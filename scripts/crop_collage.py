# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow", "numpy"]
# ///
"""Cut a collage of round images (on a plain background) into one round WebP per image.

Circles are found from gaps in the background, then read in rows, left to right, and named
after the given names (slugged the same way the scenario loader derives ids):

    uv run scripts/crop_collage.py resources/events-images.png \\
        src/divine/scenarios/exile/events "Unexpected Rain" "Storm" ... "Generic"
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SIZE = 384  # output edge in pixels: sharp on phones at ~190 CSS px
THRESHOLD = 40  # colour distance that counts as "not background"
INSET = 0.015  # trim the anti-aliased background halo just outside each circle


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace("’", "'")).strip("-")


def runs(profile: np.ndarray, min_len: int) -> list[tuple[int, int]]:
    """Index ranges where the profile is non-zero, ignoring specks shorter than min_len."""
    out, start = [], None
    for i, v in enumerate([*profile, 0]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if i - start >= min_len:
                out.append((start, i))
            start = None
    return out


def find_circles(img: Image.Image) -> list[tuple[int, int, int, int]]:
    px = np.asarray(img.convert("RGB")).astype(int)
    corners = np.array([px[2, 2], px[2, -3], px[-3, 2], px[-3, -3]])
    background = np.median(corners, axis=0)
    mask = np.linalg.norm(px - background, axis=2) > THRESHOLD
    boxes = []
    for y0, y1 in runs(mask.sum(axis=1) > 3, 50):
        band = mask[y0:y1]
        for x0, x1 in runs(band.sum(axis=0) > 3, 50):
            cell = band[:, x0:x1]
            ys = np.where(cell.any(axis=1))[0]
            boxes.append((x0, y0 + ys[0], x1, y0 + ys[-1] + 1))
    return boxes


def round_crop(img: Image.Image, box: tuple[int, int, int, int]) -> Image.Image:
    x0, y0, x1, y1 = box
    cx, cy, r = (x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, y1 - y0) / 2
    square = img.crop((round(cx - r), round(cy - r), round(cx + r), round(cy + r)))
    square = square.convert("RGBA").resize((SIZE, SIZE), Image.Resampling.LANCZOS)
    big = Image.new("L", (SIZE * 4, SIZE * 4), 0)  # draw large, shrink: smooth edge
    inset = SIZE * 4 * INSET
    ImageDraw.Draw(big).ellipse((inset, inset, SIZE * 4 - inset, SIZE * 4 - inset), fill=255)
    square.putalpha(big.resize((SIZE, SIZE), Image.Resampling.LANCZOS))
    return square


def main() -> None:
    src, out_dir, *names = sys.argv[1:]
    img = Image.open(src)
    boxes = find_circles(img)
    if len(boxes) != len(names):
        sys.exit(f"found {len(boxes)} circles but got {len(names)} names")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, box in zip(names, boxes, strict=True):
        path = out / f"{slug(name)}.webp"
        round_crop(img, box).save(path, "WEBP", quality=82, method=6)
        print(f"{box}  {path}  ({path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
