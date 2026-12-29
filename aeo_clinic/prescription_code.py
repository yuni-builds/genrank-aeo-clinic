"""진단 결과 → '바로 복붙/다운로드하는 처방 코드 3종.

① AI 봇 허용 robots.txt 패치      (robots.txt)
② 브랜드 맞춤형 llms.txt           (llms.txt)
③ Organization + FAQPage JSON-LD  (JSON-LD 스니펫 + 순수 JSON)

모든 코드는 진단 리포트의 실제 값(브랜드명·도메인·차단된 크롤러·대표 질문·순위)으로
자동 생성된다. 사실 정보(가격·운영시간 등)는 지어내지 않고, 비어 있는 답변 자리에는
"[공식 답변 작성]" 이라는 안내 문구를 남긴다. 출처: GenRank.com
"""

from __future__ import annotations

import json
from typing import Any

from .diagnosis import crawler_label

# AI 검색·답변 크롤러 (robots.txt에 Allow: / 로 열어 둘 목록)
AI_ROBOTS_AGENTS: list[tuple[str, str]] = [
    ("GPTBot", "OpenAI 크롤러"),
    ("OAI-SearchBot", "OpenAI 검색"),
    ("ChatGPT-User", "ChatGPT 브라우징"),
    ("ClaudeBot", "Anthropic Claude"),
    ("Claude-SearchBot", "Anthropic 검색"),
    ("Claude-User", "Claude 브라우징"),
    ("PerplexityBot", "Perplexity 검색"),
    ("Perplexity-User", "Perplexity 브라우징"),
    ("Google-Extended", "Gemini 학습"),
    ("Applebot-Extended", "Apple Intelligence"),
    ("CCBot", "Common Crawl"),
    ("Amazonbot", "Amazon"),
    ("Meta-ExternalAgent", "Meta AI"),
    ("Bytespider", "ByteDance"),
]

SEARCH_ROBOTS_AGENTS: list[str] = ["Googlebot", "Yeti", "Bingbot", "Daum"]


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
    try:
        return f"{float(x) * 100:.1f}%"
    except (TypeError, ValueError):
        return "—"


def _host(report: dict) -> str | None:
    sa = report.get("site_audit") or {}
    host = sa.get("host") or report.get("entity", {}).get("website")
    if not host:
        return None
    host = str(host).strip()
    host = host.replace("https://", "").replace("http://", "").strip("/")
    return host or None


def _base_url(report: dict) -> str | None:
    host = _host(report)
    return f"https://{host}" if host else None


def _generated_label(report: dict) -> str:
    meta = report.get("meta") or {}
    week = meta.get("week_start")
    gen = meta.get("generated_at") or ""
    day = gen[:10] if gen else ""
    bits = [b for b in (day, f"{week} 주 에디션" if week else None) if b]
    return " · ".join(bits) if bits else "최신"


# ------------------------------------------------------------------ ① robots
def build_robots_code(report: dict, score: dict) -> dict:
    sa = report.get("site_audit") or {}
    name = report.get("entity", {}).get("name") or "이 브랜드"
    host = _host(report) or "your-domain.example"
    base = f"https://{host}"
    blocked = [crawler_label(t) for t in (sa.get("ai_closed") or []) + (sa.get("ai_partial") or [])]
    status = sa.get("status")

    lines: list[str] = []
    lines.append(f"# AEO Clinic 자동 생성 — {name} ({host}) AI 크롤러 허용 robots.txt 패치")
    lines.append(f"# AEO 종합 점수 {score['total']}/100 ({score['grade']['letter']}) · 출처: GenRank.com · {_generated_label(report)}")
    lines.append(
        f"# 진단 상태: 홈페이지 HTTP {status if status is not None else '—'} · robots.txt {sa.get('robots') or '—'} · "
        f"sitemap {'있음' if sa.get('sitemap') else '없음'} · llms.txt {'있음' if sa.get('llms_txt') else '없음'}"
    )
    if blocked:
        lines.append(f"# ⚠ GenRank 진단에서 차단/부분 차단된 AI 크롤러: {', '.join(blocked)}")
        lines.append("#   → 기존 robots.txt에서 해당 User-agent 블록의 'Disallow: /' 줄을 지우고 아래 'Allow: /' 블록으로 바꾸세요.")
    else:
        lines.append("# → 기존 robots.txt 맨 아래에 이 블록을 그대로 붙이세요.")
    if status not in (None, 200):
        lines.append(
            f"# ⚠ 홈페이지가 HTTP {status}로 응답합니다 — 서버·WAF·CDN에서 아래 AI 크롤러를 허용 목록에 추가하세요."
        )
    if not sa.get("present"):
        lines.append("# ⚠ GenRank에 공식 웹사이트가 연결되지 않았습니다 — 아래 주소를 실제 홈페이지 도메인으로 바꿔 주세요.")
    lines.append("")

    lines.append("# 1) AI 검색·답변 크롤러 — 모두 허용")
    for ua, note in AI_ROBOTS_AGENTS:
        lines.append(f"User-agent: {ua}")
        lines.append("Allow: /")
        lines.append("")

    lines.append("# 2) 전통 검색엔진 크롤러 (색인 유지)")
    for ua in SEARCH_ROBOTS_AGENTS:
        lines.append(f"User-agent: {ua}")
        lines.append("Allow: /")
        lines.append("")

    lines.append("# 3) 사이트 구조 안내")
    lines.append(f"Sitemap: {base}/sitemap.xml")
    lines.append(f"# LLMs.txt: {base}/llms.txt")

    code = "\n".join(lines).rstrip() + "\n"
    summary = (
        f"{host}용 robots.txt 패치입니다. AI 검색·답변 크롤러 {len(AI_ROBOTS_AGENTS)}종에 Allow: / 를 열고 "
        f"Sitemap: {base}/sitemap.xml 을 안내합니다."
    )
    if blocked:
        summary += f" 지금 차단된 크롤러({', '.join(blocked)})의 Disallow 규칙을 지우는 것이 우선입니다."
    return {
        "key": "robots",
        "badge": "①",
        "title": "AI 봇 허용 robots.txt 패치",
        "filename": "robots.txt",
        "language": "robots.txt",
        "summary": summary,
        "note": f"사이트 루트의 https://{host}/robots.txt 에 반영하세요.",
        "code": code,
    }


# ------------------------------------------------------------------ ② llms.txt
def build_llms_code(report: dict, score: dict) -> dict:
    e = report.get("entity") or {}
    name = e.get("name") or "이 브랜드"
    host = _host(report)
    base = f"https://{host}" if host else None
    pc = report.get("primary_category")
    s = report.get("score") or {}
    surfaces = report.get("surfaces") or []
    sources = report.get("sources") or []
    questions = [q for q in (report.get("questions") or []) if q.get("status") != "retired"]

    lines: list[str] = []
    head = f"# {name}"
    if e.get("type"):
        head += f" ({e['type']})"
    lines.append(head)
    lines.append("")
    desc = e.get("description") or f"{name}의 공식 정보를 정리한 문서입니다."
    lines.append(f"> {desc}")
    lines.append("")
    lines.append(f"- 공식 웹사이트: {base + '/' if base else '(GenRank에 웹사이트 미연결 — 실제 공식 URL로 바꾸세요)'}")
    if pc:
        lines.append(
            f"- 분류: {pc.get('name')} — GenRank 4주 순위 {pc.get('rank')}위 / {pc.get('total')}개 브랜드"
        )
    aliases = e.get("aliases") or []
    if aliases:
        lines.append(f"- 다른 이름: {', '.join(aliases[:6])}")
    lines.append(
        f"- 생성: AEO Clinic · 데이터 출처: GenRank.com (API v2, {_generated_label(report)}) · AEO 종합 점수 {score['total']}/100 ({score['grade']['letter']})"
    )
    lines.append("- 사용법: 내용을 검토해 사이트 루트의 /llms.txt 로 올리세요. 가격·운영시간 등 사실 정보는 공식 자료로 채우세요.")
    lines.append("")

    lines.append("## GenRank.com 4주 AI 답변 현황")
    lines.append(
        f"- 언급 {_n(s.get('mentions_4w'))}/{_n(s.get('trials_4w'))}회 · 언급률 {_pct(s.get('inclusion_rate_4w'))} · 측정 질문 {_n(s.get('questions'))}개"
    )
    for sf in surfaces:
        lines.append(
            f"- {sf.get('name')}: {_n(sf.get('mentions'))}/{_n(sf.get('trials'))}회 ({_pct(sf.get('ratio'))})"
        )
    if sources:
        top = ", ".join(f"{x.get('domain')} ({_n(x.get('answers'))}회)" for x in sources[:5])
        lines.append(f"- AI가 인용한 상위 출처: {top}")
    lines.append("")

    lines.append("## 자주 묻는 질문 (GenRank가 측정한 질문 — 같은 제목으로 답변 페이지를 만드세요)")
    if questions:
        for q in questions[:8]:
            rank = q.get("mean_rank")
            rank_txt = f" · 평균 {float(rank):.1f}위" if rank is not None else ""
            lines.append(f"- [{_pct(q.get('inclusion_rate_4w'))} 포함률{rank_txt}] {q.get('text')}")
    else:
        lines.append("- (GenRank 측정 질문이 없습니다 — 고객이 실제로 묻는 질문을 적으세요)")
    lines.append("")

    lines.append("## 주요 페이지")
    lines.append(f"- 홈: {base + '/' if base else '(공식 홈페이지 URL)'}")
    lines.append("- (가격·운영시간·대표 상품·비교 페이지 URL을 여기에 추가하세요)")

    code = "\n".join(lines).rstrip() + "\n"
    summary = (
        f"‘{name}’ 소개·AI 답변 현황·대표 질문 {min(len(questions), 8)}개·주요 페이지를 담은 llms.txt 초안입니다. "
        "AI에게 브랜드를 설명하는 공식 문서로 사이트 루트(/llms.txt)에 올리세요."
    )
    return {
        "key": "llms",
        "badge": "②",
        "title": "브랜드 맞춤형 llms.txt",
        "filename": "llms.txt",
        "language": "llms.txt",
        "summary": summary,
        "note": f"사이트 루트의 https://{host + '/llms.txt' if host else 'your-domain.example/llms.txt'} 로 올리세요.",
        "code": code,
    }


# ------------------------------------------------------------------ ③ JSON-LD
def build_jsonld_code(report: dict, score: dict) -> dict:
    e = report.get("entity") or {}
    name = e.get("name") or "이 브랜드"
    base = _base_url(report)
    desc = e.get("description")
    aliases = [a for a in (e.get("aliases") or []) if a and a != name]
    questions = [q for q in (report.get("questions") or []) if q.get("status") != "retired"]

    org: dict[str, Any] = {"@type": "Organization", "name": name}
    if base:
        org["url"] = base + "/"
        org["@id"] = base + "/#organization"
    if desc:
        org["description"] = desc
    if aliases:
        org["alternateName"] = aliases[:6]

    faq_items = []
    for q in questions[:5]:
        qtext = q.get("text") or ""
        rate = _pct(q.get("inclusion_rate_4w"))
        faq_items.append(
            {
                "@type": "Question",
                "name": qtext,
                "acceptedAnswer": {
                    "@type": "Answer",
                    "text": (
                        f"[공식 답변 작성] ‘{qtext}’에 대한 답을 공식 사이트 기준으로 2~3문장 적으세요. "
                        f"(GenRank 4주 포함률 {rate})"
                    ),
                },
            }
        )

    graph: list[dict[str, Any]] = [org]
    if faq_items:
        faq: dict[str, Any] = {"@type": "FAQPage", "mainEntity": faq_items}
        if base:
            faq["@id"] = base + "/#faq"
        graph.append(faq)

    payload = {"@context": "https://schema.org", "@graph": graph}
    raw_json = json.dumps(payload, ensure_ascii=False, indent=2)

    comment = (
        f"<!-- AEO Clinic 자동 생성 · {name} Organization + FAQPage JSON-LD · "
        f"데이터 출처: GenRank.com ({_generated_label(report)}) -->"
    )
    if not base:
        comment += "\n<!-- ⚠ 공식 웹사이트가 연결되지 않아 url·@id를 비웠습니다. 실제 URL을 넣어 주세요. -->"
    comment += (
        "\n<!-- 사용법: 공식 홈페이지 <head>에 붙여 넣고, acceptedAnswer의 [공식 답변 작성] 자리를 실제 답변으로 바꾸세요. -->"
    )
    snippet = "\n".join(
        [comment, '<script type="application/ld+json">', raw_json, "</script>"]
    )

    summary = (
        f"‘{name}’의 Organization 정보"
        + (f"와 대표 질문 {len(faq_items)}개" if faq_items else "")
        + "를 담은 FAQPage 구조화 데이터(JSON-LD)입니다. 공식 홈페이지 <head>에 붙여 넣으세요."
    )
    return {
        "key": "jsonld",
        "badge": "③",
        "title": "Organization + FAQPage JSON-LD",
        "filename": "jsonld.json",
        "language": "html (JSON-LD)",
        "summary": summary,
        "note": "공식 홈페이지 <head>에 붙여 넣으세요. 답변 문구는 사실 확인 후 채워 주세요.",
        "code": snippet,
        "raw": raw_json + "\n",
    }


def build_code_pack(report: dict, score: dict) -> dict:
    """처방 코드 3종 dict → {"robots": {...}, "llms": {...}, "jsonld": {...}}."""
    return {
        "robots": build_robots_code(report, score),
        "llms": build_llms_code(report, score),
        "jsonld": build_jsonld_code(report, score),
    }
