#!/usr/bin/env python3
"""AEO Clinic README용 스크린샷 촬영 스크립트 (Playwright Headless Chromium).

사용:
    pip install playwright && playwright install chromium
    python scripts/capture_screenshots.py --base-url https://genrank-aeo-clinic.onrender.com --out docs/screenshots

결과:
    desktop (1440×1000): home-showcase.png · compare.png · report-score-blockers.png ·
                         report-prescription-codes.png · report-ticket.png · report-before-after-simulator.png
    mobile  (390px @2x = 780px 폭): mobile-home.png · mobile-report.png
"""

from __future__ import annotations

import argparse
import pathlib
import sys

from playwright.sync_api import sync_playwright

DESKTOP_SHOTS = [
    ("home-showcase.png", "/", None, 0),
    ("compare.png", "/compare?a=쿠팡&b=스타벅스", None, 0),
    ("report-score-blockers.png", "/rx/쿠팡", "#aeo-score", -70),
    ("report-prescription-codes.png", "/rx/쿠팡", "#codes", -70),
    ("report-ticket.png", "/rx/쿠팡", "#ticket", -70),
    ("report-before-after-simulator.png", "/rx/쿠팡", "#simulator", -70),
]


def capture(base_url: str, out: pathlib.Path, only: str = "all") -> None:
    out.mkdir(parents=True, exist_ok=True)
    base = base_url.rstrip("/")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        if only in ("all", "desktop"):
            ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            page = ctx.new_page()
            page.set_default_timeout(90000)
            for name, path, anchor, offset in DESKTOP_SHOTS:
                page.goto(base + path, wait_until="networkidle", timeout=90000)
                if anchor:
                    page.evaluate(
                        """([sel, off]) => {
                            document.documentElement.style.scrollBehavior = 'auto';
                            const el = document.querySelector(sel);
                            if (el) { el.scrollIntoView({block: 'start'}); window.scrollBy(0, off); }
                        }""",
                        [anchor, offset],
                    )
                    page.wait_for_timeout(250)
                else:
                    page.wait_for_timeout(300)
                page.screenshot(path=str(out / name))
                print("saved", out / name)
            ctx.close()
        if only in ("all", "mobile"):
            ctx = browser.new_context(
                viewport={"width": 390, "height": 844},
                device_scale_factor=2,
                is_mobile=True,
                has_touch=True,
            )
            page = ctx.new_page()
            page.set_default_timeout(90000)
            for name, path, height in [
                ("mobile-home.png", "/", 1400),
                ("mobile-report.png", "/rx/쿠팡", 1400),
            ]:
                page.goto(base + path, wait_until="networkidle", timeout=90000)
                page.wait_for_timeout(300)
                page.screenshot(
                    path=str(out / name),
                    full_page=True,
                    clip={"x": 0, "y": 0, "width": 390, "height": height},
                )
                print("saved", out / name)
            ctx.close()
        browser.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="https://genrank-aeo-clinic.onrender.com")
    ap.add_argument("--out", default="docs/screenshots")
    ap.add_argument("--only", choices=["all", "desktop", "mobile"], default="all")
    args = ap.parse_args()
    capture(args.base_url, pathlib.Path(args.out), args.only)
    return 0


if __name__ == "__main__":
    sys.exit(main())
