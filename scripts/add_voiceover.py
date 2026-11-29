"""Add a recorded voiceover to the demo video.

    python scripts/add_voiceover.py path/to/voice.m4a [--end SECONDS]

Reads docs/StockBridge_demo_silent.mp4 (the 2:00 screen recording), keeps the voice up to --end (default: the
whole file), speeds it up just enough to fit the video if it is longer, evens out the level, and writes
docs/StockBridge_demo.mp4, the submission video.

The scene slots in scripts/record_demo.py are fitted to the same voice file, so the narration lines up
with what is on screen.
"""
import argparse
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VIDEO = ROOT / "docs" / "StockBridge_demo_silent.mp4"
OUT = ROOT / "docs" / "StockBridge_demo.mp4"


def duration(path):
    r = subprocess.run([shutil.which("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True, check=True)
    return float(json.loads(r.stdout)["format"]["duration"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("voice")
    ap.add_argument("--end", type=float, help="seconds of voice to keep (drop trailing silence)")
    a = ap.parse_args()
    vlen = duration(VIDEO)
    end = a.end or duration(a.voice)
    tempo = max(1.0, end / vlen)
    if tempo > 1.08:
        print(f"warning: speeding the voice up {tempo:.2f}x will be noticeable; consider a shorter take")
    print(f"video {vlen:.1f}s, voice kept {end:.1f}s, tempo {tempo:.4f}")
    af = (f"atrim=end={end:.3f},asetpts=PTS-STARTPTS,atempo={tempo:.5f},highpass=f=80,"
          f"afftdn=nf=-25,loudnorm=I=-16:TP=-1.5:LRA=11,apad,atrim=duration={vlen:.3f},afade=t=out:st={vlen - 0.6:.3f}:d=0.6")
    subprocess.run([shutil.which("ffmpeg"), "-y", "-loglevel", "error", "-i", str(VIDEO), "-i", a.voice,
                    "-filter_complex", f"[1:a]{af}[a]", "-map", "0:v", "-map", "[a]", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", str(OUT)], check=True)
    print(f"{OUT} {OUT.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
