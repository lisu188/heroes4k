# Shared display geometry

The source of `hd_geometry.h` and its [MIT notice](LICENSE) is [lisu188/clash-4k](https://github.com/lisu188/clash-4k), files `src/hd_geometry.h` and `LICENSE`. These copies match the published [header](https://github.com/lisu188/clash-4k/blob/c33d581a90f3cbacf3eabddde18dc3e7b19cbfbf/src/hd_geometry.h) and [license](https://github.com/lisu188/clash-4k/blob/c33d581a90f3cbacf3eabddde18dc3e7b19cbfbf/LICENSE) at commit `c33d581a90f3cbacf3eabddde18dc3e7b19cbfbf`. The files have the following SHA-256 digests with LF endings.

| File | SHA-256 |
|---|---|
| hd_geometry.h | `6e483479b1592c366e4bcb703abdb8580217bb13289a9c10d195359011b5f796` |
| LICENSE | `5089a9f37b290a1bd4c357261d6ad4e6486c61fb683bde0e3670d5524c81d3bc` |

Both builds compile the same header. Heroes IV supplies its own mode limits and the original skin size. The game already handles vertical positioning in towns, so the picture adapter uses only the horizontal displacement there. Heroes IV’s RGB565 layers and archive bounds stay in the Heroes4K builder.

To update the copy, verify the upstream revision and notice, update the header digest in `tests/test_geometry.py`, regenerate the runtime with `python3 tools/assemble.py` and run the [validation suite](../../VALIDATION.md).
