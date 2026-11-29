"""Render docs/deck/deck.html to docs/StockBridge_pitch_deck.pdf (12 slides, 16:9).

    python scripts/render_deck.py "Team Name" "Member One, Member Two"
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
src = ROOT / "docs" / "deck" / "deck.html"
team = sys.argv[1] if len(sys.argv) > 1 else "Team name"
members = sys.argv[2] if len(sys.argv) > 2 else "Member names"
html = src.read_text(encoding="utf-8").replace("{{TEAM_NAME}}", team).replace("{{TEAM_MEMBERS}}", members)
tmp = src.with_name("_render.html")
tmp.write_text(html, encoding="utf-8")
out = ROOT / "docs" / "StockBridge_pitch_deck.pdf"
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1600, "height": 900})
    pg.goto(tmp.as_uri(), wait_until="load", timeout=90000)
    pg.evaluate("document.fonts.ready")
    pg.wait_for_timeout(800)
    n = pg.locator("section.s").count()
    pg.pdf(path=str(out), width="1600px", height="900px", print_background=True)
    for i in (0, 4, 7):
        pg.locator("section.s").nth(i).screenshot(path=str(ROOT / "docs" / "deck" / f"preview-{i + 1}.png"))
    b.close()
tmp.unlink()
print(f"{n} slides -> {out} ({out.stat().st_size // 1024} KB)")
