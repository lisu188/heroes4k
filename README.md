# Heroes4K

Heroes4K builds separate Windows copies of **Heroes of Might and Magic IV Complete** with a larger adventure map and five gameplay fixes. It supports even dimensions from **1280×720 to 3840×2160**. You supply an English GOG installation. No game executable, artwork, map or audio is included.

## Play

Close the game before installing. Use Python 3.9 or later with the standard library.

### Windows launcher

Double-click **`Heroes4K.cmd`** in the checkout. Select the directory containing `heroes4.exe`, then choose a size or type one such as `2560x1440`. **Best fit** selects your desktop resolution when supported. **Build and play** checks the original files, creates or verifies the selected copy and launches it. **Build without launching** just prepares the files. **Verify** checks the installed copy without writing anything.

The graphical launcher requires Tk, included in a standard Windows Python installation. You can also run `python launcher.py`. On other platforms it offers **Build copy** and **Verify**.

Use `--launcher` in the command below to install the launcher alongside the game copies. To package just the launcher, run `python tools/package.py build` with a fresh output directory. Put the resulting `Heroes4K.cmd` and `Heroes4K.pyzw` together in the game folder. The package contains only Python source and still needs Python installed. Once built, each game copy runs independently of Python and the launcher.

### Command line

Run these commands in the directory containing `heroes4k.py`.

```powershell
$game = 'C:\Program Files (x86)\GOG Galaxy\Games\HoMM 4 Complete'
py -3 heroes4k.py --game $game --launcher -r 1920x1080 -r 2560x1440 -r 3840x2160
```

On Linux or WSL, use `python3` and the mounted installation path. For example, to build only 4K, the default size, run

```bash
game='/mnt/c/Program Files (x86)/GOG Galaxy/Games/HoMM 4 Complete'
python3 heroes4k.py --game "$game"
```

Launch a copy directly from the game folder. The copies can coexist. Each launches at its own size and loads `Heroes4K.dll` from the game folder. The game keeps its three resolution slots and replaces one with the new size.

| Example | Launch | Original slot used |
|---|---|---|
| 1280×720 | `Heroes4K-1280x720.exe` | 800×600 |
| 1366×768 | `Heroes4K-1366x768.exe` | 1024×768 |
| 1600×900 | `Heroes4K-1600x900.exe` | 1024×768 |
| 1920×1080 | `Heroes4K-1920x1080.exe` | 1280×1024 |
| 2560×1440 | `Heroes4K-2560x1440.exe` | 1280×1024 |
| 3440×1440 | `Heroes4K-3440x1440.exe` | 1280×1024 |
| 3840×2160 | `Heroes4K.exe` | 1280×1024 |

The adventure map expands at the original pixel scale. The right-hand controls and their click targets move together. Fixed pictures, menus, towns and battles use the original layout centered on the wider screen. The runtime and builder use the same screen limits. Custom heights of 1000 through 1022 pixels now fit the middle slot’s four-digit resolution label. Text may look small on a high-density monitor. A 1280-wide build under 1024 pixels tall disables the conflicting stock 1280×1024 entry because several game windows only check the width.

The expansion intro and its subtitles use the same centered layout. On larger screens the main menu draws a dark surround with a bronze edge behind the picture. Upgrading from a copy with black menu margins requires the updated DLL or standalone executable. Rebuild the matching archives as well for the intro change.

Pick a size that your desktop and DirectDraw driver support. Windowed play needs at least 10 spare pixels across and 60 vertically. If either margin is smaller, the game forces fullscreen. A 1920×1080 desktop therefore needs fullscreen for the 1920×1080 build. The campaign editor is unchanged.

If DirectDraw rejects the custom fullscreen size, Heroes4K tries the remaining 16-bit sizes reported by the driver, largest first. For example, the 4K copy may open at 1024×768 or 800×600. Check the selected size in Game Settings. The window and controls follow the accepted size.

If every switch fails, Heroes4K checks whether the current 15- or 16-bit RGB display already matches an enabled size. It can keep playing at that size without another mode switch. If the driver cannot report a compatible mode, the game can still be clipped. Try a smaller build and check the GOG display setup.

If DirectDraw initialization, access to the game window or creation of the first drawing surface fails, the mod exits during startup. When window clipping is unavailable, the game uses its existing path for drawing without a clipper. A failed pixel-format query no longer supplies stale color information.

## DLL and standalone builds

The default game copies use [Windows load-time linking](https://learn.microsoft.com/en-us/windows/win32/dlls/using-load-time-dynamic-linking). The builder creates one shared, 32-bit **`Heroes4K.dll`** with the gameplay and display routines. Only the new game copies import it. Keep the DLL beside those executables. The original `heroes4.exe` stays unchanged, and the mod uses the existing DirectDraw driver. There is no separate injector or launcher process required during play.

For a copy with the same code built in, clear **Load Heroes4K.dll at startup** in the launcher or add `--standalone` on the command line. This produces `Heroes4K-Standalone.exe` at 4K or, for example, `Heroes4K-1920x1080-Standalone.exe` at 1080p. Both variants of a size use the same local resource archive and save folder. Add `--standalone` to `--verify` to check that variant.

### Upgrade or roll back

**If you built from PRs #18 through #21, rebuild before playing.** Those versions can exit just before the main menu on a padded screen. The affected DLLs have SHA-256 prefixes `0ea3511f` and `656467b2`. The corrected DLL starts with `1bea3d8d`. Standalone builds contain the menu code in the executable and also need rebuilding. Replace any packaged launcher that still generates the affected versions.

Close the game and move the previous **generated** executables, DLL, launcher, readme, license and corresponding `Data/Heroes4K*.h4r` files together to a backup folder. Keep the original game files, personal modifications, saves and scores in place. Build all the sizes you use with one version of the builder, then repeat the command with `--verify`. The fullscreen fallback uses two new DLL exports. An older DLL with only 20 exports cannot start a copy that needs 22. To roll back, move the newer generated files aside and restore the complete previous set.

### Older DirectDraw drivers

The standard build uses DirectDraw 7, as the GOG game does. On systems without [DirectDrawCreateEx](https://learn.microsoft.com/en-us/windows/win32/api/ddraw/nf-ddraw-directdrawcreateex), select **Use DirectDraw 4 (legacy)** or add `--directdraw4` on the command line. Leave the option selected when verifying that copy.

For example, `py -3 heroes4k.py --game $game --directdraw4` builds **`Heroes4K-DDraw4.exe`** with the same DLL and 4K archive. This copy uses the older DirectDraw factory, then requests the version 4 interface. The option works with any supported resolution and with `--standalone`. Run the builder on a system with Python 3.9 or newer. An older Windows installation may still lack suitable display modes or other game dependencies.

## Keep your original game

* `--dry-run` builds in memory and checks for conflicts. `--verify` reads back all requested files and compares them with a fresh build. Repeat the same `-r` flags and include `--launcher` to verify the two launcher files too.
* Each executable needs its matching file in `Data`, for example `Data/Heroes4K.h4r`. The builder verifies the local assets and will not replace a different file. Move older mod files aside before rebuilding. Keep generated files private.
* Start `heroes4.exe` to play the original. The mod uses `h4ksv` for saves and `Data/h4k_scores.dat` for scores. Other preferences, including fullscreen, are shared. Back up saves before experimenting. Already-applied map actions and previously credited income cannot be reconstructed.
* To uninstall, remove only the generated executables, matching `Data/Heroes4K*.h4r` files, `Heroes4K-Readme.txt` and `Heroes4K-LICENSE.txt`. Remove `Heroes4K.dll` when no linked copies remain. If installed, the `Heroes4K.cmd` and `Heroes4K.pyzw` pair can also be removed. Preserve the save folder and scores.

The supported build is English GOG Complete, Winds of War 3.0WoW, GOG build `57915408093044786`. Its `heroes4.exe` SHA-256 is `b7c2f6caeeba640b1c5f1d812b172938bb4dd4ec62e34ec93ad827bd1ffaec87`. The builder also checks `Readme.txt`, `Data/text.h4r` and the specific screen resources it reads from `heroes4.h4r`, `updates.h4r` and `x2.h4r`. Other languages, combined mods and mixed-version multiplayer are untested.

## Fixes

| Problem | Behavior in Heroes4K |
|---|---|
| Pending morale or luck decreases could become bonuses on reload | Restores the decrease sign while preserving zero and large increases. |
| A dwelling population decrease could add over 65,000 units on reload | Reconstructs the signed change from the action type and stored word. |
| Idle days shortened a standalone Tavern's cooldown | Starts a seven-day wait on hire. Unused days no longer accrue. |
| Town initialization built a disabled Prison | Honors the allowed flag and keeps explicitly prebuilt Prisons. |
| Kingdom Overview omitted income from units in town | Includes occupants in the total and town subtotal. The computer's difficulty adjustment uses the same forecast. Base income is still paid once. |

The local overlay also corrects the Ankh of Life bonus, Grandmaster Melee defense divisor, Undead Transformer results and Sanctuary duration and shared recast timer. A separate `Heroes4K-Readme.txt` clarifies Sanctuary and the boundary between Hundreds and Host. The corrections describe the existing combat rules.

## Validation and references

The DLL build with `--directdraw4` reached the 3840×2160 fullscreen menu, adventure map, Kingdom Overview, town, recruitment and combat on Windows 98 SE under QEMU. The test also saved and reloaded a scenario. Gameplay with the GOG display wrapper on modern Windows still needs verification.

A second Windows test confirmed the centered expansion intro and the fallback from 1366×768 to 1280×1024. It exposed an incorrect lookup in the padded menu. The correction passes the independent menu test and is awaiting a Windows replay.

See [validation](VALIDATION.md) for tests and limitations. The optional [frame check](VALIDATION.md#compare-a-private-frame) compares the menu picture, borders, buttons and game panels against local artwork without uploading the capture. Use the actual display size and add `--stock` after a fallback to an original resolution.

The DLL and standalone build use [Clash4K’s C++ geometry](src/shared/ORIGIN.md) for mode validation and centering. The builder includes its [MIT notice](src/shared/LICENSE) in `Heroes4K-LICENSE.txt`. Builds use the local source copy.

The separate-copy approach follows [Pharaoh HD](https://github.com/lisu188/pharaoh-hd). [Verok's HD mod](https://heroes3wog.net/heroes-of-might-and-magic-iv-hd-resolution-mod-by-verok/) and [HoMM4Recomp's research](https://github.com/GameRecomp/HoMM4Recomp/blob/main/docs/RESEARCH.md) informed the screen classes, layer formats and centering. The [Equilibris change log](https://heroes3wog.net/heroes-4-equilibris-mod-hd-beta-release/) provided leads for the gameplay investigation. Heroes4K needs none of those projects at runtime.
