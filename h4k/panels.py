"""Small, non-interactive extensions for the adventure sidebar and fixed screens."""

import struct


def inks(layer, rows, colors):
    """Make room for new BGR colors without altering any original RGB565 pixel.

    The game stores up to 256 RGB888 palette entries and displays 16-bit
    pixels. Several colors in each full palette produce exactly the same
    screen pixel. Reuse those slots, keeping index zero reserved.
    """
    palette = bytearray(layer.palette)
    count = len(palette) // 3
    slots = list(range(count, min(256, count + len(colors))))
    palette.extend(bytes(len(slots) * 3))
    remap = bytearray(range(256))
    seen = {}
    for i, (b, g, r) in enumerate(struct.iter_unpack("BBB", layer.palette)):
        if len(slots) == len(colors):
            break
        if not i:
            continue
        key = (r >> 3, g >> 2, b >> 3)
        if key in seen:
            slots.append(i)
            remap[i] = seen[key]
        else:
            seen[key] = i
    if len(slots) != len(colors):
        raise ValueError(f"No spare palette entries in {layer.name}")
    if any(n < count for n in slots):
        for i, (left, row, alpha) in enumerate(rows):
            rows[i] = left, row.translate(remap), alpha
    for index, rgb in zip(slots, colors):
        palette[3 * index : 3 * index + 3] = bytes(reversed(rgb))
    layer.palette = bytes(palette)
    return slots


def sidebar(layer, original, width, height):
    """An inset bronze frame, with a compass rose where there is room."""
    if not height:
        return []
    black, base, grain, edge, rim, gold, light = inks(
        layer,
        original,
        (
            (8, 12, 16),
            (16, 28, 32),
            (24, 36, 40),
            (69, 43, 24),
            (134, 73, 24),
            (197, 129, 51),
            (252, 203, 111),
        ),
    )
    trim = bytes([black, edge, rim, gold, rim, edge, black, base, grain, rim, base])
    rows = []
    for y in range(height):
        line = bytearray([base]) * width
        depth = min(y, height - 1 - y)
        if depth < len(trim):
            line[:] = bytes([trim[depth]]) * width
        else:
            # Fine diagonal tooling. Keep repeating marks subdued so they
            # don't compete with the gold controls on the real panel.
            for start in ((y % 24), (-y % 24)):
                line[start::24] = bytes([grain]) * len(line[start::24])
        border = trim[: min(depth, len(trim))]
        if border:
            line[: len(border)] = border
            line[-len(border) :] = border[::-1]
        rows.append(line)

    r = min(90, height // 3, width // 3)
    if r >= 24:
        # Draw on one quadrant and mirror around the two half-pixel axes.
        for y in range(r + 1):
            for x in range(r + 1):
                d = x * x + y * y
                a, b = max(x, y), min(x, y)
                ink = None
                if d <= (r - 3) ** 2:
                    ink = edge if a + b < r else grain
                if abs(d - (r - 3) ** 2) <= r:
                    ink = rim
                if abs(d - r * r) <= r:
                    ink = gold
                if a * 2 - b < r // 2 and a + b < r:
                    ink = rim if x < y else gold
                if a + 4 * b < r:
                    ink = gold if x < y else rim
                if x + y < r // 7:
                    ink = light
                if ink is not None:
                    for yy in (height // 2 + y, (height - 1) // 2 - y):
                        rows[yy][width // 2 + x] = rows[yy][(width - 1) // 2 - x] = ink
    return [(0, bytes(row), None) for row in rows]


def matte(layer, rows, width, pad_x):
    """Dark field with a thin bronze bevel around the centered picture."""
    shadow, field, grain, bronze, light = inks(
        layer, rows, ((4, 6, 8), (16, 24, 32), (16, 28, 32), (88, 55, 33), (166, 112, 62))
    )
    edge = bytes([shadow, light, bronze, shadow, bronze, shadow])
    # A small woven tile avoids a flat fill. Build it once per screen.
    tiles = []
    for y in range(32):
        tile = bytearray([field] * 32)
        tile[y] = tile[31 - y] = grain
        tiles.append((tile * (width // 32 + 1))[:width])

    def scanline(y, distance=0):
        line = tiles[y % len(tiles)].copy()
        if distance >= len(edge):
            return line
        if distance:
            line[pad_x : width - pad_x] = bytes([edge[distance]]) * (width - 2 * pad_x)
        for i in range(1, min(len(edge), pad_x + 1)):
            line[pad_x - i] = line[width - pad_x + i - 1] = edge[max(i, distance)]
        return line

    return scanline
