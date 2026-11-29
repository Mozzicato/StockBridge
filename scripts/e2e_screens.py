"""End-to-end UI walkthrough of the demo story; saves screenshots to docs/screenshots.

Requires the app running at BASE (default http://localhost:8000) on a freshly seeded DB.
    python scripts/e2e_screens.py
"""
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = os.getenv("BASE", "http://localhost:8000")
OUT = Path(__file__).resolve().parents[1] / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
errors = []


def shot(page, name):
    page.wait_for_timeout(900)
    page.screenshot(path=str(OUT / f"{name}.png"), full_page=False)
    print("shot", name)


def nav(page, label):
    page.locator("button.nav", has_text=label).click()
    page.wait_for_timeout(700)


def act_as(page, key):
    page.select_option("select[aria-label='Acting as']", key)
    page.wait_for_timeout(700)


with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_page(viewport={"width": 1440, "height": 900})
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "tile" not in m.text else None)
    page.goto(BASE)
    page.wait_for_selector(".hero")
    page.wait_for_timeout(800)
    page.screenshot(path=str(OUT / "00-home.png"), full_page=True)
    print("shot 00-home")
    page.locator("button", has_text="Try the live demo").click()
    page.wait_for_selector(".kpi")
    page.wait_for_timeout(2500)  # map tiles
    shot(page, "01-network")

    # Review the oxytocin rescue match for Surulere
    page.locator(".opp", has_text="Oxytocin").first.locator("button").click()
    page.wait_for_selector(".cand.best")
    shot(page, "02-match")
    page.locator(".cand.best details summary").click()
    page.locator(".rejlist summary").click()
    page.locator(".drawer").evaluate("e => e.scrollTo(0, e.scrollHeight)")
    shot(page, "03-match-rejected")
    page.locator(".cand.best button.primary").click()
    page.wait_for_selector(".steps")
    shot(page, "04-transfer-requested")

    # Donor pharmacist verifies & approves
    page.locator("button", has_text="to approve").first.click()
    page.locator("button", has_text="Verify & approve").first.click()
    page.wait_for_timeout(1200)
    if page.locator("button", has_text="to dispatch").count():
        page.locator("button", has_text="to dispatch").first.click()
    page.locator("label", has_text="Cold box").locator("input").check()
    page.locator("button", has_text="Record dispatch").first.click()
    page.wait_for_timeout(1200)
    # Recipient confirms receipt while offline, then reconnects
    page.locator("button", has_text="to confirm receipt").first.click()
    page.locator("button.net").click()
    page.locator("button", has_text="Confirm receipt (offline)").first.click()
    page.wait_for_timeout(600)
    shot(page, "05-offline-queued")
    page.locator("button.net").click()
    page.wait_for_timeout(2500)
    shot(page, "06-transfer-completed")

    nav(page, "My stock")
    page.locator("tr.click", has_text="Oxytocin").click()
    shot(page, "07-store")

    nav(page, "Quick update")
    page.locator(".chip", has_text="Gave labour ward").click()
    page.wait_for_selector(".draft", timeout=60000)
    shot(page, "08-capture-whatsapp")

    nav(page, "Impact")
    page.wait_for_selector(".big", timeout=60000)
    shot(page, "09-impact")
    page.locator("details.fold summary").first.click()
    page.mouse.wheel(0, 900)
    shot(page, "10-impact-tradeoff")

    act_as(page, "coord")
    nav(page, "Audit")
    shot(page, "11-ledger")

    page.set_viewport_size({"width": 390, "height": 844})
    nav(page, "Overview")
    shot(page, "12-mobile")
    b.close()

print("console/page errors:", errors or "none")
sys.exit(1 if any("Error" in e for e in errors) else 0)
