"""Compare an unscaled QEMU PPM frame with local mod or stock artwork."""

import argparse
import struct
from pathlib import Path

from h4k.layers import decode_layout
from h4k.modes import LAYOUTS, layout_for
from h4k.patch import verify
from h4k.resources import directory, member
from h4k.screens import EXPANSION_PROLOGUES, originals
from heroes4k import resolution, stem

PICTURES = {
    800: "4437f0912e77019b712400def60cd907c8af61fd510c6d4d8e1b31c2c4f8e504",
    1024: "5b0a783975842ac98c0bbeec007867664c1520605e053aeaeacbbac313cf57dd",
    1280: "ad03bbe2625bf4f7fd334c56085869d695cf433514a70faea016a78324e25965",
}


def frame_size(value, stock):
    if not stock:
        return resolution(value)
    for _, width, height in LAYOUTS:
        if value.lower() == f"{width}x{height}":
            return width, height
    raise argparse.ArgumentTypeError("Use 800x600, 1024x768 or 1280x1024 with --stock")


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


def samples(layer, stride, *, columns=None, lines=None):
    """Use opaque, non-black samples to avoid matching blank margins."""
    colors = [(r, g, b) for b, g, r in struct.iter_unpack("BBB", layer.palette)]
    x0, y0, _, bottom = layer.box
    if lines is None:
        lines = range(y0, bottom, stride)
    for y, (left, row, alpha) in enumerate(layer.rows()):
        if y0 + y not in lines:
            continue
        start = x0 + left
        indices = range(0, len(row), stride)
        if columns is not None:
            indices = (x - start for x in columns if start <= x < start + len(row))
        for i in indices:
            if not row[i] or (alpha is not None and alpha[i] != 15):
                continue
            rgb = colors[row[i]]
            if max(rgb) > 18:
                yield start + i, y0 + y, rgb


def bevels(layer, size, dx, dy):
    """Sample each narrow trim directly, even when it falls between grid points."""
    w, h = size
    for side, sign, edge, margin in (
        ("left", -1, dx, dx),
        ("right", 1, w - dx - 1, dx),
        ("top", -1, dy, dy),
        ("bottom", 1, h - dy - 1, dy),
    ):
        if not margin:
            continue
        band = tuple(edge + sign * i for i in range(1, min(margin, 5) + 1))
        if side in ("left", "right"):
            points = samples(layer, 12, columns=band, lines=range(dy, h - dy, 12))
        else:
            points = samples(layer, 12, columns=range(dx, w - dx, 12), lines=band)
        yield side + " bevel", points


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


def picture_samples(raw, skin, size, stride=9):
    """The main picture is an independent, top-down BGR bitmap in x2.h4r."""
    w, h = skin.width, skin.height
    expected = 3 * w * h
    if len(raw) != expected + 16 or struct.unpack_from("<4I", raw) != (1, h, w, expected):
        raise ValueError("Unexpected main menu picture")
    dx, dy = (size[0] - w) // 2, (size[1] - h) // 2
    # The five animated menu buttons occupy the rightmost quarter.
    for y in range(0, h, stride):
        for x in range(0, 3 * w // 4, stride):
            b, g, r = struct.unpack_from("BBB", raw, 16 + (y * w + x) * 3)
            if max(r, g, b) > 18:
                yield x + dx, y + dy, (r, g, b)


def menu_picture(pixels, size, source):
    skin = next((s for s in LAYOUTS if (s.width, s.height) == size), None)
    if skin is None:
        skin = layout_for(*size)
    key = f"bitmap_raw.menu.main.{skin.width:04}.h4d"
    raw = member(source, directory(source), key)
    verify(raw, PICTURES[skin.width], key)
    return count_matches(pixels, size, picture_samples(raw, skin, size))


def layout_key(scene, skin):
    if scene == "prologue":
        return "layers." + EXPANSION_PROLOGUES[skin.width] + ".h4d"
    return f"layers.{scene}.{skin.width:04}.h4d"


def measure(pixels, size, source, scene):
    """Measure a custom screen using its generated Heroes4K archive."""
    skin = layout_for(*size)
    key = layout_key(scene, skin)
    return measure_layout(pixels, size, skin, scene, member(source, directory(source), key))


def measure_stock(pixels, size, source, scene):
    """Use the verified original layout of the mode actually shown."""
    skin = next((s for s in LAYOUTS if (s.width, s.height) == size), None)
    if skin is None:
        raise ValueError("Expected an original game resolution")
    key = layout_key(scene, skin)
    return measure_layout(pixels, size, skin, scene, source[key])


def measure_layout(pixels, size, skin, scene, encoded):
    """Report each region separately. Dynamic elements can cover part of the art."""
    w, h = size
    if len(pixels) != w * h * 3:
        raise ValueError("RGB buffer does not match the screen size")
    dx, dy = (w - skin.width) // 2, (h - skin.height) // 2
    layers = decode_layout(encoded)
    scores = {}
    for layer in layers:
        name = layer.name.lower()
        if scene == "adventure" and name in ("left", "right", "top", "bottom"):
            points = samples(layer, 6 if name == "right" else 3)
        elif scene == "menu.main" and name.endswith("_released"):
            points = samples(layer, 5)
        elif scene == "menu.main" and name == "background":
            for side, trim in bevels(layer, size, dx, dy):
                matched, total = count_matches(pixels, size, trim)
                if total:
                    scores[side] = (matched, total)
            name = "outer frame"
            points = (
                p
                for p in samples(layer, 12)
                if p[0] < dx or p[0] >= w - dx or p[1] < dy or p[1] >= h - dy
            )
        elif scene == "prologue" and name == "top":
            name = "expansion movie frame"
            points = samples(layer, 8, columns=range(dx, w - dx, 8), lines=range(dy, h - dy, 8))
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


def check_regions(scores, minimum):
    """Keep a missing narrow bevel from hiding in a high overall score."""
    if not 0 <= minimum <= 100:
        raise ValueError("The minimum percentage must be between 0 and 100")
    if not scores or any(not total for _, total in scores.values()):
        raise ValueError("Missing artwork samples")
    failed = [
        name for name, (matches, total) in scores.items() if 100 * matches < minimum * total
    ]
    if failed:
        raise ValueError(f"Below {minimum}% in " + ", ".join(failed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", type=Path)
    parser.add_argument("size")
    parser.add_argument("--stock", action="store_true", help="Check an original or fallback mode")
    parser.add_argument(
        "--min-percent", type=int, default=0, help="Require this percentage in each sampled region"
    )
    parser.add_argument("scene", choices=["menu.main", "adventure", "town", "combat", "prologue"])
    parser.add_argument("capture", type=Path)
    args = parser.parse_args()
    try:
        size = frame_size(args.size, args.stock)
        with args.capture.open("rb") as stream:
            pixels = read_ppm(stream, size)
        data = args.game / "Data"
        if args.stock:
            needed = [s for s in LAYOUTS if (s.width, s.height) == size]
            scores = measure_stock(pixels, size, originals(data, needed), args.scene)
        else:
            with (data / (stem(size) + ".h4r")).open("rb") as source:
                scores = measure(pixels, size, source, args.scene)
        if args.scene == "menu.main":
            with (data / "x2.h4r").open("rb") as source:
                scores["menu picture"] = menu_picture(pixels, size, source)
        for label, (matched, total) in scores.items():
            if total:
                print(f"{label}  {matched}/{total} ({matched / total:.1%})")
        check_regions(scores, args.min_percent)
    except (argparse.ArgumentTypeError, OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
