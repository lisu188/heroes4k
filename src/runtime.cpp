// Runtime code shared by the standalone copy and the 32-bit Windows DLL.
// This file has no game addresses, Win32 headers or CRT dependencies.
#include "layout.h"

namespace {
struct Draw;
struct Clipper;
struct DisplayMode;
using Result = int;
using Create = Result(__attribute__((stdcall)) *)(void *, Draw **, void *);
using Query = Result(__attribute__((stdcall)) *)(Draw *, const void *, void **);
using RefCount = unsigned(__attribute__((stdcall)) *)(Draw *);

struct Interface {
    Query query;
    RefCount add_ref, release;
    void *compact;
    Result (__attribute__((stdcall)) *create_clipper)(Draw *, unsigned, Clipper **, void *);
    void *before_get_mode[7];
    Result (__attribute__((stdcall)) *get_mode)(Draw *, DisplayMode *);
    void *before_set_mode[8];
    Result (__attribute__((stdcall)) *set_mode)(Draw *, unsigned, unsigned, unsigned,
                                                 unsigned, unsigned);
};

struct Draw {
    const Interface *methods;
};

struct Mode {
    unsigned short width, height;
    unsigned char available, padding;
};

struct ClipperMethods {
    void *query, *add_ref;
    unsigned (__attribute__((stdcall)) *release)(Clipper *);
    void *other[5];
    Result (__attribute__((stdcall)) *attach)(Clipper *, unsigned, void *);
};
struct Clipper {
    const ClipperMethods *methods;
};

struct PixelFormat {
    unsigned size, flags, four_cc, bits, masks[4];
};
// The 32-bit DDSURFACEDESC2 used by DirectDraw 4 and 7.
struct DisplayMode {
    unsigned size, flags, height, width, surface_fields[14];
    PixelFormat format;
    unsigned caps_and_texture[5];
};
struct Surface;
struct SurfaceMethods {
    void *other[21];
    Result (__attribute__((stdcall)) *get_format)(Surface *, PixelFormat *);
};
struct Surface {
    const SurfaceMethods *methods;
};

// The game's case-insensitive layer lookup reads the string pointer at
// offset four. It borrows the key only for the duration of the search.
struct LayerKey {
    unsigned reserved;
    const char *text;
};
using FindLayer = void *(__attribute__((thiscall)) *)(void *, const LayerKey *);
using Allocate = void *(*)(unsigned);
using LayerWindow = void *(__attribute__((thiscall)) *)(void *, void *, int, int, void *, int);
static_assert(__builtin_offsetof(LayerKey, text) == 4);
static_assert(__builtin_offsetof(Interface, create_clipper) == 0x10);
static_assert(__builtin_offsetof(Interface, get_mode) == 0x30);
static_assert(__builtin_offsetof(Interface, set_mode) == 0x54);
static_assert(__builtin_offsetof(DisplayMode, format) == 0x48);
static_assert(sizeof(DisplayMode) == 124);
static_assert(sizeof(Mode) == 6);
static_assert(__builtin_offsetof(ClipperMethods, attach) == 0x20);
static_assert(__builtin_offsetof(SurfaceMethods, get_format) == 0x54);
static_assert(sizeof(PixelFormat) == 32);
} // namespace

// The DirectDraw 4 profile asks the original DirectDraw interface for the
// newer surface and display-mode ABI. Release only the temporary reference.
// The caller supplies the version-specific interface ID and factory.
extern "C" Result h4_draw4(Create factory, void **output, const void *iid) {
    *output = nullptr;
    Draw *first = nullptr;
    Result status = factory(nullptr, &first, nullptr);
    if (status < 0 || !first)
        return status;
    status = first->methods->query(first, iid, output);
    first->methods->release(first);
    if (status < 0)
        *output = nullptr;
    return status;
}

// On rejection of the custom fullscreen mode, try the remaining stock
// slots in descending size. Only the custom slot is enabled by the builder.
// The game's DirectDraw enumerator marks each available 16-bit stock slot.
extern "C" const Mode *h4_fallback(Draw *draw, const Mode *modes, unsigned requested) {
    for (int i = 2; i >= 0; --i) {
        const Mode &mode = modes[i];
        if (!mode.available || !mode.width || !mode.height || mode.width == requested)
            continue;
        if (draw->methods->set_mode(draw, mode.width, mode.height, 16, 0, 0) >= 0)
            return &mode;
    }

    // A driver can reject every switch while the previous fullscreen mode
    // is still usable. Ask DirectDraw what is active before sizing the client.
    DisplayMode current{};
    current.size = sizeof(current);
    constexpr unsigned required = 0x1006; // DDSD_PIXELFORMAT | DDSD_WIDTH | DDSD_HEIGHT
    constexpr unsigned rgb = 0x40;        // DDPF_RGB
    if (draw->methods->get_mode(draw, &current) != 0 ||
        (current.flags & required) != required || current.format.size != sizeof(PixelFormat) ||
        !(current.format.flags & rgb) || (current.format.bits != 15 && current.format.bits != 16))
        return nullptr;
    for (int i = 0; i < 3; ++i) {
        const Mode &mode = modes[i];
        if (mode.available && mode.width && mode.height && mode.width == current.width &&
            mode.height == current.height)
            return &mode;
    }
    return nullptr;
}

// The original rendering and cleanup paths already support a null clipper.
// Publish a window clipper only after both operations succeeded.
extern "C" Clipper *h4_clipper(Draw *draw, void *window) {
    Clipper *clipper = nullptr;
    if (draw->methods->create_clipper(draw, 0, &clipper, nullptr) < 0 || !clipper)
        return nullptr;
    if (clipper->methods->attach(clipper, 0, window) < 0) {
        clipper->methods->release(clipper);
        return nullptr;
    }
    return clipper;
}

// The original callers read the bit depth even when GetPixelFormat fails.
// A zero depth selects the existing fallback without consuming stale masks.
extern "C" Result h4_format(Surface *surface, PixelFormat *format) {
    const Result status = surface->methods->get_format(surface, format);
    if (status < 0)
        format->bits = 0;
    return status;
}

// Return the displacement in the two integer return registers on i386.
extern "C" unsigned long long h4_center(const int *screen, const int *config) {
    const auto offset = heroes::origin({screen[0], screen[1]}, config[0],
                                       {config[1], config[2]});
    return (static_cast<unsigned long long>(offset.y) << 32) |
           static_cast<unsigned>(offset.x);
}

// Attach the existing overlay layer before the menu picture. The parent
// owns the new child, just as it owns the game's bitmap and button windows.
extern "C" void h4_menu_background(void *parent, void *layout, const char *name,
                                   FindLayer find, Allocate allocate, LayerWindow attach) {
    if (!layout)
        return;
    const LayerKey key{0, name};
    void *layer = find(layout, &key);
    if (!layer)
        return;
    constexpr unsigned window_bytes = 0xc8;
    if (void *window = allocate(window_bytes))
        attach(window, layer, 0, 0, parent, 1);
}

// Saves contain the low byte or word of magnitude times direction.
// Sign extension would also turn large increases into decreases.
extern "C" int h4_restore(int raw, int direction, int modulus) {
    return raw && direction < 0 ? raw - modulus : raw;
}

// Reset stale idle counters even when loading a game saved before this fix.
extern "C" void h4_tavern(unsigned char *taken, unsigned *days, int hire) {
    if (hire) {
        *taken = 1;
        *days = 0;
    } else if (!*taken) {
        *days = 0;
    } else if (++*days >= 7) {
        *taken = 0;
        *days = 0;
    }
}

extern "C" unsigned h4_prison(unsigned built, unsigned allowed) {
    constexpr unsigned prison = 1u << 8;
    return built | (allowed & prison);
}

namespace {
// Only the two virtual methods used by the game's income calculation.
// The count interface is the secondary base at offset eight.
struct Count;
struct Unit;
struct CountMethods {
    void *other[16];
    int (__attribute__((thiscall)) *count)(Count *);
};
struct UnitMethods {
    void *other[24];
    void (__attribute__((thiscall)) *income)(Unit *, int, int *);
};
struct Count {
    const CountMethods *methods;
};
struct Unit {
    const UnitMethods *methods;
    unsigned reserved;
    Count quantity;
};
static_assert(__builtin_offsetof(Unit, quantity) == 8);
static_assert(__builtin_offsetof(CountMethods, count) == 0x40);
static_assert(__builtin_offsetof(UnitMethods, income) == 0x60);
} // namespace

extern "C" void h4_occupants(Unit *const *slots, int day, int *resources) {
    for (int i = 0; i < 7; ++i) {
        Unit *unit = slots[i];
        if (unit && unit->quantity.methods->count(&unit->quantity))
            unit->methods->income(unit, day, resources);
    }
}
