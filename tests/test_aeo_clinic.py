import copy
import json
import pathlib
import sys
import unittest
from urllib.parse import quote

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aeo_clinic.diagnosis import audit_site, build_report  # noqa: E402
from aeo_clinic.genrank import (  # noqa: E402
    GenRankError,
    category_page_url,
    entity_page_url,
)
from aeo_clinic.prescription import build_prescriptions  # noqa: E402

FX = pathlib.Path(__file__).resolve().parent / "fixtures"


def load(name: str) -> dict:
    return json.loads((FX / f"{name}.json").read_text(encoding="utf-8"))


def raw_fixture() -> dict:
    return {
        "overview": load("overview"),
        "matrix": load("matrix"),
        "history": load("history"),
        "graph": load("graph"),
    }


class FakeClient:
    configured = True

    def __init__(self, raw=None, entities=None, categories=None, fail=None):
        self.raw = raw or raw_fixture()
        self.entities = entities if entities is not None else [load("search_entity")]
        self.categories = categories if categories is not None else load("categories_search")["categories"]
        self.fail = fail
        self.calls = []

    def get_overview(self, entity_id, *, region_id=None):
        self.calls.append(("overview", entity_id))
        if self.fail:
            raise self.fail
        return self.raw["overview"], {"cached": False}

    def get_matrix(self, key, *, limit=5, pin=None):
        self.calls.append(("matrix", key))
        return self.raw["matrix"], {"cached": False}

    def get_history(self, key, *, weeks=4, top=5, entity=None):
        self.calls.append(("history", key))
        return self.raw["history"], {"cached": False}

    def get_graph(self, key, *, nodes=25, min_answers=2, domains=10):
        self.calls.append(("graph", key))
        return self.raw["graph"], {"cached": False}

    def search_entities(self, *, q=None, domain=None, limit=10, region_id=None):
        return self.entities

    def search_categories(self, *, q=None, limit=10):
        return self.categories


class DiagnosisTests(unittest.TestCase):
    def setUp(self):
        self.report = build_report(raw_fixture(), entity_ref="testcoffee")

    def test_surface_scores(self):
        r = self.report
        self.assertEqual(len(r["surfaces"]), 6)
        names = [s["name"] for s in r["surfaces"]]
        self.assertIn("ChatGPT", names)
        self.assertIn("네이버 AI탭", names)
        weak = r["weakest_surface"]
        strong = r["strongest_surface"]
        self.assertEqual(weak["name"], "ChatGPT")
        self.assertEqual((weak["mentions"], weak["trials"]), (0, 24))
        self.assertEqual(strong["name"], "네이버 AI탭")
        self.assertEqual((strong["mentions"], strong["trials"]), (10, 24))

    def test_trend_and_rivals(self):
        r = self.report
        self.assertEqual(r["trend"]["delta"], 3)  # 7위 → 4위
        self.assertEqual(len(r["trend"]["points"]), 4)
        self.assertEqual(r["rivals"][0]["name"], "모카하우스")
        self.assertEqual(r["rivals"][0]["answers"], 22)

    def test_site_audit(self):
        sa = self.report["site_audit"]
        self.assertTrue(sa["present"])
        self.assertEqual(sa["host"], "testcoffee.example.kr")
        self.assertEqual(sa["ai_closed"], ["google-extended", "gptbot", "perplexitybot"])
        self.assertEqual(sa["ai_partial"], ["claudebot"])
        self.assertEqual(sa["cited_answers"], 0)
        self.assertFalse(sa["sitemap"])
        self.assertFalse(sa["llms_txt"])

    def test_audit_site_null(self):
        self.assertEqual(audit_site(None), {"present": False})

    def test_primary_category(self):
        self.assertEqual(self.report["primary_category"]["key"], "places-cafes")
        self.assertEqual(self.report["primary_category"]["rank"], 4)
        self.assertEqual(self.report["links"]["entity"], "https://www.genrank.com/ko-kr/e/testcoffee")
        self.assertEqual(self.report["links"]["category"], "https://www.genrank.com/ko-kr/c/places-cafes")

    def test_primary_key_override(self):
        r = build_report(raw_fixture(), entity_ref="testcoffee", primary_key="places-dining")
        self.assertEqual(r["primary_category"]["key"], "places-dining")
        self.assertEqual(r["links"]["category"], "https://www.genrank.com/ko-kr/c/places-dining")


class PrescriptionTests(unittest.TestCase):
    def test_three_cards_and_evidence(self):
        report = build_report(raw_fixture(), entity_ref="testcoffee")
        cards = build_prescriptions(report)
        self.assertEqual([c["key"] for c in cards], ["crawler", "citation", "content"])
        crawler, citation, content = cards

        self.assertEqual(crawler["severity"], "high")
        self.assertIn("AI 크롤러", crawler["title"])
        self.assertIn("OpenAI GPTBot", crawler["title"])
        self.assertTrue(any("robots.txt" in a for a in crawler["actions"]))
        self.assertTrue(any("sitemap" in a for a in crawler["actions"]))

        self.assertEqual(citation["severity"], "high")
        self.assertIn("blog.naver.com", citation["title"])
        self.assertEqual(citation["link"]["url"], "https://www.genrank.com/ko-kr/sources")

        self.assertEqual(content["severity"], "high")
        self.assertIn("ChatGPT", content["title"])
        self.assertIn("0/24", content["title"])
        self.assertIn("성수동에서 스페셜티 커피 맛있는 카페 추천해 줘", content["title"])
        self.assertTrue(any("▲3" in a for a in content["actions"]))

        for c in cards:
            self.assertTrue(c["evidence"], c["key"])
            self.assertGreaterEqual(len(c["actions"]), 2, c["key"])
            self.assertTrue(c["link"]["url"].startswith("https://www.genrank.com/"))
            self.assertTrue(c["why"])

    def test_good_site_flips_card1(self):
        raw = raw_fixture()
        site = raw["overview"]["entity"]["site"]
        site["reading"]["crawlers"] = {
            "gptbot": "open",
            "claudebot": "open",
            "perplexitybot": "open",
            "googlebot": "open",
            "yeti": "open",
        }
        site["reading"]["sitemap"] = True
        site["reading"]["llms_txt"] = True
        site["cited_answers"] = 5
        report = build_report(raw, entity_ref="testcoffee")
        cards = build_prescriptions(report)
        self.assertEqual(cards[0]["severity"], "good")
        self.assertIn("열려 있습니다", cards[0]["title"])
        self.assertIn(cards[1]["severity"], ("good", "medium"))
        self.assertIn("인용", cards[1]["title"])

    def test_missing_site(self):
        raw = raw_fixture()
        raw["overview"]["entity"]["site"] = None
        report = build_report(raw, entity_ref="testcoffee")
        cards = build_prescriptions(report)
        self.assertEqual(cards[0]["severity"], "medium")
        self.assertEqual(cards[1]["severity"], "medium")
        self.assertIn("홈페이지", cards[0]["title"])

    def test_no_categories(self):
        raw = raw_fixture()
        raw["overview"]["categories"] = []
        report = build_report(raw, entity_ref="testcoffee")
        self.assertIsNone(report["primary_category"])
        cards = build_prescriptions(report)
        self.assertEqual(cards[2]["severity"], "high")
        self.assertIn("카테고리", cards[2]["title"])


class AppTests(unittest.TestCase):
    def make_client(self):
        from aeo_clinic.app import create_app

        settings = {
            "GENRANK_API_KEY": "test",
            "GENRANK_API_BASE": "https://www.genrank.com/api/v2",
            "GENRANK_SITE_BASE": "https://www.genrank.com",
            "GENRANK_LANGUAGE": "ko",
            "GENRANK_MINUTE_LIMIT": 30,
            "AEO_CACHE_DIR": str(ROOT / "var" / "test-cache"),
            "AEO_CACHE_TTL": 3600,
            "AEO_FIXTURES_DIR": "",
            "FLASK_SECRET_KEY": "test",
        }
        self.fake = FakeClient()
        app = create_app(client=self.fake, settings=settings)
        app.config.update(TESTING=True)
        return app.test_client()

    def test_index(self):
        c = self.make_client()
        res = c.get("/")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn("AEO Clinic", html)
        self.assertIn("출처: GenRank.com", html)

    def test_search_redirects_single_match(self):
        c = self.make_client()
        res = c.get("/search?q=테스트커피")
        self.assertEqual(res.status_code, 302)
        self.assertIn("/rx/testcoffee", res.headers["Location"])

    def test_search_domain(self):
        c = self.make_client()
        res = c.get("/search?q=testcoffee.example.kr")
        self.assertEqual(res.status_code, 302)

    def test_search_not_found(self):
        c = self.make_client()
        self.fake.entities = []
        res = c.get("/search?q=없는브랜드")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn("아직 AI가", html)
        self.assertIn("카페 및 베이커리", html)
        self.assertIn("출처: GenRank.com", html)

    def test_report_page(self):
        c = self.make_client()
        res = c.get("/rx/testcoffee")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        for needle in [
            "출처: GenRank.com",
            "6개 AI 성적표",
            "오늘 할 일 3가지",
            "ChatGPT",
            "네이버 AI탭",
            "AI 접근성",
            "OpenAI GPTBot",
            "성수동에서 스페셜티 커피 맛있는 카페 추천해 줘",
            "https://www.genrank.com/ko-kr/e/testcoffee",
            "https://www.genrank.com/ko-kr/c/places-cafes",
            "GenRank.com",
        ]:
            self.assertIn(needle, html, needle)

    def test_report_json(self):
        c = self.make_client()
        res = c.get("/rx/testcoffee/json")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["report"]["entity"]["name"], "테스트커피")
        self.assertEqual(len(data["prescriptions"]), 3)

    def test_error_page_rate_limit(self):
        c = self.make_client()
        self.fake.fail = GenRankError(429, "RATE_LIMITED", "per-minute limit reached", retry_after=23)
        res = c.get("/rx/testcoffee")
        self.assertEqual(res.status_code, 429)
        html = res.get_data(as_text=True)
        self.assertIn("약 23초", html)
        self.assertIn("출처: GenRank.com", html)

    def test_healthz_and_robots(self):
        c = self.make_client()
        self.assertEqual(c.get("/healthz").get_json()["configured"], True)
        self.assertIn("Allow: /", c.get("/robots.txt").get_data(as_text=True))

    def test_offline_fixture_mode(self):
        from aeo_clinic.app import create_app

        settings = {
            "GENRANK_API_KEY": "",
            "GENRANK_API_BASE": "https://www.genrank.com/api/v2",
            "GENRANK_SITE_BASE": "https://www.genrank.com",
            "GENRANK_LANGUAGE": "ko",
            "GENRANK_MINUTE_LIMIT": 30,
            "AEO_CACHE_DIR": str(ROOT / "var" / "test-cache"),
            "AEO_CACHE_TTL": 3600,
            "AEO_FIXTURES_DIR": str(FX),
            "FLASK_SECRET_KEY": "test",
        }
        app = create_app(settings=settings)
        app.config.update(TESTING=True)
        c = app.test_client()
        self.assertEqual(c.get("/rx/testcoffee").status_code, 200)
        self.assertEqual(c.get("/healthz").get_json()["configured"], True)


class HelperTests(unittest.TestCase):
    def test_split_query(self):
        from aeo_clinic.app import split_query

        self.assertEqual(split_query("쿠팡"), ("쿠팡", None))
        self.assertEqual(split_query("testcoffee.example.kr"), (None, "testcoffee.example.kr"))
        self.assertEqual(split_query("https://www.Example.co.kr/menu?x=1"), (None, "example.co.kr"))
        self.assertEqual(split_query("스타 벅스"), ("스타 벅스", None))
        self.assertEqual(split_query(""), (None, None))

    def test_url_helpers_encode_korean(self):
        self.assertEqual(entity_page_url("테스트커피"), "https://www.genrank.com/ko-kr/e/" + quote("테스트커피"))
        self.assertEqual(category_page_url("places-cafes"), "https://www.genrank.com/ko-kr/c/places-cafes")


if __name__ == "__main__":
    unittest.main()
