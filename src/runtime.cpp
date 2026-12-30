// Runtime code shared by the standalone copy and the 32-bit Windows DLL.
// This file has no game addresses, Win32 headers or CRT dependencies.
#include "layout.h"

namespace {
struct Draw;
using Result = int;
using Create = Result(__attribute__((stdcall)) *)(void *, Draw **, void *);
using Query = Result(__attribute__((stdcall)) *)(Draw *, const void *, void **);
using RefCount = unsigned(__attribute__((stdcall)) *)(Draw *);

struct Interface {
    Query query;
    RefCount add_ref, release;
};

struct Draw {
    const Interface *methods;
};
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

// Return the displacement in the two integer return registers on i386.
extern "C" unsigned long long h4_center(const int *screen, const int *config) {
    const auto offset = heroes::origin({screen[0], screen[1]}, config[0],
                                       {config[1], config[2]});
    return (static_cast<unsigned long long>(offset.y) << 32) |
           static_cast<unsigned>(offset.x);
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
