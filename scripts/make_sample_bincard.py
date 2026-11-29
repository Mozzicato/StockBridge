"""Generate a simulated, handwritten-style paper bin card for the photo-capture demo.

The last row's balance is deliberately wrong (1200 instead of 1180) to show that the
AI flags arithmetic discrepancies instead of silently trusting the card.
Usage: python scripts/make_sample_bincard.py   (needs Pillow; uses Windows handwriting fonts if present)
"""
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parents[1] / "frontend" / "public" / "sample-bincard.png"
FONTS = Path("C:/Windows/Fonts")


def font(names, size):
    for n in names:
        p = FONTS / n
        if p.exists():
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


random.seed(3)
W, H = 1100, 820
img = Image.new("RGB", (W, H), (246, 241, 226))
d = ImageDraw.Draw(img)
printed = font(["arialbd.ttf"], 26)
printed_s = font(["arial.ttf"], 18)
hand = font(["Inkfree.ttf", "segoepr.ttf", "comic.ttf"], 27)

d.text((W // 2 - 170, 28), "STOCK / BIN CARD", fill=(30, 40, 90), font=printed)
d.text((60, 82), "Item:", fill=(30, 40, 90), font=printed_s)
d.text((130, 74), "Amoxicillin 500mg caps", fill=(25, 35, 120), font=hand)
d.text((640, 82), "Unit:", fill=(30, 40, 90), font=printed_s)
d.text((700, 74), "capsules", fill=(25, 35, 120), font=hand)
d.text((60, 122), "Store: Surulere Maternity Hosp. (main store)", fill=(30, 40, 90), font=printed_s)

cols = [("Date", 60), ("Particulars / Ref", 190), ("Recd", 560), ("Issued", 680), ("Balance", 810), ("Sign", 960)]
top, row_h = 170, 72
for name, x in cols:
    d.text((x + 6, top + 14), name, fill=(30, 40, 90), font=printed_s)
for i in range(9):
    y = top + i * row_h + (50 if i else 0)
    d.line([(50, y), (W - 50, y)], fill=(150, 150, 170), width=2)
d.line([(50, top + 50), (W - 50, top + 50)], fill=(80, 80, 120), width=3)
for _, x in cols[1:]:
    d.line([(x - 4, top), (x - 4, top + 50 + 8 * row_h)], fill=(150, 150, 170), width=2)
d.rectangle([(50, top), (W - 50, top + 50 + 8 * row_h)], outline=(80, 80, 120), width=3)

rows = [
    ("01/11/26", "B/F", "", "", "1200", "BA"),
    ("03/11/26", "OPD", "", "200", "1000", "BA"),
    ("07/11/26", "Paediatrics", "", "150", "850", "BA"),
    ("12/11/26", "MSD  Bt AMX7719  Exp 30/06/2028", "1000", "", "1850", "BA"),
    ("15/11/26", "Theatre / Surgery", "", "300", "1550", "TO"),
    ("21/11/26", "OPD", "", "250", "1300", "BA"),
    ("25/11/26", "Medical ward", "", "120", "1200", "TO"),
]
for i, row in enumerate(rows):
    y = top + 50 + i * row_h + 18
    for (val, (_, x)) in zip(row, cols):
        if val:
            jitter = random.randint(-3, 3)
            size = 22 if len(val) > 18 else 27
            f = font(["Inkfree.ttf", "segoepr.ttf", "comic.ttf"], size)
            d.text((x + 8 + random.randint(0, 6), y + jitter), val, fill=(20 + random.randint(0, 20), 30, 110), font=f)

img = img.rotate(-1.2, resample=Image.BICUBIC, expand=False, fillcolor=(90, 80, 70))
img = img.filter(ImageFilter.GaussianBlur(0.6))
OUT.parent.mkdir(parents=True, exist_ok=True)
img.save(OUT, optimize=True)
print("wrote", OUT, OUT.stat().st_size // 1024, "KB")
