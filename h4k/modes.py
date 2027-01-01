"""Choose the largest original layout that fits the requested screen."""

from typing import NamedTuple


class Layout(NamedTuple):
    slot: int
    width: int
    height: int

    def matches(self, name):
        key = name.removesuffix(".h4d")
        return key.endswith((f".{self.width:04}", f"_{self.width}", f"_x{self.width}"))


LAYOUTS = (Layout(0, 800, 600), Layout(1, 1024, 768), Layout(2, 1280, 1024))
MAX_SIZE = (3840, 2160)


def layout_for(width, height):
    if not (1280 <= width <= MAX_SIZE[0] and 720 <= height <= MAX_SIZE[1]):
        raise ValueError("This layout needs 1280x720 through 3840x2160")
    if width % 2 or height % 2:
        raise ValueError("Width and height must be even")
    return next(layout for layout in reversed(LAYOUTS) if layout.height <= height)
