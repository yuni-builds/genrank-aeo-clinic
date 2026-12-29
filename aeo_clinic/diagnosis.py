"""GenRank API v2 원본 응답 → 'AEO 진단 리포트' 자료구조로 가공한다.

이 모듈은 네트워크를 타지 않는다(순수 함수). 실제 호출은 genrank.attach_live() 또는
app.py 라우트에서 하고, 여기서는 raw dict만 받아 계산한다.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .genrank import api_docs_url, category_page_url, entity_page_url, question_page_url, sources_page_url

# 검색엔진 크롤러(전통적) — 이 밖의 토큰은 'AI 크롤러'로 본다.
SEARCH_CRAWLER_TOKENS = {
    "googlebot",
    "bingbot",
    "yandexbot",
    "yeti",
    "daum",
    "daumoa",
    "applebot",
    "slurp",
    "baiduspider",
    "duckduckbot",
    "sogou",
    "exabot",
}

AI_CRAWLER_LABELS = {
    "gptbot": "OpenAI GPTBot",
    "oai-searchbot": "OpenAI SearchBot",
    "chatgpt-user": "ChatGPT-User",
    "claudebot": "Anthropic ClaudeBot",
    "anthropic-ai": "Anthropic AI",
    "perplexitybot": "PerplexityBot",
    "ccbot": "Common Crawl CCBot",
    "bytespider": "ByteSpider",
    "google-extended": "Google-Extended (AI 학습)",
    "applebot-extended": "Applebot-Extended",
    "amazonbot": "Amazonbot",
    "meta-externalagent": "Meta ExternalAgent",
    "cohere-ai": "Cohere AI",
    "naver": "네이버",
}


def _ratio(mentions: Any, trials: Any) -> float | None:
    try:
        m, t = int(mentions), int(trials)
    except (TypeError, ValueError):
        return None
    if t <= 0:
        return None
    return m / t


def _pct(x: float | None) -> str:
    if x is None:
        return "—"
    return f"{x * 100:.0f}%"


def crawler_label(token: str) -> str:
    return AI_CRAWLER_LABELS.get(token, token)


def audit_site(site: dict | None) -> dict:
    """entity.site → 접근성 체크리스트용 구조로 정리."""
    if not site:
        return {"present": False}

    reading = site.get("reading") or None
    crawlers_raw: dict[str, str] = {}
    if reading and isinstance(reading.get("crawlers"), dict):
        crawlers_raw = {str(k).lower(): str(v) for k, v in reading["crawlers"].items()}

    closed = sorted(t for t, s in crawlers_raw.items() if s == "closed")
    partial = sorted(t for t, s in crawlers_raw.items() if s == "partial")
    opened = sorted(t for t, s in crawlers_raw.items() if s == "open")

    ai_closed = [t for t in closed if t not in SEARCH_CRAWLER_TOKENS]
    ai_partial = [t for t in partial if t not in SEARCH_CRAWLER_TOKENS]

    order = {"closed": 0, "partial": 1, "open": 2}
    crawler_rows = [
        {
            "token": t,
            "label": crawler_label(t),
            "state": s,
            "is_ai": t not in SEARCH_CRAWLER_TOKENS,
        }
        for t, s in sorted(crawlers_raw.items(), key=lambda kv: (order.get(kv[1], 3), kv[0]))
    ]

    links = site.get("links") or None
    links_summary = None
    if links:
        rank = links.get("rank") or {}
        cited = links.get("cited") or {}
        links_summary = {
            "release": links.get("release"),
            "domain": links.get("domain"),
            "linking_domains": links.get("linking_domains"),
            "rank_harmonic": rank.get("harmonic"),
            "rank_pagerank": rank.get("pagerank"),
            "rank_of": rank.get("of"),
            "top": (links.get("top") or [])[:5],
            "cited_count": cited.get("count"),
            "cited_top": (cited.get("top") or [])[:5],
        }

    cited_pages = site.get("cited_pages") or None
    cited_pages_summary = None
    if cited_pages:
        cited_pages_summary = {
            "week": cited_pages.get("week"),
            "pages": cited_pages.get("pages"),
            "marked": cited_pages.get("marked"),
            "list": (cited_pages.get("list") or [])[:5],
        }

    return {
        "present": True,
        "host": site.get("host"),
        "cited_answers": site.get("cited_answers"),
        "has_reading": reading is not None,
        "read_at": (reading or {}).get("read_at"),
        "status": (reading or {}).get("status"),
        "https": (reading or {}).get("https"),
        "robots": (reading or {}).get("robots"),
        "sitemap": (reading or {}).get("sitemap"),
        "llms_txt": (reading or {}).get("llms_txt"),
        "crawler_rows": crawler_rows,
        "closed": closed,
        "partial": partial,
        "open": opened,
        "ai_closed": ai_closed,
        "ai_partial": ai_partial,
        "links": links_summary,
        "cited_pages": cited_pages_summary,
    }


def build_report(
    raw: dict,
    *,
    entity_ref: str | None = None,
    site_base: str = "https://www.genrank.com",
    generated_at: str | None = None,
    primary_key: str | None = None,
) -> dict:
    """raw = {overview, matrix, history, graph} → 템플릿이 쓰는 report dict."""
    overview = raw.get("overview") or {}
    entity = overview.get("entity") or {}
    meta = overview.get("meta") or {}

    categories = []
    for c in overview.get("categories") or []:
        categories.append(
            {
                "key": c.get("key"),
                "name": c.get("name_ko") or c.get("name_en") or c.get("key"),
                "name_en": c.get("name_en"),
                "level": c.get("level"),
                "geo_mode": c.get("geo_mode"),
                "rank": c.get("rank"),
                "total": c.get("total"),
                "score": c.get("score"),
                "mentions_4w": c.get("mentions_4w"),
                "questions": c.get("questions"),
            }
        )

    primary = None
    if categories:
        if primary_key:
            primary = next((c for c in categories if c.get("key") == primary_key), None)
        primary = primary or categories[0]

    # ------------------------------------------------------------ 6개 AI 성적표
    matrix = raw.get("matrix") or {}
    surfaces_meta = matrix.get("surfaces") or []
    rows = matrix.get("rows") or []
    entity_id = entity.get("id")
    entity_row = None
    if rows:
        entity_row = next((r for r in rows if r.get("id") == entity_id), None)
        if entity_row is None:
            entity_row = next((r for r in rows if r.get("pinned")), None)

    cell_by_model = {}
    if entity_row:
        for cell in entity_row.get("cells") or []:
            cell_by_model[cell.get("model_id")] = cell

    surface_scores: list[dict] = []
    for s in surfaces_meta:
        mid = s.get("model_id")
        cell = cell_by_model.get(mid) or {}
        trials = cell.get("trials")
        mentions = cell.get("mentions")
        surface_scores.append(
            {
                "model_id": mid,
                "name": s.get("name") or mid,
                "role": s.get("role"),
                "weight": s.get("weight"),
                "trials": trials,
                "mentions": mentions,
                "ratio": _ratio(mentions, trials),
            }
        )
    ranked_surfaces = [s for s in surface_scores if s["ratio"] is not None]
    weakest_surface = min(ranked_surfaces, key=lambda s: (s["ratio"], s["mentions"] or 0)) if ranked_surfaces else None
    strongest_surface = max(ranked_surfaces, key=lambda s: (s["ratio"], s["mentions"] or 0)) if ranked_surfaces else None

    matrix_rows = []
    for r in rows:
        cells = {c.get("model_id"): c for c in (r.get("cells") or [])}
        matrix_rows.append(
            {
                "id": r.get("id"),
                "slug": r.get("slug"),
                "name": r.get("name"),
                "rank": r.get("rank"),
                "pinned": bool(r.get("pinned")),
                "is_entity": r.get("id") == entity_id,
                "cells": [
                    {
                        "model_id": s.get("model_id"),
                        "trials": (cells.get(s.get("model_id")) or {}).get("trials"),
                        "mentions": (cells.get(s.get("model_id")) or {}).get("mentions"),
                    }
                    for s in surfaces_meta
                ],
                "total_mentions": (r.get("total") or {}).get("mentions"),
                "total_trials": (r.get("total") or {}).get("trials"),
            }
        )

    # ------------------------------------------------------------ 4주 추이
    history = raw.get("history") or {}
    hist_points = []
    for p in history.get("points") or []:
        if p.get("entity_id") == entity_id or not entity_id:
            hist_points.append({"week_start": p.get("week_start"), "rank": p.get("rank"), "score": p.get("score")})
    hist_points.sort(key=lambda p: p.get("week_start") or "")

    trend_points = []
    for t in overview.get("trend") or []:
        cat = t.get("category") or {}
        if primary and cat.get("key") != primary.get("key"):
            continue
        for p in t.get("points") or []:
            trend_points.append(
                {
                    "week_start": p.get("week_start"),
                    "rank": p.get("rank"),
                    "total": p.get("total"),
                    "methodology_version": p.get("methodology_version"),
                }
            )
    trend_points.sort(key=lambda p: p.get("week_start") or "")
    if not trend_points and hist_points:
        trend_points = [{"week_start": p["week_start"], "rank": p["rank"], "total": None} for p in hist_points]

    trend_delta = None
    if len(trend_points) >= 2 and trend_points[0].get("rank") and trend_points[-1].get("rank"):
        # 양수 = 순위 상승(숫자가 작아짐)
        trend_delta = int(trend_points[0]["rank"]) - int(trend_points[-1]["rank"])

    # ------------------------------------------------------------ 경쟁 구도 / 출처
    graph = raw.get("graph") or {}
    graph_nodes = graph.get("nodes") or []
    graph_edges = graph.get("edges") or []
    rivals_by_id: dict[str, dict] = {}
    for n in graph_nodes:
        if n.get("id") == entity_id:
            continue
        rivals_by_id[n.get("id")] = {
            "id": n.get("id"),
            "slug": n.get("slug"),
            "name": n.get("name"),
            "rank": n.get("rank"),
            "answers": n.get("answers"),
            "edge_answers": None,
            "questions": None,
            "surfaces": None,
        }
    for e in graph_edges:
        a, b = e.get("a"), e.get("b")
        if entity_id and entity_id in (a, b):
            other = b if a == entity_id else a
            if other in rivals_by_id:
                rivals_by_id[other]["edge_answers"] = e.get("answers")
                rivals_by_id[other]["questions"] = e.get("questions")
                rivals_by_id[other]["surfaces"] = e.get("surfaces")

    co_mentions = [
        {
            "id": c.get("id"),
            "slug": c.get("slug"),
            "name": c.get("name"),
            "answers": c.get("answers"),
            "questions": c.get("questions"),
            "surfaces": c.get("surfaces"),
        }
        for c in (overview.get("co_mentions") or [])
    ]
    if co_mentions:
        rivals = co_mentions
    else:
        rivals = sorted(
            rivals_by_id.values(), key=lambda r: (r.get("edge_answers") or r.get("answers") or 0), reverse=True
        )
    rivals = rivals[:8]

    sources = [
        {
            "domain": s.get("domain"),
            "type": s.get("type"),
            "answers": s.get("answers"),
            "questions": s.get("questions"),
            "surfaces": s.get("surfaces"),
        }
        for s in (overview.get("sources") or [])
    ]
    if not sources:
        sources = [
            {"domain": d.get("domain"), "type": d.get("type"), "answers": d.get("answers"), "questions": None, "surfaces": None}
            for d in ((graph.get("sources") or {}).get("domains") or [])
        ]

    # ------------------------------------------------------------ 사이트 감사
    site_audit = audit_site(entity.get("site"))
    site_audit["website"] = entity.get("website")

    # ------------------------------------------------------------ 점수
    ss = entity.get("score_summary") or {}
    score = {
        "inclusion_rate_4w": ss.get("inclusion_rate_4w"),
        "trials_4w": ss.get("trials_4w"),
        "mentions_4w": ss.get("mentions_4w"),
        "questions": ss.get("questions"),
    }

    questions = [
        {
            "slug": q.get("slug"),
            "text": q.get("text"),
            "status": q.get("status"),
            "inclusion_rate_4w": q.get("inclusion_rate_4w"),
            "mean_rank": q.get("mean_rank"),
            "models": q.get("models") or [],
            "url": question_page_url(q.get("slug") or "", site_base) if q.get("slug") else f"{site_base}/ko-kr",
        }
        for q in (overview.get("questions") or [])
    ]

    runs = overview.get("runs") or []
    latest_run = None
    completed = [r for r in runs if r.get("status") == "completed"]
    if completed:
        completed.sort(key=lambda r: r.get("week_start") or "", reverse=True)
        latest_run = completed[0]
    elif runs:
        latest_run = runs[0]

    window = matrix.get("window") or graph.get("window") or {}

    slug = entity.get("slug") or entity_ref or ""
    top_q = next((q for q in questions if q.get("slug")), None)
    links = {
        "entity": entity_page_url(slug, site_base),
        "category": category_page_url(primary["key"], site_base) if primary else f"{site_base}/ko-kr",
        "question": top_q["url"] if top_q else f"{site_base}/ko-kr",
        "question_text": top_q["text"] if top_q else None,
        "questions": [q["url"] for q in questions[:5]],
        "sources": sources_page_url(site_base),
        "docs": api_docs_url(site_base),
        "site": f"{site_base}/ko-kr",
    }

    return {
        "generated_at": generated_at or datetime.now(timezone.utc).isoformat(),
        "entity": {
            "id": entity.get("id"),
            "slug": entity.get("slug"),
            "name": entity.get("name"),
            "type": entity.get("type"),
            "website": entity.get("website"),
            "description": entity.get("description"),
            "aliases": entity.get("aliases") or [],
            "region_id": entity.get("region_id"),
        },
        "meta": {
            "api_version": meta.get("api_version"),
            "language": meta.get("language"),
            "scope": meta.get("scope"),
            "methodology_version": meta.get("methodology_version"),
            "week_start": meta.get("week_start"),
            "measured_at": meta.get("measured_at"),
            "generated_at": meta.get("generated_at"),
        },
        "score": score,
        "categories": categories,
        "primary_category": primary,
        "surfaces": surface_scores,
        "weakest_surface": weakest_surface,
        "strongest_surface": strongest_surface,
        "matrix_rows": matrix_rows,
        "window": window,
        "trend": {"points": trend_points, "delta": trend_delta, "history_points": hist_points},
        "rivals": rivals,
        "co_mentions": co_mentions,
        "sources": sources,
        "site_audit": site_audit,
        "questions": questions,
        "regions": overview.get("regions") or [],
        "run": latest_run,
        "partial": overview.get("partial") or [],
        "links": links,
    }


def pct(x: float | None) -> str:
    return _pct(x)
