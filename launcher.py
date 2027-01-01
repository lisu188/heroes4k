"""A local resolution picker for Heroes4K. Run with Python 3.9+ and Tk."""

import argparse
import os
import subprocess
import sys
import threading
from pathlib import Path
from queue import Empty, Queue

from heroes4k import install, prepare, resolution, stem

PRESETS = (
    (1280, 720),
    (1280, 800),
    (1280, 1024),
    (1366, 768),
    (1600, 900),
    (1600, 1200),
    (1680, 1050),
    (1920, 1080),
    (1920, 1200),
    (2560, 1080),
    (2560, 1440),
    (2560, 1600),
    (3440, 1440),
    (3840, 2160),
)


def size_text(size):
    return f"{size[0]}x{size[1]}"


def choices(desktop):
    """Offer the actual screen first if supported, then the common presets."""
    try:
        preferred = resolution(size_text(desktop))
    except argparse.ArgumentTypeError:
        fits = (s for s in PRESETS if s[0] <= desktop[0] and s[1] <= desktop[1])
        preferred = max(fits, key=lambda s: s[0] * s[1], default=PRESETS[0])
    return [size_text(preferred)] + [size_text(pair) for pair in PRESETS if pair != preferred]


def find_game():
    base = Path(sys.argv[0]).resolve().parent
    places = [base, Path.cwd()]
    if os.name == "nt":
        gog = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        places.extend(
            [
                gog / "GOG Galaxy" / "Games" / "HoMM 4 Complete",
                Path(r"C:\GOG Games\HoMM 4 Complete"),
            ]
        )
    return next((p for p in places if (p / "heroes4.exe").is_file()), base)


def process(folder, size, action, *, linked=True, directdraw4=False):
    if not folder:
        raise ValueError("Choose the game folder containing heroes4.exe.")
    root = Path(folder).resolve(strict=True)
    if not (root / "heroes4.exe").is_file():
        raise ValueError("Choose the game folder containing heroes4.exe.")
    files = prepare(root, [size], linked=linked, directdraw4=directdraw4)
    install(root, files, check=(action == "verify"))
    name = stem(size, linked, directdraw4) + ".exe"
    if action == "play":
        subprocess.Popen([str(root / name)], cwd=root)
    return name


# Colors match the compass and bronze border used beside the adventure map.
INK = "#101b21"
PANEL = "#192b32"
GOLD = "#efc580"
PALE = "#fff2d6"
MUTED = "#adc3c5"
EDGE = "#3e595c"


class Launcher:
    def __init__(self, window, folder):
        import tkinter as tk
        from tkinter import ttk

        self.window = window
        self.busy = False
        self.result = Queue()
        self.desktop = (window.winfo_screenwidth(), window.winfo_screenheight())
        window.title("Heroes4K")
        window.configure(bg=INK)
        window.resizable(False, False)
        window.protocol("WM_DELETE_WINDOW", self.close)
        window.bind("<Escape>", lambda _: self.close())
        window.bind("<Return>", lambda _: self.start(self.default))
        family = "Segoe UI" if os.name == "nt" else "DejaVu Sans"
        window.option_add("*Font", (family, 10))
        window.option_add("*TCombobox*Listbox.background", PANEL)
        window.option_add("*TCombobox*Listbox.foreground", PALE)
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "TCombobox",
            fieldbackground=PANEL,
            background=PANEL,
            foreground=PALE,
            arrowcolor=GOLD,
            bordercolor=EDGE,
            lightcolor=PANEL,
            darkcolor=PANEL,
            padding=7,
            insertcolor=PALE,
        )
        area = tk.Frame(window, bg=INK, padx=26, pady=22)
        area.grid(sticky="nsew")
        area.columnconfigure(0, weight=1)
        header = tk.Frame(area, bg=INK)
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 17))
        icon = tk.Canvas(header, width=58, height=58, bg=INK, highlightthickness=0)
        icon.pack(side="left", padx=(0, 13))
        icon.create_oval(5, 5, 53, 53, outline="#926538", width=2)
        for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
            icon.create_polygon(
                29 + dx * 29, 29 + dy * 29, 29 + dy * 6, 29 - dx * 6, 29, 29, fill=GOLD
            )
            icon.create_polygon(
                29 + dx * 29, 29 + dy * 29, 29 - dy * 6, 29 + dx * 6, 29, 29, fill="#af7144"
            )
        icon.create_oval(25, 25, 33, 33, fill=PALE, outline=INK)
        tk.Label(header, text="Heroes4K", font=("Georgia", 23, "bold"), fg=GOLD, bg=INK).pack(
            anchor="w"
        )
        tk.Label(header, text="Heroes of Might and Magic IV Complete", fg=MUTED, bg=INK).pack(
            anchor="w"
        )

        def label(row, text):
            tk.Label(area, text=text, fg=PALE, bg=INK, font=(family, 10, "bold")).grid(
                row=row, column=0, sticky="w", pady=(0, 5)
            )

        def button(text, command, primary=False):
            return tk.Button(
                area,
                text=text,
                command=command,
                relief="flat",
                bd=0,
                padx=15,
                pady=8,
                bg=GOLD if primary else PANEL,
                fg=INK if primary else PALE,
                disabledforeground=INK if primary else MUTED,
                activebackground=PALE,
                activeforeground=INK,
                font=(family, 10, "bold"),
                cursor="hand2",
            )

        label(1, "Game folder")
        self.path = tk.Entry(
            area,
            width=46,
            bg=PANEL,
            fg=PALE,
            disabledbackground=PANEL,
            disabledforeground=MUTED,
            insertbackground=PALE,
            bd=0,
            highlightthickness=1,
            highlightbackground=EDGE,
            highlightcolor=GOLD,
        )
        self.path.grid(row=2, column=0, sticky="nsew", padx=(0, 8))
        self.set_path(str(folder))
        browse = button("Browse…", self.browse)
        browse.grid(row=2, column=1, sticky="ew")

        tk.Frame(area, bg=EDGE, height=1).grid(row=3, column=0, columnspan=2, sticky="ew", pady=16)
        label(4, "Resolution")
        dims = choices(self.desktop)
        self.mode = ttk.Combobox(area, values=dims, height=10, width=15)
        self.mode.current(0)
        self.mode.grid(row=5, column=0, sticky="ew", padx=(0, 8))
        native = button("Best fit", lambda: self.mode.current(0))
        native.grid(row=5, column=1, sticky="ew")
        tk.Label(
            area,
            text=f"Desktop {size_text(self.desktop)}   ·   Select a preset or type a size up to 3840x2160.",
            bg=INK,
            fg=MUTED,
        ).grid(row=6, column=0, columnspan=2, sticky="w", pady=(7, 0))
        options = tk.Frame(area, bg=INK)
        options.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(10, 0))

        def checkbox(text, variable):
            return tk.Checkbutton(
                options,
                variable=variable,
                text=text,
                font=(family, 10),
                bg=INK,
                fg=PALE,
                activebackground=INK,
                activeforeground=GOLD,
                selectcolor=PANEL,
                disabledforeground=MUTED,
                highlightthickness=0,
            )

        self.linked = tk.BooleanVar(window, value=True)
        self.directdraw4 = tk.BooleanVar(window, value=False)
        use_dll = checkbox("Load Heroes4K.dll at startup", self.linked)
        legacy = checkbox("Use DirectDraw 4 (legacy)", self.directdraw4)
        use_dll.pack(side="left", padx=(0, 12))
        legacy.pack(side="right")
        self.status = tk.Label(
            area,
            bg=INK,
            fg=GOLD,
            anchor="w",
            justify="left",
            wraplength=460,
            text="A separate game copy will use the h4ksv save folder.",
        )
        self.status.grid(row=8, column=0, columnspan=2, sticky="ew", pady=16)
        self.default = "play" if os.name == "nt" else "build"
        primary = button(
            "Build and play" if self.default == "play" else "Build copy",
            lambda: self.start(self.default),
            True,
        )
        primary.grid(row=9, column=0, sticky="ew", padx=(0, 8))
        verify = button("Verify", lambda: self.start("verify"))
        verify.grid(row=9, column=1, sticky="ew")
        self.controls = (self.path, browse, self.mode, native, use_dll, legacy, primary, verify)
        if self.default == "play":
            build = button("Build without launching", lambda: self.start("build"))
            build.grid(row=10, column=0, columnspan=2, sticky="ew", pady=(8, 0))
            self.controls += (build,)
        for control in self.controls:
            if isinstance(control, (tk.Button, tk.Checkbutton)):
                control.bind("<Return>", self.invoke_control)
        window.update_idletasks()
        x, y = [
            (max(0, d - s) // 2)
            for d, s in zip(self.desktop, (window.winfo_reqwidth(), window.winfo_reqheight()))
        ]
        window.geometry(f"+{x}+{y}")

    def set_path(self, text):
        self.path.delete(0, "end")
        self.path.insert(0, text)
        self.path.xview_moveto(1)

    @staticmethod
    def invoke_control(event):
        # Enter on a focused option or Verify must not also start the game.
        event.widget.invoke()
        return "break"

    def browse(self):
        from tkinter.filedialog import askdirectory

        folder = askdirectory(
            initialdir=self.path.get(), mustexist=True, title="Locate heroes4.exe"
        )
        if folder:
            self.set_path(folder)

    def close(self):
        if not self.busy:
            self.window.destroy()

    def start(self, action):
        if self.busy:
            return
        try:
            size = resolution(self.mode.get().strip().replace("×", "x"))
        except argparse.ArgumentTypeError as error:
            self.status.configure(text=str(error), fg="#ffb9a2")
            return
        if action == "play" and any(n > screen for n, screen in zip(size, self.desktop)):
            from tkinter.messagebox import askyesno

            if not askyesno(
                "Larger than the desktop",
                "The display may reject this size. Try it anyway?",
                parent=self.window,
            ):
                return
        folder = self.path.get().strip()
        self.busy = True
        self.status.configure(text=f"Preparing {size_text(size)}…", fg=GOLD)
        for control in self.controls:
            control.configure(state="disabled")

        linked = self.linked.get()
        directdraw4 = self.directdraw4.get()

        def worker():
            try:
                name = process(folder, size, action, linked=linked, directdraw4=directdraw4)
                message = {"play": "Started", "verify": "Verified", "build": "Ready"}[action]
                self.result.put((True, f"{message} {name}"))
            except Exception as error:
                self.result.put((False, str(error)))

        threading.Thread(target=worker).start()
        self.window.after(100, self.finish)

    def finish(self):
        try:
            ok, text = self.result.get_nowait()
        except Empty:
            self.window.after(100, self.finish)
            return
        self.busy = False
        for control in self.controls:
            control.configure(state="normal")
        self.status.configure(text=text, fg=GOLD if ok else "#ffb9a2")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=find_game())
    opt = parser.parse_args()
    import tkinter as tk

    if os.name == "nt":
        import ctypes

        ctypes.windll.user32.SetProcessDPIAware()
    window = tk.Tk()
    Launcher(window, opt.game)
    window.mainloop()


if __name__ == "__main__":
    main()
