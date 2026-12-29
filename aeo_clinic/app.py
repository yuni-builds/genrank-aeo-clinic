"""AEO Clinic — AI 추천 처방전 (Flask 앱).

GenRank.com API v2(한국 지수, language=ko)로 브랜드를 진단하고
AEO 종합 점수(100점) · 핵심 차단 원인 3가지 · 처방 카드 3장 ·
바로 복붙하는 처방 코드 3종(robots.txt · llms.txt · JSON-LD) ·
Before→After 예상 점수 시뮬레이터 · 자사 사이트 크롤링 접근성 × AI 엔진 교차 분석 ·
두 브랜드 비교(/compare) · 개발팀 전달용 패치 티켓(Markdown/Slack)을 보여 준다.
모든 화면에 `출처: GenRank.com`과 해당 GenRank 페이지 딥링크를 단다.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from urllib.parse import quote

from flask import Flask, Response, abort, jsonify, redirect, render_template, request, url_for
from werkzeug.middleware.proxy_fix import ProxyFix

from .bundle import build_bundle
from .compare import build_comparison
from .config import load_settings
from .genrank import (
    GenRankClient,
    GenRankError,
    attach_live,
    category_page_url,
    entity_page_url,
)
from .og import render_brand_og
from .showcase import SHOWCASE_BRANDS, _built_snapshot, load_showcase
from .sitecheck import SiteChecker, build_live_block
from .ticket import build_patch_ticket

log = logging.getLogger(__name__)

DOMAIN_RE = re.compile(
    r"^(?:https?://)?(?:www\.)?([a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+)(?:[/?#].*)?$",
    re.IGNORECASE,
)

SAMPLE_BRANDS = ["쿠팡", "올리브영", "스타벅스", "토스"]


def split_query(raw: str) -> tuple[str | None, str | None]:
    """입력이 도메인처럼 생겼으면 (None, domain), 아니면 (name, None)."""
    q = (raw or "").strip()
    if not q or " " in q:
        return q or None, None
    m = DOMAIN_RE.match(q)
    if m and "." in m.group(1):
        return None, m.group(1).lower()
    return q, None


def create_app(client: GenRankClient | None = None, settings: dict | None = None) -> Flask:
    settings = settings or load_settings()
    app = Flask(__name__)
    app.secret_key = settings["FLASK_SECRET_KEY"]
    app.jinja_env.trim_blocks = True
    app.jinja_env.lstrip_blocks = True
    # Render 같은 리버스 프록시 뒤에서도 request.scheme/host 를 https 로 인식 (og:image 절대 URL)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=0)

    site_base = settings["GENRANK_SITE_BASE"]
    if client is None and settings.get("AEO_FIXTURES_DIR"):
        from .fixtures import FixtureClient

        client = FixtureClient(settings["AEO_FIXTURES_DIR"])
    if client is None:
        client = GenRankClient(
            settings["GENRANK_API_KEY"],
            base_url=settings["GENRANK_API_BASE"],
            language=settings["GENRANK_LANGUAGE"],
            cache_dir=settings["AEO_CACHE_DIR"],
            cache_ttl=settings["AEO_CACHE_TTL"],
            minute_limit=settings["GENRANK_MINUTE_LIMIT"],
        )
    app.config["GENRANK_CLIENT"] = client
    app.config["SITE_BASE"] = site_base

    # 실시간 대상 도메인 실측 — settings에 AEO_LIVE_SITE_CHECK="1"일 때만 켠다.
    # (테스트 settings dict에는 이 키가 없어 기본 꺼짐 → 네트워크 없이 결정적으로 동작)
    site_checker = settings.get("AEO_SITE_CHECKER")
    if site_checker is None and str(settings.get("AEO_LIVE_SITE_CHECK", "0")) == "1":
        from pathlib import Path as _Path

        site_checker = SiteChecker(
            cache_dir=_Path(settings.get("AEO_CACHE_DIR") or ".") / "sitecheck",
            ttl=int(settings.get("AEO_SITE_CHECK_TTL") or 1800),
        )
    app.config["SITE_CHECKER"] = site_checker

    def _warm_site_check():
        """첫 요청이 실측을 기다리지 않게 쇼케이스 도메인을 백그라운드에서 미리 점검."""
        try:
            for b in SHOWCASE_BRANDS:
                built = _built_snapshot(b["file"], b["slug"], site_base)
                if not built:
                    continue
                host = (built["report"].get("site_audit") or {}).get("host") or built["report"]["entity"].get("website")
                if host:
                    site_checker.check(host)
        except Exception:  # noqa: BLE001
            log.exception("site check warm-up failed")

    if isinstance(site_checker, SiteChecker):
        import threading

        threading.Thread(target=_warm_site_check, name="site-check-warmup", daemon=True).start()

    @app.template_filter("pct")
    def _fmt_pct(x):
        try:
            xf = float(x)
        except (TypeError, ValueError):
            return "—"
        return f"{xf * 100:.0f}%"

    @app.template_filter("num")
    def _fmt_num(x):
        if x is None:
            return "—"
        try:
            return f"{int(round(float(x))):,}"
        except (TypeError, ValueError):
            return str(x)

    def _ctx():
        return {
            "site_base": site_base,
            "genrank_home": f"{site_base}/ko-kr",
            "genrank_docs": f"{site_base}/data/api",
            "genrank_methodology": f"{site_base}/methodology",
            "genrank_sources": f"{site_base}/ko-kr/sources",
            "genrank_proposals": f"{site_base}/ko-kr/proposals",
            "year": datetime.now(timezone.utc).year,
        }

    def _showcase_ctx(demo: str | None, live: bool) -> dict:
        try:
            return load_showcase(demo, client=client, live=live, site_base=site_base, checker=site_checker)
        except Exception:  # 쇼케이스 실패가 첫 화면 전체를 막지 않게
            log.exception("showcase load failed")
            return {
                "showcase": None,
                "tabs": [],
                "live": False,
                "note": "쇼케이스를 불러오지 못했습니다. 아래 검색창에서 브랜드를 진단해 보세요.",
            }

    def _json_live(live: dict | None) -> dict | None:
        if not live:
            return None
        return {
            "domain": live.get("domain"),
            "checked_at": live.get("checked_at"),
            "verdict": live.get("verdict"),
            "fact": live.get("fact"),
            "implication": live.get("implication"),
            "diff_note": live.get("diff_note"),
            "home": {k: (live.get("home") or {}).get(k) for k in ("status", "bytes", "text_chars", "title", "meta_description", "jsonld_count", "has_organization", "has_faq", "js_shell")},
            "bots": [{k: b.get(k) for k in ("label", "status", "verdict", "robots_rule")} for b in live.get("bots") or []],
            "robots": {k: (live.get("robots") or {}).get(k) for k in ("status", "exists", "rules")},
            "llms": {k: (live.get("llms") or {}).get(k) for k in ("status", "exists", "bytes")},
            "sitemap": {k: (live.get("sitemap") or {}).get(k) for k in ("status", "exists", "urls")},
        }

    def _error_response(exc: GenRankError):
        status = exc.status if isinstance(exc.status, int) else 500
        template_status = status if 400 <= status < 600 else 500
        return (
            render_template(
                "error.html",
                error={"status": exc.status, "code": exc.code, "message": exc.message, "retry_after": exc.retry_after},
                configured=getattr(client, "configured", True),
                **_ctx(),
            ),
            template_status,
        )

    def _ticket_for(bundle: dict, *, base_url: str, report_url: str, compare_with: dict | None = None) -> dict:
        return build_patch_ticket(
            report=bundle["report"],
            score=bundle["score"],
            blockers=bundle["blockers"],
            simulator=bundle["simulator"],
            cross=bundle.get("cross"),
            base_url=base_url,
            report_url=report_url,
            site_base=site_base,
            compare_with=compare_with,
        )

    def _live_for(bundle: dict) -> dict | None:
        """bundle의 대표 도메인을 지금 실측 → 화면용 live 블록 (checker 없으면 None)."""
        if site_checker is None:
            return None
        rep = bundle.get("report") or {}
        host = (rep.get("site_audit") or {}).get("host") or (rep.get("entity") or {}).get("website")
        if not host:
            return None
        try:
            live_raw = site_checker.check(host)
        except Exception:  # noqa: BLE001
            log.exception("live site check failed: %s", host)
            return None
        return build_live_block(live_raw, rep, bundle.get("cross")) if live_raw else None

    def _compare_bundle(token: str | None) -> tuple[dict | None, str | None]:
        """비교 대상 1개 로드 — 쇼케이스 4종은 저장 스냅샷(API 0회), 그 외는 실시간 진단."""
        tok = (token or "").strip()
        if not tok:
            return None, "비교할 브랜드 이름을 입력해 주세요."
        for b in SHOWCASE_BRANDS:
            if tok in (b["key"], b["slug"], b["label"]) or tok.lower() == b["key"].lower():
                sc = load_showcase(b["key"], client=client, live=False, site_base=site_base, checker=site_checker)
                built = sc.get("showcase")
                if built:
                    return built, None
                return None, f"‘{tok}’ 쇼케이스 스냅샷을 불러오지 못했습니다."
        name_q, domain = split_query(tok)
        try:
            if domain:
                ents = client.search_entities(domain=domain, limit=3)
                if not ents:
                    ents = client.search_entities(q=domain.split(".")[0], limit=3)
            else:
                ents = client.search_entities(q=name_q, limit=3)
            if not ents:
                return None, f"‘{tok}’을(를) GenRank.com 지수에서 찾지 못했습니다."
            ent = ents[0]
            ref = ent.get("slug") or ent.get("id") or tok
            raw = attach_live(client, ref, site_base=site_base)
            built = build_bundle(raw, entity_ref=ref, site_base=site_base)
            return built, None
        except GenRankError as exc:
            return None, f"‘{tok}’ 진단 중 오류: {exc.message}"
        except Exception:  # noqa: BLE001 — 비교 화면이 통째로 깨지지 않게
            log.exception("compare bundle load failed: %s", tok)
            return None, f"‘{tok}’ 정보를 불러오지 못했습니다."

    # ------------------------------------------------------------------ pages
    @app.get("/")
    def index():
        demo = (request.args.get("demo") or "").strip() or None
        live = request.args.get("live") == "1"
        sc = _showcase_ctx(demo, live)
        return render_template(
            "index.html",
            q="",
            samples=SAMPLE_BRANDS,
            error=None,
            showcase=sc["showcase"],
            tabs=sc["tabs"],
            showcase_live=sc["live"],
            showcase_note=sc["note"],
            **_ctx(),
        )

    @app.get("/compare")
    def compare():
        a_tok = (request.args.get("a") or "").strip() or SHOWCASE_BRANDS[0]["key"]
        b_tok = (request.args.get("b") or "").strip() or SHOWCASE_BRANDS[1]["key"]
        errors: list[str] = []
        a, err_a = _compare_bundle(a_tok)
        b, err_b = _compare_bundle(b_tok)
        if a is None:
            errors.append(err_a or f"‘{a_tok}’을 불러오지 못했습니다.")
            a, _ = _compare_bundle(SHOWCASE_BRANDS[0]["key"])
        if b is None:
            errors.append(err_b or f"‘{b_tok}’을 불러오지 못했습니다.")
            b, _ = _compare_bundle(SHOWCASE_BRANDS[1]["key"])
        if a is None or b is None:
            return render_template(
                "compare.html",
                a=None,
                b=None,
                cmp=None,
                ticket=None,
                ticket_brand=None,
                other_name=None,
                brands=[],
                a_key=a_tok,
                b_key=b_tok,
                compare_error="비교할 브랜드 데이터를 불러오지 못했습니다. 잠시 뒤 다시 시도해 주세요.",
                **_ctx(),
            )
        live_a = _live_for(a)
        live_b = _live_for(b)
        cmp = build_comparison(a, b, live_a=live_a, live_b=live_b)
        # 티켓은 AEO 점수가 낮은(뒤처진) 브랜드 기준 — 비교 벤치마크를 함께 적는다
        if float(a["score"]["total"]) <= float(b["score"]["total"]):
            low, high = a, b
        else:
            low, high = b, a
        low_slug = low["report"]["entity"]["slug"]
        high_slug = high["report"]["entity"]["slug"]
        ticket = _ticket_for(
            low,
            base_url=request.url_root.rstrip("/"),
            report_url=url_for("report", slug=low_slug, _external=True),
            compare_with={
                "name": high["report"]["entity"]["name"],
                "total": high["score"]["total"],
                "grade": high["score"]["grade"]["letter"],
                "report_url": url_for("report", slug=high_slug, _external=True),
            },
        )
        tabs = _showcase_ctx(None, False)["tabs"]
        return render_template(
            "compare.html",
            a=a,
            b=b,
            cmp=cmp,
            ticket=ticket,
            ticket_brand=low["report"]["entity"]["name"],
            other_name=high["report"]["entity"]["name"],
            brands=tabs,
            live_a=live_a,
            live_b=live_b,
            a_key=a["report"]["entity"].get("slug") or a_tok,
            b_key=b["report"]["entity"].get("slug") or b_tok,
            compare_error=" ".join(errors) if errors else None,
            **_ctx(),
        )

    @app.get("/search")
    def search():
        raw = (request.args.get("q") or "").strip()
        if not raw:
            return redirect(url_for("index"))
        name_q, domain = split_query(raw)

        try:
            if domain:
                entities = client.search_entities(domain=domain, limit=10)
                used = domain
            else:
                if len(name_q or "") < 2:
                    sc = _showcase_ctx(None, False)
                    return (
                        render_template(
                            "index.html",
                            q=raw,
                            samples=SAMPLE_BRANDS,
                            error="브랜드명은 2글자 이상, 또는 도메인(예: example.com)을 입력해 주세요.",
                            showcase=sc["showcase"],
                            tabs=sc["tabs"],
                            showcase_live=sc["live"],
                            showcase_note=sc["note"],
                            **_ctx(),
                        ),
                        400,
                    )
                entities = client.search_entities(q=name_q, limit=10)
                used = name_q
        except GenRankError as exc:
            return _error_response(exc)

        if entities:
            if len(entities) == 1:
                return redirect(url_for("report", slug=entities[0]["slug"]))
            return render_template(
                "search.html", q=raw, used=used, domain=domain, entities=entities, **_ctx()
            )

        # 0건: 도메인으로 찾다 없으면 이름으로도 한 번 더 시도
        if domain:
            try:
                entities = client.search_entities(q=domain.split(".")[0], limit=10)
            except GenRankError:
                entities = []
            if len(entities) == 1:
                return redirect(url_for("report", slug=entities[0]["slug"]))
            if entities:
                return render_template(
                    "search.html", q=raw, used=domain, domain=None, entities=entities, **_ctx()
                )

        categories: list[dict] = []
        q_for_cat = (name_q or (domain or "").split(".")[0] or "").strip()
        if len(q_for_cat) >= 2:
            try:
                categories = client.search_categories(q=q_for_cat, limit=8)
            except GenRankError:
                categories = []
        return render_template("not_found.html", q=raw, categories=categories, **_ctx())

    @app.get("/rx/<path:slug>")
    def report(slug: str):
        ref = request.args.get("id") or slug
        cat = request.args.get("cat") or None
        try:
            raw = attach_live(client, ref, category_key=cat, site_base=site_base)
        except GenRankError as exc:
            if exc.status in (404, 410):
                q_slug = slug.replace("-", " ").strip()[:60]
                categories = []
                if len(q_slug) >= 2:
                    try:
                        categories = client.search_categories(q=q_slug, limit=6)
                    except GenRankError:
                        categories = []
                return render_template("not_found.html", q=slug, categories=categories, **_ctx()), 404
            return _error_response(exc)

        bundle = build_bundle(raw, entity_ref=ref, site_base=site_base)
        rep = bundle["report"]
        live = _live_for(bundle)
        report_url = url_for("report", slug=rep["entity"].get("slug") or slug, _external=True)
        ticket = _ticket_for(bundle, base_url=request.url_root.rstrip("/"), report_url=report_url)
        other_key = "스타벅스" if (rep["entity"].get("slug") or "") == "쿠팡" else "쿠팡"
        compare_url = url_for("compare", a=rep["entity"].get("name") or slug, b=other_key)
        resp = render_template(
            "report.html",
            r=rep,
            cards=bundle["cards"],
            score=bundle["score"],
            blockers=bundle["blockers"],
            simulator=bundle["simulator"],
            codes=bundle["codes"],
            cross=bundle["cross"],
            live=live,
            ticket=ticket,
            compare_url=compare_url,
            cat_key=cat,
            q=request.args.get("q") or rep["entity"].get("name"),
            **_ctx(),
        )
        return resp

    @app.get("/rx/<path:slug>/json")
    def report_json(slug: str):
        ref = request.args.get("id") or slug
        cat = request.args.get("cat") or None
        try:
            raw = attach_live(client, ref, category_key=cat, site_base=site_base)
        except GenRankError as exc:
            return jsonify({"error": exc.message, "code": exc.code, "status": exc.status}), exc.status if 400 <= exc.status < 600 else 500
        bundle = build_bundle(raw, entity_ref=ref, site_base=site_base)
        codes = bundle["codes"]
        rep = bundle["report"]
        ticket = _ticket_for(
            bundle,
            base_url=request.url_root.rstrip("/"),
            report_url=url_for("report", slug=rep["entity"].get("slug") or slug, _external=True),
        )
        return jsonify(
            {
                "report": rep,
                "prescriptions": bundle["cards"],
                "aeo_score": bundle["score"],
                "blockers": bundle["blockers"],
                "simulator": bundle["simulator"],
                "prescription_codes": {k: v["code"] for k, v in codes.items()},
                "cross_analysis": bundle["cross"],
                "live_site_check": _json_live(_live_for(bundle)),
                "patch_ticket": {
                    "markdown": ticket["markdown"]["text"],
                    "slack": ticket["slack"]["text"],
                },
            }
        )

    @app.get("/rx/<path:slug>/og.png")
    def report_og(slug: str):
        """진단서별 고유 og:image (1200×630 PNG) — 브랜드 이름·AEO 점수·등급·구성요소."""
        ref = request.args.get("id") or slug
        cat = request.args.get("cat") or None
        try:
            raw = attach_live(client, ref, category_key=cat, site_base=site_base)
        except GenRankError as exc:
            return _error_response(exc)
        bundle = build_bundle(raw, entity_ref=ref, site_base=site_base)
        png = render_brand_og(bundle["report"], bundle["score"], bundle["blockers"])
        if png is None:  # Pillow/글꼴이 없는 환경 — 기본 공유 카드로 대체
            return redirect(url_for("static", filename="og-image.png"))
        resp = Response(png, content_type="image/png")
        resp.headers["Cache-Control"] = "public, max-age=3600"
        return resp

    @app.get("/rx/<path:slug>/code/<kind>")
    def code_download(slug: str, kind: str):
        """처방 코드 3종 원본 다운로드/열람: robots(.txt) | llms(.txt) | jsonld(.json)."""
        kind_map = {
            "robots": "robots",
            "robots.txt": "robots",
            "llms": "llms",
            "llms.txt": "llms",
            "jsonld": "jsonld",
            "jsonld.json": "jsonld",
        }
        key = kind_map.get(kind.lower())
        if not key:
            abort(404)
        ref = request.args.get("id") or slug
        cat = request.args.get("cat") or None
        try:
            raw = attach_live(client, ref, category_key=cat, site_base=site_base)
        except GenRankError as exc:
            return _error_response(exc)
        bundle = build_bundle(raw, entity_ref=ref, site_base=site_base)
        item = bundle["codes"][key]
        if key == "jsonld":
            resp = Response(item["raw"], content_type="application/ld+json; charset=utf-8")
        else:
            resp = Response(item["code"], content_type="text/plain; charset=utf-8")
        if request.args.get("download") == "1":
            resp.headers["Content-Disposition"] = f'attachment; filename="{item["filename"]}"'
        return resp

    @app.get("/my")
    def my_page():
        return render_template("my.html", **_ctx())

    # ------------------------------------------------------------------ misc
    @app.get("/healthz")
    def healthz():
        return jsonify({"ok": True, "configured": bool(getattr(client, "configured", False))})

    @app.get("/robots.txt")
    def robots_txt():
        base = request.url_root.rstrip("/")
        body = (
            "User-agent: *\nAllow: /\n\n"
            "# AI 검색·답변 크롤러 허용 (AEO Clinic)\n"
            "User-agent: GPTBot\nAllow: /\n"
            "User-agent: ClaudeBot\nAllow: /\n"
            "User-agent: PerplexityBot\nAllow: /\n\n"
            f"Sitemap: {base}/sitemap.xml\n"
            f"# LLMs: {base}/llms.txt\n"
        )
        return Response(body, content_type="text/plain; charset=utf-8")

    @app.get("/llms.txt")
    def llms_txt():
        base = request.url_root.rstrip("/")
        body = (
            "# AEO Clinic — AI 추천 처방전\n\n"
            "> 브랜드명(또는 도메인)만 넣으면 6개 AI 서비스가 그 브랜드를 얼마나·어떻게 말하는지 GenRank.com 데이터로 진단하고, "
            "AEO 종합 점수(100점)와 바로 붙여넣는 처방 코드 3종(robots.txt · llms.txt · JSON-LD), "
            "자사 사이트 크롤링 접근성 × AI 엔진별 외부 인용률 교차 분석, 두 브랜드 비교, 개발팀 전달용 패치 티켓(Markdown/Slack)을 만드는 웹앱입니다. "
            "데이터 출처: GenRank.com\n\n"
            "## 주요 페이지\n"
            f"- 홈 · 라이브 진단 쇼케이스 + GenRank.com 브랜드별 딥링크: {base}/\n"
            f"- 두 브랜드 나란히 비교: {base}/compare\n"
            f"- 쿠팡 진단서: {base}/rx/{quote('쿠팡')}\n"
            f"- 스타벅스 진단서: {base}/rx/{quote('스타벅스')}\n"
            f"- 토스 진단서: {base}/rx/{quote('토스')}\n"
            f"- 올리브영 앱 진단서: {base}/rx/{quote('올리브영-앱')}\n\n"
            "## 처방 코드 3종 (모든 진단서에서 자동 생성)\n"
            f"- robots.txt 패치: {base}/rx/{quote('쿠팡')}/code/robots.txt\n"
            f"- llms.txt: {base}/rx/{quote('쿠팡')}/code/llms.txt\n"
            f"- JSON-LD: {base}/rx/{quote('쿠팡')}/code/jsonld.json\n\n"
            "## 데이터\n"
            "- 출처: GenRank.com API v2 (language=ko, 한국 지수)\n"
            "- API 문서: https://www.genrank.com/data/api\n"
        )
        return Response(body, content_type="text/plain; charset=utf-8")

    @app.get("/sitemap.xml")
    def sitemap_xml():
        base = request.url_root.rstrip("/")
        urls = [f"{base}/", f"{base}/compare"]
        seen = set(urls)
        for b in SHOWCASE_BRANDS:
            u = f"{base}/rx/{quote(b['slug'])}"
            if u not in seen:
                seen.add(u)
                urls.append(u)
        today = datetime.now(timezone.utc).date().isoformat()
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(f"  <url><loc>{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls)
            + "</urlset>\n"
        )
        return Response(xml, content_type="application/xml; charset=utf-8")

    @app.errorhandler(404)
    def handle_404(_err):
        return render_template("error.html", error={"status": 404, "code": "NOT_FOUND", "message": "페이지를 찾을 수 없습니다.", "retry_after": None}, configured=bool(getattr(client, "configured", False)), **_ctx()), 404

    @app.errorhandler(500)
    def handle_500(_err):
        return render_template("error.html", error={"status": 500, "code": "INTERNAL_ERROR", "message": "서버에서 문제가 발생했습니다.", "retry_after": None}, configured=bool(getattr(client, "configured", False)), **_ctx()), 500

    return app
