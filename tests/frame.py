"""Compare a private, unscaled QEMU PPM frame with the installed mod artwork."""

import argparse
import struct
from pathlib import Path

from h4k.layers import decode_layout
from h4k.modes import layout_for
from h4k.resources import directory, member
from heroes4k import resolution, stem


def read_ppm(stream, size):
    """Read QEMU's P6 format. Never resize an unexpected mode to fit."""
    width, height = size
    if stream.readline(16).strip() != b"P6":
        raise ValueError("Expected a binary QEMU PPM capture")
    if stream.readline(64).split() != [str(width).encode(), str(height).encode()]:
        raise ValueError(f"Expected a full {width}x{height} frame")
    if stream.readline(16).strip() != b"255":
        raise ValueError("Expected 8 bits per channel")
    length = width * height * 3
    data = stream.read(length + 1)
    if len(data) != length:
        raise ValueError("Unexpected capture length")
    return data


def samples(layer, stride):
    """Use opaque, non-black samples to avoid matching blank margins."""
    colors = [(r, g, b) for b, g, r in struct.iter_unpack("BBB", layer.palette)]
    x0, y0, _, _ = layer.box
    for y, (left, row, alpha) in enumerate(layer.rows()):
        if y % stride:
            continue
        for i in range(0, len(row), stride):
            if not row[i] or (alpha is not None and alpha[i] != 15):
                continue
            rgb = colors[row[i]]
            if max(rgb) > 18:
                yield x0 + left + i, y0 + y, rgb


def count_matches(pixels, size, points):
    """Allow the loss of low bits when RGB555/565 is expanded for display."""
    width, height = size
    matched = total = 0
    for x, y, color in points:
        if not (0 <= x < width and 0 <= y < height):
            raise ValueError("Sample outside the requested screen")
        pos = (width * y + x) * 3
        total += 1
        if all(abs(pixels[pos + i] - channel) <= 8 for i, channel in enumerate(color)):
            matched += 1
    return matched, total


def measure(pixels, size, source, scene):
    """Report each region separately. Dynamic elements can cover part of the art."""
    skin = layout_for(*size)
    w, h = size
    dx, dy = (w - skin.width) // 2, (h - skin.height) // 2
    key = f"layers.{scene}.{skin.width:04}.h4d"
    layers = decode_layout(member(source, directory(source), key))
    scores = {}
    for layer in layers:
        name = layer.name.lower()
        if scene == "adventure" and name in ("left", "right", "top", "bottom"):
            points = samples(layer, 6 if name == "right" else 3)
        elif scene == "menu.main" and name.endswith("_released"):
            points = samples(layer, 5)
        elif scene == "menu.main" and name == "background":
            name = "outer frame"
            points = (
                p
                for p in samples(layer, 12)
                if p[0] < dx or p[0] >= w - dx or p[1] < dy or p[1] >= h - dy
            )
        elif scene == "town" and name == "background":
            name = "town panel"
            points = (
                p
                for p in samples(layer, 12)
                if dx <= p[0] < w - dx and dy + 3 * skin.height // 4 <= p[1] < h - dy
            )
        elif scene == "combat" and name == "background":
            name = "combat panel"
            points = (
                p
                for p in samples(layer, 12)
                if w - dx - 100 <= p[0] < w - dx and dy <= p[1] < h - dy
            )
        else:
            continue
        matched, total = count_matches(pixels, size, points)
        if total:
            scores[name] = (matched, total)
    if not scores:
        raise ValueError(f"No sampleable artwork for {scene}")
    return scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("size", type=resolution)
    parser.add_argument("scene", choices=["menu.main", "adventure", "town", "combat"])
    parser.add_argument("capture", type=Path)
    args = parser.parse_args()
    try:
        with args.capture.open("rb") as stream:
            pixels = read_ppm(stream, args.size)
        path = args.game / "Data" / (stem(args.size) + ".h4r")
        with path.open("rb") as source:
            scores = measure(pixels, args.size, source, args.scene)
        for label, (matched, total) in scores.items():
            print(f"{label}  {matched}/{total} ({matched / total:.1%})")
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
