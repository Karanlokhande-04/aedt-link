"""Cinematic terminal effects for AEDT Link (pure stdlib).

Auto-disables when stdout is redirected, CI is set, or NO_COLOR is set.
Writes directly to sys.__stdout__ so quickstart_log.txt stays free of ANSI codes.

Run `python fx.py` to preview the full animation.
"""
import ctypes
import math
import os
import sys
import threading
import time

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
HIDE_CURSOR = "\033[?25l"
SHOW_CURSOR = "\033[?25h"

LOGO = [
    r"   ___   ___ ___ _____   _    _      _   ",
    r"  / _ \ | __|   \_   _| | |  (_)_ _ | |__",
    r" / ___ \| _|| |) || |   | |__| | ' \| / /",
    r"/_/   \_\___|___/ |_|   |____|_|_||_|_\_\\",
]

_VT_CHECKED = False
_VT_OK = True


def _stream():
    return getattr(sys, "__stdout__", None) or sys.stdout


def _supports_utf8():
    enc = (getattr(_stream(), "encoding", None) or "").lower()
    return "utf" in enc


def _enable_windows_vt():
    global _VT_CHECKED, _VT_OK
    if _VT_CHECKED:
        return _VT_OK
    _VT_CHECKED = True
    if os.name != "nt":
        _VT_OK = True
        return True
    try:
        k32 = ctypes.windll.kernel32
        h = k32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_ulong()
        if not k32.GetConsoleMode(h, ctypes.byref(mode)):
            _VT_OK = False
            return False
        if not k32.SetConsoleMode(h, mode.value | 0x0004):
            _VT_OK = False
            return False
        _VT_OK = True
    except Exception:
        _VT_OK = False
    return _VT_OK


def enabled():
    """Return True only on an interactive color-capable terminal."""
    if os.environ.get("CI") or os.environ.get("NO_COLOR") is not None:
        return False
    st = _stream()
    if st is None:
        return False
    try:
        if not st.isatty():
            return False
    except Exception:
        return False
    return _enable_windows_vt()


def _write(text):
    st = _stream()
    try:
        st.write(text)
        st.flush()
    except Exception:
        pass


def _rgb(r, g, b, text):
    return f"\033[38;2;{r};{g};{b}m{text}{RESET}"


def _lerp_palette(t, stops):
    t = max(0.0, min(1.0, t))
    seg = t * (len(stops) - 1)
    i = min(int(seg), len(stops) - 2)
    u = seg - i
    a, b = stops[i], stops[i + 1]
    return (
        int(a[0] + (b[0] - a[0]) * u),
        int(a[1] + (b[1] - a[1]) * u),
        int(a[2] + (b[2] - a[2]) * u),
    )


PALETTE = [
    (56, 189, 248),   # cyan
    (129, 140, 248),  # indigo
    (244, 114, 182),  # magenta
    (245, 158, 11),   # amber
]


def _wave_line(text, phase=0.0):
    n = max(1, len(text) - 1)
    out = []
    for i, ch in enumerate(text):
        if ch == " ":
            out.append(" ")
        else:
            t = (i / n + phase) % 1.0
            # Mirror smoothly so colors loop seamlessly
            tm = t * 2.0 if t < 0.5 else (1.0 - t) * 2.0
            r, g, b = _lerp_palette(tm, PALETTE)
            out.append(f"\033[38;2;{r};{g};{b}m{ch}")
    return "".join(out) + RESET


def waves(frames=16, width=54, delay=0.045):
    """Animate a multi-row radiating RF wavefield spreading from the center."""
    if not enabled():
        return
    rows = 5
    mid_r = rows // 2
    mid_c = width / 2.0
    chars = " .:-=+*#%@"
    _write(HIDE_CURSOR)
    try:
        # Reserve vertical space
        _write("\n" * rows)
        for f in range(frames):
            phase = f * 0.55
            # Move cursor back up to top of wave block
            _write(f"\033[{rows}A")
            for r in range(rows):
                buf = []
                for c in range(width):
                    dx = (c - mid_c) * 0.42
                    dy = (r - mid_r) * 1.15
                    dist = math.hypot(dx, dy)
                    val = math.sin(dist * 1.15 - phase) * math.exp(-dist * 0.14)
                    norm = max(0.0, (val + 1.0) * 0.5 * math.exp(-dist * 0.08))
                    # Antenna mast icon right at the center
                    if r == mid_r and c == int(mid_c):
                        buf.append(f"{BOLD}{_rgb(254, 240, 138, '^')}")
                    else:
                        idx = min(len(chars) - 1, int(norm * len(chars)))
                        ch = chars[idx]
                        if ch == " ":
                            buf.append(" ")
                        else:
                            cr, cg, cb = _lerp_palette(min(1.0, dist / 9.5), PALETTE)
                            buf.append(f"\033[38;2;{cr};{cg};{cb}m{ch}")
                _write("\r  " + "".join(buf) + RESET + "\n")
            time.sleep(delay)
        # Clear wavefield softly
        _write(f"\033[{rows}A")
        for _ in range(rows):
            _write("\r" + " " * (width + 4) + "\n")
        _write(f"\033[{rows}A")
    finally:
        _write(SHOW_CURSOR)


def banner(title="AEDT Link", subtitle="One-click Python + PyAEDT setup for ANSYS Electronics Desktop"):
    """Play RF wavefield, reveal colour-sweeping block logo, then print subtitle."""
    if not enabled():
        return
    use_logo = title.strip().lower() == "aedt link"
    _write("\n")
    waves(frames=14, width=50, delay=0.04)
    _write(HIDE_CURSOR)
    try:
        if use_logo:
            # Sweep a live diagonal RGB sheen across the block-art logo
            rows = len(LOGO)
            _write("\n" * rows)
            for f in range(12):
                _write(f"\033[{rows}A")
                phase = f / 11.0
                for r_i, line in enumerate(LOGO):
                    colored = _wave_line(line, phase=phase + r_i * 0.06)
                    _write(f"\r  {BOLD}{colored}\n")
                time.sleep(0.045)
        else:
            prefix = "  "
            for i, ch in enumerate(title):
                r, g, b = _lerp_palette(i / max(1, len(title) - 1), PALETTE)
                prefix += f"{BOLD}\033[38;2;{r};{g};{b}m{ch}{RESET}"
                _write("\r" + prefix + _rgb(56, 189, 248, "_"))
                time.sleep(0.035)
            _write("\r" + prefix + " \n")

        rule_char = "─" if _supports_utf8() else "-"
        rule = _wave_line(rule_char * 50, phase=0.1)
        _write(f"  {rule}\n")
        if subtitle:
            _write(f"  {DIM}{subtitle}{RESET}\n\n")
    finally:
        _write(SHOW_CURSOR)


class Spinner:
    """Animated spinner with live elapsed timer, settling on green [ OK ] or red [FAIL]."""

    BRAILLE = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")
    ASCII = ("|", "/", "-", "\\")

    def __init__(self, label):
        self.label = label
        self._stop = threading.Event()
        self._thread = None
        self._ok = True
        self._t0 = 0.0

    def fail(self):
        self._ok = False

    def __enter__(self):
        if not enabled():
            return self
        self._t0 = time.monotonic()
        self._thread = threading.Thread(target=self._spin, daemon=True)
        self._thread.start()
        return self

    def _spin(self):
        glyphs = self.BRAILLE if _supports_utf8() else self.ASCII
        i = 0
        _write(HIDE_CURSOR)
        while not self._stop.is_set():
            g = glyphs[i % len(glyphs)]
            elapsed = time.monotonic() - self._t0
            r, gr, b = _lerp_palette((i % 20) / 19.0, PALETTE)
            tag = _rgb(r, gr, b, f"[{g}]")
            _write(f"\r  {tag} {self.label} {DIM}{elapsed:.1f}s{RESET}  ")
            i += 1
            time.sleep(0.08)

    def __exit__(self, exc_type, _exc, _tb):
        if not enabled():
            return False
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1.0)
        elapsed = time.monotonic() - self._t0
        ok = self._ok and exc_type is None
        tag = _rgb(52, 211, 153, "[ OK ]") if ok else _rgb(248, 113, 113, "[FAIL]")
        _write(f"\r  {tag} {self.label} {DIM}({elapsed:.1f}s){RESET}   \n{SHOW_CURSOR}")
        return False


def ready(text="PyAEDT is ready"):
    """Animated glowing RF pulse rings settling cleanly on '((( PyAEDT is ready )))'."""
    final = f"((( {text} )))"
    if not enabled():
        print(final)
        return
    frames = [
        f"        ( {text} )        ",
        f"      ( ( {text} ) )      ",
        f"    ( ( ( {text} ) ) )    ",
        f"  ( (   {text}   ) )  ",
        f"    ((( {text} )))    ",
    ]
    _write("\n" + HIDE_CURSOR)
    try:
        for i in range(10):
            s = frames[min(i, len(frames) - 1)] if i < 5 else f"    ((( {text} )))    "
            _write(f"\r  {BOLD}{_wave_line(s, phase=i * 0.14)}{RESET}   ")
            time.sleep(0.09)
        _write("\n\n")
    finally:
        _write(SHOW_CURSOR)


def demo():
    """Run a quick visual preview of all console effects."""
    if not enabled():
        print("AEDT Link")
        print("[ OK ] Detecting ANSYS Electronics Desktop")
        print("[ OK ] Preparing Python environment (.venv)")
        print("[ OK ] Connecting to HFSS")
        print("((( PyAEDT is ready )))")
        return
    banner("AEDT Link", "Console animation preview  ·  python fx.py")
    for label, secs in (
        ("Detecting ANSYS Electronics Desktop", 1.0),
        ("Preparing Python environment (.venv)", 1.1),
        ("Connecting to HFSS (patch antenna demo)", 1.0),
    ):
        with Spinner(label):
            time.sleep(secs)
    ready("PyAEDT is ready")


if __name__ == "__main__":
    demo()
