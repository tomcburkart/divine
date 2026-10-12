# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow", "numpy", "scipy"]
# ///
"""Cut a sprite sheet (one row of poses per character, on white) into transparent WebPs.

Each row becomes ``<out_dir>/<slug(name)>/1.webp, 2.webp, ...``. Labels on the left are
skipped (``--skip-left`` pixels). Only white that is connected to the edge of a pose is
removed, plus enclosed pockets of flat, untinted background white (between arm and body,
say); tinted, shaded white like clothes and clouds survives. All poses of a character
share one canvas, bottom-centred, so the feet stay put when the pose changes.

    uv run scripts/cut_sprites.py resources/gods-sprites.png \\
        src/divine/scenarios/exile/sprites "God of Foresight" "God of Thrift" ...
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

WHITE = 238  # every channel at least this bright counts as background
PAD = 2  # transparent margin around each canvas
# An enclosed white region is background (not clothing) if it is flat and untinted:
POCKET_AREA = 30  # px, at least
POCKET_BRIGHTNESS = 248  # mean of each pixel's darkest channel, at least
POCKET_TINT = 2.5  # mean spread between a pixel's channels, at most


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace("’", "'")).strip("-")


def runs(profile: np.ndarray, min_len: int, max_gap: int = 0) -> list[tuple[int, int]]:
    """Non-zero index ranges, merging gaps up to ``max_gap`` and dropping short specks."""
    spans: list[list[int]] = []
    for i, on in enumerate(profile):
        if not on:
            continue
        if spans and i - spans[-1][1] <= max_gap + 1:
            spans[-1][1] = i
        else:
            spans.append([i, i])
    return [(a, b + 1) for a, b in spans if b + 1 - a >= min_len]


def remove_background(rgb: np.ndarray) -> np.ndarray:
    """RGBA where the white connected to the border is transparent, with soft edges."""
    white = (rgb >= WHITE).all(axis=2)
    pockets = np.zeros_like(white)
    labels, count = ndimage.label(white)
    values = rgb.astype(int)
    for k in range(1, count + 1):
        region = labels == k
        if region.sum() < POCKET_AREA:
            continue
        v = values[region]
        tint = (v.max(axis=1) - v.min(axis=1)).mean()
        if v.min(axis=1).mean() >= POCKET_BRIGHTNESS and tint <= POCKET_TINT:
            pockets |= region
    bg = np.zeros_like(white)
    bg[0, :], bg[-1, :], bg[:, 0], bg[:, -1] = white[0, :], white[-1, :], white[:, 0], white[:, -1]
    while True:  # flood fill by repeated 4-neighbour dilation, restricted to white
        grown = bg.copy()
        grown[1:, :] |= bg[:-1, :]
        grown[:-1, :] |= bg[1:, :]
        grown[:, 1:] |= bg[:, :-1]
        grown[:, :-1] |= bg[:, 1:]
        grown &= white
        if (grown == bg).all():
            break
        bg = grown
    bg |= pockets
    alpha = np.where(bg, 0, 255).astype(np.uint8)
    # Pixels touching the background fade with their brightness (anti-aliased halo).
    edge = np.zeros_like(bg)
    edge[1:, :] |= bg[:-1, :]
    edge[:-1, :] |= bg[1:, :]
    edge[:, 1:] |= bg[:, :-1]
    edge[:, :-1] |= bg[:, 1:]
    edge &= ~bg
    darkness = 765 - rgb.astype(int).sum(axis=2)
    alpha[edge] = np.clip(darkness[edge] * 255 // 120, 0, 255).astype(np.uint8)
    return np.dstack([rgb, alpha])


def row_bands(profile: np.ndarray, count: int) -> list[tuple[int, int]]:
    """Split into ``count`` rows, cutting at the emptiest line near each even boundary
    (poses of neighbouring rows can nearly touch, so gaps alone are not reliable)."""
    h = len(profile)
    window = h // count // 4
    cuts = [0]
    for k in range(1, count):
        b = k * h // count
        cuts.append(b - window + int(np.argmin(profile[b - window : b + window])))
    cuts.append(h)
    return list(zip(cuts[:-1], cuts[1:], strict=True))


def cut(sheet: Image.Image, skip_left: int, count: int) -> list[list[Image.Image]]:
    px = np.asarray(sheet.convert("RGB"))
    ink = ~(px >= WHITE).all(axis=2)
    ink[:, :skip_left] = False
    rows = []
    for y0, y1 in row_bands(ink.sum(axis=1), count):
        band = ink[y0:y1]
        poses = []
        for x0, x1 in runs(band.sum(axis=0) > 0, 30, max_gap=12):
            ys = np.where(band[:, x0:x1].any(axis=1))[0]
            box = px[y0 + ys[0] : y0 + ys[-1] + 1, x0:x1]
            poses.append(Image.fromarray(remove_background(box), "RGBA"))
        rows.append(poses)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("sheet")
    ap.add_argument("out_dir")
    ap.add_argument("names", nargs="+")
    ap.add_argument("--skip-left", type=int, default=310, help="label column width in px")
    a = ap.parse_args()
    rows = cut(Image.open(a.sheet), a.skip_left, len(a.names))
    for name, poses in zip(a.names, rows, strict=True):
        w = max(p.width for p in poses) + 2 * PAD
        h = max(p.height for p in poses) + 2 * PAD
        out = Path(a.out_dir) / slug(name)
        out.mkdir(parents=True, exist_ok=True)
        for old in out.glob("*.webp"):
            old.unlink()
        for i, pose in enumerate(poses, 1):
            canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            canvas.alpha_composite(pose, ((w - pose.width) // 2, h - PAD - pose.height))
            canvas.save(out / f"{i}.webp", "WEBP", quality=88, method=6)
        print(f"{slug(name)}: {len(poses)} poses, {w}x{h}")


if __name__ == "__main__":
    main()
