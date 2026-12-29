"""진단 결과 → '처방 카드 3장' 규칙.

1) AI 크롤러 허용 (robots.txt · sitemap · llms.txt · 응답 상태)  ← entity.site.reading
2) 인용되는 페이지 보강 (자사 사이트가 인용됐는지, 어떤 출처가 인용됐는지) ← entity.site.cited_answers, sources, links
3) 약한 AI에서 질문형 콘텐츠로 뒤집기 (6개 AI 성적표 · 대표 질문 · 4주 추이) ← matrix, questions, history

모든 카드는 근거 숫자와 GenRank.com 딥링크를 갖는다.
"""

from __future__ import annotations

from typing import Any

from .diagnosis import crawler_label


def _pct(x: float | None) -> str:
    if x is None:
        return "—"
    return f"{x * 100:.0f}%"


def _n(x: Any) -> str:
    if x is None:
        return "—"
    try:
        return f"{int(x):,}"
    except (TypeError, ValueError):
        return str(x)


def _links_phrase(sa: dict) -> list[str]:
    out: list[str] = []
    links = sa.get("links")
    if links:
        out.append(
            f"외부 링크: 연결 도메인 {_n(links.get('linking_domains'))}개 · "
            f"PageRank 순위 {_n(links.get('rank_pagerank'))}/{_n(links.get('rank_of'))}"
        )
    cp = sa.get("cited_pages")
    if cp and cp.get("pages"):
        out.append(
            f"AI 인용 답변에서 자사 사이트로 링크한 페이지 {_n(cp.get('pages'))}개"
            f"(그중 광고·nofollow 표시 {_n(cp.get('marked'))}개, {cp.get('week')} 주)"
        )
    return out


# --------------------------------------------------------------------- card 1
def card_crawler(report: dict) -> dict:
    sa = report["site_audit"]
    name = report["entity"].get("name") or "이 브랜드"
    link = {"label": f"GenRank ‘{name}’ 페이지", "url": report["links"]["entity"]}

    if not sa.get("present"):
        return {
            "order": 1,
            "key": "crawler",
            "tag": "① AI 크롤러 허용",
            "severity": "medium",
            "severity_label": "이번 주",
            "title": "홈페이지를 GenRank에 연결해 AI가 우리 사이트를 읽게 하세요",
            "summary": f"GenRank에 ‘{name}’의 웹사이트가 등록되어 있지 않아 robots.txt와 AI 크롤러 허용 여부를 진단하지 못했습니다.",
            "why": (
                f"GenRank는 답변에 인용된 사이트와 브랜드 홈페이지를 대조해 웹사이트를 연결합니다. "
                f"‘{name}’은 아직 저장된 웹사이트가 없어(entity.site=null) 크롤링 상태를 볼 수 없습니다."
            ),
            "evidence": [
                "entity.site: 없음 (웹사이트 미등록)",
                "AI는 공식 사이트가 없으면 백과·커뮤니티·블로그·예약 사이트를 대신 인용합니다.",
            ],
            "actions": [
                "공식 홈페이지 주소를 정하고, 상호·브랜드명·도메인 표기를 한 가지로 통일하세요",
                "홈페이지 첫 화면에 브랜드명·업종·지역·대표 상품을 글자로 적어 두세요 (이미지 안에만 넣지 않기)",
                "GenRank 브랜드 페이지에서 웹사이트가 연결되는지 확인하고, 연결되면 다시 진단하세요",
            ],
            "link": link,
        }

    host = sa.get("host") or ""
    reading = sa.get("read_at")
    if not sa.get("has_reading"):
        return {
            "order": 1,
            "key": "crawler",
            "tag": "① AI 크롤러 허용",
            "severity": "medium",
            "severity_label": "이번 주",
            "title": f"{host}가 아직 읽히지 않았습니다 — 첫 크롤링을 기다리는 중",
            "summary": "GenRank가 홈페이지를 아직 읽지 않아 robots.txt·AI 크롤러 상태를 판단할 수 없습니다.",
            "why": (
                f"‘{name}’의 웹사이트({host})는 저장되어 있지만 reading이 비어 있습니다. "
                "GenRankBot이 월 1회 정도 사이트를 읽으므로, 그 전에 크롤링을 막는 설정이 없는지 직접 확인해 두세요."
            ),
            "evidence": [
                f"웹사이트: {host}",
                "reading: null (아직 읽지 않음)",
                f"자사 사이트 인용 답변: {_n(sa.get('cited_answers'))}회",
            ],
            "actions": [
                f"https://{host}/robots.txt 가 200으로 열리고 AI 크롤러(GPTBot·ClaudeBot·PerplexityBot 등)를 막지 않는지 확인하세요",
                f"https://{host}/sitemap.xml 이 있는지 확인하고, 없으면 만들어 robots.txt에 Sitemap: https://{host}/sitemap.xml 을 추가하세요",
                f"https://{host}/llms.txt 에 브랜드 소개·핵심 페이지·FAQ 링크를 20~30줄로 정리해 두세요",
            ],
            "link": link,
        }

    ai_closed = sa.get("ai_closed") or []
    ai_partial = sa.get("ai_partial") or []
    all_closed = sa.get("closed") or []
    status = sa.get("status")
    https = sa.get("https")
    robots = sa.get("robots")
    sitemap = sa.get("sitemap")
    llms = sa.get("llms_txt")

    problems: list[tuple[str, str]] = []
    if status != 200:
        problems.append(("high", f"홈페이지가 HTTP {status}로 응답" if status else "홈페이지 응답 없음(HTTP 0)"))
    if https is False:
        problems.append(("high", "HTTPS 아님"))
    if robots == "unreadable":
        problems.append(("high", "robots.txt를 읽을 수 없음"))
    if ai_closed:
        problems.append(("high", f"AI 크롤러 {len(ai_closed)}곳 차단: {', '.join(crawler_label(t) for t in ai_closed)}"))
    if ai_partial:
        problems.append(("medium", f"AI 크롤러 {len(ai_partial)}곳 부분 차단: {', '.join(crawler_label(t) for t in ai_partial)}"))
    if sitemap is False:
        problems.append(("medium", "sitemap.xml 없음"))
    if llms is False:
        problems.append(("medium", "llms.txt 없음"))

    highs = [p for lvl, p in problems if lvl == "high"]
    if highs:
        severity, severity_label = "high", "지금 바로"
    elif problems:
        severity, severity_label = "medium", "이번 주"
    else:
        severity, severity_label = "good", "잘 되고 있어요"

    total_crawlers = len(sa.get("crawler_rows") or [])
    open_crawlers = len(sa.get("open") or [])

    robots_kr = {"found": "발견", "none": "없음(전체 허용)", "unreadable": "읽을 수 없음"}.get(robots or "", "—")

    if severity == "good":
        title = "AI 크롤러가 열려 있습니다 — 콘텐츠만 보강하면 됩니다"
        summary = f"{host}는 AI 크롤러 {open_crawlers}곳에 모두 열려 있고 robots.txt·sitemap·llms.txt도 정상입니다."
        why = (
            f"GenRank가 {reading}에 {host}를 읽었습니다: 응답 {status}, robots.txt {robots_kr}, "
            f"크롤러 {open_crawlers}/{total_crawlers}곳 open, sitemap {'있음' if sitemap else '없음'}, "
            f"llms.txt {'있음' if llms else '없음'}."
        )
        actions = [
            "지금처럼 유지하고, 주 1회 새 질문·새 페이지가 인용되는지 GenRank에서 다시 진단하세요",
            "인용되고 있는 페이지의 제목·첫 문단을 실제 질문 문장으로 다듬으세요",
        ]
    else:
        main_problem = highs[0] if highs else problems[0][1]
        if highs:
            title = f"AI가 우리 사이트를 못 읽게 막혀 있습니다 — {main_problem}"
        else:
            title = f"{main_problem} — 지금 고치면 AI가 읽기 시작합니다"
        summary = " / ".join(p for _, p in problems)
        why = (
            f"GenRank가 {reading}에 {host}를 읽은 결과: 응답 {status}, robots.txt {robots_kr}, "
            f"크롤러 {open_crawlers}/{total_crawlers}곳 허용, sitemap {'있음' if sitemap else '없음'}, "
            f"llms.txt {'있음' if llms else '없음'}."
        )
        actions = []
        if status != 200:
            actions.append(f"홈페이지가 HTTP {status or 0}로 응답합니다 — 서버·도메인 상태를 먼저 고치세요")
        if https is False:
            actions.append("https로 이전하고 http 주소는 https로 리다이렉트하세요")
        if ai_closed or ai_partial:
            tokens = ai_closed + ai_partial
            actions.append(
                f"robots.txt에서 {', '.join(crawler_label(t) for t in tokens)} 의 Disallow 규칙을 지우고 "
                "`User-agent: GPTBot` 아래 `Allow: /` 처럼 허용으로 바꾸세요"
            )
        if robots == "unreadable":
            actions.append("robots.txt가 200으로 응답하도록 고치세요 (지금은 읽을 수 없는 응답입니다)")
        if sitemap is False:
            actions.append(f"sitemap.xml을 만들어 robots.txt에 `Sitemap: https://{host}/sitemap.xml` 을 추가하세요")
        if llms is False:
            actions.append(f"{host}/llms.txt 에 브랜드 소개·핵심 페이지·FAQ 링크를 20~30줄로 정리하세요")
        actions.append("수정한 뒤 1~2주 있으면 GenRank에서 다시 진단해 크롤러 상태를 확인하세요")

    evidence = [f"홈페이지 응답: HTTP {status} · https {'예' if https else '아니오'} (읽은 날 {reading})"]
    if all_closed:
        evidence.append(f"차단된 크롤러: {', '.join(crawler_label(t) for t in all_closed)}")
    evidence.append(f"크롤러 허용 현황: open {open_crawlers} · partial {len(sa.get('partial') or [])} · closed {len(all_closed)} (총 {total_crawlers}곳)")
    evidence.append(f"sitemap: {'있음' if sitemap else '없음'} · llms.txt: {'있음' if llms else '없음'} · robots.txt: {robots_kr}")
    evidence.extend(_links_phrase(sa))

    return {
        "order": 1,
        "key": "crawler",
        "tag": "① AI 크롤러 허용",
        "severity": severity,
        "severity_label": severity_label,
        "title": title,
        "summary": summary,
        "why": why,
        "evidence": evidence,
        "actions": actions,
        "link": link,
    }


# --------------------------------------------------------------------- card 2
def card_citation(report: dict) -> dict:
    sa = report["site_audit"]
    name = report["entity"].get("name") or "이 브랜드"
    score = report.get("score") or {}
    mentions = score.get("mentions_4w")
    sources = report.get("sources") or []
    top = sources[:5]
    domains = ", ".join(s["domain"] for s in top[:3]) if top else None
    link = {"label": "GenRank 출처 페이지", "url": report["links"]["sources"]}
    entity_link = {"label": f"GenRank ‘{name}’ 페이지", "url": report["links"]["entity"]}

    src_evidence = []
    for s in top:
        bits = f"{s['domain']} — 인용 답변 {_n(s.get('answers'))}회"
        if s.get("questions") is not None:
            bits += f" · 질문 {_n(s.get('questions'))}개"
        if s.get("surfaces") is not None:
            bits += f" · AI {_n(s.get('surfaces'))}곳"
        src_evidence.append(bits)

    cited = sa.get("cited_answers") if sa.get("present") else None
    host = sa.get("host") or report["entity"].get("website")

    if cited == 0:
        top_domain = top[0]["domain"] if top else "다른 사이트"
        return {
            "order": 2,
            "key": "citation",
            "tag": "② 인용되는 페이지 보강",
            "severity": "high",
            "severity_label": "지금 바로",
            "title": f"AI가 인용하는 출처 1위는 ‘{top_domain}’ — 자사 사이트 인용은 0회",
            "summary": f"최근 4주 ‘{name}’ 언급 답변 {_n(mentions)}회 중 자사 사이트({host})를 인용한 답변은 0회입니다.",
            "why": (
                f"GenRank 집계상 ‘{name}’ 관련 답변 {_n(mentions)}회에서 자사 사이트를 인용한 답변은 0회이고, "
                f"대신 {domains or '다른 출처'} 등이 인용됐습니다. AI는 자사 사이트에서 같은 사실을 확인할 수 있어야 인용합니다."
            ),
            "evidence": [
                f"자사 사이트 인용 답변: 0 / {_n(mentions)}회 (최근 4주)",
                f"AI가 인용한 출처: {', '.join(s['domain'] for s in top) if top else '집계 없음'}",
                *src_evidence,
                *_links_phrase(sa),
            ],
            "actions": [
                f"‘{top_domain}’에 실린 브랜드 정보(가격·메뉴·운영시간·대표 상품·특징)를 최신으로 맞추세요",
                f"자사 사이트({host}) 한 페이지에 같은 정보를 표·목록으로 정리하세요 — AI가 대조할 수 있는 원본이 됩니다",
                "Organization·Product·FAQPage 구조화 데이터(JSON-LD)로 상호·주소·연락처·대표 항목을 명시하세요",
            ],
            "link": link,
            "entity_link": entity_link,
        }

    if cited is not None and cited > 0:
        cp = sa.get("cited_pages") or {}
        pages = cp.get("list") or []
        severity = "good" if (pages or sa.get("links")) else "medium"
        title = f"자사 사이트가 {cited}회 인용되고 있습니다 — 인용 페이지를 더 강하게"
        why = (
            f"최근 4주 ‘{name}’ 언급 답변 {_n(mentions)}회 중 {cited}회가 자사 사이트({host})를 인용했습니다."
            + (f" AI가 인용한 상위 출처는 {domains}입니다." if domains else "")
        )
        actions = []
        if pages:
            actions.append(f"인용된 페이지: {pages[0].get('url')} — 이 페이지의 정보·날짜를 최신으로 유지하세요")
        actions.append("인용되는 페이지의 제목에 질문 표현을 그대로 넣고, 첫 3줄에 결론을 적으세요")
        if domains:
            actions.append(f"상위 인용 출처({top[0]['domain']})에도 같은 최신 정보를 맞춰 두면 인용이 더 쌓입니다")
        evidence = [
            f"자사 사이트 인용 답변: {cited} / {_n(mentions)}회 (최근 4주)",
            *src_evidence[:4],
            *_links_phrase(sa),
        ]
        if pages:
            evidence.append("인용 페이지: " + ", ".join(p.get("url", "") for p in pages[:3]))
        return {
            "order": 2,
            "key": "citation",
            "tag": "② 인용되는 페이지 보강",
            "severity": severity,
            "severity_label": "잘 되고 있어요" if severity == "good" else "이번 주",
            "title": title,
            "summary": f"자사 사이트가 최근 4주 답변 {_n(mentions)}회 중 {cited}회 인용됐습니다.",
            "why": why,
            "evidence": evidence,
            "actions": actions,
            "link": link,
            "entity_link": entity_link,
        }

    # cited_answers를 모르거나 사이트가 없는 경우
    if not sa.get("present") or cited is None:
        return {
            "order": 2,
            "key": "citation",
            "tag": "② 인용되는 페이지 보강",
            "severity": "medium",
            "severity_label": "이번 주",
            "title": "어떤 출처가 AI에 인용되는지 보고, 그중 내 것을 늘리세요",
            "summary": (
                f"‘{name}’ 관련 답변 {_n(mentions)}회가 인용한 출처 상위는 {domains}입니다."
                if domains
                else f"‘{name}’ 관련 답변 {_n(mentions)}회가 있습니다."
            ),
            "why": (
                f"최근 4주 ‘{name}’ 언급 답변 {_n(mentions)}회에서 AI가 인용한 출처는 {domains or '아직 집계 없음'}입니다. "
                "자사 웹사이트가 GenRank에 연결되지 않아 자사 인용 여부는 확인되지 않았습니다."
            ),
            "evidence": [
                f"자사 사이트 인용 답변: 확인 안 됨 (웹사이트 미연결)",
                *src_evidence,
            ],
            "actions": [
                "GenRank 브랜드 페이지에서 공식 홈페이지가 연결되는지 확인하세요",
                f"위 출처({domains or '상위 출처'})에 있는 브랜드 정보를 최신으로 맞추세요",
                "자사 사이트에 가격·메뉴·운영시간·대표 상품을 표로 정리한 페이지를 두세요",
            ],
            "link": link,
            "entity_link": entity_link,
        }

    return {
        "order": 2,
        "key": "citation",
        "tag": "② 인용되는 페이지 보강",
        "severity": "medium",
        "severity_label": "이번 주",
        "title": "AI가 인용한 출처를 확인하고, 그중 내 것을 늘리세요",
        "summary": f"‘{name}’ 관련 답변 {_n(mentions)}회의 인용 출처를 정리했습니다.",
        "why": f"최근 4주 ‘{name}’ 언급 답변 {_n(mentions)}회에서 인용된 출처 상위는 {domains or '집계 없음'}입니다.",
        "evidence": [f"자사 사이트 인용 답변: {_n(cited)} / {_n(mentions)}회", *src_evidence],
        "actions": [
            f"‘{domains or '상위 출처'}’에 실린 브랜드 정보를 최신으로 맞추세요",
            "자사 사이트에 같은 정보를 한 페이지로 정리하세요",
        ],
        "link": link,
        "entity_link": entity_link,
    }


# --------------------------------------------------------------------- card 3
def card_content(report: dict) -> dict:
    name = report["entity"].get("name") or "이 브랜드"
    primary = report.get("primary_category")
    weak = report.get("weakest_surface")
    strong = report.get("strongest_surface")
    questions = report.get("questions") or []
    trend = report.get("trend") or {}
    points = trend.get("points") or []
    delta = trend.get("delta")
    rivals = report.get("rivals") or []
    score = report.get("score") or {}
    link = {
        "label": f"GenRank ‘{primary['name']}’ 카테고리" if primary else "GenRank 카테고리",
        "url": report["links"]["category"],
    }

    top_q = None
    if questions:
        top_q = max(questions, key=lambda q: (q.get("inclusion_rate_4w") or 0, -(q.get("mean_rank") or 999)))
    q_text = top_q.get("text") if top_q else None
    q_rate = _pct(top_q.get("inclusion_rate_4w")) if top_q else "—"
    q_rank = top_q.get("mean_rank") if top_q else None

    surface_line = " · ".join(
        f"{s['name']} {_n(s.get('mentions'))}/{_n(s.get('trials'))}" for s in (report.get("surfaces") or [])
    )

    trend_line = None
    if len(points) >= 2:
        first, last = points[0], points[-1]
        trend_line = f"최근 4주 순위: #{first.get('rank')} ({first.get('week_start')}) → #{last.get('rank')} ({last.get('week_start')})"

    rival = rivals[0] if rivals else None
    rival_line = None
    if rival:
        rival_line = f"가장 자주 함께 언급되는 브랜드: {rival.get('name')} (같은 답변 {_n(rival.get('answers'))}회)"

    evidence = []
    if surface_line:
        evidence.append(f"6개 AI 언급/시도: {surface_line}")
    if top_q:
        rank_part = f", 평균 순위 {q_rank}위" if q_rank is not None else ""
        evidence.append(f"대표 질문: “{q_text}” — 4주 포함률 {q_rate}{rank_part}")
    if trend_line:
        evidence.append(trend_line)
    if rival_line:
        evidence.append(rival_line)

    if not primary or not weak:
        return {
            "order": 3,
            "key": "content",
            "tag": "③ 질문형 콘텐츠",
            "severity": "high",
            "severity_label": "지금 바로",
            "title": "아직 순위가 있는 카테고리가 없습니다 — 질문에 답하는 콘텐츠부터",
            "summary": f"GenRank 지수에 ‘{name}’은 등록되어 있지만 순위가 잡힌 카테고리가 없습니다.",
            "why": f"‘{name}’의 4주 언급은 {_n(score.get('mentions_4w'))}회/{_n(score.get('trials_4w'))}회 시도입니다.",
            "evidence": evidence or ["카테고리 순위: 없음"],
            "actions": [
                "고객이 실제로 묻는 질문을 10개 적고, 그 질문을 제목으로 한 답변형 페이지를 만드세요",
                "가격·비교·추천 기준을 표로 정리하면 AI가 인용하기 쉬운 형식이 됩니다",
            ],
            "link": link,
        }

    if weak and weak.get("ratio") is not None:
        sev = "high" if weak["ratio"] == 0 else ("medium" if weak["ratio"] < 0.5 else "good")
        sev_label = {"high": "지금 바로", "medium": "이번 주", "good": "잘 되고 있어요"}[sev]
        if sev == "good":
            title = "6개 AI에서 고르게 언급됩니다 — 대표 질문을 지키세요"
        else:
            title = (
                f"{weak['name']}에서 {_n(weak.get('mentions'))}/{_n(weak.get('trials'))}회뿐"
                + (f" — ‘{q_text}’ 질문을 노리세요" if q_text else "")
            )
        why = (
            f"6개 AI 서비스 중 {weak['name']}의 언급이 {_n(weak.get('mentions'))}/{_n(weak.get('trials'))}({_pct(weak.get('ratio'))})로 가장 적고, "
            + (
                f"가장 많은 곳은 {strong['name']} {_n(strong.get('mentions'))}/{_n(strong.get('trials'))}({_pct(strong.get('ratio'))})입니다. "
                if strong
                else ""
            )
            + (
                f"GenRank가 측정한 대표 질문 “{q_text}”에서 ‘{name}’의 4주 포함률은 {q_rate}, 평균 순위는 {q_rank}위입니다."
                if top_q
                else ""
            )
        )
        actions = []
        if q_text:
            actions.append(f"“{q_text}”를 그대로 제목으로 쓴 답변형 페이지를 만드세요 (질문 → 3줄 결론 → 비교표 → 근거 순)")
        actions.append(f"{weak['name']}에서 자주 언급되는 경쟁 브랜드의 소개·비교 페이지를 참고해 빠진 항목을 채우세요")
        if delta is not None and len(points) >= 2:
            if delta > 0:
                actions.append(f"4주 사이 #{points[0].get('rank')}→#{points[-1].get('rank')}로 올랐습니다(▲{delta}) — 최근 바꾼 콘텐츠를 기록해 이어가세요")
            elif delta < 0:
                actions.append(f"4주 사이 #{points[0].get('rank')}→#{points[-1].get('rank')}로 내렸습니다(▼{abs(delta)}) — 경쟁 브랜드와 비교해 빠진 주제를 채우세요")
            else:
                actions.append("4주 사이 순위 변동이 없습니다 — 새 질문·새 콘텐츠로 돌파하세요")
        if rival:
            actions.append(f"함께 언급되는 ‘{rival.get('name')}’가 다루는 주제를 점검해, 우리가 답하지 못한 질문을 찾으세요")
        return {
            "order": 3,
            "key": "content",
            "tag": "③ 질문형 콘텐츠",
            "severity": sev,
            "severity_label": sev_label,
            "title": title,
            "summary": (
                f"가장 약한 AI는 {weak['name']} ({_n(weak.get('mentions'))}/{_n(weak.get('trials'))}), "
                f"가장 강한 AI는 {strong['name'] if strong else '—'}입니다."
            ),
            "why": why,
            "evidence": evidence,
            "actions": actions,
            "link": link,
        }

    return {
        "order": 3,
        "key": "content",
        "tag": "③ 질문형 콘텐츠",
        "severity": "medium",
        "severity_label": "이번 주",
        "title": "질문형 콘텐츠로 순위를 지키세요",
        "summary": f"‘{primary['name']}’ 카테고리 {primary.get('rank')}위/{primary.get('total')}위.",
        "why": f"‘{name}’은 ‘{primary['name']}’에서 {primary.get('rank')}위/{primary.get('total')}위, 4주 언급 {_n(score.get('mentions_4w'))}회입니다.",
        "evidence": evidence or ["6개 AI 성적표 없음"],
        "actions": [
            "대표 질문을 제목으로 한 답변형 페이지를 유지·보강하세요",
            "가격·비교·추천 기준을 표로 정리하세요",
        ],
        "link": link,
    }


def build_prescriptions(report: dict) -> list[dict]:
    return [card_crawler(report), card_citation(report), card_content(report)]
