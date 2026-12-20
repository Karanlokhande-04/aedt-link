"""Terminal visual effects for AEDT Link (pure stdlib, auto-disables in CI / redirected / NO_COLOR).

Run `python fx.py` to preview the full animation demo.
"""
import ctypes
import os
import sys
import threading
import time

RESET = "\033[0m"
DIM = "\033[2m"
BOLD = "\033[1m"
HIDE_CURSOR = "\033[?25l"
SHOW_CURSOR = "\033[?25h"

_VT_CHECKED = False
_VT_OK = True


def _stream():
    # Use the real terminal stream so quickstart.py's Tee log stays free of ANSI codes.
    return getattr(sys, "__stdout__", None) or sys.stdout


def _enable_windows_vt():
    global _VT_CHECKED, _VT_OK
    if _VT_CHECKED:
        return _VT_OK
    _VT_CHECKED = True
    if os.name != "nt":
        _VT_OK = True
        return True
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_ulong()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            _VT_OK = False
            return False
        if not kernel32.SetConsoleMode(handle, mode.value | 0x0004):  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
            _VT_OK = False
            return False
        _VT_OK = True
    except Exception:
        _VT_OK = False
    return _VT_OK


def enabled():
    """Return True only when writing to an interactive color-capable terminal."""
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


def _gradient_char(ch, idx, total, start=(56, 189, 248), mid=(186, 230, 253), end=(245, 158, 11)):
    if total <= 1:
        return _rgb(*start, ch)
    t = idx / (total - 1)
    if t < 0.5:
        u = t * 2.0
        a, b = start, mid
    else:
        u = (t - 0.5) * 2.0
        a, b = mid, end
    r = int(a[0] + (b[0] - a[0]) * u)
    g = int(a[1] + (b[1] - a[1]) * u)
    bl = int(a[2] + (b[2] - a[2]) * u)
    return _rgb(r, g, bl, ch)


def _gradient_text(text):
    n = len(text)
    return "".join(_gradient_char(ch, i, n) for i, ch in enumerate(text))


def waves(cycles=2, delay=0.075):
    """Animate radio waves spreading outward from the center."""
    frames = [
        "          .          ",
        "        ( | )        ",
        "      ( ( | ) )      ",
        "    ( ( ( | ) ) )    ",
        "  ( (   ( | )   ) )  ",
        "( (       |       ) )",
    ]
    if not enabled():
        return
    _write(HIDE_CURSOR)
    try:
        for _ in range(cycles):
            for i, frame in enumerate(frames):
                colored = _gradient_text(frame)
                _write("\r  " + colored + "   ")
                time.sleep(delay)
        _write("\r" + " " * 32 + "\r")
    finally:
        _write(SHOW_CURSOR)


def banner(title="AEDT Link", subtitle="Python + PyAEDT setup for ANSYS Electronics Desktop"):
    """Show spreading radio waves followed by a colour-gradient typed title."""
    if not enabled():
        return
    _write("\n")
    waves(cycles=1, delay=0.065)
    _write(HIDE_CURSOR)
    try:
        prefix = "  "
        total = len(title)
        for i, ch in enumerate(title):
            prefix += f"{BOLD}" + _gradient_char(ch, i, total)
            _write("\r" + prefix + _rgb(56, 189, 248, "_"))
            time.sleep(0.045)
        _write("\r" + prefix + " \n")
        if subtitle:
            _write("  " + f"{DIM}{subtitle}{RESET}\n")
        _write("\n")
    finally:
        _write(SHOW_CURSOR)


class Spinner:
    """Context manager showing an animated spinner ending in [ OK ] or [FAIL]."""

    GLYPHS = ("|", "/", "-", "\\")

    def __init__(self, label):
        self.label = label
        self._stop = threading.Event()
        self._thread = None
        self._ok = True

    def fail(self):
        self._ok = False

    def __enter__(self):
        if not enabled():
            return self
        self._thread = threading.Thread(target=self._spin, daemon=True)
        self._thread.start()
        return self

    def _spin(self):
        i = 0
        _write(HIDE_CURSOR)
        while not self._stop.is_set():
            g = self.GLYPHS[i % len(self.GLYPHS)]
            _write(f"\r  {_rgb(56, 189, 248, '[ ' + g + ' ]')} {self.label}")
            i += 1
            time.sleep(0.09)

    def __exit__(self, exc_type, _exc, _tb):
        if not enabled():
            return False
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1.0)
        ok = self._ok and exc_type is None
        tag = _rgb(52, 211, 153, "[ OK ]") if ok else _rgb(248, 113, 113, "[FAIL]")
        _write(f"\r  {tag} {self.label}   \n{SHOW_CURSOR}")
        return False


def ready(text="PyAEDT is ready"):
    """Show pulsing radio waves settling on '((( PyAEDT is ready )))'."""
    final = f"((( {text} )))"
    if not enabled():
        print(final)
        return
    steps = [
        f"    ( {text} )    ",
        f"  ( ( {text} ) )  ",
        f"((( {text} )))",
        f"  ( ( {text} ) )  ",
        f"((( {text} )))",
    ]
    _write("\n" + HIDE_CURSOR)
    try:
        for s in steps:
            _write("\r  " + BOLD + _gradient_text(s) + "   ")
            time.sleep(0.14)
        _write("\n\n")
    finally:
        _write(SHOW_CURSOR)


def demo():
    """Run a quick visual preview of all console effects."""
    if not enabled():
        print("AEDT Link")
        print("[ OK ] Detecting ANSYS Electronics Desktop")
        print("[ OK ] Preparing Python environment")
        print("[ OK ] Connecting to HFSS")
        print("((( PyAEDT is ready )))")
        return
    banner("AEDT Link", "Console animation preview (python fx.py)")
    for label, secs in (
        ("Detecting ANSYS Electronics Desktop", 0.9),
        ("Preparing Python environment (.venv)", 1.0),
        ("Connecting to HFSS", 0.9),
    ):
        with Spinner(label):
            time.sleep(secs)
    ready("PyAEDT is ready")


if __name__ == "__main__":
    demo()
