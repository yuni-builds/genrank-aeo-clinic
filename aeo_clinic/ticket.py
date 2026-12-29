"""개발팀 전달용 패치 티켓 생성 — GitHub 이슈용 Markdown / Slack 메시지.

진단 결과(점수·차단 원인·시뮬레이터 항목·처방 코드·교차 분석)를 그대로 옮겨
마케팅·SEO 담당자가 개발팀에 원클릭으로 넘길 수 있는 티켓 초안을 만든다.
복사 버튼은 static/app.js 의 data-copy-target 을 그대로 쓴다.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote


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


def _clip(text: str, limit: int = 140) -> str:
    t = " ".join(str(text or "").split())
    return t if len(t) <= limit else t[: limit - 1] + "…"


def _site_line(sa: dict) -> str:
    if not sa.get("present"):
        return "공식 홈페이지 미연결 (entity.site 없음)"
    if not sa.get("has_reading"):
        return "GenRankBot 사이트 읽기 전 (reading 없음)"
    return (
        f"HTTP {sa.get('status') if sa.get('status') is not None else '—'} · "
        f"robots.txt {sa.get('robots') or '—'} · "
        f"sitemap {'있음' if sa.get('sitemap') else '없음'} · "
        f"llms.txt {'있음' if sa.get('llms_txt') else '없음'} · "
        f"AI 크롤러 차단 {len(sa.get('ai_closed') or [])}곳"
    )


def build_patch_ticket(
    *,
    report: dict,
    score: dict,
    blockers: list[dict],
    simulator: dict,
    cross: dict | None = None,
    base_url: str,
    report_url: str,
    site_base: str = "https://www.genrank.com",
    compare_with: dict | None = None,
) -> dict:
    """진단 결과 → {markdown, slack, summary} 티켓 초안."""
    ent = report.get("entity") or {}
    name = ent.get("name") or "브랜드"
    slug = ent.get("slug") or ""
    website = ent.get("website") or "공식 홈페이지 미연결"
    sa = report.get("site_audit") or {}
    rscore = report.get("score") or {}
    links = report.get("links") or {}
    meta = report.get("meta") or {}
    pc = report.get("primary_category") or {}
    total = score.get("total")
    grade = (score.get("grade") or {}).get("letter") or "—"
    grade_label = (score.get("grade") or {}).get("label") or ""
    mentions = rscore.get("mentions_4w")
    trials = rscore.get("trials_4w")
    rate = rscore.get("inclusion_rate_4w")
    cited = sa.get("cited_answers")

    slug_q = quote(slug, safe="")
    code_base = f"{base_url.rstrip('/')}/rx/{slug_q}/code"

    top_blockers = blockers[:3]
    fixes = simulator.get("fixes") or []

    # ------------------------------------------------------------------ Markdown
    md: list[str] = []
    md.append(f"## [AEO 패치] {name} — AI 검색 노출 진단 {total}/100 ({grade})")
    md.append("")
    md.append(f"**대상 브랜드:** {name} ({website})")
    md.append(f"**GenRank.com 브랜드 페이지:** {links.get('entity') or site_base}")
    md.append(f"**진단서:** {report_url}")
    if compare_with:
        md.append(
            f"**비교 벤치마크:** {compare_with.get('name')} — AEO {compare_with.get('total')}/100 "
            f"({compare_with.get('grade')}), {compare_with.get('report_url')}"
        )
    week = meta.get("week_start") or "—"
    md.append(
        f"**기준:** {week} 주 에디션 · GenRank.com API v2 (language=ko) · AEO Clinic 자체 지표(GenRank.com 공식 지표 아님)"
    )
    md.append("")
    md.append("### 지금 상태 (요약)")
    md.append(f"- AEO 종합 점수: **{total}/100** · 등급 **{grade}** ({grade_label})")
    if pc:
        md.append(f"- 카테고리: {pc.get('name')} {pc.get('rank')}위 / {pc.get('total')}개 브랜드")
    md.append(f"- 4주 언급: {_n(mentions)}/{_n(trials)}회 ({_pct(rate)})")
    if cited is not None:
        md.append(f"- 자사 사이트 인용: {_n(cited)}/{_n(mentions)}회")
    md.append(f"- 사이트: {_site_line(sa)}")
    if cross:
        sr = cross.get("spec_risk") or {}
        gg = cross.get("ghost_gap") or {}
        md.append(
            f"- 공식 스펙 누락 리스크: {sr.get('score')}/100 ({sr.get('level')}) — {sr.get('summary')}"
        )
        md.append(
            f"- 유령 브랜드 격차 지수: {gg.get('score')}/100 ({gg.get('level')}) — {gg.get('summary')}"
        )
    md.append("")
    if top_blockers:
        md.append("### 지금 점수를 깎는 차단 원인 Top 3")
        for i, b in enumerate(top_blockers, start=1):
            md.append(f"{i}. **{b.get('title')}** — {_clip(b.get('detail'), 180)}")
        md.append("")
    md.append(
        f"### 이번 스프린트 반영 항목 (모두 반영 시 +{simulator.get('total_gain')}점 → "
        f"{simulator.get('max_after')}/100 예상)"
    )
    for fx in fixes:
        md.append(
            f"- [ ] **{fx.get('label')}** ({fx.get('tag')}, +{fx.get('gain')}점) — {_clip(fx.get('detail'), 150)}"
        )
    if not fixes:
        md.append("- [x] 자동 점검 항목 모두 충족 — 유지 점검만 하면 됩니다.")
    md.append("")
    md.append("### 첨부할 패치 파일 (AEO Clinic 자동 생성 — 붙여넣기 전 내용 검토)")
    md.append(f"- robots.txt 패치: {code_base}/robots.txt?download=1")
    md.append(f"- llms.txt: {code_base}/llms.txt?download=1")
    md.append(f"- Organization + FAQPage JSON-LD: {code_base}/jsonld.json?download=1")
    md.append("")
    md.append("### 완료 기준 (Definition of Done)")
    md.append("- [ ] 패치 적용 후 배포하고 `robots.txt`·`llms.txt`·`sitemap.xml`이 200 OK인지 확인")
    md.append("- [ ] AI 크롤러(GPTBot·ClaudeBot·PerplexityBot 등) `Allow: /` 확인")
    md.append("- [ ] 다음 주 GenRank.com 새 에디션에서 AEO Clinic으로 같은 브랜드를 재진단해 점수·인용 변화 확인")
    md.append("")
    md.append("---")
    md.append("출처: GenRank.com · AEO 점수·격차 지수는 API 횟수(언급·시도·인용)로 AEO Clinic이 계산한 자체 지표입니다.")
    markdown_text = "\n".join(md)

    # --------------------------------------------------------------------- Slack
    sl: list[str] = []
    sl.append(f"*[AEO 패치 요청] {name} — {total}/100 ({grade})*")
    sl.append(f"• 4주 언급 {_n(mentions)}/{_n(trials)}회 ({_pct(rate)})" + (
        f" · 자사 인용 {_n(cited)}/{_n(mentions)}회" if cited is not None else ""
    ))
    sl.append(f"• 사이트: {_site_line(sa)}")
    if cross:
        sr = cross.get("spec_risk") or {}
        gg = cross.get("ghost_gap") or {}
        sl.append(
            f"• 공식 스펙 누락 리스크 {sr.get('score')}/100 ({sr.get('level')}) · "
            f"유령 브랜드 격차 {gg.get('score')}/100 ({gg.get('level')})"
        )
    if compare_with:
        sl.append(
            f"• 비교: *{compare_with.get('name')}* AEO {compare_with.get('total')}/100 ({compare_with.get('grade')})"
        )
    if top_blockers:
        sl.append("*차단 원인 Top 3*")
        for i, b in enumerate(top_blockers, start=1):
            sl.append(f"{i}. {_clip(b.get('title'), 110)}")
    sl.append(f"*개발팀 반영 항목 — 모두 반영 시 +{simulator.get('total_gain')}점 → {simulator.get('max_after')}/100*")
    for i, fx in enumerate(fixes[:8], start=1):
        sl.append(f"{i}. {_clip(fx.get('label'), 80)} `+{fx.get('gain')}점` — {_clip(fx.get('detail'), 100)}")
    sl.append(f"패치 파일 3종: {base_url.rstrip('/')}/rx/{slug_q}#codes")
    sl.append(f"진단서: {report_url}")
    sl.append(f"GenRank.com 브랜드 페이지: {links.get('entity') or site_base}")
    sl.append("_출처: GenRank.com · AEO Clinic 자체 지표_")
    slack_text = "\n".join(sl)

    summary = (
        f"{name} AEO {total}/100 ({grade}) · 차단 원인 {len(top_blockers)}개 · "
        f"반영 항목 {len(fixes)}개 (+{simulator.get('total_gain')}점 예상)"
    )
    return {
        "markdown": {
            "label": "Markdown — GitHub 이슈·지라 티켓용",
            "short": "Markdown",
            "text": markdown_text,
            "filename": f"aeo-patch-ticket-{slug or 'brand'}.md",
            "lines": len(markdown_text.splitlines()),
            "chars": len(markdown_text),
        },
        "slack": {
            "label": "Slack — 채널 공유용 (mrkdwn)",
            "short": "Slack",
            "text": slack_text,
            "filename": f"aeo-patch-ticket-{slug or 'brand'}.slack.txt",
            "lines": len(slack_text.splitlines()),
            "chars": len(slack_text),
        },
        "summary": summary,
    }
