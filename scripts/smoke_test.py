#!/usr/bin/env python3
"""실제 GenRank API v2 스모크 테스트 (API 키 필요).

사용법:
    export GENRANK_API_KEY=...        # 또는 프로젝트 루트 .env 에 GENRANK_API_KEY=...
    python scripts/smoke_test.py [브랜드명 또는 도메인]   # 기본: 쿠팡

키 값은 절대 출력하지 않는다. 호출 경로와 결과 요약만 보여 준다.
"""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aeo_clinic.app import split_query  # noqa: E402
from aeo_clinic.config import load_settings  # noqa: E402
from aeo_clinic.diagnosis import build_report  # noqa: E402
from aeo_clinic.genrank import GenRankClient, GenRankError, attach_live  # noqa: E402
from aeo_clinic.prescription import build_prescriptions  # noqa: E402


def main() -> int:
    query = sys.argv[1] if len(sys.argv) > 1 else "쿠팡"
    s = load_settings()
    if not s["GENRANK_API_KEY"]:
        print("GENRANK_API_KEY 가 없습니다. .env 또는 환경변수로 설정해 주세요.")
        return 2

    client = GenRankClient(
        s["GENRANK_API_KEY"],
        base_url=s["GENRANK_API_BASE"],
        language=s["GENRANK_LANGUAGE"],
        cache_dir=s["AEO_CACHE_DIR"],
        cache_ttl=s["AEO_CACHE_TTL"],
        minute_limit=s["GENRANK_MINUTE_LIMIT"],
    )
    print(f"API: {s['GENRANK_API_BASE']} · language={s['GENRANK_LANGUAGE']} · key set: {client.configured}")

    try:
        runs, meta = client.get_runs()
        run_list = runs.get("runs") or runs.get("items") or []
        print(f"GET /runs → {len(run_list)}건 (cached={meta.get('cached')})")
        if run_list:
            r0 = run_list[0]
            print("   최신 run:", r0.get("week_start"), r0.get("status"), r0.get("language"))

        name_q, domain = split_query(query)
        if domain:
            ents = client.search_entities(domain=domain, limit=5)
        else:
            ents = client.search_entities(q=name_q, limit=5)
        print(f"GET /entities/search q={query!r} → {len(ents)}건")
        for e in ents[:3]:
            print("   -", e.get("name"), "|", e.get("slug"), "|", e.get("id"))

        if not ents:
            cats = client.search_categories(q=(name_q or domain.split(".")[0]), limit=5)
            print(f"   (지수에 없음) GET /categories?q= → {len(cats)}건")
            for c in cats[:3]:
                print("   -", c.get("key"), c.get("name_ko"), "brands=", c.get("brands"))
            return 0

        ent = ents[0]
        raw = attach_live(client, ent["id"])
        rep = build_report(raw, entity_ref=ent["id"])
        cards = build_prescriptions(rep)

        print(f"GET /entities/{ent['id']}/overview → name={rep['entity']['name']} categories={len(rep['categories'])}")
        print(f"GET /categories/{{key}}/matrix, history, graph → surfaces={len(rep['surfaces'])} trend_points={len(rep['trend']['points'])} rivals={len(rep['rivals'])} sources={len(rep['sources'])}")
        print("   primary:", rep["primary_category"]["key"] if rep["primary_category"] else None,
              "rank:", rep["primary_category"]["rank"] if rep["primary_category"] else None,
              "mentions_4w:", rep["score"]["mentions_4w"], "/", rep["score"]["trials_4w"])
        print("   site_audit:", {k: rep["site_audit"].get(k) for k in ("present", "host", "robots", "sitemap", "llms_txt", "cited_answers")})
        print("   weakest/strongest surface:", (rep["weakest_surface"] or {}).get("name"), "/", (rep["strongest_surface"] or {}).get("name"))
        print("   prescriptions:", [(c["key"], c["severity"]) for c in cards])
        for c in cards:
            print("     ·", c["title"])
        print("OK — 실제 API 응답으로 리포트·처방 카드 생성 완료")
        return 0
    except GenRankError as exc:
        print(f"GenRankError: status={exc.status} code={exc.code} retry_after={exc.retry_after}")
        print("   ", exc.message[:300])
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
