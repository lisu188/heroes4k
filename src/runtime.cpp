// Runtime code shared by the standalone copy and the 32-bit Windows DLL.
// This file has no game addresses, Win32 headers or CRT dependencies.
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
