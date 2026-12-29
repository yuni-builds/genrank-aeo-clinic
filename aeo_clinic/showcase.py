"""첫 화면 '라이브 진단 쇼케이스' 데이터 로더.

- `aeo_clinic/data/showcase/*.json` — GenRank.com API v2 실제 응답을 저장한 스냅샷(2026-12-29 생성).
  로그인·검색 없이도 첫 화면에서 바로 실제 처방전을 보여 주기 위한 것. 출처: GenRank.com
- `live=True`면 GenRank API를 실시간 호출하고, 실패하면 스냅샷으로 자동 대체한다.
- `checker`(SiteChecker)가 있으면 대상 도메인을 **지금** 직접 HTTP 요청으로 실측해
  `built["live"]`(실시간 실측 블록)로 붙인다.
"""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path

from .bundle import DEFAULT_SITE_BASE, build_bundle
from .genrank import attach_live
from .sitecheck import build_live_block

log = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parent / "data" / "showcase"

# 첫 화면 원클릭 전환 탭 (대표 브랜드 4개)
SHOWCASE_BRANDS: list[dict] = [
    {"key": "쿠팡", "slug": "쿠팡", "label": "쿠팡", "file": "coupang.json"},
    {"key": "스타벅스", "slug": "스타벅스", "label": "스타벅스", "file": "starbucks.json"},
    {"key": "토스", "slug": "토스", "label": "토스", "file": "toss.json"},
    {"key": "올리브영", "slug": "올리브영-앱", "label": "올리브영 앱", "file": "oliveyoung.json"},
]

SNAPSHOT_DATE = "2026-12-29"


@lru_cache(maxsize=8)
def _load_snapshot_raw(file: str) -> dict | None:
    path = DATA_DIR / file
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        log.exception("showcase snapshot read failed: %s", file)
        return None


@lru_cache(maxsize=16)
def _built_snapshot(file: str, slug: str, site_base: str) -> dict | None:
    raw = _load_snapshot_raw(file)
    if not raw:
        return None
    return build_bundle(raw, entity_ref=slug, site_base=site_base)


def resolve_brand(key: str | None) -> dict:
    if key:
        k = key.strip()
        for b in SHOWCASE_BRANDS:
            if k in (b["key"], b["slug"], b["label"]):
                return b
    return SHOWCASE_BRANDS[0]


def _tabs(active_key: str, site_base: str) -> list[dict]:
    """쇼케이스 브랜드 4종 탭 — 첫 화면에 GenRank.com 브랜드·카테고리·질문 딥링크를
    바로 노출하기 위해 rep.links.* 와 대표 질문 TOP 3 링크를 함께 담는다."""
    tabs = []
    for b in SHOWCASE_BRANDS:
        built = _built_snapshot(b["file"], b["slug"], site_base)
        rep = built["report"] if built else None
        pc = (rep or {}).get("primary_category") or {}
        qs = [
            {
                "text": q.get("text"),
                "url": q.get("url"),
                "inclusion_rate_4w": q.get("inclusion_rate_4w"),
            }
            for q in ((rep or {}).get("questions") or [])[:3]
            if q.get("url")
        ]
        tabs.append(
            {
                "key": b["key"],
                "label": b["label"],
                "slug": b["slug"],
                "active": b["key"] == active_key,
                "total": built["score"]["total"] if built else None,
                "grade": built["score"]["grade"]["letter"] if built else None,
                "entity_url": (rep or {}).get("links", {}).get("entity"),
                "category_url": (rep or {}).get("links", {}).get("category"),
                "category_name": pc.get("name"),
                "category_rank": pc.get("rank"),
                "category_total": pc.get("total"),
                "website": (rep or {}).get("entity", {}).get("website"),
                "questions": qs,
            }
        )
    return tabs


def load_showcase(
    key: str | None = None,
    *,
    client=None,
    live: bool = False,
    site_base: str = DEFAULT_SITE_BASE,
    checker=None,
) -> dict:
    """첫 화면 쇼케이스 dict → {showcase, tabs, live, note}."""
    brand = resolve_brand(key)
    tabs = _tabs(brand["key"], site_base)
    note = None
    used_live = False
    built = None

    if live and client is not None and getattr(client, "configured", False):
        try:
            raw = attach_live(client, brand["slug"], site_base=site_base)
            built = build_bundle(raw, entity_ref=brand["slug"], site_base=site_base)
            used_live = True
        except Exception as exc:  # GenRankError 포함 — 스냅샷으로 대체
            log.warning("showcase live fetch failed: %s", exc)
            note = (
                f"실시간 API 호출에 실패해 저장된 실데이터 스냅샷({SNAPSHOT_DATE} 기준)으로 보여 드립니다."
            )
            built = None

    if built is None:
        snap = _built_snapshot(brand["file"], brand["slug"], site_base)
        if snap is not None:
            built = dict(snap)  # 캐시 원본은 건드리지 않고 복사본에 brand 정보만 얹는다

    if built is None:
        return {
            "showcase": None,
            "tabs": tabs,
            "live": False,
            "note": note or "쇼케이스를 불러오지 못했습니다. 아래 검색창에서 브랜드를 진단해 보세요.",
        }

    built["brand"] = {"key": brand["key"], "label": brand["label"], "slug": brand["slug"]}

    # 실시간 도메인 실측 (GenRank 스냅샷과 별개로 '지금' 직접 HTTP 요청)
    live_block = None
    if checker is not None:
        try:
            website = (built["report"].get("site_audit") or {}).get("host") or built["report"]["entity"].get("website")
            live_raw = checker.check(website) if website else None
            if live_raw is not None:
                live_block = build_live_block(live_raw, built["report"], built.get("cross"))
        except Exception:  # noqa: BLE001 — 실측 실패가 쇼케이스를 막지 않게
            log.exception("showcase live site check failed")
    built["live"] = live_block
    return {"showcase": built, "tabs": tabs, "live": used_live, "note": note}
