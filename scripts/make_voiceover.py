"""Generate the demo narration with a Nigerian English neural voice and fit the video scenes to it.

    python scripts/make_voiceover.py [--voice en-NG-AbeoNeural] [--rate -2%]

1. Reads the nine blocks from docs/voiceover_script.md.
2. Synthesises each block with Microsoft's neural TTS (edge-tts; only the script text is sent).
3. Sets each scene slot in scripts/record_demo.py to the block's length plus a short pause,
   scaled so the whole video is exactly 2:00.
4. Writes docs/voiceover_ai.m4a with each block starting LEAD seconds into its scene.

Then run scripts/record_demo.py and scripts/add_voiceover.py docs/voiceover_ai.m4a.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "docs" / "voiceover_script.md"
RECORDER = ROOT / "scripts" / "record_demo.py"
OUT = ROOT / "docs" / "voiceover_ai.m4a"
NAMES = ["intro", "problem", "overview", "match", "ruled_out", "transfer", "capture", "impact", "close"]
TOTAL = 120.0
LEAD = 0.35   # silence before each block starts
GAP = 0.6     # minimum silence after each block


def duration(path):
    r = subprocess.run([shutil.which("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True, check=True)
    return float(json.loads(r.stdout)["format"]["duration"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice", default="en-NG-AbeoNeural")
    ap.add_argument("--rate", default="-2%")
    a = ap.parse_args()

    rows = [l for l in SCRIPT.read_text(encoding="utf-8").splitlines() if re.match(r"\| \d:\d\d", l)]
    texts = [r.split("|")[3].strip() for r in rows]
    assert len(texts) == len(NAMES), f"expected {len(NAMES)} blocks, found {len(texts)}"

    tmp = Path(tempfile.mkdtemp())
    files, lens = [], []
    for i, t in enumerate(texts):
        f = tmp / f"b{i}.mp3"
        subprocess.run([sys.executable, "-m", "edge_tts", "--voice", a.voice, f"--rate={a.rate}", "--text", t,
                        "--write-media", str(f)], check=True, capture_output=True)
        files.append(f)
        lens.append(duration(f))
        print(f"{NAMES[i]:10s} {lens[-1]:5.1f}s")

    need = [d + LEAD + GAP for d in lens]
    if sum(need) > TOTAL:
        raise SystemExit(f"narration needs {sum(need):.1f}s; use a faster --rate")
    k = TOTAL / sum(need)
    slots = [round(n * k, 2) for n in need]
    slots[-1] = round(TOTAL - sum(slots[:-1]), 2)

    src = RECORDER.read_text(encoding="utf-8")
    for n, s in zip(NAMES, slots):
        src, c = re.subn(rf'\("{n}", [\d.]+,', f'("{n}", {s},', src)
        assert c == 1, n
    src = re.sub(r"# \(name, seconds, on-screen caption\).*",
                 f"# (name, seconds, on-screen caption) - slots fitted to docs/voiceover_ai.m4a ({a.voice})", src)
    RECORDER.write_text(src, encoding="utf-8")

    starts, t = [], 0.0
    for s in slots:
        starts.append(t)
        t += s
    inputs = sum([["-i", str(f)] for f in files], [])
    delays = ";".join(f"[{i}:a]aresample=48000,adelay={int((st + LEAD) * 1000)}:all=1[d{i}]" for i, st in enumerate(starts))
    mix = "".join(f"[d{i}]" for i in range(len(files))) + f"amix=inputs={len(files)}:normalize=0,apad,atrim=duration={TOTAL}[out]"
    subprocess.run([shutil.which("ffmpeg"), "-y", "-loglevel", "error", *inputs, "-filter_complex", f"{delays};{mix}",
                    "-map", "[out]", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", str(OUT)], check=True)
    print("slots", slots, "->", OUT, f"{duration(OUT):.1f}s")


if __name__ == "__main__":
    main()
