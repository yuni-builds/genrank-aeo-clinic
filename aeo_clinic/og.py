"""진단서별 og:image(1200×630 PNG) 동적 렌더링.

`/rx/<slug>` 마다 브랜드 이름·AEO 점수·등급·구성요소가 들어간 고유한 공유 카드를 만든다.
글꼴은 저장소에 포함한 Noto Sans KR Bold 서브셋(한글 음절 + 라틴 + 기호, OFL 1.1)을 쓴다.
Pillow가 없거나 글꼴을 찾지 못하면 None을 돌려주고, 라우트는 기본 og-image.png로 대체한다.
"""

from __future__ import annotations

import io
import threading
from collections import OrderedDict
from pathlib import Path

FONT_PATH = Path(__file__).resolve().parent / "static" / "fonts" / "NotoSansKR-Bold-subset.ttf"

W, H = 1200, 630
BG = (247, 244, 238)
INK = (23, 33, 30)
MUTED = (95, 111, 105)
LINE = (229, 223, 211)
ACCENT = (12, 122, 91)
ACCENT_SOFT = (227, 242, 236)
GOOD = (29, 107, 65)
GOOD_SOFT = (230, 243, 234)
MEDIUM = (138, 106, 20)
MEDIUM_SOFT = (251, 243, 217)
HIGH = (180, 67, 29)
HIGH_SOFT = (251, 237, 229)
CARD = (255, 255, 255)

_GRADE_COLORS = {
    "A": (GOOD, GOOD_SOFT),
    "B": (GOOD, GOOD_SOFT),
    "C": ((185, 138, 16), MEDIUM_SOFT),
    "D": (HIGH, HIGH_SOFT),
    "E": ((156, 47, 26), HIGH_SOFT),
}

_CACHE: "OrderedDict[tuple, bytes]" = OrderedDict()
_CACHE_LOCK = threading.Lock()
_CACHE_MAX = 48


def _font(size: int):
    from PIL import ImageFont

    return ImageFont.truetype(str(FONT_PATH), size)


def _fit(draw, text: str, max_width: int, start: int, minimum: int = 34):
    size = start
    while size > minimum:
        f = _font(size)
        if draw.textlength(text, font=f) <= max_width:
            return f, size
        size -= 2
    return _font(minimum), minimum


def render_brand_og(report: dict, score: dict, blockers: list[dict] | None = None) -> bytes | None:
    """진단 리포트 + 점수 → 1200×630 PNG bytes (실패 시 None)."""
    if not FONT_PATH.is_file():
        return None
    try:
        from PIL import Image, ImageDraw
    except Exception:  # Pillow 미설치
        return None

    ent = report.get("entity") or {}
    name = ent.get("name") or "브랜드"
    week = (report.get("meta") or {}).get("week_start") or ""
    pc = report.get("primary_category") or {}
    total = float(score.get("total") or 0)
    grade = (score.get("grade") or {}).get("letter") or "E"
    grade_label = (score.get("grade") or {}).get("label") or ""
    parts = score.get("parts") or []
    accent, accent_soft = _GRADE_COLORS.get(grade, (HIGH, HIGH_SOFT))
    website = ent.get("website") or ""
    cat_txt = (
        f"{pc.get('name')} {pc.get('rank')}위/{pc.get('total')}개" if pc and pc.get("name") else ""
    )
    rscore = report.get("score") or {}
    rate = rscore.get("inclusion_rate_4w")
    mentions = rscore.get("mentions_4w")
    trials = rscore.get("trials_4w")

    cache_key = (
        name,
        website,
        round(total, 1),
        grade,
        week,
        cat_txt,
        tuple((p.get("key"), p.get("points")) for p in parts),
        mentions,
        trials,
    )
    with _CACHE_LOCK:
        hit = _CACHE.get(cache_key)
        if hit is not None:
            _CACHE.move_to_end(cache_key)
            return hit

    try:
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)

        # 배경 장식 원
        d.ellipse((930, -170, 1330, 230), fill=accent_soft)
        d.ellipse((-160, 470, 220, 850), fill=(240, 235, 225))

        # 상단 브랜드 바
        d.rounded_rectangle((60, 48, 104, 92), radius=13, fill=ACCENT)
        d.rectangle((78, 58, 86, 82), fill=(255, 255, 255))
        d.rectangle((70, 66, 94, 74), fill=(255, 255, 255))
        d.text((120, 70), "AEO Clinic", font=_font(30), fill=INK, anchor="lm")
        d.text((296, 70), "AI 추천 처방전", font=_font(22), fill=MUTED, anchor="lm")
        d.text((W - 60, 70), "출처: GenRank.com", font=_font(22), fill=MUTED, anchor="rm")

        # 브랜드 이름
        f_name, _sz = _fit(d, name, 700, 84, minimum=40)
        d.text((60, 132), name, font=f_name, fill=INK, anchor="lt")
        sub_bits = [b for b in [website, cat_txt] if b]
        d.text((62, 244), " · ".join(sub_bits) if sub_bits else "GenRank.com 지수 진단", font=_font(24), fill=MUTED, anchor="lt")

        # 4주 언급 요약
        if mentions is not None and trials is not None:
            rate_txt = f" · 언급률 {float(rate) * 100:.0f}%" if rate is not None else ""
            d.text(
                (62, 286),
                f"4주 언급 {int(round(float(mentions))):,}/{int(round(float(trials))):,}회{rate_txt}",
                font=_font(24),
                fill=INK,
                anchor="lt",
            )

        # 오른쪽 점수 링
        cx, cy, r = 990, 208, 112
        ring_w = 24
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(234, 228, 215))
        # conic-gradient 대신 부채꼴 조각으로 채운다 (0~total%)
        import math

        pct = max(0.0, min(100.0, total)) / 100.0
        if pct > 0:
            steps = max(1, int(360 * pct))
            for i in range(steps):
                a0 = -90 + i * (360 * pct / steps)
                a1 = a0 + (360 * pct / steps) + 0.8
                d.pieslice(
                    (cx - r, cy - r, cx + r, cy + r),
                    start=a0,
                    end=min(a1, -90 + 360 * pct),
                    fill=accent,
                )
        d.ellipse((cx - r + ring_w, cy - r + ring_w, cx + r - ring_w, cy + r - ring_w), fill=CARD)
        total_txt = f"{total:g}"
        d.text((cx, cy - 10), total_txt, font=_font(64), fill=INK, anchor="mm")
        d.text((cx, cy + 44), "/ 100", font=_font(22), fill=MUTED, anchor="mm")

        # 등급 배지
        d.rounded_rectangle((855, 352, 1125, 408), radius=28, fill=accent_soft)
        grade_txt = f"등급 {grade} · {grade_label}"
        f_g, _ = _fit(d, grade_txt, 252, 24, minimum=16)
        d.text((990, 380), grade_txt, font=f_g, fill=accent, anchor="mm")

        # 구성요소 4개 카드
        card_y, card_h = 430, 122
        gap = 18
        card_w = (W - 120 - gap * (len(parts) - 1)) / max(1, len(parts))
        for i, p in enumerate(parts):
            x = 60 + i * (card_w + gap)
            d.rounded_rectangle((x, card_y, x + card_w, card_y + card_h), radius=18, fill=CARD, outline=LINE, width=2)
            d.text((x + 20, card_y + 16), p.get("title") or "", font=_font(22), fill=MUTED, anchor="lt")
            pts = float(p.get("points") or 0)
            mx = float(p.get("max") or 1) or 1
            d.text((x + 20, card_y + 48), f"{pts:g}", font=_font(38), fill=INK, anchor="lt")
            d.text((x + 26 + d.textlength(f"{pts:g}", font=_font(38)), card_y + 62), f"/{mx:g}", font=_font(20), fill=MUTED, anchor="lt")
            bar_x0, bar_x1 = x + 20, x + card_w - 20
            bar_y0, bar_y1 = card_y + 98, card_y + 106
            d.rounded_rectangle((bar_x0, bar_y0, bar_x1, bar_y1), radius=4, fill=(239, 234, 222))
            fill_w = max(0.0, min(1.0, pts / mx)) * (bar_x1 - bar_x0)
            if fill_w > 4:
                d.rounded_rectangle((bar_x0, bar_y0, bar_x0 + fill_w, bar_y1), radius=4, fill=ACCENT)

        # 하단 푸터
        foot = "출처: GenRank.com · AEO 점수는 AEO Clinic 자체 지표(공식 지표 아님)"
        d.text((60, H - 40), foot, font=_font(19), fill=MUTED, anchor="lm")
        d.text((W - 60, H - 40), "genrank-aeo-clinic.onrender.com", font=_font(19), fill=MUTED, anchor="rm")

        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        png = buf.getvalue()
    except Exception:
        return None

    with _CACHE_LOCK:
        _CACHE[cache_key] = png
        while len(_CACHE) > _CACHE_MAX:
            _CACHE.popitem(last=False)
    return png
