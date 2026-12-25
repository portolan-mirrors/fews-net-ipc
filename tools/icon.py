#!/usr/bin/env python3
"""Draw the catalog icon as a 64 px PNG: five bars in the IPC phase colours.

Drawn for this mirror; it is not a FEWS NET or IPC logo. stac-js rejects SVG
icons, hence PNG.

    python3 tools/icon.py
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fews  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "catalog" / "_assets" / "icon.png"
S = 256  # drawn at 4x, saved at 64 px
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=48, fill=255)
img.paste(Image.new("RGBA", (S, S), "#1f2a30"), (0, 0), mask)
d = ImageDraw.Draw(img)
# Five rising bars, Phase 1 to Phase 5.
gap, left, right, base = 10, 30, S - 30, S - 36
width = (right - left - 4 * gap) / 5
for i, (_, colour) in enumerate(fews.PHASES.values()):
    x0 = left + i * (width + gap)
    top = base - 40 - i * 34
    d.rounded_rectangle([x0, top, x0 + width, base], radius=8, fill=colour)
out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
out.paste(img, (0, 0), mask)
OUT.parent.mkdir(parents=True, exist_ok=True)
out.resize((64, 64), Image.LANCZOS).save(OUT)
print(OUT)
