#!/usr/bin/env python3
"""AEO Clinic og:image (1200×630) 생성 스크립트.

결과물: aeo_clinic/static/og-image.png
사용: python scripts/generate_og_image.py [--fonts /path/to/NotoSansKR-dir]

외부 폰트 파일은 저장소에 포함하지 않고, 실행 환경의 Noto Sans KR 글꼴을 찾아 쓴다.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "aeo_clinic" / "static" / "og-image.png"

W, H = 1200, 630
BG = (247, 244, 238)
INK = (23, 33, 30)
MUTED = (95, 111, 105)
LINE = (229, 223, 211)
ACCENT = (12, 122, 91)
ACCENT_SOFT = (227, 242, 236)
HIGH = (180, 67, 29)
HIGH_SOFT = (251, 237, 229)
CARD = (255, 255, 255)

FONT_DIRS = [
    os.environ.get("OG_FONT_DIR", ""),
    "/workspace/work_tmp/dacon_fonts",
    "/usr/share/fonts/pickle-hwp",
    "/usr/share/fonts/truetype/noto",
    "/usr/share/fonts/opentype/noto",
]


def find_font(weight: str) -> str | None:
    names = {
        "black": ["NotoSansKR-Black.ttf", "NotoSansCJKkr-Black.ttf"],
        "bold": ["NotoSansKR-Bold.ttf", "NotoSansCJKkr-Bold.ttf", "NotoSansCJKkr-Regular.ttf"],
        "medium": ["NotoSansKR-Medium.ttf", "NotoSansCJKkr-Medium.ttf", "NotoSansCJKkr-Regular.ttf"],
        "regular": ["NotoSansKR-Regular.ttf", "NotoSansCJKkr-Regular.ttf", "NotoSansKR-VF.ttf"],
    }[weight]
    for d in FONT_DIRS:
        if not d:
            continue
        for n in names:
            p = pathlib.Path(d) / n
            if p.is_file():
                return str(p)
    return None


def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    path = find_font(weight)
    if path:
        return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def rounded(draw: ImageDraw.ImageDraw, box, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fonts", default="")
    args = ap.parse_args()
    if args.fonts:
        FONT_DIRS.insert(0, args.fonts)

    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    # 부드러운 장식 원 (오른쪽 위)
    d.ellipse((920, -220, 1400, 260), fill=(235, 243, 237))
    d.ellipse((-180, 470, 220, 870), fill=(240, 235, 224))

    # --- 브랜드 마크
    rounded(d, (64, 50, 112, 98), 14, ACCENT)
    d.rectangle((83, 60, 93, 88), fill=CARD)
    d.rectangle((72, 69, 104, 79), fill=CARD)
    d.text((126, 48), "AEO Clinic", font=font("black", 30), fill=INK)
    d.text((126, 86), "AI 추천 처방전", font=font("medium", 17), fill=MUTED)

    # --- 헤드라인
    d.text((64, 148), "AI 검색 노출(AEO) 진단 · 처방", font=font("bold", 20), fill=ACCENT)
    d.text((62, 182), "AI는 우리 브랜드를", font=font("black", 62), fill=INK)
    d.text((62, 256), "추천하고 있을까요?", font=font("black", 62), fill=INK)
    d.text(
        (64, 348),
        "6개 AI 노출률을 진단하고 AEO 종합 점수와",
        font=font("medium", 23),
        fill=MUTED,
    )
    d.text((64, 382), "처방 코드 3종을 바로 드립니다.", font=font("medium", 23), fill=MUTED)

    # --- 특징 칩
    chips = ["AEO 종합 점수 100점", "robots.txt · llms.txt · JSON-LD", "Before → After 시뮬레이터"]
    x = 64
    y = 440
    for text in chips:
        f = font("bold", 17)
        tw = d.textlength(text, font=f)
        w = int(tw + 28)
        if x + w > 720:
            x = 64
            y += 44
        rounded(d, (x, y, x + w, y + 36), 18, CARD, outline=LINE, width=1)
        d.text((x + 14, y + 7), text, font=f, fill=INK)
        x += w + 8

    # --- 하단 크레딧
    d.text((64, 568), "데이터 출처: GenRank.com  ·  genrank-aeo-clinic.onrender.com", font=font("medium", 18), fill=MUTED)

    # --- 오른쪽: 점수 카드
    cx0, cy0, cx1, cy1 = 768, 76, 1140, 566
    rounded(d, (cx0 + 6, cy0 + 10, cx1 + 6, cy1 + 10), 30, (224, 218, 206))  # shadow
    rounded(d, (cx0, cy0, cx1, cy1), 30, CARD, outline=LINE, width=2)

    d.text((cx0 + 28, cy0 + 24), "AEO 종합 점수", font=font("bold", 19), fill=MUTED)
    d.text((cx1 - 28, cy0 + 24), "쿠팡 · 실데이터", font=font("medium", 16), fill=MUTED, anchor="ra")

    # 점수 링 (쿠팡 46.5/100)
    score = 46.5
    ccx, ccy, r = (cx0 + cx1) // 2, cy0 + 170, 78
    ring_box = (ccx - r, ccy - r, ccx + r, ccy + r)
    d.arc(ring_box, 0, 360, fill=(234, 228, 215), width=18)
    d.arc(ring_box, -90, -90 + int(360 * score / 100), fill=ACCENT, width=18)
    d.text((ccx, ccy - 14), "46.5", font=font("black", 50), fill=INK, anchor="mm")
    d.text((ccx, ccy + 28), "/ 100", font=font("medium", 16), fill=MUTED, anchor="mm")

    # 등급 배지
    badge_text = "D  ·  차단 원인 있음"
    f_badge = font("bold", 18)
    bw = int(d.textlength(badge_text, font=f_badge) + 36)
    rounded(d, (ccx - bw // 2, cy0 + 262, ccx + bw // 2, cy0 + 298), 18, HIGH_SOFT)
    d.text((ccx, cy0 + 280), badge_text, font=f_badge, fill=HIGH, anchor="mm")

    # AI 엔진별 노출률 막대 3개
    bars = [("네이버 AI 브리핑", 0.41), ("Claude Haiku 5.5", 0.41), ("GPT-6 Luna", 0.31)]
    by = cy0 + 314
    for label, ratio in bars:
        d.text((cx0 + 28, by), label, font=font("bold", 14), fill=INK)
        d.text((cx1 - 28, by), f"{ratio * 100:.0f}%", font=font("bold", 14), fill=MUTED, anchor="ra")
        bar_x0, bar_y0, bar_x1, bar_y1 = cx0 + 28, by + 21, cx1 - 28, by + 31
        rounded(d, (bar_x0, bar_y0, bar_x1, bar_y1), 5, (239, 234, 224))
        rounded(d, (bar_x0, bar_y0, bar_x0 + int((bar_x1 - bar_x0) * ratio), bar_y1), 5, ACCENT)
        by += 46

    d.text((cx0 + 28, cy1 - 32), "출처: GenRank.com", font=font("bold", 14), fill=MUTED)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT, "PNG", optimize=True)
    print(f"saved {OUT} ({OUT.stat().st_size:,} bytes) {img.size[0]}x{img.size[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
