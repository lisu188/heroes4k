# Validation

Run from the checkout. The installer uses only the Python standard library. The game-backed checks below read a matching installation and leave all generated game files in memory.

```bash
game='/mnt/c/Program Files (x86)/GOG Galaxy/Games/HoMM 4 Complete'
python3 -B -m unittest -v
python3 -B -m tests.installation "$game"
python3 -B -m tests.display "$game"
python3 -B -m tests.engine "$game"
```

The first command includes 35 checks for the archive reader, palettes, packed alpha, controls, frame measurements, fail-closed installation, rollback, output conflicts, reproducible assembly, launcher and zipapp. Regenerate `h4k/hooks.py` with `python3 tools/assemble.py` after changing any runtime source under `src/`. This step uses freestanding 32-bit C++17 and GNU binutils with ELF i386 and i386pe support. The committed payload was built with g++ 13.3 and binutils 2.42. No 32-bit C++ runtime is needed. The assembly test skips if those tools are unavailable.

The second command checks the exact set of changed help fields and verifies the original table indices. It builds 1280×720, 1280×766, 1280×768, 1280×1022, 1280×1024, 1366×768, 1600×900, 1600×1000, 1920×1080, 2560×1440, 3440×1440, 3840×720, 1280×2160, 3838×2158 and 3840×2160. It also compares the standalone builds at 720p and 4K with their DLL counterparts. It reopens every generated archive and checks screen bounds, control images, position changes, resolution captions, section permissions, checksums and the original executable hash. On extended backgrounds and the sidebar, it compares every original image span after conversion to RGB565, including alpha where present. The frame uses spare palette slots or duplicates of existing 16-bit colors. Index zero remains reserved.

The last two commands require Linux, GNU binutils and `qemu-system-i386`. A headless, silent 32 MiB diskless guest executes the original game routines, the DLL-linked copy and the standalone build at their game addresses. The display checks also run the archive loader and verify the overlay comes before the original optional archive. Tests supply minimal objects, stream operations and window callbacks. The display checks cover failed DirectDraw initialization, a missing primary surface, missing color masks, selection in Game Settings and both mode-change paths, including the dimensions passed to DirectDraw and to the game windows. They also check offsets and town scaling in the original modes that remain available. No game assets go into the repository.

The driver test follows the menu routine at `0x773E7A`, the GOG resize adapter and the original display switch at `0x8D3750` up to simulated Windows and DirectDraw calls. It checks all three original sizes and seven custom profiles in each of the two builds. Each profile is tried with six combinations of window size, fullscreen choice and driver response. The test checks the cooperative level, mode request, the retry at 15 bits after `0x88760078`, window position and size, and surface setup. It also checks the exact 10-pixel horizontal and 60-pixel vertical margins where the game can keep a window open. The mode still has to be accepted by the real driver.

When both color depths failed, the game still resized its window and controls to the rejected dimensions. The fallback at `0x8D3933` tries only enabled, nonempty stock modes, in descending order. After the last rejection, [GetDisplayMode](https://learn.microsoft.com/en-us/windows/win32/api/ddraw/nf-ddraw-idirectdraw7-getdisplaymode) can identify a compatible display that is already active. The 32-bit [DDSURFACEDESC2](https://learn.microsoft.com/en-us/windows/win32/api/ddraw/ns-ddraw-ddsurfacedesc2) must report dimensions and a 15- or 16-bit RGB format. Both dimensions must exactly match an enabled game size. The menu and adventure paths pass the accepted or confirmed size to the client rectangle at `0x773F59` and `0x4B57C6`.

The rejection tests cover both callers in both builds. Cases include two rejected alternatives, unavailable modes, the disabled 1280×1024 slot, successful reuse at both depths, a failed display query, incomplete descriptors and incompatible formats. The original game is the control. Clipping is still possible if every switch fails and there is no confirmed match.

The startup test follows the code from `0x8D27FA` through the attempt to create the first drawing surface. The original code can call into DirectDraw with no object, and then use an absent surface to query its pixel format. The tests replace the external calls with counters. Both builds exit early if there is no object, the driver rejects the window’s cooperative level or no primary surface is available. The success case still reaches the next rendering stage.

Windowed setup at `0x8D2CDB` also used the clipper immediately after requesting it. The game already handles a null clipper during drawing, display changes and cleanup. The replacement only publishes a clipper after the driver attaches it to the window. Failed attachment releases the temporary reference. The tests exercise failed creation, a success code with no object, failed attachment and successful attachment.

The three `GetPixelFormat` calls at `0x8D2848`, `0x8D2CC5` and `0x8D2DEF` use two different register pairs. The regression test simulates a failed call that writes a partial 16-bit format. The original sites leave the depth at 16. The two builds return the error with depth zero, skipping the invalid masks. Successful 16-bit queries preserve the original result.

### Geometry and runtime rules

The host C++17 test covers all 4,765,425 integer width and height pairs from 798×598 through 3842×2162. For all 923,601 valid pairs it checks the displacement against the old assembly formula and the four bounds of the centered skin. It also checks oversized art, odd margins, stock fallback and 23 shared display cases against the Python installer. These are geometry checks, independent of driver support.

The 1024×768 slot can use heights up to 1022. At 1600×1000 and 1280×1022 the installer previously checked 11 original bytes against a 12-byte replacement. It now verifies the complete padded field and the installation tests check the adjacent control names. The display suite exercises both builds and mode switches at both four-digit heights.

The [shared geometry source](src/shared/ORIGIN.md) is pinned locally. The runtime uses freestanding C++17 for window clipper setup, pixel format handling, the DirectDraw 4 query, centering, signed action restoration, Tavern counter, Prison flag and income from occupied army slots. Assembly still handles fixed game addresses, register and stack preservation, flags, resource load order and jumps back to the original rendering or failure paths. The income methods use the i386 thiscall ABI in C++.

### DirectDraw 4 compatibility

The original Windows 98 SE DirectDraw library in the local test media exports `DirectDrawCreate` and lacks `DirectDrawCreateEx`. An opt-in executable uses `DirectDrawCreate` followed by a query for `IDirectDraw4`. The C++ routine releases the temporary reference. The assembly adapts the game’s four-argument call. The display suite checks both variants for a failed factory, a failed interface query and a successful query. It checks the parameter stack, returned pointer, interface ID, result code and release count. The Windows play check is separate.

## DLL and executable layout

The same C++ and assembly build the standalone routines and a PE32 DLL with 22 exports. The new executable preserves the original 12 import descriptors, adds the mod’s named imports and uses small jumps in the aligned end of the code section. The DLL’s address table is in writable, non-executable data. The original executable’s load configuration sits at the start of the next section header, so the builder moves its 64 bytes intact before using that header. See the [Microsoft PE specification](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format).

The test reads the exported names, import thunks and relocation records from the generated files. It exercises the DLL at `0x01500000` in the diskless test VM, away from its preferred base of `0x01200000`. The real Windows loader and DirectDraw are separate play checks. No system DLL is replaced.

## Paired gameplay checks

The game routines are exercised with the same inputs before and after the patch. Addresses are virtual addresses in the supported build. With all five original maps installed, each of the 362 cases runs once per image. The two map checks skip when their scenarios are absent. They verify the file hashes before reading any records.

| Cases | Code under test | Example result |
|---:|---|---|
| 40 | Saved luck and morale at `0x81F16E` and combat caps | Reloaded −1 stays −1 instead of reaching +10. |
| 23 | Pending morale records from three installed scenarios | Eleven penalties keep their sign. Twelve +6 controls still give +6 across two target types. |
| 160 | Saved population at `0x81F709`, all eight dwelling slots | A decrease of 3 from 10 leaves 7. A 40,000 increase keeps its sign. |
| 38 | Hiring at `0x470C61`, daily update at `0x470DF0` | Idle periods through 365 days and save round trips leave a seven-update wait. |
| 27 | Town initialization at `0x89A997` and the Prison control | Three map formats, including explicitly built and disabled structures. |
| 2 | Custom town building records from the installed maps | The disabled Prison stays unavailable in both towns, and both Taverns remain disabled. |
| 72 | Overview forecast at `0x7E1163` and subtotal at `0x7E14EB` | A 500-gold hall plus 780 from a hero gives 1,280, including inside the town. At the 2× computer setting the adjusted credit is 2,560. |

The morale tests use **Escape from Biggun’s Playground**, **Black Jack** and **Who First**. The first map has three −1 actions. The other two have eight −6 actions between them. The original routines restore the raw penalties as 255 and 250, both capped to +10 for a susceptible unit. The mod restores −1 and −6. The town tests use **In War with the In-Laws** and **Vengeance of the Undead**.

These checks replay the selected records through the game routines with small in-memory objects. They stop after calculating the combat modifier or reading the Prison control, before a full battle or prisoner exchange. The maps stay local.

## Play checks

1. Launch the desired executable. Confirm the centered intro, open Options and verify the selected size. Accept the settings, then select New Game and a scenario with a starting town.
2. Check the adventure frame on each edge. Scroll, move a hero, select through the minimap and check the income total. Open a town, then return to the same map.
3. Save and reload, verify the save path, end a turn and enter combat. Check the battlefield, spell help, cursor and exit controls.
4. Where the driver offers another slot, change resolution from the menu and the adventure screen. Confirm that labels, pointer coordinates and artwork still agree.
5. Exit and launch the original game to check isolation. Keep all personal saves and screenshots outside the repository.

### Compare a private frame

The optional verifier takes a full, unscaled QEMU P6 PPM capture from a private test session. Supply the directory containing the matching generated archive. Use the actual game size. For example, on a private 4K session run

```bash
python3 -B -m tests.frame "$game" 3840x2160 menu.main /private/menu.ppm
python3 -B -m tests.frame "$game" 3840x2160 adventure /private/map.ppm
python3 -B -m tests.frame "$game" 3840x2160 prologue /private/intro.ppm
```

For an original or fallback mode use `--stock` with the actual screen size of 800×600, 1024×768 or 1280×1024. This reads the original verified layouts from the local game archives. The installation tests check that all fifteen combinations of stock size and scene have measurable artwork and give zero matches on blank frames.

```bash
python3 -B -m tests.frame --stock "$game" 1024x768 menu.main /private/fallback.ppm
```

By default the checker prints the match counts, including zero scores on blank frames. For a stable menu with the pointer clear of the buttons, add `--min-percent 80` to require at least 80% in **each** sampled region. The command then exits with an error and names every failing region. The comparison uses the unrounded counts. A good picture cannot mask a missing five-pixel border. Choose a threshold that allows for any animation or controls covering the artwork.

On the first 4K Windows captures, that threshold caught all four missing bevels and the black outer frame. It also rejected the misplaced expansion movie. The same check passed on the adventure map, where the lowest score was 15,907 of 19,678 samples on the right panel.

The other scene names are `town` and `combat`. The check rejects truncated frames, extra data and different dimensions. It samples opaque pixels from the installed layer positions, skips black and near-black entries and allows up to eight levels of variation in each color channel for 16-bit display conversion. The output contains only regional counts. The program writes no capture or game data.

Interpret the numbers by region. For example, the menu frame alone can also match a different fixed screen. Check the five buttons separately. The game draws the main menu picture in a separate call. The verifier checks the original bitmap in `Data/x2.h4r` by hash and samples the left three quarters of its centered position, clear of the buttons. A hovered button, open dialog, moving icon or army can cover part of the underlying layer. The measurements complement checks of the map content, driver mode, cursor and input. No percentage alone establishes playability.

The local calibration used sparse synthetic frames populated only at the reference positions. At 3840×2160 it matched 52,763 menu frame and button samples, 11,662 menu picture samples, 31,438 adventure samples, 1,819 town samples and 680 combat samples. Shifting that sparse test pattern one pixel to the right gave zero matches. Empty frames also gave zero matches at 1280×720, 1366×768, 1920×1080 and 3840×2160. These are calibration results, separate from a real game run.

The checker also samples each menu bevel separately. A twelve-pixel grid can miss the five-pixel trim altogether. On a 4K frame the new checks cover 258 bright points on each vertical edge and 321 on each horizontal edge. A missing margin has no bevel to measure. The tests include horizontal padding alone, vertical padding alone and one-pixel margins.

The `prologue` check measures the expansion cinematic frame within the centered picture. In the first Windows run, the 1280×1024 frame matched 15,540 of 15,680 points at (0, 0) and none at (1280, 568). Winds of War reads its own `gs_Prologue_x` layouts from `x2.h4r`. The builder now moves the animation and voice-over rectangles together and extends the outer layer named `Top`. The original cinematic data stays in the game. Check the movie and subtitle placement visually as well.

### Main menu background

The menu at `0x76D9B0` clears the previous child windows and loads both a layout and a raw bitmap. The game created the picture and buttons without creating a window for the layout's `Background` layer. On a padded screen the call at `0x76DBD8` now attaches that layer to the same parent first. The picture keeps its original size and the buttons are still created last. No extra window is needed without padding.

The display suite calls the real case-insensitive layer lookup and records both constructor calls. It checks creation order, arguments, stack balance and the original picture position in both builds. A missing layout, a missing layer, an unsuccessful allocation or a switch to an original resolution skips the extra window. For a live check, open Settings more than once, switch to a stock mode and back, and compare the picture, button input and all four bevels after each redraw.

The original test put a layout pointer at the start of the menu's resource handle. The second Windows run exposed that mistake. The game stores a reference at offset `0xD0` and the layout at `0xD4`. Its button code reads the second field at `0x76DC96` before calling the layer lookup at `0x76DCCE`. The test now runs the game's own handle addressing, assignment and pointer load at `0x76DB2D`, `0x776847` and `0x76DC96`. It failed in both the DLL and standalone builds with the original hook. Both pass after correcting the layout argument.

## Observations

### Windows

The first fullscreen run used the DLL from `94d6495` and the frame checker from `194432d` on Windows 98 SE 4.10.2222. The private QEMU guest used a Pentium III, 256 MiB RAM, 128 MiB VGA, the Default Monitor with EDID off and a maximum mode of 3840×2160. The game used system DirectDraw. Audio output, network and host display were disabled. The game files and Windows image had separate disposable write layers.

* The guest's loader rejected a deliberately incomplete test copy missing `Heroes4K.dll`. The unmodified GOG executable and the default Heroes4K executable both needed `DDRAW.DLL:DirectDrawCreateEx`, which this Windows installation did not export.
* `Heroes4K-DDraw4.exe` with the 22-export DLL reached a 3840×2160 framebuffer. The menu occupied (1280, 568) through (2559, 1591). All five released buttons matched over 91% of their reference samples. The picture matched 11,533 of 11,662. Options opened Game Settings with 3840×2160 and Full Screen selected.
* Two visual defects remained in this build. The expansion cinematic was in the upper left. Both the stable menu and its redraw after settings had black margins, with 0 of 48,398 outer frame samples matched. Checking the first capture again found 0 of 1,158 bevel samples.
* Normal mouse input started **Head of the Dragon**. All top, left and bottom border samples matched, as did 80.84% on the right, which also contains active controls. The sidebar opened Kingdom Overview with 750 gold per day. The town thumbnail opened Belg. Clicking its building showed 19 Berserkers in recruitment. Closing both panels returned to the map.
* After a manual save, clicking a distant spot on the minimap moved the view into the fog of war. Loading the selected save brought back the town and the hero. Clicking the Centaurs plotted a route, and a second click sent the hero into combat. The battlefield was centered, a manual move changed the hero's position and the crossed swords enabled automatic combat.
* The battle ended in victory. The adventure screen reappeared. The sidebar opened Game Settings before and after the switch to 1024×768. It showed 1024×768 selected, with the 3840×2160 option still available. Selecting it brought back the full 4K map and working Quit control. After normal Windows shutdown, the private disk contained one 98,058-byte save in `h4ksv` and none in `games`.

The [Windows observer from Pharaoh HD](https://github.com/lisu188/pharaoh-hd/tree/66ebc295faa24bcffe135db43d3a49b8f05b496e/tests/windows) reported 85 modes. Its executable had SHA-256 `fc8a1620d8cf23805080c1b456b6d0eed870257781447ced14af85ae5ffb94ad`. The table lists samples after the client finished resizing. Times are guest ticks in the log. They do not measure performance.

| Guest ms | Screen at 16 bits | Foreground client | Confirmed content |
|---|---|---|---|
| 126001 | 3840×2160 | 3840×2160 | Game started, menu and scenario reached |
| 711132 | 1024×768 | 1024×768 | Post-battle town and hero on the adventure map |
| 730542 | 3840×2160 | 3840×2160 | Adventure borders and sidebar controls restored |
| 771232 | 800×600 | 800×600 | Windows desktop after quitting |

During each mode change, the window briefly measured 19 pixels short. The first matching display sample could still show a blank transition. The content checks used later stable frames and mouse input.

#### Second Windows run

The guest used the build from `5e37fc9` and the frame checker from `a98550a`. Both runs used the same Windows image and display driver. The private Windows overlay used copy-on-read for this run.

* With the older 20-export DLL, Windows refused the same DirectDraw 4 executable and named the missing `HEROES4K.DLL:display_surface` import.
* With DLL `656467b2`, two 3840×2160 movie frames matched 15,624 and 15,566 of 15,680 samples in the centered frame. The 640×480 animation started at (1600, 700). Both the picture and the subtitle area changed during playback. The game returned to the desktop before reaching the 4K menu on two launches. This led to the layout correction above.
* The guest rejected 1366×768. The game opened at 1280×1024 with the matching resolution selected and the custom 1366×768 caption still in the middle slot. The picture matched 11,533 of 11,662 samples. The Options button switched the game to 800×600, where the picture matched 4,283 of 4,307 samples. Selecting 1366×768 again restored the same 1280×1024 menu and the same selection in Game Settings. Both frames and the settings crops matched their first observations byte for byte. Quit returned to the desktop.
* The observer matched the 16-bit guest screen and foreground client at 139,860 ms (1280×1024), 185,813 ms (800×600) and 212,029 ms (1280×1024). The private save from the first test stayed unchanged.

Before the DLL change, on Windows 11 with Python 3.13, the builder created and read back 1280×720, 1366×768, 1920×1080 and 3840×2160 copies in a separate directory. With the bundled GOG DirectDraw wrapper, the 4K game created a 3840×2160 client area on a private Windows desktop. That checks the size reported by Windows. The capture selected a helper window, so this run provides no visual or performance evidence.

### Earlier compatibility tests

An earlier Wine 9.0 test under QEMU reached the 3840×2160 menu, confirmed the selected caption and opened the scenario picker with normal mouse input. Fullscreen Wine GDI on a 24-bit Xvfb desktop performed very slow full-frame conversions during map loading. That run does not establish a playable frame rate. On a separate 3936×2304 Xvfb desktop at 16 bits, the 3840×2160 window drew the full frame and opened **Head of the Dragon**. The map used its native scale, with unexplored areas covered by the game’s fog of war. Through the sidebar, the test opened Kingdom Overview (750 gold/day), opened a town, clicked a building, reached recruitment and returned to the map. A manual save landed in `h4ksv` and the test copy's original `games` directory stayed empty. The test loaded the save, entered combat, moved a stack and enabled automatic combat. These observations preceded the updated frame colors. This was an isolated game copy on a local virtual desktop with Wine's GDI renderer, no audio and no network. Gameplay with the GOG wrapper, physical display behavior, campaign completion and multiplayer remain unverified.

### Launcher

The packaged Tk launcher ran on a 1366×768 virtual desktop. It reported the missing game in an empty directory, selected the desktop size and then built and verified the copy with matching game files present. The executable and overlay were byte-identical to the command-line outputs.

The updated package was also checked in isolated Tk sessions at 1280×720 with 96 DPI and 1600×900 with 144 DPI. These tests exposed the Windows controls on Linux with process launching mocked. Enter toggled each checkbox and activated only the focused button. Verify passed the chosen resolution, standalone and DirectDraw 4 options without starting a game. The Windows batch entry point and process launch still need a Windows desktop check.
