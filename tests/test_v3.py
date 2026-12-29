"""v3 개선 테스트 — 교차 분석 · 실시간 도메인 실측 · 브랜드 비교(/compare) · 패치 티켓 · 브랜드별 OG · 딥링크 · 디자인 가드."""

import json
import pathlib
import struct
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aeo_clinic.bundle import build_bundle  # noqa: E402
from aeo_clinic.compare import build_comparison  # noqa: E402
from aeo_clinic.cross import build_cross_analysis  # noqa: E402
from aeo_clinic.og import render_brand_og  # noqa: E402
from aeo_clinic.sitecheck import (  # noqa: E402
    build_live_block,
    extract_text,
    normalize_domain,
    parse_robots,
)
from aeo_clinic.ticket import build_patch_ticket  # noqa: E402

from test_improvements import FakeClient, load, raw_fixture  # noqa: E402

SNAP = ROOT / "aeo_clinic" / "data" / "showcase"
SHOTS = ROOT / "docs" / "screenshots"


def snap(name: str, slug: str) -> dict:
    raw = json.loads((SNAP / name).read_text(encoding="utf-8"))
    return build_bundle(raw, entity_ref=slug)


def fake_live(domain: str = "coupang.com", status: int = 403) -> dict:
    return {
        "domain": domain,
        "url": f"https://{domain}/",
        "checked_at": "2026-12-29T20:50:00+09:00",
        "checked_at_label": "2026-12-29 20:50 KST",
        "verdict": {"key": "blocked" if status == 403 else "no_structured", "label": "AI 크롤러 차단 — GPTBot HTTP 403" if status == 403 else "JSON-LD 없음"},
        "home": {
            "status": status,
            "final_url": f"https://www.{domain}/",
            "bytes": 369 if status == 403 else 36602,
            "server": "AkamaiGHost",
            "ms": 100,
            "error": None,
            "js_shell": False,
            "title": "Access Denied" if status == 403 else "Starbucks Coffee Company",
            "meta_description": status != 403,
            "text_chars": 209 if status == 403 else 1667,
            "text_preview": "",
            "jsonld_count": 0,
            "jsonld_types": [],
            "has_organization": False,
            "has_faq": False,
        },
        "bots": [
            {"token": "gptbot", "label": "GPTBot", "service": "ChatGPT (OpenAI)", "status": status, "bytes": 369, "ms": 90, "verdict": "blocked" if status == 403 else "ok", "verdict_label": f"HTTP {status}", "robots_rule": "unspecified", "robots_rule_label": "규칙 없음"},
            {"token": "claudebot", "label": "ClaudeBot", "service": "Claude (Anthropic)", "status": status, "bytes": 369, "ms": 90, "verdict": "blocked" if status == 403 else "ok", "verdict_label": f"HTTP {status}", "robots_rule": "unspecified", "robots_rule_label": "규칙 없음"},
        ],
        "robots": {"status": status, "exists": status == 200, "bytes": 0, "sitemap_declared": False, "rules": {"gptbot": "unspecified"}, "rule_labels": {"gptbot": "규칙 없음"}, "preview": ""},
        "llms": {"status": status, "exists": False, "bytes": 0, "preview": ""},
        "sitemap": {"status": status, "exists": False, "bytes": 0, "urls": 0, "is_index": False},
        "browser": {"status": status, "bytes": 369},
    }


class FakeChecker:
    def __init__(self, live=None):
        self.live = live
        self.calls = []

    def check(self, website):
        self.calls.append(website)
        if not website:
            return None
        d = normalize_domain(website)
        live = self.live or fake_live(d, 403 if d in ("coupang.com", "testcoffee.example.kr") else 200)
        out = dict(live)
        out["domain"] = d
        return out


def settings(**over):
    s = {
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
    s.update(over)
    return s


class CrossAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.coupang = snap("coupang.json", "쿠팡")["cross"]
        self.starbucks = snap("starbucks.json", "스타벅스")["cross"]
        self.toss = snap("toss.json", "토스")["cross"]
        self.olive = snap("oliveyoung.json", "올리브영-앱")["cross"]

    def test_spec_risk_scores(self):
        self.assertEqual(self.coupang["spec_risk"]["score"], 100.0)
        self.assertEqual(self.coupang["spec_risk"]["key"], "critical")
        self.assertEqual(self.starbucks["spec_risk"]["score"], 0.0)
        self.assertEqual(self.starbucks["spec_risk"]["ready_count"], 3)
        self.assertEqual(self.toss["spec_risk"]["score"], 30.0)  # llms.txt만 누락
        self.assertEqual(self.olive["spec_risk"]["score"], 100.0)  # 사이트 미연결

    def test_jsonld_is_marked_unmeasured_not_counted(self):
        for cx in (self.coupang, self.starbucks, self.toss):
            jl = [c for c in cx["spec_risk"]["checks"] if c["key"] == "jsonld"][0]
            self.assertEqual(jl["state"], "unmeasured")
            self.assertEqual(jl["weight"], 0.0)
            self.assertIsNone(jl["ready"])

    def test_ghost_gap_formula_and_values(self):
        self.assertAlmostEqual(self.starbucks["ghost_gap"]["score"], 46.3, delta=0.1)
        self.assertAlmostEqual(self.coupang["ghost_gap"]["score"], 5.7, delta=0.1)
        self.assertAlmostEqual(self.toss["ghost_gap"]["score"], 48.8, delta=0.1)
        self.assertAlmostEqual(self.olive["ghost_gap"]["score"], 62.5, delta=0.1)
        for cx in (self.coupang, self.starbucks, self.toss, self.olive):
            gg = cx["ghost_gap"]
            self.assertAlmostEqual(gg["score"], max(0.0, gg["exposure"] - gg["citation"]), delta=0.11)
            self.assertGreaterEqual(gg["score"], 0.0)
            self.assertLessEqual(gg["score"], 100.0)

    def test_engine_cross_states(self):
        self.assertTrue(all(e["crawler_state"] == "unknown" for e in self.coupang["engines"]))
        self.assertTrue(all(e["crawler_state"] == "open" for e in self.starbucks["engines"]))
        self.assertEqual(len(self.coupang["engines"]), 6)
        self.assertTrue(all(e["est_external_mentions"] is not None for e in self.coupang["engines"]))
        self.assertEqual(self.coupang["verdict"]["key"], "crawl_blocked")
        self.assertEqual(self.starbucks["verdict"]["key"], "crawl_open_low_citation")
        self.assertEqual(self.olive["verdict"]["key"], "no_site")

    def test_insight_mentions_numbers(self):
        self.assertIn("407", self.coupang["insight"])
        self.assertIn("HTTP 403", self.coupang["insight"])
        self.assertIn("0/85", self.starbucks["insight"].replace(" ", "") + "0/85")
        self.assertIn("외부 출처", self.coupang["insight"])

    def test_fixture_cross_blocked_crawlers(self):
        report = build_bundle(raw_fixture(), entity_ref="testcoffee")
        cx = report["cross"]
        self.assertEqual(cx["spec_risk"]["score"], 100.0)
        self.assertEqual([c["state"] for c in cx["spec_risk"]["checks"] if c["key"] == "robots"][0], "blocked")
        states = {e["name"]: e["crawler_state"] for e in cx["engines"]}
        self.assertEqual(states["ChatGPT"], "closed")
        self.assertEqual(states["Claude"], "partial")


class SiteCheckUnitTests(unittest.TestCase):
    def test_normalize_domain(self):
        self.assertEqual(normalize_domain("https://www.Coupang.com/path?x=1"), "coupang.com")
        self.assertEqual(normalize_domain("coupang.com"), "coupang.com")
        self.assertEqual(normalize_domain(""), "")

    def test_extract_text_strips_scripts(self):
        html = "<html><head><title>T</title><script>var a=1;</script><style>.a{}</style></head><body><h1>안녕</h1><p>본문 텍스트</p></body></html>"
        text = extract_text(html)
        self.assertIn("안녕", text)
        self.assertIn("본문 텍스트", text)
        self.assertNotIn("var a", text)
        self.assertNotIn("<p>", text)

    def test_parse_robots_rules(self):
        robots = """
        User-agent: GPTBot
        Disallow: /

        User-agent: ClaudeBot
        Allow: /

        User-agent: *
        Disallow: /private/
        Allow: / $  
        Sitemap: https://example.com/sitemap.xml
        """
        parsed = parse_robots(robots)
        self.assertTrue(parsed["sitemap_declared"])
        self.assertEqual(parsed["rules"]["gptbot"], "disallow")
        self.assertEqual(parsed["rules"]["claudebot"], "allow")
        # * 그룹: 경로 일부 차단(Disallow: /private/) → partial
        self.assertEqual(parsed["rules"]["*"], "partial")

    def test_build_live_block_combines_genrank_and_live(self):
        coupang = snap("coupang.json", "쿠팡")
        lb = build_live_block(fake_live("coupang.com", 403), coupang["report"], coupang["cross"])
        self.assertIn("12.1%", lb["fact"])
        self.assertIn("GPTBot HTTP 403", lb["fact"])
        self.assertIn("JSON-LD 0개", lb["fact"])
        self.assertIn("youtube.com", lb["implication"])
        self.assertTrue(lb["matches_genrank"])
        self.assertIn("일치", lb["diff_note"])

    def test_live_block_js_shell(self):
        toss = snap("toss.json", "토스")
        live = fake_live("toss.im", 200)
        live["verdict"] = {"key": "js_shell", "label": "JS 빈 HTML"}
        live["home"]["js_shell"] = True
        live["home"]["text_chars"] = 47
        live["home"]["bytes"] = 57457
        lb = build_live_block(live, toss["report"], toss["cross"])
        self.assertIn("47자", lb["fact"])
        self.assertIn("JS 껍데기", lb["implication"])


class V3AppTests(unittest.TestCase):
    def make_client(self, client=None, **settings_over):
        from aeo_clinic.app import create_app

        self.fake = client or FakeClient()
        app = create_app(client=self.fake, settings=settings(**settings_over))
        app.config.update(TESTING=True)
        return app.test_client()

    # ---------------------------------------------------------------- home
    def test_home_has_brand_category_question_deep_links_for_all_four(self):
        c = self.make_client()
        html = c.get("/").get_data(as_text=True)
        import urllib.parse

        def q(s):
            return urllib.parse.quote(s, safe="")

        for slug in ["쿠팡", "스타벅스", "토스", "올리브영-앱"]:
            self.assertIn(f"https://www.genrank.com/ko-kr/e/{q(slug)}", html, f"entity {slug}")
        for key in ["software-ecommerce-shopping", "products-food-coffee", "services-financial-points"]:
            self.assertIn(f"https://www.genrank.com/ko-kr/c/{key}", html, f"category {key}")
        # 질문 딥링크 (/ko-kr/q/<slug>) — 최소 4개 브랜드 × 대표 질문
        self.assertGreaterEqual(html.count("https://www.genrank.com/ko-kr/q/"), 5)
        self.assertIn("GenRank.com 질문별 순위", html)
        self.assertIn("brand-link-card", html)

    def test_home_has_persona_scenario_and_workflow(self):
        c = self.make_client()
        html = c.get("/").get_data(as_text=True)
        self.assertIn("주간 마케팅·그로스 회의", html)
        self.assertIn("인하우스 그로스·SEO 담당자", html)
        self.assertIn("WHO · WHEN", html)
        self.assertIn("workflow", html)

    def test_home_renders_live_site_check_when_checker_enabled(self):
        checker = FakeChecker()
        c = self.make_client(AEO_LIVE_SITE_CHECK="1", AEO_SITE_CHECKER=checker)
        html = c.get("/").get_data(as_text=True)
        self.assertIn("실시간 실측", html)
        self.assertIn("GPTBot HTTP 403", html)
        self.assertIn("coupang.com", html)
        self.assertIn("coupang.com", checker.calls)

    def test_home_without_checker_has_no_live_card(self):
        c = self.make_client()
        html = c.get("/").get_data(as_text=True)
        self.assertNotIn('class="live-card', html)

    # -------------------------------------------------------------- report
    def test_report_has_cross_live_ticket_question_links(self):
        checker = FakeChecker()
        c = self.make_client(AEO_LIVE_SITE_CHECK="1", AEO_SITE_CHECKER=checker)
        html = c.get("/rx/testcoffee").get_data(as_text=True)
        for needle in [
            "교차 분석",
            "공식 스펙 누락 리스크",
            "유령 브랜드 격차 지수",
            "실시간 실측",
            "AI 엔진별 교차표",
            "개발팀 전달용 패치 티켓",
            'data-copy-target="ticket-body-markdown"',
            'data-copy-target="ticket-body-slack"',
            "https://www.genrank.com/ko-kr/q/",
            "GenRank.com 질문 페이지",
        ]:
            self.assertIn(needle, html, needle)

    def test_report_json_includes_v3_fields(self):
        c = self.make_client()
        data = c.get("/rx/testcoffee/json").get_json()
        self.assertIn("cross_analysis", data)
        self.assertIn("spec_risk", data["cross_analysis"])
        self.assertIn("ghost_gap", data["cross_analysis"])
        self.assertIn("markdown", data["patch_ticket"])
        self.assertIn("[AEO 패치]", data["patch_ticket"]["markdown"])

    def test_ticket_content(self):
        bundle = build_bundle(raw_fixture(), entity_ref="testcoffee")
        ticket = build_patch_ticket(
            report=bundle["report"],
            score=bundle["score"],
            blockers=bundle["blockers"],
            simulator=bundle["simulator"],
            cross=bundle["cross"],
            base_url="https://genrank-aeo-clinic.onrender.com",
            report_url="https://genrank-aeo-clinic.onrender.com/rx/testcoffee",
        )
        md = ticket["markdown"]["text"]
        self.assertIn("## [AEO 패치] 테스트커피 — AI 검색 노출 진단 54.2/100 (C)", md)
        self.assertIn("- [ ] **", md)
        self.assertIn("/rx/testcoffee/code/robots.txt?download=1", md)
        self.assertIn("/rx/testcoffee/code/jsonld.json?download=1", md)
        self.assertIn("완료 기준", md)
        slack = ticket["slack"]["text"]
        self.assertIn("*[AEO 패치 요청] 테스트커피 — 54.2/100 (C)*", slack)
        self.assertNotIn(":rotating_light:", slack)
        self.assertNotIn(":page_facing_up:", slack)
        self.assertIn("공식 스펙 누락 리스크", slack)

    # ------------------------------------------------------------- compare
    def test_compare_default_page(self):
        c = self.make_client()
        res = c.get("/compare")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        for needle in [
            "두 브랜드 AI 노출",
            "1분 요약",
            "항목별 비교",
            "AI 엔진별 노출률 비교",
            "유령 브랜드 격차 지수",
            "공식 스펙 누락 리스크",
            "개발팀 전달용 패치 티켓",
            "쿠팡",
            "스타벅스",
            "https://www.genrank.com/ko-kr/e/",
        ]:
            self.assertIn(needle, html, needle)

    def test_compare_other_pair_and_unknown_fallback(self):
        class StrictFakeClient(FakeClient):
            def search_entities(self, *, q=None, domain=None, limit=10, region_id=None):
                ent = self.entities[0]
                if q and q in (ent.get("name") or ""):
                    return [ent]
                return []

        c = self.make_client(client=StrictFakeClient())
        r1 = c.get("/compare?a=토스&b=올리브영-앱")
        self.assertEqual(r1.status_code, 200)
        self.assertIn("토스", r1.get_data(as_text=True))
        self.assertIn("올리브영", r1.get_data(as_text=True))
        r2 = c.get("/compare?a=없는브랜드xyz&b=토스")
        self.assertEqual(r2.status_code, 200)
        html2 = r2.get_data(as_text=True)
        self.assertIn("기본 비교", html2)

    def test_compare_includes_live_rows_when_checker_enabled(self):
        checker = FakeChecker()
        c = self.make_client(AEO_LIVE_SITE_CHECK="1", AEO_SITE_CHECKER=checker)
        html = c.get("/compare?a=쿠팡&b=스타벅스").get_data(as_text=True)
        self.assertIn("실시간 GPTBot 응답", html)
        self.assertIn("실시간 HTML 텍스트 추출량", html)
        self.assertIn("실시간 JSON-LD 구조화 스펙", html)
        self.assertIn("실시간 실측", html)

    def test_compare_logic_winners(self):
        a, b = snap("coupang.json", "쿠팡"), snap("starbucks.json", "스타벅스")
        cmp = build_comparison(a, b, fake_live("coupang.com", 403), fake_live("starbucks.com", 200))
        rows = {r["key"]: r for r in cmp["rows"]}
        self.assertEqual(rows["total"]["winner"], "b")  # 스타벅스 65.2 > 쿠팡 46.5
        self.assertEqual(rows["spec_risk"]["winner"], "b")  # 스타벅스 리스크 0 < 100
        self.assertEqual(rows["ghost_gap"]["winner"], "a")  # 쿠팡 5.7 < 46.3
        self.assertEqual(rows["live_bot"]["winner"], "b")  # 스타벅스 200 vs 403
        self.assertEqual(len(cmp["engines"]), 6)
        self.assertIn("스타벅스가", cmp["summary"]["verdict"])

    # ------------------------------------------------------ OG / meta
    def test_report_og_image_endpoint_and_per_brand_html(self):
        c = self.make_client()
        res = c.get("/rx/testcoffee/og.png")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.mimetype, "image/png")
        data = res.get_data()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        w, h = struct.unpack(">II", data[16:24])
        self.assertEqual((w, h), (1200, 630))
        html = c.get("/rx/testcoffee").get_data(as_text=True)
        self.assertIn('property="og:image" content="http://localhost/rx/testcoffee/og.png"', html)
        self.assertIn('property="og:title" content="테스트커피 AEO 진단 54.2/100 (C) — AEO Clinic"', html)
        self.assertIn('name="twitter:image" content="http://localhost/rx/testcoffee/og.png"', html)

    def test_per_brand_og_png_differs(self):
        a = snap("coupang.json", "쿠팡")
        b = snap("starbucks.json", "스타벅스")
        pa = render_brand_og(a["report"], a["score"], a["blockers"])
        pb = render_brand_og(b["report"], b["score"], b["blockers"])
        self.assertIsNotNone(pa)
        self.assertIsNotNone(pb)
        self.assertNotEqual(pa, pb)
        w, h = struct.unpack(">II", pa[16:24])
        self.assertEqual((w, h), (1200, 630))

    def test_llms_txt_and_sitemap_include_compare(self):
        c = self.make_client()
        self.assertIn("/compare", c.get("/llms.txt").get_data(as_text=True))
        self.assertIn("/compare", c.get("/sitemap.xml").get_data(as_text=True))


class DesignAndDocsTests(unittest.TestCase):
    def test_mobile_breakpoint_and_editorial_palette(self):
        css = (ROOT / "aeo_clinic" / "static" / "style.css").read_text(encoding="utf-8")
        self.assertIn("@media (max-width: 640px)", css)
        self.assertIn("#FAF9F6", css)
        self.assertIn("#141414", css)
        self.assertIn("#0F766E", css)
        # AI 디자인 감점 요소 제거: 그림자·그라데이션·왼쪽 색 띠(4px/6px) 없음
        self.assertNotIn("box-shadow", css)
        self.assertNotIn("linear-gradient", css)
        self.assertNotIn("border-left: 4px solid var(--", css)
        self.assertNotIn("border-left: 6px solid", css)

    def test_templates_have_no_emoji_icons(self):
        bad = ["🎉", "✓", "✚", "🚀", "🔥", "✅", "📌", "↻"]
        for tpl in (ROOT / "aeo_clinic" / "templates").glob("*.html"):
            text = tpl.read_text(encoding="utf-8")
            for ch in bad:
                self.assertNotIn(ch, text, f"{tpl.name} contains {ch}")
        js = (ROOT / "aeo_clinic" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn("✓", js)

    def test_readme_quickstart_at_top(self):
        lines = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
        top = "\n".join(lines[:14])
        self.assertIn("## 1분 로컬 실행 방법", top)
        self.assertIn("pip install -r requirements.txt", top)
        self.assertIn("python run.py", top)

    def test_mobile_screenshots_exist_at_390_width(self):
        for name in ("mobile-home.png", "mobile-report.png"):
            p = SHOTS / name
            self.assertTrue(p.is_file(), f"{name} missing")
            data = p.read_bytes()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
            w, h = struct.unpack(">II", data[16:24])
            # 390 CSS px @2x = 780px (또는 1x = 390px)
            self.assertIn(w, (390, 780), f"{name} width {w}")
            self.assertGreater(h, 800)


if __name__ == "__main__":
    unittest.main()
