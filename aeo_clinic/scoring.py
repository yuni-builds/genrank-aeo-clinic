"""AEO 종합 점수(100점) · 핵심 차단 원인 3가지 · Before→After 시뮬레이터.

점수는 GenRank.com API v2가 제공한 횟수(counts: mentions/trials/answers)만으로
이 서비스(AEO Clinic)가 계산한 자체 지표다. GenRank.com의 공식 점수가 아니다.

구성 (합계 100점)
  · AI 노출        35점 — 4주 언급률(언급/시도). 40%를 만점 기준으로 환산
  · AI 엔진 커버리지 15점 — 6개 AI 중 이름이 나온 엔진의 비율
  · 인용·신뢰       25점 — 자사 사이트 인용률(16) + 웹사이트 연결(4) + 인용 증거 페이지(5)
  · 사이트 AI 접근성 25점 — HTTP 200·HTTPS(5) + AI 크롤러 허용(8) + robots.txt(3)
                            + sitemap.xml(3) + llms.txt(3) + 외부 링크(3)
"""

from __future__ import annotations

from typing import Any

SCORE_VERSION = "1.0"
BENCHMARK_MENTION_RATE = 0.40  # 4주 언급률 40% = AI 노출 만점
BENCHMARK_CITED_RATE = 0.10  # 자사 사이트 인용률 10% = 인용 만점

GRADE_TABLE = [
    (80.0, "A", "AI 추천 상위권"),
    (65.0, "B", "노출 양호"),
    (50.0, "C", "개선 여지"),
    (35.0, "D", "차단 원인 있음"),
    (0.0, "E", "AI가 읽지 못하는 상태"),
]

PART_MAX = {"visibility": 35.0, "coverage": 15.0, "citation": 25.0, "site": 25.0}

SITE_SUB_MAX = {"http": 5.0, "crawlers": 8.0, "robots": 3.0, "sitemap": 3.0, "llms": 3.0, "links": 3.0}
CITATION_SUB_MAX = {"cite_rate": 16.0, "linked": 4.0, "proof": 5.0}


def grade_for(total: float) -> dict:
    t = float(total or 0)
    for floor, letter, label in GRADE_TABLE:
        if t >= floor:
            return {"letter": letter, "label": label}
    return {"letter": "E", "label": GRADE_TABLE[-1][2]}


def _f(x: Any, default: float = 0.0) -> float:
    try:
        if x is None:
            return default
        return float(x)
    except (TypeError, ValueError):
        return default


def _pct(x: Any) -> str:
    if x is None:
        return "—"
    return f"{_f(x) * 100:.1f}%"


def _n(x: Any) -> str:
    if x is None:
        return "—"
    try:
        return f"{int(round(float(x))):,}"
    except (TypeError, ValueError):
        return str(x)


def build_aeo_score(report: dict) -> dict:
    """진단 리포트 → AEO 종합 점수 dict (총점·등급·구성요소·세부 감점)."""
    score = report.get("score") or {}
    sa = report.get("site_audit") or {}
    mentions = score.get("mentions_4w")
    trials = score.get("trials_4w")
    rate = score.get("inclusion_rate_4w")
    if rate is None and mentions is not None and trials:
        rate = _f(mentions) / _f(trials) if _f(trials) > 0 else None

    # ---------------------------------------------------------- 1) AI 노출 (35)
    vis_ratio = min(1.0, max(0.0, _f(rate)) / BENCHMARK_MENTION_RATE) if rate is not None else 0.0
    vis_pts = round(PART_MAX["visibility"] * vis_ratio, 1)

    # ------------------------------------------------- 2) AI 엔진 커버리지 (15)
    surfaces = report.get("surfaces") or []
    total_engines = len(surfaces)
    mentioned = [s for s in surfaces if (s.get("mentions") or 0) > 0]
    cov_pts = round(PART_MAX["coverage"] * (len(mentioned) / total_engines), 1) if total_engines else 0.0

    # ------------------------------------------------------ 3) 인용·신뢰 (25)
    cited = sa.get("cited_answers")
    cited_ratio = None
    if cited is not None and mentions:
        cited_ratio = min(1.0, _f(cited) / _f(mentions))
    cite_rate_pts = (
        round(CITATION_SUB_MAX["cite_rate"] * min(1.0, _f(cited_ratio) / BENCHMARK_CITED_RATE), 1)
        if cited_ratio is not None
        else 0.0
    )
    linked_pts = CITATION_SUB_MAX["linked"] if sa.get("present") else 0.0
    cp = sa.get("cited_pages") or {}
    has_cited_pages = _f(cp.get("pages")) > 0
    proof_pts = CITATION_SUB_MAX["proof"] if (_f(cited) > 0 or has_cited_pages) else 0.0
    citation_pts = round(cite_rate_pts + linked_pts + proof_pts, 1)

    # ------------------------------------------------ 4) 사이트 AI 접근성 (25)
    status = sa.get("status")
    https = sa.get("https")
    present = bool(sa.get("present"))
    if present:
        if status == 200 and https:
            http_pts = 5.0
        elif status == 200 or https:
            http_pts = 2.0
        else:
            http_pts = 0.0

        rows = sa.get("crawler_rows") or []
        ai_rows = [r for r in rows if r.get("is_ai")]
        if ai_rows:
            open_cnt = sum(1 for r in ai_rows if r.get("state") == "open")
            partial_cnt = sum(1 for r in ai_rows if r.get("state") == "partial")
            crawler_pts = round(SITE_SUB_MAX["crawlers"] * (open_cnt + 0.4 * partial_cnt) / len(ai_rows), 1)
        else:
            crawler_pts = 0.0

        robots_pts = SITE_SUB_MAX["robots"] if sa.get("robots") in ("found", "none") else 0.0
        sitemap_pts = SITE_SUB_MAX["sitemap"] if sa.get("sitemap") else 0.0
        llms_pts = SITE_SUB_MAX["llms"] if sa.get("llms_txt") else 0.0
        links_pts = SITE_SUB_MAX["links"] if (sa.get("links") or sa.get("cited_pages")) else 0.0
    else:
        http_pts = crawler_pts = robots_pts = sitemap_pts = llms_pts = links_pts = 0.0

    site_pts = round(http_pts + crawler_pts + robots_pts + sitemap_pts + llms_pts + links_pts, 1)

    total = round(min(100.0, max(0.0, vis_pts + cov_pts + citation_pts + site_pts)), 1)
    grade = grade_for(total)

    weak = report.get("weakest_surface")
    weak_txt = (
        f" · 가장 약한 AI {weak['name']} {_n(weak.get('mentions'))}/{_n(weak.get('trials'))}"
        if weak
        else ""
    )

    if present:
        ai_total = len([r for r in (sa.get("crawler_rows") or []) if r.get("is_ai")])
        ai_open = len([r for r in (sa.get("crawler_rows") or []) if r.get("is_ai") and r.get("state") == "open"])
        crawler_txt = f"AI 크롤러 {ai_open}/{ai_total}곳 open" if ai_total else "AI 크롤러 확인 불가"
        site_detail = (
            f"HTTP {status if status is not None else '—'} · {crawler_txt} · "
            f"robots.txt {sa.get('robots') or '—'} · sitemap {'있음' if sa.get('sitemap') else '없음'} · "
            f"llms.txt {'있음' if sa.get('llms_txt') else '없음'}"
        )
    else:
        site_detail = "GenRank에 공식 웹사이트가 연결되지 않아 사이트 접근성을 진단하지 못했습니다"

    def _m(x):
        return _n(x)

    parts = [
        {
            "key": "visibility",
            "title": "AI 노출",
            "max": PART_MAX["visibility"],
            "points": vis_pts,
            "detail": f"4주 언급 {_m(mentions)}/{_m(trials)}회 · 언급률 {_pct(rate)} (만점 기준 40%)",
        },
        {
            "key": "coverage",
            "title": "AI 엔진 커버리지",
            "max": PART_MAX["coverage"],
            "points": cov_pts,
            "detail": (
                f"{total_engines}개 AI 중 {len(mentioned)}곳에서 언급{weak_txt}"
                if total_engines
                else "6개 AI 성적표가 없습니다"
            ),
        },
        {
            "key": "citation",
            "title": "인용·신뢰",
            "max": PART_MAX["citation"],
            "points": citation_pts,
            "detail": (
                f"자사 사이트 인용 {_m(cited)}/{_m(mentions)}회"
                f"{f' ({_pct(cited_ratio)})' if cited_ratio is not None else ''} · "
                f"웹사이트 연결 {'예' if present else '아니오'}"
            ),
        },
        {
            "key": "site",
            "title": "사이트 AI 접근성",
            "max": PART_MAX["site"],
            "points": site_pts,
            "detail": site_detail,
        },
    ]

    sub = {
        "cite_rate": cite_rate_pts,
        "linked": linked_pts,
        "proof": proof_pts,
        "http": http_pts,
        "crawlers": crawler_pts,
        "robots": robots_pts,
        "sitemap": sitemap_pts,
        "llms": llms_pts,
        "links": links_pts,
    }

    return {
        "version": SCORE_VERSION,
        "total": total,
        "grade": grade,
        "parts": parts,
        "sub": sub,
        "benchmarks": {
            "mention_rate": BENCHMARK_MENTION_RATE,
            "cited_rate": BENCHMARK_CITED_RATE,
        },
        "formula": (
            "AEO 종합 점수 = AI 노출 35 + AI 엔진 커버리지 15 + 인용·신뢰 25 + 사이트 AI 접근성 25. "
            "GenRank.com API가 준 횟수(언급·시도·인용)만으로 AEO Clinic이 계산한 자체 지표이며 GenRank.com 공식 점수가 아닙니다."
        ),
    }


# --------------------------------------------------------------------- blockers
def build_blockers(report: dict, score: dict | None = None) -> list[dict]:
    """진단 결과에서 '핵심 차단 원인' 최대 3개를 고른다 (없으면 강점으로 채움)."""
    sc = score or build_aeo_score(report)
    sa = report.get("site_audit") or {}
    name = report.get("entity", {}).get("name") or "이 브랜드"
    s = report.get("score") or {}
    mentions = s.get("mentions_4w")
    trials = s.get("trials_4w")
    rate = s.get("inclusion_rate_4w")
    sources = report.get("sources") or []
    top_src = sources[0] if sources else None
    cands: list[dict] = []

    # --- 사이트 접근성 ------------------------------------------------
    if sa.get("present"):
        host = sa.get("host") or report["entity"].get("website")
        status = sa.get("status")
        if status != 200:
            cands.append({
                "priority": 100,
                "severity": "high",
                "key": "http",
                "title": f"홈페이지가 HTTP {status or 0} 응답 — AI 크롤러가 사이트를 읽지 못함",
                "detail": (
                    f"GenRankBot이 {host}에서 HTTP {status or 0}을 받았습니다. "
                    "AI 크롤러(GPTBot·ClaudeBot·PerplexityBot 등)가 접속할 수 있게 응답 코드와 봇 차단 설정을 확인하세요."
                ),
                "gain_hint": f"사이트 접근성 {round(5 - sc['sub']['http'], 1)}점",
            })
        if sa.get("ai_closed"):
            from .diagnosis import crawler_label

            labels = ", ".join(crawler_label(t) for t in sa["ai_closed"][:4])
            cands.append({
                "priority": 95,
                "severity": "high",
                "key": "crawlers",
                "title": f"AI 크롤러 {len(sa['ai_closed'])}곳 차단 — {labels}",
                "detail": (
                    f"robots.txt가 {host}에서 AI 크롤러의 접근을 막고 있습니다. "
                    "차단된 User-agent 블록의 Disallow: / 를 지우고 Allow: / 로 바꾸세요."
                ),
                "gain_hint": f"사이트 접근성 {round(8 - sc['sub']['crawlers'], 1)}점",
            })
        elif sa.get("ai_partial"):
            cands.append({
                "priority": 82,
                "severity": "medium",
                "key": "crawlers",
                "title": f"AI 크롤러 {len(sa['ai_partial'])}곳 부분 차단",
                "detail": "일부 경로만 허용되어 AI가 사이트의 핵심 페이지를 읽지 못할 수 있습니다.",
                "gain_hint": f"사이트 접근성 {round(8 - sc['sub']['crawlers'], 1)}점",
            })
        if sa.get("robots") == "unreadable":
            cands.append({
                "priority": 86,
                "severity": "high",
                "key": "robots",
                "title": "robots.txt를 읽을 수 없음 — AI가 크롤링 규칙을 확인 못 함",
                "detail": f"https://{host}/robots.txt 가 200 OK 텍스트로 응답하도록 고치세요.",
                "gain_hint": f"사이트 접근성 {round(3 - sc['sub']['robots'], 1)}점",
            })
        if sa.get("sitemap") is False or sa.get("llms_txt") is False:
            missing = []
            if sa.get("sitemap") is False:
                missing.append("sitemap.xml")
            if sa.get("llms_txt") is False:
                missing.append("llms.txt")
            cands.append({
                "priority": 72,
                "severity": "medium",
                "key": "structure",
                "title": f"{' · '.join(missing)} 없음 — AI에게 사이트 구조·브랜드 정보를 알려 줄 파일이 없음",
                "detail": (
                    f"GenRankBot이 {host}에서 {'와 '.join(missing)}을 찾지 못했습니다. "
                    "아래 처방 코드 3종으로 바로 만들 수 있습니다."
                ),
                "gain_hint": f"사이트 접근성 {round((3 - sc['sub']['sitemap']) + (3 - sc['sub']['llms']), 1)}점",
            })
        if not (sa.get("links") or sa.get("cited_pages")):
            cands.append({
                "priority": 48,
                "severity": "low",
                "key": "links",
                "title": "외부 링크 신호 없음 — Common Crawl 웹 그래프에 연결이 적음",
                "detail": "업계 디렉터리·뉴스·커뮤니티에 브랜드 페이지 링크를 확보하세요.",
                "gain_hint": f"사이트 접근성 {round(3 - sc['sub']['links'], 1)}점",
            })
    else:
        cands.append({
            "priority": 90,
            "severity": "high",
            "key": "site_missing",
            "title": "공식 홈페이지가 GenRank에 연결되지 않음 — AI 접근성 진단 불가",
            "detail": (
                f"‘{name}’은(는) entity.site가 비어 있어 robots.txt·AI 크롤러 상태를 볼 수 없습니다. "
                "공식 홈페이지를 연결하면 사이트 접근성 25점을 되찾을 수 있습니다."
            ),
            "gain_hint": "사이트 접근성 25점",
        })

    # --- 인용 ----------------------------------------------------------
    cited = sa.get("cited_answers")
    if cited == 0:
        src_txt = (
            f" AI가 대신 인용한 1위 출처는 {top_src['domain']}({_n(top_src.get('answers'))}회)입니다."
            if top_src
            else ""
        )
        cands.append({
            "priority": 92,
            "severity": "high",
            "key": "cited_zero",
            "title": f"AI가 자사 사이트를 한 번도 인용하지 않음 (0/{_n(mentions)}회)",
            "detail": (
                f"최근 4주 ‘{name}’ 언급 답변 {_n(mentions)}회 중 자사 사이트를 인용한 답변은 0회입니다.{src_txt}"
            ),
            "gain_hint": f"인용·신뢰 {round(16 - sc['sub']['cite_rate'], 1)}점",
        })
    elif cited is not None and mentions:
        cr = _f(cited) / _f(mentions) if _f(mentions) > 0 else 0.0
        if cr < BENCHMARK_CITED_RATE:
            src_txt = (
                f" 인용 1위 출처는 {top_src['domain']}입니다."
                if top_src
                else ""
            )
            cands.append({
                "priority": 66,
                "severity": "medium",
                "key": "cited_low",
                "title": f"자사 사이트 인용률 {cr * 100:.1f}% ({_n(cited)}/{_n(mentions)}회) — 인용 상위는 외부 출처",
                "detail": (
                    f"AI가 ‘{name}’을 말할 때 자사 사이트를 인용한 비율이 {cr * 100:.1f}%입니다.{src_txt}"
                ),
                "gain_hint": f"인용·신뢰 {round(16 - sc['sub']['cite_rate'], 1)}점",
            })

    # --- 약한 AI --------------------------------------------------------
    weak = report.get("weakest_surface")
    if weak and weak.get("ratio") is not None and _f(weak.get("ratio")) < 0.5:
        ratio = _f(weak.get("ratio"))
        cands.append({
            "priority": 62 if ratio == 0 else 56,
            "severity": "high" if ratio == 0 else "medium",
            "key": "weak_surface",
            "title": (
                f"가장 약한 AI는 {weak['name']} — {_n(weak.get('mentions'))}/{_n(weak.get('trials'))}회 "
                f"({_pct(ratio)})"
            ),
            "detail": (
                f"6개 AI 중 {weak['name']}의 언급이 가장 적습니다. "
                "이 AI가 자주 인용하는 출처와 질문 형식에 맞춘 콘텐츠를 보강하세요."
            ),
            "gain_hint": "AI 엔진 커버리지·노출",
        })

    # --- 노출률 ---------------------------------------------------------
    if rate is not None and _f(rate) < BENCHMARK_MENTION_RATE:
        cands.append({
            "priority": 46,
            "severity": "medium",
            "key": "visibility",
            "title": f"4주 AI 언급률 {_pct(rate)} ({_n(mentions)}/{_n(trials)}회) — 상위권 기준 40%",
            "detail": (
                f"‘{name}’ 관련 답변 {_n(trials)}번 중 이름이 나온 횟수는 {_n(mentions)}번입니다. "
                "대표 질문을 제목으로 한 답변형 페이지로 노출을 늘리세요."
            ),
            "gain_hint": f"AI 노출 {round(35 - sc['parts'][0]['points'], 1)}점",
        })

    # --- 카테고리 순위 ---------------------------------------------------
    pc = report.get("primary_category")
    if pc and pc.get("rank") and pc.get("rank") > 1:
        cands.append({
            "priority": 44,
            "severity": "low",
            "key": "rank",
            "title": f"‘{pc.get('name')}’ 카테고리 {pc.get('rank')}위/{pc.get('total')} — 1위와의 격차",
            "detail": "상위 브랜드가 다루는 주제·비교표를 점검해 빠진 항목을 채우세요.",
            "gain_hint": "카테고리 순위",
        })
    elif not pc:
        cands.append({
            "priority": 50,
            "severity": "medium",
            "key": "rank",
            "title": "순위가 잡힌 카테고리가 없음",
            "detail": "GenRank 지수에 브랜드는 있지만 카테고리 순위가 없습니다. 질문형 콘텐츠부터 만드세요.",
            "gain_hint": "카테고리 순위",
        })

    delta = (report.get("trend") or {}).get("delta")
    if delta is not None and delta < 0:
        cands.append({
            "priority": 40,
            "severity": "low",
            "key": "trend_down",
            "title": f"4주 사이 순위 {abs(int(delta))}계단 하락",
            "detail": "경쟁 브랜드와 비교해 최근 빠진 주제가 있는지 확인하세요.",
            "gain_hint": "4주 추이",
        })

    cands.sort(key=lambda c: -c["priority"])
    top = cands[:3]

    # 3개가 안 되면 강점으로 채운다.
    if len(top) < 3:
        strong = report.get("strongest_surface")
        if strong and strong.get("ratio") is not None:
            top.append({
                "priority": 0,
                "severity": "good",
                "key": "strength_surface",
                "title": f"가장 강한 AI는 {strong['name']} — {_n(strong.get('mentions'))}/{_n(strong.get('trials'))}회 ({_pct(strong.get('ratio'))})",
                "detail": "이 AI에서 잘 나오는 질문·형식을 다른 AI에도 그대로 적용해 보세요.",
                "gain_hint": "",
            })
    if len(top) < 3 and pc and pc.get("rank") == 1:
        top.append({
            "priority": 0,
            "severity": "good",
            "key": "strength_rank",
            "title": f"‘{pc.get('name')}’ 카테고리 1위 / {pc.get('total')}개 브랜드",
            "detail": "현재 순위를 유지하려면 새 질문이 인용되는지 주간으로 확인하세요.",
            "gain_hint": "",
        })
    if len(top) < 3 and sa.get("present") and sa.get("status") == 200 and not sa.get("ai_closed"):
        top.append({
            "priority": 0,
            "severity": "good",
            "key": "strength_site",
            "title": "AI 크롤러가 열려 있고 사이트가 정상 응답",
            "detail": "robots.txt·크롤러 허용이 잘 되어 있습니다. 콘텐츠 품질로 인용을 늘리세요.",
            "gain_hint": "",
        })

    out = []
    for i, c in enumerate(top[:3], start=1):
        item = dict(c)
        item["rank"] = i
        out.append(item)
    return out


# ------------------------------------------------------------------- simulator
def _split(total_deficit: float, ratio: float) -> tuple[float, float]:
    first = round(total_deficit * ratio, 1)
    second = round(total_deficit - first, 1)
    return first, second


def build_simulator(report: dict, score: dict | None = None) -> dict:
    """Before→After 예상 점수 시뮬레이터 — 실제 감점 항목별 체크박스와 예상 점수."""
    sc = score or build_aeo_score(report)
    sa = report.get("site_audit") or {}
    sub = sc["sub"]
    name = report.get("entity", {}).get("name") or "이 브랜드"
    host = sa.get("host") or report["entity"].get("website") or "your-domain.example"
    host = str(host).replace("https://", "").replace("http://", "").strip("/")

    # 컴포넌트별 남은 감점
    d_vis = round(PART_MAX["visibility"] - sc["parts"][0]["points"], 1)
    d_cov = round(PART_MAX["coverage"] - sc["parts"][1]["points"], 1)
    d_cite_rate = round(CITATION_SUB_MAX["cite_rate"] - sub["cite_rate"], 1)
    d_linked = round(CITATION_SUB_MAX["linked"] - sub["linked"], 1)
    d_proof = round(CITATION_SUB_MAX["proof"] - sub["proof"], 1)
    d_http = round(SITE_SUB_MAX["http"] - sub["http"], 1)
    d_crawl = round(SITE_SUB_MAX["crawlers"] - sub["crawlers"], 1)
    d_robots = round(SITE_SUB_MAX["robots"] - sub["robots"], 1)
    d_sitemap = round(SITE_SUB_MAX["sitemap"] - sub["sitemap"], 1)
    d_llms = round(SITE_SUB_MAX["llms"] - sub["llms"], 1)
    d_links = round(SITE_SUB_MAX["links"] - sub["links"], 1)

    fixes: list[dict] = []

    def add(fid: str, tag: str, label: str, detail: str, gain: float):
        gain = round(gain, 1)
        if gain >= 0.1:
            fixes.append({"id": fid, "tag": tag, "label": label, "detail": detail, "gain": gain})

    # --- 사이트 ----------------------------------------------------------
    if sa.get("present"):
        status = sa.get("status")
        if d_http >= 0.1:
            add(
                "http", "사이트", "홈페이지 응답·HTTPS 정상화",
                f"현재 HTTP {status if status is not None else '—'} · HTTPS {'예' if sa.get('https') else '아니오'} — 크롤러가 200 OK를 받도록 고치세요.",
                d_http,
            )
        if d_crawl + d_robots >= 0.1:
            blocked = (sa.get("ai_closed") or []) + (sa.get("ai_partial") or [])
            if blocked:
                detail = f"차단/부분 차단된 AI 크롤러 {len(blocked)}곳을 Allow: / 로 바꾸는 robots.txt 패치를 적용하세요."
            else:
                detail = "robots.txt에 AI 크롤러(GPTBot·ClaudeBot·PerplexityBot 등) Allow: / 블록을 추가하세요."
            add("robots", "사이트", "AI 크롤러 허용 robots.txt 적용", detail, d_crawl + d_robots)
        if d_sitemap >= 0.1:
            add(
                "sitemap", "사이트", "sitemap.xml 게시",
                f"https://{host}/sitemap.xml 을 만들고 robots.txt에 Sitemap: 줄을 추가하세요.",
                d_sitemap,
            )
        if d_llms >= 0.1:
            add(
                "llms", "사이트", "llms.txt 게시",
                f"https://{host}/llms.txt 에 브랜드 소개·핵심 페이지·FAQ를 정리하세요 (처방 코드 ② 사용).",
                d_llms,
            )
        if d_links >= 0.1:
            add(
                "links", "사이트", "외부 링크·디렉터리 등재",
                "업계 디렉터리·뉴스·커뮤니티에 브랜드 공식 페이지 링크를 확보하세요.",
                d_links,
            )
    else:
        add(
            "site_link", "사이트", "공식 홈페이지를 GenRank에 연결하고 AI 크롤러 열기",
            f"‘{name}’의 공식 홈페이지 주소를 정해 GenRank 브랜드 페이지에 연결하세요 — 사이트 접근성 25점과 인용 추적을 회복할 수 있습니다.",
            25.0 + d_linked,
        )
        d_linked = 0.0

    # --- 인용·신뢰 --------------------------------------------------------
    if d_linked >= 0.1:
        add(
            "site_link", "인용", "공식 홈페이지를 GenRank에 연결",
            f"‘{name}’의 공식 홈페이지가 연결되어야 AI 인용 여부를 추적할 수 있습니다.",
            d_linked,
        )
    if d_cite_rate >= 0.1:
        jsonld_gain, page_gain = _split(d_cite_rate, 0.4)
        add(
            "jsonld", "인용", "Organization + FAQPage JSON-LD 삽입",
            "처방 코드 ③을 공식 홈페이지 <head>에 넣어 검색엔진·AI가 상호·FAQ를 구조적으로 읽게 하세요.",
            jsonld_gain,
        )
        add(
            "cite_page", "인용", "공식 정보 페이지 정리 + 상위 인용 출처 최신화",
            "가격·운영시간·대표 상품을 표로 정리한 공식 페이지를 만들고, AI가 인용한 상위 출처의 정보도 최신으로 맞추세요.",
            page_gain + d_proof,
        )
    elif d_proof >= 0.1:
        add(
            "cite_page", "인용", "AI 답변이 인용할 공식 페이지 만들기",
            "AI가 인용한 답변에서 자사 사이트로 링크하는 페이지를 만들어 인용 증거를 늘리세요.",
            d_proof,
        )

    # --- 노출·커버리지 ------------------------------------------------------
    if d_vis >= 0.1:
        faq_gain, compare_gain = _split(d_vis, 0.6)
        add(
            "faq_pages", "콘텐츠", "대표 질문 Top 3를 제목으로 답변형 페이지 작성",
            "‘질문 → 3줄 결론 → 비교표 → 근거’ 순으로 답하는 페이지를 만드세요 (대표 질문은 아래 대표 질문 섹션 참고).",
            faq_gain,
        )
        add(
            "compare", "콘텐츠", "경쟁 브랜드 비교표·가격/운영 정보 표 보강",
            "같은 카테고리 상위 브랜드와 비교표, 가격·운영시간·대표 상품 표를 추가하세요.",
            compare_gain,
        )
    if d_cov >= 0.1:
        weak = report.get("weakest_surface")
        add(
            "weak_engine", "콘텐츠", "가장 약한 AI가 인용하는 출처·형식에 맞춘 콘텐츠",
            (
                f"{weak['name']}에서 가장 언급이 적습니다 — 이 AI가 자주 인용하는 출처와 질문 형식을 참고해 빠진 항목을 채우세요."
                if weak
                else "언급이 없는 AI에 맞춰 질문형 콘텐츠를 보강하세요."
            ),
            d_cov,
        )

    fixes.sort(key=lambda f: -f["gain"])

    before = sc["total"]
    total_gain = round(sum(f["gain"] for f in fixes), 1)
    max_after = round(min(100.0, before + total_gain), 1)

    return {
        "before": before,
        "grade_before": sc["grade"],
        "fixes": fixes,
        "total_gain": total_gain,
        "max_after": max_after,
        "grade_after_max": grade_for(max_after),
    }
