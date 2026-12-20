"""Plain aligned status-line output for AEDT Link (stdlib only).

Emits [ OK ], [WARN], [FAIL], or [INFO] lines. Color is applied only to the
[ OK ] (green) and [FAIL] (red) tags on an interactive terminal, and disabled
when CI is set, NO_COLOR is set, or output is redirected.
"""
import ctypes
import os
import sys

RESET = "\033[0m"
TAGS = {
    "OK": ("[ OK ]", "\033[32m"),
    "WARN": ("[WARN]", ""),
    "FAIL": ("[FAIL]", "\033[31m"),
    "INFO": ("[INFO]", ""),
}

_VT_CHECKED = False
_VT_OK = True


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
        _VT_OK = bool(k32.SetConsoleMode(h, mode.value | 0x0004))
    except Exception:
        _VT_OK = False
    return _VT_OK


def use_color(stream=None):
    """Return True only for an interactive terminal with color enabled."""
    if os.environ.get("CI") or os.environ.get("NO_COLOR") is not None:
        return False
    st = stream if stream is not None else sys.stdout
    try:
        if st is None or not st.isatty():
            return False
    except Exception:
        return False
    return _enable_windows_vt()


def format_line(level, message, color=False):
    tag, ansi = TAGS.get(level.upper(), TAGS["INFO"])
    if color and ansi:
        return f" {ansi}{tag}{RESET} {message}"
    return f" {tag} {message}"


def status(level, message, stream=None):
    st = stream if stream is not None else sys.stdout
    line = format_line(level, message, color=use_color(st))
    print(line, file=st, flush=True)


def ok(message, stream=None):
    status("OK", message, stream=stream)


def warn(message, stream=None):
    status("WARN", message, stream=stream)


def fail(message, stream=None):
    status("FAIL", message, stream=stream)


def info(message, stream=None):
    status("INFO", message, stream=stream)


if __name__ == "__main__":
    info("AEDT Link status output")
    ok("Check passed")
    warn("Warning example")
    fail("Failure example")
