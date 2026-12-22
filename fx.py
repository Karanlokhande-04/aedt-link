"""Minimal CAD-style terminal UI and animations for AEDT Link (pure stdlib).

Renders a side-by-side instrument panel featuring a smooth 3D Braille-wireframe
microstrip patch antenna (4x2 subpixels per cell), live azimuth/elevation readout,
subtle step spinners, and a restrained completion transition.

Auto-disables when stdout is redirected, CI is set, or NO_COLOR is set.
Writes directly to sys.__stdout__ so quickstart_log.txt stays free of ANSI codes.

Preview:  python fx.py
"""
import ctypes
import math
import os
import shutil
import sys
import threading
import time

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
HIDE_CURSOR = "\033[?25l"
SHOW_CURSOR = "\033[?25h"

# Disciplined GitHub-dark / engineering palette: monochrome + single copper accent
BORDER = (48, 54, 61)       # #30363d hairline
FG_MAIN = (240, 246, 252)   # #f0f6fc crisp white
FG_MUTED = (139, 148, 158)  # #8b949e secondary text
FG_DIM = (110, 118, 129)    # #6e7681 labels / inactive
COPPER = (217, 146, 43)     # #d9922b Ansys amber / copper patch
COPPER_HI = (240, 195, 122) # #f0c37a patch highlight
SLATE_HI = (148, 163, 184)  # #94a3b8 PCB wireframe
STEEL = (88, 166, 255)      # #58a6ff subtle RF reference ring
GREEN = (63, 185, 80)       # #3fb950 status ok
RED = (248, 81, 73)         # #f85149 status fail

# Unicode Braille dot bitmask indexed by (dy in 0..3, dx in 0..1)
_BRAILLE_BITS = (
    (0x01, 0x08),
    (0x02, 0x10),
    (0x04, 0x20),
    (0x40, 0x80),
)

_VT_CHECKED = False
_VT_OK = True


def _stream():
    return getattr(sys, "__stdout__", None) or sys.stdout


def _supports_utf8():
    return "utf" in (getattr(_stream(), "encoding", None) or "").lower()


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
        if not k32.SetConsoleMode(h, mode.value | 0x0004):  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
            _VT_OK = False
            return False
        # Enable UTF-8 on classic cmd.exe so Braille subpixels render cleanly.
        try:
            k32.SetConsoleOutputCP(65001)
            st = _stream()
            if hasattr(st, "reconfigure"):
                st.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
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


def _term_width():
    try:
        return max(50, shutil.get_terminal_size((80, 24)).columns)
    except Exception:
        return 80


def _fg(rgb, text):
    return f"\033[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m{text}{RESET}"


def _mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


# ------------------------------------------------------- Braille 3D canvas
class _BrailleCanvas:
    """Subpixel wireframe canvas: (cols x rows) cells => (2*cols x 4*rows) pixels."""

    def __init__(self, cols, rows):
        self.cols = cols
        self.rows = rows
        self.pw = cols * 2
        self.ph = rows * 4
        self.bits = [[0] * cols for _ in range(rows)]
        # Layer priority: 0=empty, 1=grid/ref, 2=substrate, 3=rf_ring, 4=copper
        self.prio = [[0] * cols for _ in range(rows)]
        self.color = [[SLATE_HI] * cols for _ in range(rows)]

    def dot(self, x, y, rgb, layer=2):
        ix, iy = int(round(x)), int(round(y))
        if not (0 <= ix < self.pw and 0 <= iy < self.ph):
            return
        cx, cy = ix >> 1, iy >> 2
        dx, dy = ix & 1, iy & 3
        self.bits[cy][cx] |= _BRAILLE_BITS[dy][dx]
        if layer >= self.prio[cy][cx]:
            self.prio[cy][cx] = layer
            self.color[cy][cx] = rgb

    def line(self, x0, y0, x1, y1, rgb, layer=2, step_scale=1.0):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(math.ceil(dist * step_scale)))
        for i in range(steps + 1):
            t = i / steps
            self.dot(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, rgb, layer=layer)

    def dashed_line(self, x0, y0, x1, y1, rgb, layer=1, on=3, off=3):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(math.ceil(dist)))
        period = on + off
        for i in range(steps + 1):
            if (i % period) < on:
                t = i / steps
                self.dot(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, rgb, layer=layer)

    def render_rows(self):
        lines = []
        for cy in range(self.rows):
            parts = []
            prev = None
            for cx in range(self.cols):
                b = self.bits[cy][cx]
                if b == 0:
                    parts.append(" ")
                    continue
                col = self.color[cy][cx]
                if col != prev:
                    parts.append(f"\033[38;2;{col[0]};{col[1]};{col[2]}m")
                    prev = col
                parts.append(chr(0x2800 + b))
            if prev is not None:
                parts.append(RESET)
            lines.append("".join(parts))
        return lines

    def render_plain_rows(self):
        return [
            "".join(" " if self.bits[cy][cx] == 0 else chr(0x2800 + self.bits[cy][cx]) for cx in range(self.cols))
            for cy in range(self.rows)
        ]


def _proj(pt, az, el, cx, cy, scale):
    x, y, z = pt
    ca, sa = math.cos(az), math.sin(az)
    xr = x * ca - y * sa
    yr = x * sa + y * ca
    ce, se = math.cos(el), math.sin(el)
    y2 = yr * ce - z * se
    z2 = yr * se + z * ce
    persp = 1.0 / (1.0 + y2 * 0.010)
    return (cx + xr * scale * persp, cy - z2 * scale * persp)


def _wire_box(canvas, x0, y0, z0, dx, dy, dz, az, el, cx, cy, scale, rgb, layer=2):
    x1, y1, z1 = x0 + dx, y0 + dy, z0 + dz
    v = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    p = [_proj(pt, az, el, cx, cy, scale) for pt in v]
    edges = (
        (0, 1), (1, 2), (2, 3), (3, 0),
        (4, 5), (5, 6), (6, 7), (7, 4),
        (0, 4), (1, 5), (2, 6), (3, 7),
    )
    for a, b in edges:
        canvas.line(p[a][0], p[a][1], p[b][0], p[b][1], rgb, layer=layer)


def _render_patch_wireframe(cols, rows, az, el, wave_phase):
    cv = _BrailleCanvas(cols, rows)
    cx = cv.pw * 0.5
    cy = cv.ph * 0.62
    scale = min(cv.pw / 58.0, cv.ph / 38.0)

    # Subtle axis hairlines beneath the board
    a0 = _proj((-26, 0, -2.5), az, el, cx, cy, scale)
    a1 = _proj((26, 0, -2.5), az, el, cx, cy, scale)
    b0 = _proj((0, -26, -2.5), az, el, cx, cy, scale)
    b1 = _proj((0, 26, -2.5), az, el, cx, cy, scale)
    cv.dashed_line(a0[0], a0[1], a1[0], a1[1], BORDER, layer=1, on=2, off=4)
    cv.dashed_line(b0[0], b0[1], b1[0], b1[1], BORDER, layer=1, on=2, off=4)

    # Subtle expanding radiation wavefront ellipses (2 clean CAD rings)
    for k in range(2):
        p = (wave_phase + k * 0.5) % 1.0
        r = 6.0 + 19.0 * p
        z = 4.0 + 15.0 * p
        col = _mix(STEEL, (22, 32, 46), p ** 1.15)
        steps = 64
        for s in range(steps):
            t0 = 2.0 * math.pi * s / steps
            if s % 2 == 0 or p < 0.55:
                px, py = _proj((r * math.cos(t0), r * math.sin(t0), z), az, el, cx, cy, scale)
                cv.dot(px, py, col, layer=3)

    # FR4 dielectric substrate wireframe (40 x 40 x 1.6 mm, slightly thick for clarity)
    _wire_box(cv, -20, -20, 0.0, 40, 40, 2.8, az, el, cx, cy, scale, SLATE_HI, layer=2)

    # Microstrip feed trace (copper accent)
    feed = [
        _proj((-1.6, -20.0, 2.85), az, el, cx, cy, scale),
        _proj((1.6, -20.0, 2.85), az, el, cx, cy, scale),
        _proj((1.6, -9.0, 2.85), az, el, cx, cy, scale),
        _proj((-1.6, -9.0, 2.85), az, el, cx, cy, scale),
    ]
    for i in range(4):
        q0, q1 = feed[i], feed[(i + 1) % 4]
        cv.line(q0[0], q0[1], q1[0], q1[1], COPPER, layer=4)

    # Radiating copper patch (28 x 18 mm) + crisp diagonal CAD hatch
    patch = [
        _proj((-14, -9, 2.85), az, el, cx, cy, scale),
        _proj((14, -9, 2.85), az, el, cx, cy, scale),
        _proj((14, 9, 2.85), az, el, cx, cy, scale),
        _proj((-14, 9, 2.85), az, el, cx, cy, scale),
    ]
    for i in range(4):
        q0, q1 = patch[i], patch[(i + 1) % 4]
        cv.line(q0[0], q0[1], q1[0], q1[1], COPPER_HI, layer=4)
    # Subtle internal copper hatch lines (gives solid metallic CAD read)
    for hx in (-9.5, -5.0, -0.5, 4.0, 8.5):
        h0 = _proj((hx, -8.5, 2.85), az, el, cx, cy, scale)
        h1 = _proj((hx, 8.5, 2.85), az, el, cx, cy, scale)
        cv.dashed_line(h0[0], h0[1], h1[0], h1[1], COPPER, layer=4, on=1, off=3)

    return cv


def _pad_visible(text, visible_len, target):
    return text + " " * max(0, target - visible_len)


def _panel_frame(cv_rows, left_w, right_rows, right_w, title, subtitle_tag, utf8):
    tl, tr, bl, br = ("╭", "╮", "╰", "╯") if utf8 else ("+", "+", "+", "+")
    hz, vt, jt, jb = ("─", "│", "┬", "┴") if utf8 else ("-", "|", "+", "+")

    head_left = f"{hz} {title} "
    head_right = f" {subtitle_tag} {hz}"
    top_inner_w = left_w + 1 + right_w
    dash_fill = max(0, top_inner_w - len(head_left) - len(head_right))
    top_line = (
        f"  {_fg(BORDER, tl + hz + ' ')}{_fg(FG_MAIN, BOLD + title + RESET)}"
        f"{_fg(BORDER, ' ' + hz * dash_fill)}"
        f"{_fg(FG_DIM, ' ' + subtitle_tag + ' ')}{_fg(BORDER, hz + tr)}"
    )
    bot_line = f"  {_fg(BORDER, bl + hz * left_w + jb + hz * right_w + br)}"

    # Replace single divider char position cleanly on top border
    lines = [top_line]
    n_rows = max(len(cv_rows), len(right_rows))
    for i in range(n_rows):
        lrow = cv_rows[i] if i < len(cv_rows) else " " * left_w
        rtxt, rvis = right_rows[i] if i < len(right_rows) else ("", 0)
        lines.append(
            f"  {_fg(BORDER, vt)}{lrow}"
            f"{_fg(BORDER, vt)}{_pad_visible(rtxt, rvis, right_w)}{_fg(BORDER, vt)}"
        )
    lines.append(bot_line)
    return lines


def _telemetry_rows(az_deg, el_deg, freq_ghz, s11_db, subtitle, progress_frac, utf8):
    bar_w = 14
    fill = int(round(max(0.0, min(1.0, progress_frac)) * bar_w))
    on_ch = "━" if utf8 else "="
    off_ch = "─" if utf8 else "-"
    bar = _fg(COPPER, on_ch * fill) + _fg(BORDER, off_ch * (bar_w - fill))

    def kv(k, v, vc=FG_MAIN):
        plain_len = 2 + len(k) + 1 + len(v)
        return (f"  {_fg(FG_DIM, k)} {_fg(vc, v)}", plain_len)

    sub_text = subtitle if len(subtitle) <= 28 else "Python + PyAEDT · Windows"

    return [
        (f"  {_fg(FG_MAIN, BOLD + 'ANSYS AEDT · HFSS' + RESET)}", 19),
        (f"  {_fg(FG_MUTED, sub_text)}", 2 + len(sub_text)),
        ("", 0),
        kv("AZ / EL ", f"{az_deg:03d}° / {el_deg:02d}°"),
        kv("MODE    ", "TM10  ·  FR4"),
        kv("RESON   ", f"{freq_ghz:4.2f} GHz  {s11_db:5.1f} dB", COPPER_HI if s11_db < -15 else FG_MAIN),
        (f"  {bar}", 2 + bar_w),
    ]


def banner(title="AEDT Link", subtitle="Python + PyAEDT setup for Windows"):
    """Animate a restrained CAD-style Braille wireframe panel and leave it on screen."""
    if not enabled():
        return
    utf8 = _supports_utf8()
    tw = _term_width()

    # Fallback clean one-line header on very narrow or non-UTF-8 terminals
    if not utf8 or tw < 76:
        _write(f"\n  {_fg(FG_MAIN, BOLD + title + RESET)}  {_fg(COPPER, '·')}  {_fg(FG_MUTED, subtitle)}\n")
        _write(f"  {_fg(BORDER, ('-' * min(54, tw - 4)))}\n\n")
        return

    left_w = 38
    panel_rows = 7
    right_w = 32
    frames = 42
    delay = 0.038

    _write(HIDE_CURSOR + "\n")
    total_lines = panel_rows + 2  # top + body + bottom border
    try:
        _write("\n" * total_lines)
        for f in range(frames):
            t = f / float(frames - 1)
            # Smooth ease-out rotation settling onto a classic isometric front-3/4 view
            eased = 1.0 - (1.0 - t) ** 2.4
            az = -0.68 - 2.0 * math.pi * (1.0 - eased)
            el = 0.44 + 0.08 * math.sin(t * math.pi)
            az_deg = int((math.degrees(az)) % 360)
            el_deg = int(round(math.degrees(el)))
            freq = 2.15 + 0.30 * eased
            s11 = -4.0 - 18.4 * (eased ** 1.6)

            cv = _render_patch_wireframe(left_w, panel_rows, az, el, wave_phase=f * 0.055)
            right = _telemetry_rows(az_deg, el_deg, freq, s11, subtitle, t, utf8)
            frame_lines = _panel_frame(cv.render_rows(), left_w, right, right_w, title, "HFSS", utf8)

            buf = [f"\033[{total_lines}A"]
            for line in frame_lines:
                buf.append(f"\r{line}\033[K\n")
            _write("".join(buf))
            time.sleep(delay)
        _write("\n")
    finally:
        _write(SHOW_CURSOR)


class Spinner:
    """Minimal Braille spinner with live elapsed time, settling cleanly on [ OK ] / [FAIL]."""

    FRAMES_UTF8 = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")
    FRAMES_ASCII = ("|", "/", "-", "\\")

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
        glyphs = self.FRAMES_UTF8 if _supports_utf8() else self.FRAMES_ASCII
        i = 0
        _write(HIDE_CURSOR)
        while not self._stop.is_set():
            g = glyphs[i % len(glyphs)]
            elapsed = time.monotonic() - self._t0
            _write(f"\r  {_fg(COPPER, g)}  {_fg(FG_MAIN, self.label)}  {_fg(FG_DIM, f'{elapsed:.1f}s')}\033[K")
            i += 1
            time.sleep(0.075)

    def __exit__(self, exc_type, _exc, _tb):
        if not enabled():
            return False
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1.0)
            if self._thread.is_alive():
                # thread stuck; force cursor restore and log
                _write(f"\r  {_fg(RED, '!')}  {_fg(FG_MAIN, self.label)}  {_fg(FG_DIM, 'spinner hung')}\033[K\n{SHOW_CURSOR}")
                return False
        elapsed = time.monotonic() - self._t0
        ok = self._ok and exc_type is None
        if ok:
            mark = _fg(GREEN, "✓") if _supports_utf8() else _fg(GREEN, "+")
        else:
            mark = _fg(RED, "✗") if _supports_utf8() else _fg(RED, "x")
        _write(f"\r  {mark}  {_fg(FG_MAIN, self.label)}  {_fg(FG_DIM, f'{elapsed:.1f}s')}\033[K\n{SHOW_CURSOR}")
        return False


def ready(text="PyAEDT is ready"):
    """Subtle hairline sweep settling cleanly on a single status confirmation line."""
    if not enabled():
        print(text)
        return
    utf8 = _supports_utf8()
    dot = "●" if utf8 else "*"
    hch = "─" if utf8 else "-"
    w = 36
    _write("\n" + HIDE_CURSOR)
    try:
        for i in range(14):
            n = int(round((i + 1) / 14.0 * w))
            rule = _fg(BORDER, hch * max(0, n - 4)) + _fg(COPPER, hch * min(4, n)) + " " * (w - n)
            _write(f"\r  {rule}\033[K")
            time.sleep(0.018)
        _write(f"\r  {_fg(GREEN, dot)}  {_fg(FG_MAIN, BOLD + text + RESET)}\033[K\n")
        _write(f"     {_fg(FG_DIM, 'Run 2_LAUNCH.bat for demo, scripts, live session, or Jupyter')}\n\n")
    finally:
        _write(SHOW_CURSOR)


def demo():
    """Run a live preview of the CAD instrument banner, step spinners, and ready state."""
    if not enabled():
        print("AEDT Link")
        print("[ OK ] Detecting ANSYS Electronics Desktop")
        print("[ OK ] Preparing Python environment (.venv)")
        print("[ OK ] Connecting to HFSS")
        print("PyAEDT is ready")
        return
    banner("AEDT Link", "Python + PyAEDT setup")
    for label, secs in (
        ("Detecting ANSYS Electronics Desktop", 0.9),
        ("Checking Python environment (.venv)", 0.9),
        ("Opening HFSS patch antenna project", 1.0),
    ):
        with Spinner(label):
            time.sleep(secs)
    ready("PyAEDT is ready")


if __name__ == "__main__":
    demo()
