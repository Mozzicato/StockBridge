"""Record the 2-minute StockBridge demo video -> docs/StockBridge_demo_silent.mp4 (no sound).

Each scene has a fixed slot (SCENES below) that matches docs/voiceover_script.md. While recording,
a scene that finishes early is padded; afterwards every scene is re-timed to its exact slot, so a slow
AI response can't push the narration out of sync. Add your recorded voice with scripts/add_voiceover.py.

Requires the app at BASE on freshly reset data, Playwright, and ffmpeg on PATH.
    python scripts/record_demo.py
"""
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = os.getenv("BASE", "http://localhost:8000")
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "StockBridge_demo_silent.mp4"
W, H = 1366, 768

# (name, seconds, on-screen caption) - slots fitted to docs/voiceover_ai.m4a (en-NG-AbeoNeural)
SCENES = [
    ("intro", 12.82, "One hospital runs out of a medicine while another nearby lets it expire."),
    ("problem", 9.31, "Only about a third of essential medicines are available and in date."),
    ("overview", 11.83, "What will run out, what will expire, and the fixes, most urgent first."),
    ("match", 17.93, "Safety checks first: licence, reserve, cold chain, expiry, freshness, distance."),
    ("ruled_out", 5.76, "Every facility that's ruled out shows exactly why."),
    ("transfer", 16.97, "Approve, reserve, confirm the cold box, dispatch. Works offline."),
    ("capture", 17.15, "Text an update, even in Pidgin. AI drafts it; a person confirms."),
    ("impact", 17.07, "90-day replay, 10 runs: −29% stockout days, −73% expired value, ₦8.8M saved."),
    ("close", 11.16, "Medicine that would have been wasted reaches the patient who needs it."),
]

CAPTION_JS = """(t) => {
  let el = document.getElementById('__cap');
  if (!el) { el = document.createElement('div'); el.id='__cap';
    Object.assign(el.style, {position:'fixed', left:'50%', bottom:'22px', transform:'translateX(-50%)', zIndex: 99999,
      background:'rgba(20,35,30,.92)', color:'#fff', padding:'11px 22px', borderRadius:'12px', font:'500 18px IBM Plex Sans, sans-serif',
      maxWidth:'1100px', textAlign:'center', boxShadow:'0 8px 30px rgba(0,0,0,.25)'});
    document.body.appendChild(el); }
  el.textContent = t; el.style.display = t ? 'block' : 'none';
}"""


def main():
    vid_dir = Path(tempfile.mkdtemp())
    marks = []  # (start, end) in seconds of raw video, one per scene
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": W, "height": H}, record_video_dir=str(vid_dir),
                            record_video_size={"width": W, "height": H})
        pg = ctx.new_page()
        t0 = time.monotonic()
        now = lambda: time.monotonic() - t0  # noqa: E731
        wait = lambda s: pg.wait_for_timeout(int(s * 1000))  # noqa: E731

        def nav(label):
            pg.locator("button.nav", has_text=label).click()
            wait(0.8)

        def caption(text):
            pg.evaluate(CAPTION_JS, text)

        # load the homepage before the first scene so the video doesn't open on a blank page
        pg.goto(BASE)
        pg.wait_for_selector(".hero")
        wait(1.5)

        def scene(i, actions):
            name, slot, text = SCENES[i]
            start = now()
            caption(text)
            actions()
            left = slot - (now() - start)
            if left > 0:
                wait(left)
            marks.append((start, now()))
            print(f"{name:10s} slot {slot:>5}s  recorded {marks[-1][1] - start:5.1f}s")

        scene(0, lambda: wait(0.1))
        scene(1, lambda: pg.evaluate("window.scrollTo({top: 620, behavior: 'smooth'})"))

        def overview():
            pg.evaluate("window.scrollTo({top: 0})")
            pg.locator("button", has_text="Try the live demo").click()
            pg.wait_for_selector(".kpi")
            wait(3)
            caption(SCENES[2][2])
        scene(2, overview)

        def match():
            pg.locator(".opp", has_text="Oxytocin").first.locator("button").click()
            pg.wait_for_selector(".cand.best")
            wait(4)
            pg.locator(".cand.best details summary").click()
            caption(SCENES[3][2])
        scene(3, match)

        def ruled_out():
            pg.locator(".rejlist summary").click()
            pg.locator(".drawer").evaluate("e => e.scrollTo({top: e.scrollHeight, behavior: 'smooth'})")
        scene(4, ruled_out)

        def transfer():
            pg.locator(".drawer").evaluate("e => e.scrollTo({top: 0})")
            pg.locator(".cand.best button.primary").click()
            pg.wait_for_selector(".steps")
            caption(SCENES[5][2])
            wait(1.6)
            pg.locator("button", has_text="to approve").first.click()
            wait(1.0)
            pg.locator("button", has_text="Verify & approve").first.click()
            wait(1.6)
            pg.locator("label", has_text="Cold box").locator("input").check()
            wait(0.8)
            pg.locator("button", has_text="Record dispatch").first.click()
            wait(1.4)
            pg.locator("button", has_text="to confirm receipt").first.click()
            wait(0.8)
            pg.locator("button.net").click()
            wait(0.8)
            pg.locator("button", has_text="Confirm receipt (offline)").first.click()
            wait(1.6)
            pg.locator("button.net").click()
            wait(1.5)
        scene(5, transfer)

        def capture():
            nav("Quick update")
            caption(SCENES[6][2])
            pg.locator(".chip", has_text="Gave labour ward").click()
            pg.wait_for_selector(".draft", timeout=90000)
            wait(3)
            pg.locator("button", has_text="Confirm").last.click()
            wait(1.5)
        scene(6, capture)

        def impact():
            nav("Impact")
            pg.wait_for_selector(".big", timeout=60000)
            caption(SCENES[7][2])
            wait(7)
            pg.locator(".tabs button", has_text="Medicine expired").click()
        scene(7, impact)

        def close():
            pg.locator("details.fold summary").first.click()
            pg.mouse.wheel(0, 500)
            wait(4.5)
            pg.locator(".appbar .brand").click()
            pg.wait_for_selector(".hero")
            caption(SCENES[8][2])
        scene(8, close)

        video = pg.video.path()
        ctx.close()
        b.close()

    # re-time each scene to its exact slot, then join
    parts = []
    for i, ((start, end), (_, slot, _)) in enumerate(zip(marks, SCENES)):
        k = slot / max(end - start, 0.1)
        parts.append(f"[0:v]trim=start={start:.3f}:end={end:.3f},setpts=(PTS-STARTPTS)*{k:.5f},fps=24,"
                     f"scale=1280:-2,trim=duration={slot}[v{i}]")
    graph = ";".join(parts) + ";" + "".join(f"[v{i}]" for i in range(len(SCENES))) + f"concat=n={len(SCENES)}:v=1:a=0[out]"
    ffmpeg = shutil.which("ffmpeg")
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", video, "-filter_complex", graph, "-map", "[out]",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "26", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                    str(OUT)], check=True)
    total = sum(s for _, s, _ in SCENES)
    print(f"{OUT} {OUT.stat().st_size / 1e6:.1f} MB, {total}s")


if __name__ == "__main__":
    main()
