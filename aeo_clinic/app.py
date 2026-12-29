"""AEO Clinic — AI 추천 처방전 (Flask 앱).

GenRank.com API v2(한국 지수, language=ko)로 브랜드를 진단하고
AEO 종합 점수(100점) · 핵심 차단 원인 3가지 · 처방 카드 3장 ·
바로 복붙하는 처방 코드 3종(robots.txt · llms.txt · JSON-LD) ·
Before→After 예상 점수 시뮬레이터를 보여 준다.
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
from .config import load_settings
from .genrank import (
    GenRankClient,
    GenRankError,
    attach_live,
    category_page_url,
    entity_page_url,
)
from .showcase import SHOWCASE_BRANDS, load_showcase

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
            return load_showcase(demo, client=client, live=live, site_base=site_base)
        except Exception:  # 쇼케이스 실패가 첫 화면 전체를 막지 않게
            log.exception("showcase load failed")
            return {
                "showcase": None,
                "tabs": [],
                "live": False,
                "note": "쇼케이스를 불러오지 못했습니다. 아래 검색창에서 브랜드를 진단해 보세요.",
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
        resp = render_template(
            "report.html",
            r=rep,
            cards=bundle["cards"],
            score=bundle["score"],
            blockers=bundle["blockers"],
            simulator=bundle["simulator"],
            codes=bundle["codes"],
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
        return jsonify(
            {
                "report": bundle["report"],
                "prescriptions": bundle["cards"],
                "aeo_score": bundle["score"],
                "blockers": bundle["blockers"],
                "simulator": bundle["simulator"],
                "prescription_codes": {k: v["code"] for k, v in codes.items()},
            }
        )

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
            "AEO 종합 점수(100점)와 바로 붙여넣는 처방 코드 3종(robots.txt · llms.txt · JSON-LD)을 처방하는 웹앱입니다. "
            "데이터 출처: GenRank.com\n\n"
            "## 주요 페이지\n"
            f"- 홈 · 라이브 진단 쇼케이스: {base}/\n"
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
        urls = [f"{base}/"]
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
