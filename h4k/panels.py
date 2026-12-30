"""Small, non-interactive extensions for the adventure sidebar and fixed screens."""

import struct


def inks(layer, colors):
    """Use the nearest nontransparent entries in a BGR palette."""
    palette = list(struct.iter_unpack("BBB", layer.palette))
    for rgb in colors:
        color = rgb[::-1]
        if len(palette) < 256 and color not in palette[1:]:
            layer.palette += bytes(color)
            palette.append(color)

        def distance(index):
            return sum((c - p) ** 2 for c, p in zip(color, palette[index]))

        yield min(range(1, len(palette)), key=distance)


def sidebar(layer, width, height):
    """An inset bronze frame, with a compass rose where there is room."""
    if not height:
        return []
    black, base, grain, edge, rim, gold, light = inks(
        layer,
        (
            (22, 12, 9),
            (50, 26, 13),
            (65, 34, 16),
            (90, 43, 16),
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


def matte(layer, width, pad_x):
    """Quiet background and narrow bevel immediately around a fixed picture."""
    shadow, field, bronze, light = inks(
        layer, ((5, 6, 8), (17, 15, 15), (88, 55, 33), (166, 112, 62))
    )
    edge = bytes([shadow, light, bronze, shadow, bronze, shadow])
    outer = bytes([field]) * width

    def scanline(distance):
        middle = width - 2 * pad_x
        color = edge[distance] if distance else shadow
        side = bytes(
            edge[max(i, distance)] if i < len(edge) else field for i in range(pad_x, 0, -1)
        )
        return side + bytes([color]) * middle + side[::-1]

    frame = [scanline(y) for y in range(len(edge))]
    return lambda distance: frame[distance] if distance < len(frame) else outer
