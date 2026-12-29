"""v2 개선(첫 화면 쇼케이스 · AEO 점수 · 처방 코드 3종 · 시뮬레이터 · OG 메타) 테스트."""

import json
import pathlib
import struct
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aeo_clinic.bundle import build_bundle  # noqa: E402
from aeo_clinic.diagnosis import build_report  # noqa: E402
from aeo_clinic.genrank import GenRankError  # noqa: E402
from aeo_clinic.prescription_code import build_code_pack  # noqa: E402
from aeo_clinic.scoring import (  # noqa: E402
    build_aeo_score,
    build_blockers,
    build_simulator,
    grade_for,
)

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

    def get_overview(self, entity_id, *, region_id=None):
        if self.fail:
            raise self.fail
        return self.raw["overview"], {"cached": False}

    def get_matrix(self, key, *, limit=5, pin=None):
        return self.raw["matrix"], {"cached": False}

    def get_history(self, key, *, weeks=4, top=5, entity=None):
        return self.raw["history"], {"cached": False}

    def get_graph(self, key, *, nodes=25, min_answers=2, domains=10):
        return self.raw["graph"], {"cached": False}

    def search_entities(self, *, q=None, domain=None, limit=10, region_id=None):
        return self.entities

    def search_categories(self, *, q=None, limit=10):
        return self.categories[:limit]


class ScoringTests(unittest.TestCase):
    def setUp(self):
        self.report = build_report(raw_fixture(), entity_ref="testcoffee")
        self.score = build_aeo_score(self.report)

    def test_parts_sum_to_total(self):
        parts_sum = round(sum(p["points"] for p in self.score["parts"]), 1)
        self.assertEqual(parts_sum, self.score["total"])
        self.assertEqual([p["max"] for p in self.score["parts"]], [35.0, 15.0, 25.0, 25.0])
        self.assertTrue(0 <= self.score["total"] <= 100)

    def test_expected_testcoffee_values(self):
        parts = {p["key"]: p["points"] for p in self.score["parts"]}
        self.assertEqual(parts["visibility"], 24.5)  # 0.28 / 0.40 * 35
        self.assertEqual(parts["coverage"], 12.5)  # 5 of 6 engines mentioned
        self.assertEqual(parts["citation"], 4.0)  # cited 0, website linked 4
        self.assertEqual(parts["site"], 13.2)  # http 5 + crawlers 2.2 + robots 3 + links 3
        self.assertEqual(self.score["total"], 54.2)
        self.assertEqual(self.score["grade"]["letter"], "C")

    def test_grade_bands(self):
        self.assertEqual(grade_for(80.0)["letter"], "A")
        self.assertEqual(grade_for(79.9)["letter"], "B")
        self.assertEqual(grade_for(65.0)["letter"], "B")
        self.assertEqual(grade_for(50.0)["letter"], "C")
        self.assertEqual(grade_for(35.0)["letter"], "D")
        self.assertEqual(grade_for(0)["letter"], "E")

    def test_unknown_site_scores_zero_site_part(self):
        raw = raw_fixture()
        raw["overview"]["entity"]["site"] = None
        report = build_report(raw, entity_ref="testcoffee")
        score = build_aeo_score(report)
        parts = {p["key"]: p["points"] for p in score["parts"]}
        self.assertEqual(parts["site"], 0.0)
        self.assertEqual(parts["citation"], 0.0)

    def test_blockers_top3(self):
        blockers = build_blockers(self.report, self.score)
        self.assertEqual(len(blockers), 3)
        self.assertEqual([b["rank"] for b in blockers], [1, 2, 3])
        self.assertIn("AI 크롤러", blockers[0]["title"])
        self.assertIn("인용하지 않음", blockers[1]["title"])
        self.assertIn("sitemap.xml", blockers[2]["title"])
        for b in blockers:
            self.assertTrue(b["title"])
            self.assertTrue(b["detail"])

    def test_simulator_gains_match_total_deficit(self):
        sim = build_simulator(self.report, self.score)
        self.assertEqual(sim["before"], self.score["total"])
        self.assertEqual(sim["max_after"], 100.0)
        self.assertAlmostEqual(
            sum(f["gain"] for f in sim["fixes"]), 100.0 - self.score["total"], delta=0.11
        )
        ids = [f["id"] for f in sim["fixes"]]
        self.assertEqual(len(ids), len(set(ids)), "fix id must be unique")
        self.assertTrue(all(f["gain"] > 0 for f in sim["fixes"]))
        self.assertTrue(any(f["id"] == "robots" for f in sim["fixes"]))
        self.assertTrue(any(f["id"] == "jsonld" for f in sim["fixes"]))

    def test_code_pack(self):
        codes = build_code_pack(self.report, self.score)
        self.assertEqual(set(codes), {"robots", "llms", "jsonld"})

        robots = codes["robots"]["code"]
        self.assertIn("User-agent: GPTBot", robots)
        self.assertIn("Allow: /", robots)
        self.assertIn("Sitemap: https://testcoffee.example.kr/sitemap.xml", robots)
        self.assertIn("OpenAI GPTBot", robots)  # 차단된 크롤러 안내
        self.assertEqual(codes["robots"]["filename"], "robots.txt")

        llms = codes["llms"]["code"]
        self.assertTrue(llms.startswith("# 테스트커피"))
        self.assertIn("성수동에서 스페셜티 커피 맛있는 카페 추천해 줘", llms)
        self.assertIn("GenRank.com", llms)
        self.assertIn("llms.txt", llms)

        payload = json.loads(codes["jsonld"]["raw"])
        graph = payload["@graph"]
        self.assertEqual([g["@type"] for g in graph], ["Organization", "FAQPage"])
        self.assertEqual(graph[0]["name"], "테스트커피")
        self.assertEqual(graph[0]["url"], "https://testcoffee.example.kr/")
        self.assertEqual(graph[0]["@id"], "https://testcoffee.example.kr/#organization")
        faq = graph[1]["mainEntity"]
        self.assertTrue(faq)
        for q in faq:
            self.assertEqual(q["@type"], "Question")
            self.assertEqual(q["acceptedAnswer"]["@type"], "Answer")
            self.assertIn("공식 답변 작성", q["acceptedAnswer"]["text"])
        self.assertIn('<script type="application/ld+json">', codes["jsonld"]["code"])

    def test_code_pack_without_website(self):
        raw = raw_fixture()
        raw["overview"]["entity"]["site"] = None
        raw["overview"]["entity"]["website"] = None
        report = build_report(raw, entity_ref="testcoffee")
        score = build_aeo_score(report)
        codes = build_code_pack(report, score)
        self.assertIn("your-domain.example", codes["robots"]["code"])
        payload = json.loads(codes["jsonld"]["raw"])
        self.assertNotIn("url", payload["@graph"][0])
        self.assertIn("공식 웹사이트가 연결되지 않아", codes["jsonld"]["code"])

    def test_bundle_keys(self):
        bundle = build_bundle(raw_fixture(), entity_ref="testcoffee")
        self.assertEqual(
            set(bundle), {"report", "cards", "score", "blockers", "simulator", "codes", "cross"}
        )


class AppV2Tests(unittest.TestCase):
    def make_client(self, client=None):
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
        self.fake = client or FakeClient()
        app = create_app(client=self.fake, settings=settings)
        app.config.update(TESTING=True)
        return app.test_client()

    # ------------------------------------------------------------ home
    def test_home_showcase_renders_real_snapshot(self):
        c = self.make_client()
        res = c.get("/")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        for needle in [
            "AEO 종합 점수",
            "AI 엔진별 노출률",
            "핵심 차단 원인 3가지",
            "showcase-tab",
            "46.5",
            "쿠팡",
            "스타벅스",
            "토스",
            "올리브영 앱",
            "처방 코드 3종 받기",
            "Before → After 점수 시뮬레이터",
            "출처: GenRank.com",
        ]:
            self.assertIn(needle, html, needle)

    def test_home_demo_tabs_switch_brand(self):
        c = self.make_client()
        res = c.get("/?demo=스타벅스")
        html = res.get_data(as_text=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn("65.2", html)
        self.assertIn('aria-current="true"', html)
        self.assertIn("스타벅스", html)

    def test_home_meta_tags_and_og_image(self):
        c = self.make_client()
        html = c.get("/").get_data(as_text=True)
        self.assertIn('property="og:image"', html)
        self.assertIn("/static/og-image.png", html)
        self.assertIn('property="og:title"', html)
        self.assertIn('property="og:description"', html)
        self.assertIn('property="og:url"', html)
        self.assertIn('name="twitter:card" content="summary_large_image"', html)
        self.assertIn('name="twitter:image"', html)
        self.assertIn('rel="canonical"', html)

    def test_home_live_showcase_success(self):
        c = self.make_client()
        res = c.get("/?demo=쿠팡&live=1")
        html = res.get_data(as_text=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn("실시간 API 진단", html)
        self.assertIn("테스트커피", html)  # FakeClient가 돌려준 실제(픽스처) 응답

    def test_home_live_showcase_falls_back_to_snapshot(self):
        failing = FakeClient(fail=GenRankError(503, "NETWORK_ERROR", "down"))
        c = self.make_client(client=failing)
        res = c.get("/?demo=쿠팡&live=1")
        html = res.get_data(as_text=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn("46.5", html)
        self.assertIn("저장된 실데이터 스냅샷", html)

    def test_og_image_static_served_1200x630(self):
        c = self.make_client()
        res = c.get("/static/og-image.png")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.mimetype, "image/png")
        data = res.get_data()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        width, height = struct.unpack(">II", data[16:24])
        self.assertEqual((width, height), (1200, 630))
        res.close()

    # ----------------------------------------------------------- report
    def test_report_has_score_blockers_codes_simulator(self):
        c = self.make_client()
        res = c.get("/rx/testcoffee")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        for needle in [
            "AEO 종합 점수",
            "54.2",
            "핵심 차단 원인 3가지",
            "바로 복붙하는 처방 코드 3종",
            "Before → After 예상 점수 시뮬레이터",
            'name="fix"',
            "data-gain=",
            "sim-before",
            "sim-after",
            "User-agent: GPTBot",
            "Organization + FAQPage JSON-LD",
            "이 진단 저장",
            "내 진단 기록",
        ]:
            self.assertIn(needle, html, needle)

    def test_report_per_brand_meta(self):
        c = self.make_client()
        html = c.get("/rx/testcoffee").get_data(as_text=True)
        self.assertIn("테스트커피 AEO 진단 54.2/100", html)
        self.assertIn('property="og:image"', html)
        # v3: 진단서마다 고유한 OG 이미지(/rx/<slug>/og.png) · canonical · og:url
        self.assertIn("/rx/testcoffee/og.png", html)
        self.assertIn('rel="canonical" href="http://localhost/rx/testcoffee"', html)
        self.assertIn('property="og:url" content="http://localhost/rx/testcoffee"', html)
        self.assertIn('name="twitter:card" content="summary_large_image"', html)

    def test_report_json_includes_v2_fields(self):
        c = self.make_client()
        res = c.get("/rx/testcoffee/json")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn("aeo_score", data)
        self.assertEqual(len(data["blockers"]), 3)
        self.assertTrue(data["simulator"]["fixes"])
        self.assertEqual(set(data["prescription_codes"]), {"robots", "llms", "jsonld"})
        self.assertEqual(len(data["prescriptions"]), 3)

    def test_code_endpoints(self):
        c = self.make_client()
        robots = c.get("/rx/testcoffee/code/robots.txt")
        self.assertEqual(robots.status_code, 200)
        self.assertTrue(robots.mimetype.startswith("text/plain"))
        self.assertIn("User-agent: GPTBot", robots.get_data(as_text=True))

        llms = c.get("/rx/testcoffee/code/llms.txt")
        self.assertEqual(llms.status_code, 200)
        self.assertTrue(llms.get_data(as_text=True).startswith("# 테스트커피"))

        jld = c.get("/rx/testcoffee/code/jsonld.json")
        self.assertEqual(jld.status_code, 200)
        payload = json.loads(jld.get_data(as_text=True))
        self.assertEqual(payload["@context"], "https://schema.org")

        dl = c.get("/rx/testcoffee/code/robots.txt?download=1")
        self.assertIn("attachment", dl.headers.get("Content-Disposition", ""))
        self.assertIn("robots.txt", dl.headers.get("Content-Disposition", ""))

        self.assertEqual(c.get("/rx/testcoffee/code/unknown").status_code, 404)

        # 확장자 없는 별칭도 동작
        self.assertEqual(c.get("/rx/testcoffee/code/jsonld").status_code, 200)
        self.assertEqual(c.get("/rx/testcoffee/code/llms").status_code, 200)

    def test_my_page_llms_and_sitemap(self):
        c = self.make_client()
        my = c.get("/my")
        self.assertEqual(my.status_code, 200)
        self.assertIn("내 진단 기록", my.get_data(as_text=True))

        llms = c.get("/llms.txt")
        self.assertEqual(llms.status_code, 200)
        self.assertIn("AEO Clinic", llms.get_data(as_text=True))

        sm = c.get("/sitemap.xml")
        self.assertEqual(sm.status_code, 200)
        xml = sm.get_data(as_text=True)
        self.assertIn("/rx/", xml)
        self.assertIn("<loc>", xml)

        robots = c.get("/robots.txt").get_data(as_text=True)
        self.assertIn("Sitemap:", robots)
        self.assertIn("Allow: /", robots)

    def test_search_validation_keeps_showcase(self):
        c = self.make_client()
        res = c.get("/search?q=가")
        self.assertEqual(res.status_code, 400)
        html = res.get_data(as_text=True)
        self.assertIn("브랜드명은 2글자 이상", html)
        self.assertIn("AEO 종합 점수", html)


if __name__ == "__main__":
    unittest.main()
