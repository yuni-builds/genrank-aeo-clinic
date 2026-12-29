"""AEO Clinic — AI 추천 처방전 (Flask 앱).

GenRank.com API v2(한국 지수, language=ko)로 브랜드를 진단하고 처방 카드 3장을 보여 준다.
모든 화면에 `출처: GenRank.com`과 해당 GenRank 페이지 딥링크를 단다.
"""

from __future__ import annotations

import logging
import re
from datetime import datetime, timezone
from urllib.parse import quote

from flask import Flask, jsonify, redirect, render_template, request, url_for, Response

from .config import load_settings
from .diagnosis import build_report
from .prescription import build_prescriptions
from .genrank import (
    GenRankClient,
    GenRankError,
    attach_live,
    category_page_url,
    entity_page_url,
)

log = logging.getLogger(__name__)

DOMAIN_RE = re.compile(
    r"^(?:https?://)?(?:www\.)?([a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+)(?:[/?#].*)?$",
    re.IGNORECASE,
)

SAMPLE_BRANDS = ["쿠팡", "다이소", "올리브영", "스타벅스", "토스"]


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

    def _error_response(exc: GenRankError):
        status = exc.status if isinstance(exc.status, int) else 500
        if status == 404:
            status = 404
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
        return render_template("index.html", q="", samples=SAMPLE_BRANDS, error=None, **_ctx())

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
                    return (
                        render_template(
                            "index.html",
                            q=raw,
                            samples=SAMPLE_BRANDS,
                            error="브랜드명은 2글자 이상, 또는 도메인(예: example.com)을 입력해 주세요.",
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

        rep = build_report(raw, entity_ref=ref, site_base=site_base, primary_key=(raw.get("primary") or {}).get("key"))
        cards = build_prescriptions(rep)
        resp = render_template("report.html", r=rep, cards=cards, q=request.args.get("q") or rep["entity"].get("name"), **_ctx())
        return resp

    @app.get("/rx/<path:slug>/json")
    def report_json(slug: str):
        ref = request.args.get("id") or slug
        cat = request.args.get("cat") or None
        try:
            raw = attach_live(client, ref, category_key=cat, site_base=site_base)
        except GenRankError as exc:
            return jsonify({"error": exc.message, "code": exc.code, "status": exc.status}), exc.status if 400 <= exc.status < 600 else 500
        rep = build_report(raw, entity_ref=ref, site_base=site_base, primary_key=(raw.get("primary") or {}).get("key"))
        cards = build_prescriptions(rep)
        return jsonify({"report": rep, "prescriptions": cards})

    # ------------------------------------------------------------------ misc
    @app.get("/healthz")
    def healthz():
        return jsonify({"ok": True, "configured": bool(getattr(client, "configured", False))})

    @app.get("/robots.txt")
    def robots_txt():
        body = "User-agent: *\nAllow: /\n"
        return Response(body, mimetype="text/plain")

    @app.get("/sitemap.xml")
    def sitemap_xml():
        base = request.url_root.rstrip("/")
        urls = [f"{base}/"]
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(f"  <url><loc>{u}</loc></url>\n" for u in urls)
            + "</urlset>\n"
        )
        return Response(xml, mimetype="application/xml")

    @app.errorhandler(404)
    def handle_404(_err):
        return render_template("error.html", error={"status": 404, "code": "NOT_FOUND", "message": "페이지를 찾을 수 없습니다.", "retry_after": None}, configured=bool(getattr(client, "configured", False)), **_ctx()), 404

    @app.errorhandler(500)
    def handle_500(_err):
        return render_template("error.html", error={"status": 500, "code": "INTERNAL_ERROR", "message": "서버에서 문제가 발생했습니다.", "retry_after": None}, configured=bool(getattr(client, "configured", False)), **_ctx()), 500

    return app
