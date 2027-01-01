"""Build the adventure frame and fixed-screen mattes from local artwork."""

from .layers import decode_layout, encode_layout
from .modes import layout_for, LAYOUTS
from .panels import matte, sidebar
from .patch import verify
from .resources import directory, member

# Preserve the actual spelling in x2.h4r, including the lowercase 800 name.
EXPANSION_PROLOGUES = {
    800: "dialog.win_lose.gs_Prologue_x800",
    1024: "Dialog.win_lose.gs_Prologue_x1024",
    1280: "Dialog.win_lose.gs_Prologue_x1280",
}

# Hash only the layouts used. Do not copy or unpack the large game archives.
DIGESTS = {
    "adventure.0800": "4d00b61ba5f68ab93f058884b441e9ee58eca44a7d3f0604f9f4d4523e13c10f",
    "menu.main.0800": "7c421aaf7e181cd680510e8b5302fc6c65f8763b128948f4099a6d226a3041c4",
    "combat.0800": "209d4dd580b00cea99f4df6961dd2bacda8c6e412cea78616f77a6c77281d219",
    "town.0800": "865b517ba38f31d5c08f797a70ff314214453271ca1312304247e5d6889b4195",
    "dialog.win_lose.Logo_800": "1c6d005a6d43fb4f32b25e7092f0076e8e43ba886dd2195b0960f9d7367558e6",
    "dialog.win_lose.Prologue_800": "567530d19824faec3f086c1a70e0974cf78465c81f27b3274ad360e25b7fd608",
    "adventure.1024": "554e5f1787f4b471cc65f3279c8c965db0dce263dc1361dda00f71ade763c92c",
    "menu.main.1024": "12a7eced56ef734cbbe5c137b0c0e3267daf54a1019a650e2dd01e7e0ed9f6d4",
    "combat.1024": "4dbac7ed6dddee3db6e39e4a21b7cac2199699c22012aa89555a4d24fa19c591",
    "town.1024": "f6deb7930ed8394c8959e150381ad6dc20e4682bbc7682cf61693dcf36ebb7f0",
    "dialog.win_lose.Logo_1024": "352bbbdc256ba8cc069cda6ca3c5cb0450609bac51b59889b6606b3da19863f3",
    "dialog.win_lose.Prologue_1024": "fa6794498d0788a6f4bc5de3ec13dfa0233ac3f45245fc81ba87684a32944a22",
    "dialog.win_lose.Epilogue_1024": "b3a9084cc90b1d9a5661023c65c4cd6db6ce57b09e988cf2a9002479db9ece2e",
    "adventure.1280": "1a9c577cab96383573e04ec4fb362147d015b1ce7e9f51c67f7eace887bb0b96",
    "menu.main.1280": "d30dc5600fb0ca75dbe795c879cfb266f0588e2f67cce2c54f0d5d0540135da0",
    "combat.1280": "ffc324724237a65fc191e5c937f6c3650fe2c6d04d3440b8a09ba3dba554360a",
    "town.1280": "ef489b0a59989080edf0ddf97cd5177c392fc18ff1245ef2b891312cc2e3657c",
    "dialog.win_lose.Logo_1280": "393fb9834acdcd9d42aefe3de23e6812a00c66daaccbb0af3825333ad0045aac",
    "dialog.win_lose.Prologue_1280": "8f50a8c29b9ae12494e40eb4028ccec0178308884061b3bd6b6539d6c1c4172a",
    "dialog.win_lose.Epilogue_1280": "95bfaa7cddf6377ae2b7be7ba54fbbb3c137d2896c67b8d7e9cbadb3a7d59552",
    # The 800 frame in storm.h4r has an extra layer. Use the actual x2 version.
    EXPANSION_PROLOGUES[800]: "1dc2150ef3024d1497cb5ff871ae8edc29b2863649cc17fa2f9a6a3b70233b31",
    EXPANSION_PROLOGUES[1024]: "a0a35cbad694d7ead96de622b2783fd635cca1ab787853d550d0d560a523d670",
    EXPANSION_PROLOGUES[1280]: "f5cd2241936f911ffcc7d8d47822856563bbaf4cc429986d57afd60737f1c1cc",
}


def source_archive(name):
    if name.startswith("adventure."):
        return "updates.h4r"
    if name in EXPANSION_PROLOGUES.values():
        return "x2.h4r"
    return "heroes4.h4r"


def originals(data_dir, needed=LAYOUTS):
    layouts = {}
    for filename in ("heroes4.h4r", "updates.h4r", "x2.h4r"):
        with (data_dir / filename).open("rb", buffering=512 * 1024) as src:
            index = directory(src)
            for name, digest in DIGESTS.items():
                if not any(layout.matches(name) for layout in needed):
                    continue
                if source_archive(name) != filename:
                    continue
                key = f"layers.{name}.h4d"
                data = member(src, index, key)
                verify(data, digest, f"{filename}/{key}")
                layouts[key] = data
    return layouts


def repeat(strip, size):
    """Continue an interior strip without stretching corner ornaments."""
    return (strip * (size // len(strip) + 1))[:size]


def wider(layer, extra):
    x, y, right, bottom = layer.box
    split = (right - x) // 2

    def insert(row, pos):
        if row is None:
            return None
        strip = row[max(0, pos - 32) : pos]
        return row[:pos] + repeat(strip, extra) + row[pos:]

    def lines():
        for left, pixels, alpha in layer.rows():
            pos = split - left
            if pos <= 0:
                yield left + extra, pixels, alpha
            elif pos >= len(pixels):
                yield left, pixels, alpha
            else:
                yield left, insert(pixels, pos), insert(alpha, pos)

    layer.replace((x, y, right + extra, bottom), lines())


def taller(layer, extra):
    x, y, right, bottom = layer.box
    rows = list(layer.rows())
    if layer.name == "Right":
        # All instruments and their click targets stay together. The
        # background of the sidebar extends equally above and below them.
        pad = extra // 2
        extra_rows = sidebar(layer, rows, right - x, pad)
        rows = extra_rows + rows + extra_rows
    else:
        split = len(rows) // 2
        rows[split:split] = repeat(rows[split - 32 : split], extra)
    layer.replace((x, y, right, bottom + extra), rows)


def adventure(layers, dx, dy, base_w=1280):
    for layer in layers:
        name = layer.name.title()
        if name in ("Top", "Top_Border", "Bottom", "Bottom_Border"):
            wider(layer, dx)
            if name.startswith("Bottom"):
                layer.move(0, dy)
        elif name in ("Left", "Left_Border", "Right", "Right_Border"):
            taller(layer, dy)
            if name.startswith("Right"):
                layer.move(dx, 0)
        elif base_w == 800 and layer.box[0] < 499:
            # In the smallest class resources run along the lower map
            # border, to the left of the sidebar that starts at x=499.
            layer.move(dx, dy)
        else:
            layer.move(dx, dy // 2)


def surround(layer, dx, dy, base_w=1280, base_h=1024):
    """Keep the original picture intact with an opaque matte outside it."""
    x0, y0, x1, y1 = layer.box
    rows = list(layer.rows())
    if layer.mode == 0:
        # These opaque layers reserve palette index zero.
        if any(0 in pixels for _, pixels, _ in rows):
            raise ValueError(f"Unexpected transparent index in {layer.name}")
        layer.mode = 1
    pad_x, pad_y = dx // 2, dy // 2
    width, height = base_w + dx, base_h + dy
    border = matte(layer, rows, width, pad_x)
    clear = bytes(base_w)
    full = b"\x0f" * width

    def lines():
        for y in range(height):
            if y < pad_y or y >= pad_y + base_h:
                yield 0, border(y, max(pad_y - y, y - pad_y - base_h + 1)), full
                continue
            row = border(y)
            row[pad_x : pad_x + base_w] = clear
            opacity = None
            if layer.mode == 4:
                opacity = bytearray(full[:pad_x] + clear + full[:pad_x])
            if y0 <= y < y1:
                left, pixels, alpha = rows[y - y0]
                start = x0 + left
                row[start : start + len(pixels)] = pixels
                if opacity is not None:
                    opacity[start : start + len(pixels)] = alpha
            yield 0, row, opacity

    layer.replace((0, 0, width, height), lines())


def reshape(key, original, width, height):
    layout = layout_for(width, height)
    if not layout.matches(key):
        raise ValueError(f"Wrong layout for {width}x{height}: {key}")
    dx, dy = width - layout.width, height - layout.height
    if not dx and not dy:
        return original
    layers = decode_layout(original)
    if key.startswith("layers.adventure."):
        adventure(layers, dx, dy, layout.width)
    else:
        if ".gs_Prologue_x" in key:
            background = "Top"
        elif key.startswith("layers.dialog.win_lose."):
            background = "Bottom"
        else:
            background = "Background"
        for layer in layers:
            layer.move(dx // 2, dy // 2)
            if layer.name == background:
                surround(layer, dx, dy, layout.width, layout.height)
    return encode_layout(layers)
