"""교차 분석 — 자사 사이트 크롤링 접근성 × AI 엔진별 외부 인용률.

GenRank.com API v2가 따로따로 주는 두 종류의 사실을 결합해, 어느 한쪽 표만 봐서는
알 수 없는 '새 사실'을 계산한다. (AEO Clinic 자체 지표 — GenRank.com 공식 지표 아님)

  입력 ①  entity.site.reading / cited_answers
           GenRankBot이 읽은 홈페이지 응답(HTTP), robots.txt·sitemap.xml·llms.txt,
           크롤러별 허용 상태, 자사 사이트가 인용된 답변 수
  입력 ②  categories/{key}/matrix
           6개 AI 엔진별 언급(mentions)/시도(trials)

  출력
   · 공식 스펙 누락 리스크 (0–100) — robots.txt AI 허용(40) + sitemap.xml(30) + llms.txt(30)
     중 빠진 비중. JSON-LD는 GenRank API가 측정하지 않으므로 '미측정'으로 표시하고
     처방 코드 ③(Organization + FAQPage)으로 보완하도록 안내한다.
   · 유령 브랜드 격차 지수 (0–100) — AI 노출 강도(0–100) − 공식 출처 인용 강도(0–100).
     'AI가 브랜드를 말하는 힘'에 비해 '공식 홈페이지가 답변 근거로 인용되는 힘'이
     얼마나 뒤처지는지. 높을수록 제3자 출처(블로그·커뮤니티·디렉터리)가 AI 설명을 점유.
   · 외부 출처 의존도 (%) — 브랜드를 언급한 답변 중 자사 사이트를 인용하지 않은 비율.
   · AI 엔진별 교차표 — 엔진별 언급률 × 그 엔진 크롤러의 허용 상태 ×
     자사 인용 없이 언급된 추정 횟수(엔진 언급 × 외부 의존도).
"""

from __future__ import annotations

from typing import Any

BENCHMARK_MENTION_RATE = 0.40  # AEO 점수와 같은 만점 기준 (4주 언급률 40%)
BENCHMARK_CITED_RATE = 0.10  # 자사 사이트 인용률 10% = 인용 강도 100

SPEC_WEIGHTS = {"robots": 40.0, "sitemap": 30.0, "llms": 30.0}

# AI 엔진(model_id/이름) → 그 엔진이 쓰는 크롤러 토큰과 표시 이름
ENGINE_CRAWLERS: list[tuple[tuple[str, ...], tuple[str, ...], str]] = [
    (
        ("openai/", "gpt-", "gpt6", "chatgpt", "oai"),
        ("gptbot", "oai-searchbot", "chatgpt-user"),
        "OpenAI GPTBot · ChatGPT-User · OAI-SearchBot",
    ),
    (
        ("anthropic/", "claude"),
        ("claudebot", "claude-user", "claude-searchbot", "anthropic-ai"),
        "Anthropic ClaudeBot · Claude-User · Claude-SearchBot",
    ),
    (
        ("serpapi/google", "google/gemini", "google/ai", "gemini", "ai-overview", "ai overview"),
        ("google-extended", "googlebot"),
        "Google-Extended · Googlebot",
    ),
    (
        ("naver",),
        ("yeti", "naver", "daum"),
        "Naver Yeti · Naver · Daum",
    ),
]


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


def _pct(x: Any, digits: int = 1) -> str:
    if x is None:
        return "—"
    return f"{_f(x) * 100:.{digits}f}%"


def _engine_crawler_spec(model_id: str, name: str) -> tuple[tuple[str, ...], str]:
    hay = f"{model_id or ''} {name or ''}".lower()
    for needles, tokens, label in ENGINE_CRAWLERS:
        if any(n in hay for n in needles):
            return tokens, label
    return (), "크롤러 매핑 없음"


def _crawler_state(sa: dict, tokens: tuple[str, ...]) -> tuple[str, str, list[dict]]:
    """→ (state, state_label, matched_rows)."""
    if not sa.get("present"):
        return "no_site", "사이트 미연결", []
    if not sa.get("has_reading"):
        return "unknown", "읽지 않음", []
    status = sa.get("status")
    if status != 200:
        return "unknown", "확인 불가", []
    rows = {r.get("token"): r for r in (sa.get("crawler_rows") or [])}
    if not rows:
        return "unknown", "크롤러 정보 없음", []
    if not tokens:
        return "unlisted", "기본 규칙", []
    matched = [rows[t] for t in tokens if t in rows]
    if not matched:
        return "unlisted", "명시 규칙 없음(기본 허용)", []
    states = [r.get("state") for r in matched]
    if any(s == "closed" for s in states):
        return "closed", "차단", matched
    if any(s == "partial" for s in states):
        return "partial", "부분 허용", matched
    if all(s == "open" for s in states):
        return "open", "허용", matched
    return "unlisted", "기본 규칙", matched


def build_cross_analysis(report: dict, score: dict | None = None) -> dict:
    """진단 리포트 → 교차 분석 dict (공식 스펙 누락 리스크 · 유령 브랜드 격차 · 엔진별 교차표)."""
    sa = report.get("site_audit") or {}
    sc = report.get("score") or {}
    ent = report.get("entity") or {}
    name = ent.get("name") or "이 브랜드"
    host = sa.get("host") or ent.get("website") or None
    pc = report.get("primary_category")
    surfaces = report.get("surfaces") or []
    sources = report.get("sources") or []

    mentions = sc.get("mentions_4w")
    trials = sc.get("trials_4w")
    rate = sc.get("inclusion_rate_4w")
    if rate is None and mentions is not None and trials:
        rate = _f(mentions) / _f(trials) if _f(trials) > 0 else None

    # ------------------------------------------------------------ 공식 스펙 체크리스트
    items: list[dict] = []
    present = bool(sa.get("present"))
    has_reading = bool(sa.get("has_reading")) and present
    status = sa.get("status")
    robots = sa.get("robots")
    ai_closed = sa.get("ai_closed") or []
    ai_partial = sa.get("ai_partial") or []
    crawler_rows = [r for r in (sa.get("crawler_rows") or []) if r.get("is_ai")]
    ai_open = [r for r in crawler_rows if r.get("state") == "open"]

    # 1) robots.txt — AI 크롤러 허용
    if not present:
        robots_ready = False
        robots_state, robots_label = "missing", "미연결"
        robots_evidence = "공식 홈페이지가 GenRank.com에 연결되지 않음"
    elif not has_reading:
        robots_ready = False
        robots_state, robots_label = "unknown", "확인 불가"
        robots_evidence = "GenRankBot이 아직 이 사이트를 읽지 않음"
    elif status != 200:
        robots_ready = False
        robots_state, robots_label = "unknown", "확인 불가"
        robots_evidence = f"홈페이지가 HTTP {status} 응답 — robots.txt·크롤러 규칙을 읽지 못함"
    elif ai_closed:
        robots_ready = False
        robots_state, robots_label = "blocked", "차단"
        robots_evidence = f"AI 크롤러 {len(ai_closed)}곳 차단: {', '.join(ai_closed[:4])}"
    elif ai_partial:
        robots_ready = False
        robots_state, robots_label = "partial", "부분 차단"
        robots_evidence = f"AI 크롤러 {len(ai_partial)}곳 부분 차단"
    elif robots == "found":
        robots_ready = True
        robots_state, robots_label = "ready", "허용"
        robots_evidence = (
            f"robots.txt 있음 · AI 크롤러 {len(ai_open)}/{len(crawler_rows)}곳 open"
            if crawler_rows
            else "robots.txt 있음"
        )
    elif robots == "none":
        robots_ready = False
        robots_state, robots_label = "missing", "없음"
        robots_evidence = "robots.txt가 없어 AI 크롤러 허용을 명시하지 않음"
    else:
        robots_ready = False
        robots_state, robots_label = "unknown", "확인 불가"
        robots_evidence = f"robots.txt 상태: {robots or '알 수 없음'}"

    items.append({
        "key": "robots",
        "label": "robots.txt — AI 크롤러 허용",
        "short": "robots.txt",
        "weight": SPEC_WEIGHTS["robots"],
        "ready": robots_ready,
        "state": robots_state,
        "state_label": robots_label,
        "evidence": robots_evidence,
    })

    # 2) sitemap.xml
    sitemap_ready = bool(sa.get("sitemap")) if has_reading else False
    if not present:
        sm_state, sm_label, sm_ev = "missing", "미연결", "공식 홈페이지가 GenRank.com에 연결되지 않음"
    elif not has_reading:
        sm_state, sm_label, sm_ev = "unknown", "확인 불가", "GenRankBot이 아직 이 사이트를 읽지 않음"
    elif sitemap_ready:
        sm_state, sm_label, sm_ev = "ready", "있음", "sitemap.xml 이 게시되어 있음"
    else:
        sm_state, sm_label, sm_ev = "missing", "없음", "GenRankBot이 sitemap.xml을 찾지 못함"
    items.append({
        "key": "sitemap",
        "label": "sitemap.xml 게시",
        "short": "sitemap.xml",
        "weight": SPEC_WEIGHTS["sitemap"],
        "ready": sitemap_ready,
        "state": sm_state,
        "state_label": sm_label,
        "evidence": sm_ev,
    })

    # 3) llms.txt
    llms_ready = bool(sa.get("llms_txt")) if has_reading else False
    if not present:
        ll_state, ll_label, ll_ev = "missing", "미연결", "공식 홈페이지가 GenRank.com에 연결되지 않음"
    elif not has_reading:
        ll_state, ll_label, ll_ev = "unknown", "확인 불가", "GenRankBot이 아직 이 사이트를 읽지 않음"
    elif llms_ready:
        ll_state, ll_label, ll_ev = "ready", "있음", "llms.txt 가 게시되어 있음"
    else:
        ll_state, ll_label, ll_ev = "missing", "없음", "GenRankBot이 llms.txt를 찾지 못함 — AI용 브랜드 안내서 없음"
    items.append({
        "key": "llms",
        "label": "llms.txt 게시 (AI용 브랜드 안내서)",
        "short": "llms.txt",
        "weight": SPEC_WEIGHTS["llms"],
        "ready": llms_ready,
        "state": ll_state,
        "state_label": ll_label,
        "evidence": ll_ev,
    })

    # 4) JSON-LD — GenRank API가 측정하지 않음 (정직하게 미측정으로 표시)
    items.append({
        "key": "jsonld",
        "label": "Organization + FAQPage JSON-LD",
        "short": "JSON-LD",
        "weight": 0.0,
        "ready": None,
        "state": "unmeasured",
        "state_label": "미측정",
        "evidence": (
            "GenRank API v2 reading에는 JSON-LD 항목이 없어 미측정 — "
            "처방 코드 ③(Organization+FAQPage)을 생성해 <head>에 넣으면 보완됩니다"
        ),
    })

    measured = [i for i in items if i["weight"] > 0]
    total_w = sum(i["weight"] for i in measured) or 1.0
    missing_w = sum(i["weight"] for i in measured if not i["ready"])
    risk = round(min(100.0, 100.0 * missing_w / total_w), 1)
    ready_cnt = sum(1 for i in measured if i["ready"])
    if risk >= 80:
        risk_key, risk_level = "critical", "매우 높음"
    elif risk >= 50:
        risk_key, risk_level = "high", "높음"
    elif risk >= 25:
        risk_key, risk_level = "medium", "보통"
    elif risk > 0:
        risk_key, risk_level = "low", "낮음"
    else:
        risk_key, risk_level = "none", "없음"
    missing_shorts = [i["short"] for i in measured if not i["ready"]]
    spec_summary = (
        f"측정한 공식 스펙 3종(robots.txt 허용·sitemap.xml·llms.txt) 중 {ready_cnt}종 준비 — "
        + (f"빠진 것: {', '.join(missing_shorts)}" if missing_shorts else "빠진 항목 없음")
    )

    spec_risk = {
        "score": risk,
        "level": risk_level,
        "key": risk_key,
        "summary": spec_summary,
        "ready_count": ready_cnt,
        "measured_count": len(measured),
        "missing": missing_shorts,
        "checks": items,
        "read_at": sa.get("read_at"),
        "note": (
            "GenRankBot 사이트 읽기 결과(entity.site.reading)와 AEO Clinic 가중치(robots 40 · sitemap 30 · llms.txt 30)로 계산. "
            "JSON-LD는 GenRank API가 측정하지 않아 점수에서 제외하고 '미측정'으로 표시합니다."
        ),
    }

    # ------------------------------------------------------------ 유령 브랜드 격차
    exposure = round(min(100.0, max(0.0, _f(rate) / BENCHMARK_MENTION_RATE * 100.0)), 1) if rate is not None else 0.0
    cited = sa.get("cited_answers")
    if present and cited is not None and mentions:
        own_rate = min(1.0, max(0.0, _f(cited) / _f(mentions)))
        citation_strength = round(min(100.0, own_rate / BENCHMARK_CITED_RATE * 100.0), 1)
        external_answers = max(0.0, _f(mentions) - _f(cited))
    else:
        own_rate = 0.0 if present else None
        citation_strength = 0.0
        external_answers = _f(mentions) if mentions is not None else 0.0
    external_share = (1.0 - own_rate) if own_rate is not None else 1.0
    ghost = round(max(0.0, exposure - citation_strength), 1)

    if ghost >= 50:
        ghost_key, ghost_level = "critical", "매우 큼 — 유령 브랜드"
    elif ghost >= 30:
        ghost_key, ghost_level = "high", "큼"
    elif ghost >= 15:
        ghost_key, ghost_level = "medium", "보통"
    elif ghost > 0:
        ghost_key, ghost_level = "low", "작음"
    else:
        ghost_key, ghost_level = "none", "없음 — 공식 출처가 근거"

    mention_txt = (
        f"AI 언급 {_n(mentions)}회 중 자사 사이트 인용 {_n(cited)}회 — "
        f"{_n(external_answers)}회({_pct(external_share)})가 외부 출처에 의존"
        if present and cited is not None and mentions is not None
        else (
            f"AI 언급 {_n(mentions)}회 — 공식 홈페이지가 연결되지 않아 자사 인용 0회, 모든 설명이 외부 출처에 의존"
            if mentions is not None
            else "언급 데이터 없음"
        )
    )

    ghost_gap = {
        "score": ghost,
        "level": ghost_level,
        "key": ghost_key,
        "exposure": exposure,
        "citation": citation_strength,
        "own_cite_rate": own_rate,
        "own_cited": cited if cited is not None else None,
        "mentions": mentions,
        "trials": trials,
        "mention_rate": rate,
        "external_answers": round(external_answers, 1),
        "external_share": round(external_share, 3),
        "summary": mention_txt,
        "formula": (
            "유령 브랜드 격차 지수 = AI 노출 강도 − 공식 출처 인용 강도. "
            "AI 노출 강도 = 4주 언급률 ÷ 40% × 100, 공식 출처 인용 강도 = 자사 사이트 인용률 ÷ 10% × 100 (각 0~100)."
        ),
    }

    # ------------------------------------------------------------ 외부 출처
    own_domain = (host or "").lower().replace("www.", "")
    external_top = []
    for s in sources:
        dom = (s.get("domain") or "").lower()
        if own_domain and (dom == own_domain or dom.endswith("." + own_domain)):
            continue
        external_top.append({
            "domain": s.get("domain"),
            "type": s.get("type"),
            "answers": s.get("answers"),
            "surfaces": s.get("surfaces"),
        })
        if len(external_top) >= 4:
            break

    # ------------------------------------------------------------ AI 엔진별 교차표
    engines: list[dict] = []
    state_counts = {"open": 0, "partial": 0, "closed": 0, "unknown": 0, "unlisted": 0, "no_site": 0}
    for s in surfaces:
        mid = s.get("model_id") or ""
        nm = s.get("name") or mid
        tokens, bot_label = _engine_crawler_spec(mid, nm)
        cstate, clabel, _matched = _crawler_state(sa, tokens)
        state_counts[cstate] = state_counts.get(cstate, 0) + 1
        m = s.get("mentions")
        t = s.get("trials")
        ratio = s.get("ratio")
        if ratio is None and m is not None and t:
            ratio = _f(m) / _f(t) if _f(t) > 0 else None
        est_ext = round(_f(m) * external_share, 1) if m is not None else None

        if cstate == "no_site":
            flag, flag_label = "no_site", "사이트 미연결"
        elif cstate == "closed":
            flag, flag_label = "blocked", "크롤러 차단"
        elif cstate == "unknown":
            flag, flag_label = "unknown", "크롤러 확인 불가"
        elif cstate == "partial":
            flag, flag_label = "partial", "크롤러 부분 허용"
        elif ratio is not None and ratio >= 0.15 and (own_rate is None or own_rate < 0.05):
            flag, flag_label = "citation_gap", "허용 · 인용 격차"
        elif ratio is not None and ratio < 0.15:
            flag, flag_label = "weak", "허용 · 노출 약함"
        else:
            flag, flag_label = "ok", "허용 · 인용 중"

        engines.append({
            "model_id": mid,
            "name": nm,
            "mentions": m,
            "trials": t,
            "ratio": ratio,
            "ratio_pct": round((ratio or 0.0) * 100.0, 1),
            "crawler_state": cstate,
            "crawler_state_label": clabel,
            "crawler_bots": bot_label,
            "est_external_mentions": est_ext,
            "flag": flag,
            "flag_label": flag_label,
        })

    # 엔진별 교차 판정 (한 문단)
    if not present:
        verdict_key, verdict_label = "no_site", "사이트 미연결 — AI가 공식 스펙을 읽을 수 없음"
    elif not has_reading:
        verdict_key, verdict_label = "unread", "아직 사이트를 읽지 않음 — GenRankBot 월 1회 읽기"
    elif status != 200 or ai_closed:
        verdict_key, verdict_label = "crawl_blocked", "AI 크롤러가 공식 페이지를 읽지 못하는 상태"
    elif own_rate is not None and own_rate < 0.05:
        verdict_key, verdict_label = "crawl_open_low_citation", "크롤링은 열려 있지만 공식 사이트 인용은 낮음"
    elif missing_shorts:
        verdict_key, verdict_label = "spec_gap", "크롤링·인용은 되지만 공식 스펙 일부 누락"
    else:
        verdict_key, verdict_label = "healthy", "공식 스펙·인용 모두 양호"

    # 새 사실 한 문장 (표면에 그대로 노출)
    if not present:
        insight = (
            f"공식 홈페이지가 GenRank.com에 연결되지 않아 AI가 공식 스펙(robots.txt·sitemap·llms.txt·JSON-LD)을 읽을 수 없고, "
            f"AI 언급 {_n(mentions)}회가 모두 외부 출처만으로 설명됩니다. 사이트를 연결하면 접근성 25점과 인용 추적이 살아납니다."
        )
    elif status != 200:
        top_src = f"{external_top[0]['domain']}({_n(external_top[0]['answers'])}회)" if external_top else "외부 출처"
        insight = (
            f"홈페이지가 HTTP {status} 응답을 보내 AI 크롤러가 공식 페이지를 읽지 못합니다. "
            f"AI가 ‘{name}’을 언급한 {_n(mentions)}회 중 자사 사이트 인용은 {_n(cited)}회({_pct(own_rate)})뿐이고, "
            f"나머지 {_n(external_answers)}회는 {top_src} 등 외부 출처가 근거입니다."
        )
    elif ai_closed or ai_partial:
        blocked_txt = f"차단 {len(ai_closed)}곳" + (f"·부분 차단 {len(ai_partial)}곳" if ai_partial else "")
        insight = (
            f"robots.txt가 AI 크롤러를 막고 있습니다({blocked_txt}). "
            f"노출률이 가장 낮은 엔진은 {_weakest_engine(engines)} — 차단을 풀고 llms.txt·JSON-LD를 갖추면 "
            f"외부 출처 의존({_pct(external_share)})을 공식 출처로 돌릴 수 있습니다."
        )
    elif own_rate is not None and own_rate < 0.05:
        top_src = f"{external_top[0]['domain']}({_n(external_top[0]['answers'])}회)" if external_top else "외부 출처"
        missing_txt = ", ".join(missing_shorts) if missing_shorts else "JSON-LD"
        insight = (
            f"크롤링은 열려 있지만(AI 크롤러 {len(ai_open)}/{len(crawler_rows)}곳 open) "
            f"AI 언급 {_n(mentions)}회 중 자사 사이트 인용은 {_n(cited)}회({_pct(own_rate)})뿐 — "
            f"크롤링 차단이 아니라 공식 스펙 누락({missing_txt})과 구조화 콘텐츠(JSON-LD·FAQ) 부족 문제입니다. "
            f"1위 외부 출처는 {top_src}입니다."
        )
    else:
        insight = (
            f"AI 언급 {_n(mentions)}회 중 자사 사이트 인용 {_n(cited)}회({_pct(own_rate)}) · "
            f"공식 스펙 {ready_cnt}/3 준비 · 유령 브랜드 격차 {ghost}. "
            "지금 수준을 유지하려면 매주 새 에디션에서 인용 변화를 확인하세요."
        )

    return {
        "spec_risk": spec_risk,
        "ghost_gap": ghost_gap,
        "external": {
            "own_domain": host,
            "top": external_top,
            "share": round(external_share, 3),
        },
        "engines": engines,
        "engine_summary": {
            "counts": state_counts,
            "total": len(engines),
            "open": state_counts.get("open", 0),
            "unknown": state_counts.get("unknown", 0),
            "closed": state_counts.get("closed", 0),
        },
        "verdict": {"key": verdict_key, "label": verdict_label},
        "insight": insight,
        "headline": (
            f"공식 스펙 누락 리스크 {risk} · 유령 브랜드 격차 {ghost} · 외부 출처 의존 {_pct(external_share)}"
        ),
    }


def _weakest_engine(engines: list[dict]) -> str:
    ranked = [e for e in engines if e.get("ratio") is not None]
    if not ranked:
        return "—"
    w = min(ranked, key=lambda e: (e["ratio"], e.get("mentions") or 0))
    return f"{w['name']} {_pct(w.get('ratio'))}"
