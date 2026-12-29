"""진단 원본(raw) → 화면이 쓰는 묶음(리포트·처방 카드·AEO 점수·차단 원인·시뮬레이터·처방 코드 3종)."""

from __future__ import annotations

from .cross import build_cross_analysis
from .diagnosis import build_report
from .prescription import build_prescriptions
from .prescription_code import build_code_pack
from .scoring import build_aeo_score, build_blockers, build_simulator

DEFAULT_SITE_BASE = "https://www.genrank.com"


def build_bundle(raw: dict, *, entity_ref: str, site_base: str = DEFAULT_SITE_BASE) -> dict:
    report = build_report(
        raw,
        entity_ref=entity_ref,
        site_base=site_base,
        primary_key=(raw.get("primary") or {}).get("key"),
    )
    score = build_aeo_score(report)
    return {
        "report": report,
        "cards": build_prescriptions(report),
        "score": score,
        "blockers": build_blockers(report, score),
        "simulator": build_simulator(report, score),
        "codes": build_code_pack(report, score),
        "cross": build_cross_analysis(report, score),
    }
