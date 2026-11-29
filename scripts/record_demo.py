"""Record a captioned demo video of the StockBridge story -> docs/StockBridge_demo.mp4 (<10 MB).

Requires the app at BASE on freshly reset data, Playwright, and ffmpeg on PATH.
    python scripts/record_demo.py
"""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = os.getenv("BASE", "http://localhost:8000")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "StockBridge_demo.mp4"
W, H = 1366, 768

CAPTION_JS = """(t) => {
  let el = document.getElementById('__cap');
  if (!el) { el = document.createElement('div'); el.id='__cap';
    Object.assign(el.style, {position:'fixed', left:'50%', bottom:'22px', transform:'translateX(-50%)', zIndex: 99999,
      background:'rgba(15,31,26,.92)', color:'#fff', padding:'12px 22px', borderRadius:'12px', font:'600 19px IBM Plex Sans, sans-serif',
      maxWidth:'1100px', textAlign:'center', boxShadow:'0 8px 30px rgba(0,0,0,.25)'});
    document.body.appendChild(el); }
  el.textContent = t; el.style.display = t ? 'block' : 'none';
}"""


def main():
    vid_dir = Path(tempfile.mkdtemp())
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": W, "height": H}, record_video_dir=str(vid_dir),
                            record_video_size={"width": W, "height": H})
        pg = ctx.new_page()

        def cap(text, wait=3.2):
            pg.evaluate(CAPTION_JS, text)
            pg.wait_for_timeout(int(wait * 1000))

        def nav(label):
            pg.locator("button.nav", has_text=label).click()
            pg.wait_for_timeout(900)

        pg.goto(BASE)
        pg.wait_for_selector(".kpi")
        pg.wait_for_timeout(2500)
        cap("StockBridge: one hospital runs out of a medicine while another nearby lets it expire. We bridge them.", 4.5)
        cap("Overview: 8 items will run out before the next delivery, ₦400k of medicine will expire unused, and the fixes are listed first.", 4.5)
        cap("Recommended action: Surulere Maternity has under 3 days of oxytocin left. Yaba has a batch expiring unused.", 4)
        pg.locator(".opp", has_text="Oxytocin").first.locator("button").click()
        pg.wait_for_selector(".cand.best")
        pg.locator(".cand.best details summary").click()
        cap("Eligibility first: pharmacy licence, donor reserve, use-before-expiry, cold chain, data freshness and travel time are hard checks.", 4.5)
        cap("Best match: Yaba, 24 min away, cold chain at both ends. This transfer rescues 92 ampoules from expiry.", 4.5)
        pg.locator(".rejlist summary").click()
        pg.locator(".drawer").evaluate("e => e.scrollTo({top: e.scrollHeight, behavior: 'smooth'})")
        cap("Every 'no' has a reason: no cold storage, needs its own stock, counted 20 days ago, too far, lapsed licence.", 5)
        pg.locator(".drawer").evaluate("e => e.scrollTo({top: 0, behavior: 'smooth'})")
        pg.wait_for_timeout(800)
        pg.locator(".cand.best button.primary").click()
        pg.wait_for_selector(".steps")
        cap("Surulere's storekeeper requests 92 ampoules. Nothing moves until the donor verifies and approves.", 3.8)
        pg.locator("button", has_text="to approve").first.click()
        pg.wait_for_timeout(900)
        cap("Now acting as Yaba's pharmacist: approving reserves the stock in the ledger, so it can't be promised twice.", 3.8)
        pg.locator("button", has_text="Verify & approve").first.click()
        pg.wait_for_timeout(1400)
        cap("Cold-chain item: dispatch is blocked until the cold box and temperature logger are confirmed.", 3.8)
        pg.locator("label", has_text="Cold box").locator("input").check()
        pg.wait_for_timeout(500)
        pg.locator("button", has_text="Record dispatch").first.click()
        pg.wait_for_timeout(1400)
        pg.locator("button", has_text="to confirm receipt").first.click()
        pg.wait_for_timeout(700)
        cap("Back at Surulere, the connection drops. Receipt is confirmed offline and queued on the device.", 3.5)
        pg.locator("button.net").click()
        pg.wait_for_timeout(600)
        pg.locator("button", has_text="Confirm receipt (offline)").first.click()
        pg.wait_for_timeout(1800)
        cap("Reconnect: the queue syncs exactly once, and both hospitals' ledgers reconcile.", 2.5)
        pg.locator("button.net").click()
        pg.wait_for_timeout(2500)
        cap("Completed: 92 ampoules rescued from expiry, stockout days and an emergency purchase avoided.", 4.5)

        nav("Quick update")
        cap("Capture fits how stores already work: WhatsApp messages in English or Pidgin, and photos of paper bin cards.", 4)
        pg.locator(".chip", has_text="Gave labour ward").click()
        pg.wait_for_selector(".draft", timeout=60000)
        pg.wait_for_timeout(800)
        cap("Claude Haiku turns the message into draft entries. 'We no get' becomes unmet demand; anything unclear is flagged.", 5)
        pg.locator("button", has_text="Confirm").last.click()
        pg.wait_for_timeout(1500)
        cap("A person confirms. Only then does the ledger change.", 2.6)
        pg.locator(".chip", has_text="Sample bin card").click()
        pg.wait_for_selector(".draft", timeout=90000)
        pg.wait_for_timeout(1200)
        cap("Bin card photo: 6 entries extracted, and the card's own 20-unit balance error is caught.", 5.5)

        nav("Overview")
        pg.locator(".opp", has_text="Malaria").locator("button").click()
        pg.wait_for_selector(".callout.bad")
        cap("When the network genuinely can't help, StockBridge says so and consolidates one order to the State store.", 4.5)
        pg.locator(".drawer-h button").click()

        nav("Impact")
        pg.wait_for_selector(".big", timeout=60000)
        pg.wait_for_timeout(800)
        cap("Impact: a 90-day replay with the same demand and supply shocks. −29% stockout days, −73% expired value (10-world mean).", 5.5)
        pg.locator("details.fold summary").first.click()
        pg.mouse.wheel(0, 700)
        cap("We report trade-offs too: courier runs raise transport CO₂e, so transfers are consolidated into scheduled runs.", 5)
        nav("Audit")
        cap("Every one of 15,000+ events balances to zero: stock can't appear, vanish or be double-promised.", 4.5)
        cap("StockBridge: medicine that would have been waste reaches the patient who needed it.", 4)
        video = pg.video.path()
        ctx.close()
        b.close()

    ffmpeg = shutil.which("ffmpeg")
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", video, "-vf", "fps=24,scale=1280:-2", "-c:v", "libx264",
                    "-preset", "slow", "-crf", "26", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUT)], check=True)
    print(f"{OUT} {OUT.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
