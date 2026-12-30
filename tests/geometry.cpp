// Compare the runtime against the pre-C++ offset calculation for every
// supported pair, both stock fallbacks and neighboring invalid sizes.
#include "../src/layout.h"

#include <cassert>
#include <cstdio>

int main() {
    int accepted = 0;
    for (int w = 798; w <= 3842; ++w) {
        for (int h = 598; h <= 2162; ++h) {
            const hd::Size screen{w, h};
            const bool valid = w >= 1280 && w <= 3840 && h >= 720 && h <= 2160 &&
                               w % 2 == 0 && h % 2 == 0;
            assert(heroes::supported(screen) == valid);
            const hd::Size skin = h < 768 ? hd::Size{800, 600} :
                                  h < 1024 ? hd::Size{1024, 768} : hd::Size{1280, 1024};
            const auto o = heroes::origin(screen, w, skin);
            if (!valid) {
                assert(o.x == 0 && o.y == 0);
                continue;
            }
            ++accepted;
            assert(o.x == (w - skin.width) / 2 && o.y == (h - skin.height) / 2);
            assert(o.x >= 0 && o.x + skin.width <= w);
            assert(o.y >= 0 && o.y + skin.height <= h);
        }
    }
    assert(accepted == 923601);
    const hd::Size stock[] = {{800, 600}, {1024, 768}, {1280, 1024}};
    for (const auto size : stock) {
        const auto o = heroes::origin(size, 3840, {800, 600});
        assert(o.x == 0 && o.y == 0);
    }
    const auto bad = heroes::origin({1280, 720}, 1280, {1280, 1024});
    assert(bad.x == 0 && bad.y == 0);
    hd::Point p{5, 6};
    assert(!hd::center({1280, 720}, {0, 600}, p));
    assert(!hd::center({1280, 720}, {1281, 600}, p));
    assert(p.x == 5 && p.y == 6);
    assert(hd::center({1281, 721}, {800, 600}, p));
    assert(p.x == 240 && p.y == 60);

    // Check exactly the skins selected by the Python builder as well.
    int w, h, sw, sh;
    while (std::scanf("%d%d%d%d", &w, &h, &sw, &sh) == 4) {
        const auto o = heroes::origin({w, h}, w, {sw, sh});
        std::printf("%d %d %d\n", heroes::supported({w, h}), o.x, o.y);
    }
}
