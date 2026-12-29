"""두 브랜드 나란히 비교 — /compare 페이지 계산 (AEO Clinic 자체 지표)."""

from __future__ import annotations

from typing import Any


def _f(x: Any, default: float = 0.0) -> float:
    try:
        if x is None:
            return default
        return float(x)
    except (TypeError, ValueError):
        return default


def _n(x: Any) -> str:
    if x is None:
        return "—"
    try:
        return f"{int(round(float(x))):,}"
    except (TypeError, ValueError):
        return str(x)


def _pct(x: Any) -> str:
    if x is None:
        return "—"
    return f"{_f(x) * 100:.1f}%"


def _winner(a_num, b_num, higher_is_better: bool) -> str:
    if a_num is None or b_num is None:
        return "none"
    if abs(_f(a_num) - _f(b_num)) < 1e-9:
        return "tie"
    a_wins = (_f(a_num) > _f(b_num)) if higher_is_better else (_f(a_num) < _f(b_num))
    return "a" if a_wins else "b"


def _ratio_or_none(num, den):
    try:
        num_f, den_f = float(num), float(den)
    except (TypeError, ValueError):
        return None
    if den_f <= 0:
        return None
    return num_f / den_f


def build_comparison(a: dict, b: dict, live_a: dict | None = None, live_b: dict | None = None) -> dict:
    """bundle A, B (+ 실시간 실측) → 비교 표·엔진 비교·요약."""
    ra, rb = a["report"], b["report"]
    sa, sb = a["score"], b["score"]
    ca, cb = a["cross"], b["cross"]
    ra_s, rb_s = ra.get("score") or {}, rb.get("score") or {}
    sita, sitb = ra.get("site_audit") or {}, rb.get("site_audit") or {}
    name_a = (ra.get("entity") or {}).get("name") or "A"
    name_b = (rb.get("entity") or {}).get("name") or "B"

    rows: list[dict] = []

    def add_row(key, label, a_text, b_text, a_num, b_num, higher_is_better, hint=""):
        rows.append({
            "key": key,
            "label": label,
            "hint": hint,
            "a_text": a_text,
            "b_text": b_text,
            "a_num": a_num,
            "b_num": b_num,
            "higher_is_better": higher_is_better,
            "winner": _winner(a_num, b_num, higher_is_better),
        })

    add_row(
        "total", "AEO 종합 점수",
        f"{sa['total']:g} ({sa['grade']['letter']})", f"{sb['total']:g} ({sb['grade']['letter']})",
        sa["total"], sb["total"], True, "100점 · 높을수록 좋음",
    )
    parts_a = {p["key"]: p for p in sa.get("parts") or []}
    parts_b = {p["key"]: p for p in sb.get("parts") or []}
    for key in ("visibility", "coverage", "citation", "site"):
        pa, pb = parts_a.get(key), parts_b.get(key)
        if pa and pb:
            add_row(
                f"part_{key}", f"└ {pa['title']}",
                f"{pa['points']:g}/{pa['max']:g}", f"{pb['points']:g}/{pb['max']:g}",
                pa["points"], pb["points"], True, pa.get("detail", "")[:80],
            )

    rate_a, rate_b = ra_s.get("inclusion_rate_4w"), rb_s.get("inclusion_rate_4w")
    add_row(
        "mention_rate", "4주 AI 언급률",
        _pct(rate_a), _pct(rate_b),
        rate_a, rate_b, True, "언급 ÷ 시도 (높을수록 좋음)",
    )
    add_row(
        "mentions", "4주 언급 횟수",
        f"{_n(ra_s.get('mentions_4w'))}/{_n(ra_s.get('trials_4w'))}",
        f"{_n(rb_s.get('mentions_4w'))}/{_n(rb_s.get('trials_4w'))}",
        ra_s.get("mentions_4w"), rb_s.get("mentions_4w"), True, "답변에 이름이 나온 횟수 / 시도",
    )
    cite_rate_a = ca["ghost_gap"].get("own_cite_rate")
    cite_rate_b = cb["ghost_gap"].get("own_cite_rate")
    add_row(
        "own_cite_rate", "자사 사이트 인용률",
        _pct(cite_rate_a) if cite_rate_a is not None else "—",
        _pct(cite_rate_b) if cite_rate_b is not None else "—",
        cite_rate_a, cite_rate_b, True, "AI 답변이 공식 홈페이지를 인용한 비율 (10% = 만점 기준)",
    )
    add_row(
        "ghost_gap", "유령 브랜드 격차 지수",
        f"{ca['ghost_gap']['score']:g} · {ca['ghost_gap']['level']}",
        f"{cb['ghost_gap']['score']:g} · {cb['ghost_gap']['level']}",
        ca["ghost_gap"]["score"], cb["ghost_gap"]["score"], False,
        "AI 노출 강도 − 공식 출처 인용 강도 (낮을수록 공식 출처가 근거)",
    )
    add_row(
        "spec_risk", "공식 스펙 누락 리스크",
        f"{ca['spec_risk']['score']:g} · {ca['spec_risk']['level']}",
        f"{cb['spec_risk']['score']:g} · {cb['spec_risk']['level']}",
        ca["spec_risk"]["score"], cb["spec_risk"]["score"], False,
        "robots.txt 허용 · sitemap.xml · llms.txt 중 빠진 비중 (낮을수록 좋음)",
    )

    def _ai_rows(sa_audit):
        return [r for r in (sa_audit.get("crawler_rows") or []) if r.get("is_ai")]

    def crawler_text(sa_audit):
        if not sa_audit.get("present"):
            return "사이트 미연결"
        if not sa_audit.get("has_reading"):
            return "읽지 않음"
        if sa_audit.get("status") != 200:
            return f"HTTP {sa_audit.get('status')} — 확인 불가"
        rows_ai = _ai_rows(sa_audit)
        if not rows_ai:
            return "크롤러 정보 없음"
        open_n = sum(1 for r in rows_ai if r.get("state") == "open")
        return f"{open_n}/{len(rows_ai)}곳 open"

    def crawler_num(sa_audit):
        if not sa_audit.get("present") or sa_audit.get("status") != 200:
            return None
        rows_ai = _ai_rows(sa_audit)
        if not rows_ai:
            return None
        return sum(1 for r in rows_ai if r.get("state") == "open") / len(rows_ai)

    add_row(
        "crawlers", "AI 크롤러 허용",
        crawler_text(sita), crawler_text(sitb),
        crawler_num(sita), crawler_num(sitb), True,
        "GenRankBot이 읽은 AI 크롤러 허용 상태 (open 비율)",
    )
    add_row(
        "specs", "공식 스펙 파일 (robots·sitemap·llms)",
        f"{ca['spec_risk']['ready_count']}/3", f"{cb['spec_risk']['ready_count']}/3",
        ca["spec_risk"]["ready_count"], cb["spec_risk"]["ready_count"], True,
        "GenRankBot 읽기 기준 · JSON-LD는 미측정",
    )

    pc_a, pc_b = ra.get("primary_category") or {}, rb.get("primary_category") or {}
    add_row(
        "rank", "대표 카테고리",
        f"{pc_a.get('name')} {pc_a.get('rank')}위/{pc_a.get('total')}개" if pc_a else "—",
        f"{pc_b.get('name')} {pc_b.get('rank')}위/{pc_b.get('total')}개" if pc_b else "—",
        pc_a.get("rank"), pc_b.get("rank"), False, "카테고리 내 순위 (낮을수록 좋음)",
    )

    # ------------------------------------------------------ 실시간 실측 비교
    if live_a or live_b:
        def _live_home(lv):
            return (lv or {}).get("home") or {}

        def _live_gpt(lv):
            bots = (lv or {}).get("bots") or []
            return next((x for x in bots if x.get("token") == "gptbot"), bots[0] if bots else None)

        ha, hb = _live_home(live_a), _live_home(live_b)
        ga, gb = _live_gpt(live_a), _live_gpt(live_b)
        add_row(
            "live_bot", "실시간 GPTBot 응답 (지금 직접 요청)",
            f"HTTP {ga['status']}" if ga and ga.get("status") is not None else "—",
            f"HTTP {gb['status']}" if gb and gb.get("status") is not None else "—",
            ga.get("status") if ga else None, gb.get("status") if gb else None, False,
            "AEO Clinic 서버가 방금 User-Agent: GPTBot으로 요청한 응답 코드 (낮을수록 좋음 · 200 = 읽을 수 있음)",
        )
        add_row(
            "live_text", "실시간 HTML 텍스트 추출량",
            f"{ha.get('text_chars', 0):,}자" + (" (JS 껍데기)" if ha.get("js_shell") else ""),
            f"{hb.get('text_chars', 0):,}자" + (" (JS 껍데기)" if hb.get("js_shell") else ""),
            ha.get("text_chars"), hb.get("text_chars"), True,
            "GPTBot이 받은 HTML에서 태그를 걷어낸 본문 글자 수",
        )
        add_row(
            "live_jsonld", "실시간 JSON-LD 구조화 스펙",
            f"{ha.get('jsonld_count', 0)}개" + (" (Org·FAQ)" if ha.get("has_organization") and ha.get("has_faq") else ""),
            f"{hb.get('jsonld_count', 0)}개" + (" (Org·FAQ)" if hb.get("has_organization") and hb.get("has_faq") else ""),
            ha.get("jsonld_count"), hb.get("jsonld_count"), True,
            "Organization · FAQPage JSON-LD 포함 개수",
        )
        lla, llb = (live_a or {}).get("llms") or {}, (live_b or {}).get("llms") or {}
        add_row(
            "live_llms", "실시간 llms.txt",
            f"HTTP {lla.get('status')}" + (f" ({lla.get('bytes', 0):,}B)" if lla.get("exists") else ""),
            f"HTTP {llb.get('status')}" + (f" ({llb.get('bytes', 0):,}B)" if llb.get("exists") else ""),
            200 if lla.get("exists") else (lla.get("status") or 0), 200 if llb.get("exists") else (llb.get("status") or 0), False,
            "AI용 브랜드 안내서 llms.txt 응답 (낮을수록 좋음 · 200 = 있음)",
        )

    # ------------------------------------------------------------ 엔진별 비교
    b_surfaces = {s.get("model_id"): s for s in (rb.get("surfaces") or [])}
    b_by_name = {s.get("name"): s for s in (rb.get("surfaces") or [])}
    engines: list[dict] = []
    for sa_s in ra.get("surfaces") or []:
        sb_s = b_surfaces.get(sa_s.get("model_id")) or b_by_name.get(sa_s.get("name")) or {}
        a_r, b_r = sa_s.get("ratio"), sb_s.get("ratio")
        a_pct = round(_f(a_r) * 100, 1) if a_r is not None else None
        b_pct = round(_f(b_r) * 100, 1) if b_r is not None else None
        gap = round((a_pct - b_pct), 1) if (a_pct is not None and b_pct is not None) else None
        engines.append({
            "model_id": sa_s.get("model_id"),
            "name": sa_s.get("name"),
            "a_pct": a_pct,
            "b_pct": b_pct,
            "a_text": f"{_pct(a_r)} ({_n(sa_s.get('mentions'))}/{_n(sa_s.get('trials'))})",
            "b_text": f"{_pct(b_r)} ({_n(sb_s.get('mentions'))}/{_n(sb_s.get('trials'))})",
            "a_mentions": sa_s.get("mentions"),
            "b_mentions": sb_s.get("mentions"),
            "gap_pts": gap,
            "winner": ("a" if gap and gap > 0 else ("b" if gap and gap < 0 else "tie")) if gap is not None else "none",
        })

    comparable = [r for r in rows if r["winner"] in ("a", "b")]
    a_wins = sum(1 for r in comparable if r["winner"] == "a")
    b_wins = sum(1 for r in comparable if r["winner"] == "b")
    ties = sum(1 for r in rows if r["winner"] == "tie")
    eng_a = sum(1 for e in engines if e["winner"] == "a")
    eng_b = sum(1 for e in engines if e["winner"] == "b")
    eng_tie = sum(1 for e in engines if e["winner"] == "tie")
    scored_engines = [e for e in engines if e["gap_pts"] is not None]
    biggest = max(scored_engines, key=lambda e: abs(e["gap_pts"])) if scored_engines else None

    diff = round(_f(sa["total"]) - _f(sb["total"]), 1)
    if abs(diff) < 0.05:
        lead = f"두 브랜드의 AEO 종합 점수는 {sa['total']:g}점으로 같습니다."
    else:
        lead_name = name_a if diff > 0 else name_b
        lead = f"AEO 종합 점수는 {lead_name}가 {abs(diff):g}점 앞섭니다 ({sa['total']:g} vs {sb['total']:g})."

    if biggest:
        gap_name = name_a if biggest["gap_pts"] > 0 else name_b
        engine_line = (
            f"6개 AI 엔진 중 {name_a} {eng_a}개 · {name_b} {eng_b}개 우세 — "
            f"가장 큰 격차는 {biggest['name']}에서 {gap_name} +{abs(biggest['gap_pts']):g}%p입니다."
        )
    else:
        engine_line = "엔진별 노출률을 비교할 데이터가 부족합니다."

    verdict = (
        f"{lead} {engine_line} "
        f"항목별로는 {name_a} {a_wins}개 · {name_b} {b_wins}개 우세(동점 {ties}개)."
    )

    return {
        "a_name": name_a,
        "b_name": name_b,
        "rows": rows,
        "engines": engines,
        "summary": {
            "a_wins": a_wins,
            "b_wins": b_wins,
            "ties": ties,
            "engine_a_wins": eng_a,
            "engine_b_wins": eng_b,
            "engine_ties": eng_tie,
            "biggest_engine": biggest,
            "score_diff": diff,
            "verdict": verdict,
            "lead": lead,
            "engine_line": engine_line,
        },
    }
