#ifndef HEROES4K_LAYOUT_H
#define HEROES4K_LAYOUT_H

#include "shared/hd_geometry.h"

namespace heroes {

constexpr bool supported(hd::Size screen) noexcept {
    return hd::supported(screen, {1280, 720}, {3840, 2160}, true);
}

// The game's mode dispatch identifies a screen by width. Other slots
// retain their original coordinates, including when switching mid-game.
constexpr hd::Point origin(hd::Size screen, int selected, hd::Size skin) noexcept {
    hd::Point offset{};
    if (screen.width == selected && supported(screen))
        hd::center(screen, skin, offset);
    return offset;
}

} // namespace heroes

#endif
