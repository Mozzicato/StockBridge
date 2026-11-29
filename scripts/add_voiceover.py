"""Add a recorded voiceover to the demo video.

    python scripts/add_voiceover.py path/to/voice.m4a [offset_seconds]

Reads docs/StockBridge_demo.mp4 (the silent 2:00 recording), evens out the voice level, pads or trims
it to the video's length, and writes docs/StockBridge_demo_voiced.mp4. A positive offset delays the voice;
a negative one starts it earlier.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VIDEO = ROOT / "docs" / "StockBridge_demo.mp4"
OUT = ROOT / "docs" / "StockBridge_demo_voiced.mp4"


def duration(path):
    probe = shutil.which("ffprobe")
    r = subprocess.run([probe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True, check=True)
    return float(json.loads(r.stdout)["format"]["duration"])


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    voice = Path(sys.argv[1])
    offset = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    vlen, alen = duration(VIDEO), duration(voice)
    print(f"video {vlen:.1f}s, voice {alen:.1f}s, offset {offset:+.1f}s")
    if alen + offset > vlen + 0.5:
        print(f"warning: the voice runs {alen + offset - vlen:.1f}s past the end and will be cut off")
    delay = f"adelay={int(offset * 1000)}:all=1," if offset > 0 else ""
    trim = f"atrim=start={-offset},asetpts=PTS-STARTPTS," if offset < 0 else ""
    af = f"{trim}{delay}highpass=f=80,loudnorm=I=-16:TP=-1.5:LRA=11,apad,atrim=duration={vlen:.3f}"
    subprocess.run([shutil.which("ffmpeg"), "-y", "-loglevel", "error", "-i", str(VIDEO), "-i", str(voice),
                    "-filter_complex", f"[1:a]{af}[a]", "-map", "0:v", "-map", "[a]", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(OUT)], check=True)
    print(f"{OUT} {OUT.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
