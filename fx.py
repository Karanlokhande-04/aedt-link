"""Interactive terminal animation engine for AEDT Link (pure stdlib).

Renders a truecolor half-block 3D rotating microstrip patch antenna with
propagating RF wavefronts, a laser-swept block wordmark, an animated S11
return-loss VNA sweep, signal-bar spinners, and a lock-on ready finale.

Auto-disables when stdout is redirected, CI is set, or NO_COLOR is set.
Writes directly to sys.__stdout__ so quickstart_log.txt stays free of ANSI codes.

Run `python fx.py` to preview the full sequence.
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

# Bold half-block friendly wordmark (5 rows, clean engineering proportions)
WORDMARK = [
    " █████╗ ███████╗██████╗ ████████╗   ██╗     ██╗███╗   ██╗██╗  ██╗",
    "██╔══██╗██╔════╝██╔══██╗╚══██╔══╝   ██║     ██║████╗  ██║██║ ██╔╝",
    "███████║█████╗  ██║  ██║   ██║      ██║     ██║██╔██╗ ██║█████╔╝ ",
    "██╔══██║██╔══╝  ██║  ██║   ██║      ██║     ██║██║╚██╗██║██╔═██╗ ",
    "██║  ██║███████╗██████╔╝   ██║      ███████╗██║██║ ╚████║██║  ██╗",
    "╚═╝  ╚═╝╚══════╝╚═════╝    ╚═╝      ╚══════╝╚═╝╚═╝  ╚═══╝╚═╝  ╚═╝",
]

WORDMARK_ASCII = [
    r"   ___   ___ ___ _____   _    ___ _  _ _  __",
    r"  / _ \ | __|   \_   _| | |  |_ _| \| | |/ /",
    r" / ___ \| _|| |) || |   | |__ | || .` | ' < ",
    r"/_/   \_\___|___/ |_|   |____|___|_|\_|_|\_\\",
]

# Disciplined RF-lab palette (deep slate bg, steel-blue RF, copper/amber patch)
BG_RGB = (10, 15, 26)
COPPER_TOP = (232, 162, 68)
COPPER_SIDE = (168, 98, 30)
FR4_TOP = (26, 86, 66)
FR4_SIDE = (16, 54, 42)
GND_COLOR = (120, 74, 24)
STEEL = (92, 176, 232)
ICE = (235, 244, 255)
AMBER = (228, 154, 48)
GREEN = (52, 211, 153)
RED = (248, 113, 113)
MUTED = (100, 116, 139)

SPECULAR_STOPS = [
    (118, 138, 164),
    (186, 212, 240),
    (255, 255, 255),
    (242, 186, 92),
    (118, 138, 164),
]

WAVE_STOPS = [
    (14, 34, 58),
    (28, 110, 174),
    (74, 186, 242),
    (226, 168, 72),
    (255, 244, 214),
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
        if not k32.SetConsoleMode(h, mode.value | 0x0004):  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
            _VT_OK = False
            return False
        # Upgrade classic Windows cmd.exe to UTF-8 so half-block graphics render crisply.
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


def _term_width():
    try:
        return max(52, shutil.get_terminal_size((80, 24)).columns)
    except Exception:
        return 80


def _fg(rgb, text=""):
    r, g, b = rgb
    if text:
        return f"\033[38;2;{r};{g};{b}m{text}{RESET}"
    return f"\033[38;2;{r};{g};{b}m"


def _mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


def _palette(t, stops):
    t = max(0.0, min(1.0, t))
    seg = t * (len(stops) - 1)
    i = min(int(seg), len(stops) - 2)
    return _mix(stops[i], stops[i + 1], seg - i)


def _color_text(text, stops, phase=0.0):
    n = max(1, len(text) - 1)
    out = []
    prev = None
    for i, ch in enumerate(text):
        if ch == " ":
            out.append(" ")
            continue
        t = (i / n + phase) % 1.0
        rgb = _palette(t, stops)
        if rgb != prev:
            out.append(f"\033[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m")
            prev = rgb
        out.append(ch)
    out.append(RESET)
    return "".join(out)


# ------------------------------------------------------------ 3D pixel engine
def _rot(p, az, el):
    x, y, z = p
    ca, sa = math.cos(az), math.sin(az)
    xr = x * ca - y * sa
    yr = x * sa + y * ca
    ce, se = math.cos(el), math.sin(el)
    y2 = yr * ce - z * se
    z2 = yr * se + z * ce
    return (xr, y2, z2)


def _project(p, az, el, cx, cy, scale):
    xr, yr, zr = _rot(p, az, el)
    # Subtle perspective depth for convincing 3D volume
    persp = 1.0 / (1.0 + yr * 0.011)
    sx = cx + xr * scale * persp
    sy = cy - zr * scale * persp
    return sx, sy, yr


def _point_in_poly(x, y, pts):
    inside = False
    n = len(pts)
    px1, py1 = pts[0]
    for i in range(1, n + 1):
        px2, py2 = pts[i % n]
        if (py1 > y) != (py2 > y):
            if x < (px2 - px1) * (y - py1) / (py2 - py1 + 1e-12) + px1:
                inside = not inside
        px1, py1 = px2, py2
    return inside


def _shade(rgb, normal, az, el):
    # Rotate light softly relative to viewer for consistent metallic specular feel
    nx, ny, nz = _rot(normal, az, el)
    nlen = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    nx, ny, nz = nx / nlen, ny / nlen, nz / nlen
    lx, ly, lz = 0.42, -0.58, 0.70
    diff = max(0.0, nx * lx + ny * ly + nz * lz)
    k = 0.48 + 0.62 * diff
    return (
        min(255, int(rgb[0] * k)),
        min(255, int(rgb[1] * k)),
        min(255, int(rgb[2] * k)),
    )


def _make_box(x0, y0, z0, dx, dy, dz, top_rgb, side_rgb, bottom_rgb=None):
    x1, y1, z1 = x0 + dx, y0 + dy, z0 + dz
    v = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    bot = bottom_rgb or side_rgb
    return [
        ([v[0], v[3], v[2], v[1]], (0, 0, -1), bot, False),
        ([v[0], v[1], v[5], v[4]], (0, -1, 0), side_rgb, False),
        ([v[2], v[3], v[7], v[6]], (0, 1, 0), side_rgb, False),
        ([v[1], v[2], v[6], v[5]], (1, 0, 0), side_rgb, False),
        ([v[3], v[0], v[4], v[7]], (-1, 0, 0), side_rgb, False),
        ([v[4], v[5], v[6], v[7]], (0, 0, 1), top_rgb, True),
    ]


# Pre-built multi-layer microstrip patch geometry (proportional to quickstart.py DEMO)
_FACES = (
    _make_box(-20, -20, -1.0, 40, 40, 0.8, GND_COLOR, GND_COLOR)
    + _make_box(-20, -20, -0.2, 40, 40, 3.2, FR4_TOP, FR4_SIDE)
    + _make_box(-2.0, -20.0, 3.0, 4.0, 11.2, 0.7, COPPER_TOP, COPPER_SIDE)
    + _make_box(-14.0, -9.0, 3.0, 28.0, 18.0, 0.85, COPPER_TOP, COPPER_SIDE)
)
_TOP_PATCH_FACE = _FACES[-1]


def _render_fb_to_ansi(fb, w, h, utf8):
    """Pack RGB pixel buffer (w x h) into terminal rows using half-block chars."""
    lines = []
    if utf8:
        for y in range(0, h, 2):
            row = []
            prev_fg = None
            prev_bg = None
            for x in range(w):
                top = fb[y][x]
                bot = fb[y + 1][x] if y + 1 < h else BG_RGB
                if top != prev_fg:
                    row.append(f"\033[38;2;{top[0]};{top[1]};{top[2]}m")
                    prev_fg = top
                if bot != prev_bg:
                    row.append(f"\033[48;2;{bot[0]};{bot[1]};{bot[2]}m")
                    prev_bg = bot
                row.append("▀")
            row.append(RESET)
            lines.append("".join(row))
    else:
        ramp = " .:-=+*#%@"
        for y in range(0, h, 2):
            row = []
            prev_fg = None
            for x in range(w):
                t = fb[y][x]
                b = fb[y + 1][x] if y + 1 < h else BG_RGB
                rgb = ((t[0] + b[0]) // 2, (t[1] + b[1]) // 2, (t[2] + b[2]) // 2)
                lum = (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255.0
                ch = ramp[min(len(ramp) - 1, int(lum * len(ramp)))]
                if rgb != prev_fg:
                    row.append(f"\033[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m")
                    prev_fg = rgb
                row.append(ch)
            row.append(RESET)
            lines.append("".join(row))
    return lines


def _raster_scene(w, h, phase):
    """Render one frame: spotlight RF floor + radiating rings + 3D patch antenna."""
    fb = [[BG_RGB] * w for _ in range(h)]
    az = -0.78 + phase * 2.0 * math.pi
    el = 0.50 + 0.10 * math.sin(phase * 2.0 * math.pi)
    cx = w * 0.5
    cy = h * 0.64
    scale = min(w * 0.0075, h * 0.0175)

    # 1. Background radial spotlight + faint RF wavefront ripples
    for y in range(h):
        dy = (y - cy * 0.86) / (h * 0.58)
        for x in range(w):
            dx = (x - cx) / (w * 0.42)
            d = math.hypot(dx, dy)
            spot = math.exp(-d * d * 2.4)
            # Propagating concentric waves radiating out
            ripple = math.sin(d * 10.5 - phase * 4.0 * math.pi)
            ring = max(0.0, ripple) ** 3 * math.exp(-d * 1.45) * 0.42
            rgb = _mix(BG_RGB, (20, 44, 74), spot * 0.75)
            if ring > 0.02:
                rgb = _mix(rgb, _palette(min(1.0, d * 0.85), WAVE_STOPS), ring)
            fb[y][x] = rgb

    # 2. Compute 3D elliptical wavefronts rising above the radiating patch (split back/front)
    back_rings = []
    front_rings = []
    for k in range(3):
        p = (phase * 2.0 + k / 3.0) % 1.0
        r_ring = 5.5 + 21.5 * p
        z_ring = 4.5 + 16.5 * p
        alpha = max(0.0, 0.94 * (1.0 - p) ** 1.05)
        wcol = _palette(0.28 + 0.68 * p, WAVE_STOPS)
        steps = 96
        for s in range(steps):
            ang = 2.0 * math.pi * s / steps
            sx, sy, depth = _project(
                (r_ring * math.cos(ang), r_ring * math.sin(ang), z_ring),
                az, el, cx, cy, scale,
            )
            ix, iy = int(round(sx)), int(round(sy))
            if 0 <= ix < w and 0 <= iy < h:
                (back_rings if depth > 0 else front_rings).append((ix, iy, wcol, alpha))

    for ix, iy, wcol, alpha in back_rings:
        fb[iy][ix] = _mix(fb[iy][ix], wcol, alpha)

    # 3. Back-to-front painter-sorted 3D faces of the patch PCB
    projected = []
    for verts, normal, base_rgb, is_top_patch in _FACES:
        pts3 = [_project(v, az, el, cx, cy, scale) for v in verts]
        # Backface culling in screen space
        x0, y0, _ = pts3[0]
        x1, y1, _ = pts3[1]
        x2, y2, _ = pts3[2]
        cross = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
        if not is_top_patch and normal == (0, 0, -1):
            continue
        depth = sum(p[2] for p in pts3) / 4.0
        pts2 = [(p[0], p[1]) for p in pts3]
        col = _shade(base_rgb, normal, az, el)
        projected.append((depth, pts2, col, is_top_patch, cross))

    # Draw deepest faces first, always keeping the top radiating patch face on top
    projected.sort(key=lambda item: (1 if item[3] else 0, -item[0]))
    pulse = 0.5 + 0.5 * math.sin(phase * 4.0 * math.pi)
    for _, pts2, col, is_top_patch, _ in projected:
        xs = [p[0] for p in pts2]
        ys = [p[1] for p in pts2]
        min_x = max(0, int(math.floor(min(xs))))
        max_x = min(w - 1, int(math.ceil(max(xs))))
        min_y = max(0, int(math.floor(min(ys))))
        max_y = min(h - 1, int(math.ceil(max(ys))))
        pcx = sum(xs) * 0.25
        pcy = sum(ys) * 0.25
        span = max(1.0, max(xs) - min(xs))
        for py in range(min_y, max_y + 1):
            for px in range(min_x, max_x + 1):
                if _point_in_poly(px + 0.5, py + 0.5, pts2):
                    if is_top_patch:
                        # Subtle TM10 standing-wave copper heat shimmer across patch center
                        d_center = min(1.0, abs(px - pcx) / (span * 0.55) + abs(py - pcy) / (span * 0.7))
                        heat = max(0.0, 1.0 - d_center) * (0.45 + 0.55 * pulse)
                        fb[py][px] = _mix(col, (255, 240, 168), heat * 0.78)
                    else:
                        fb[py][px] = col

    # 4. Crisp edge-highlight border on the FR4 slab + glowing patch rim
    for ring_pts, rim_rgb, mix_a in (
        ([_project(v, az, el, cx, cy, scale) for v in [(-20, -20, 3.0), (20, -20, 3.0), (20, 20, 3.0), (-20, 20, 3.0)]],
         (52, 211, 153), 0.70),
        ([_project(v, az, el, cx, cy, scale) for v in _TOP_PATCH_FACE[0]],
         (254, 240, 138), 0.85),
    ):
        for i in range(4):
            ax_, ay_, _ = ring_pts[i]
            bx_, by_, _ = ring_pts[(i + 1) % 4]
            dist = max(1, int(math.hypot(bx_ - ax_, by_ - ay_) * 1.4))
            for s in range(dist + 1):
                t = s / dist
                ix = int(round(ax_ + (bx_ - ax_) * t))
                iy = int(round(ay_ + (by_ - ay_) * t))
                if 0 <= ix < w and 0 <= iy < h:
                    fb[iy][ix] = _mix(fb[iy][ix], rim_rgb, mix_a)

    # 4b. Front half of 3D wave rings passes in front of the PCB
    for ix, iy, wcol, alpha in front_rings:
        fb[iy][ix] = _mix(fb[iy][ix], wcol, alpha)

    # 5. Frame subtle corner HUD ticks inside the viewport
    tick = (72, 96, 128)
    for tx, ty in ((0, 0), (1, 0), (2, 0), (0, 1),
                   (w - 1, 0), (w - 2, 0), (w - 3, 0), (w - 1, 1),
                   (0, h - 1), (1, h - 1), (2, h - 1), (0, h - 2),
                   (w - 1, h - 1), (w - 2, h - 1), (w - 3, h - 1), (w - 1, h - 2)):
        fb[ty][tx] = tick

    return fb


def antenna_intro(frames=34, delay=0.042):
    """Render an interactive rotating 3D microstrip patch antenna + E-field waves."""
    if not enabled():
        return
    utf8 = _supports_utf8()
    tw = _term_width()
    w = min(68, tw - 4)
    if w % 2 == 1:
        w -= 1
    h = 28  # 14 crisp half-block terminal rows
    term_rows = h // 2
    hud_rows = term_rows + 1  # framebuffer + 1 telemetry row

    _write(HIDE_CURSOR + "\n")
    try:
        # Reserve space atomically
        _write("\n" * hud_rows)
        for f in range(frames):
            phase = f / float(frames)
            fb = _raster_scene(w, h, phase)
            rows = _render_fb_to_ansi(fb, w, h, utf8)
            az_deg = int(((-45.0 + 360.0 * phase) % 360.0))
            s11 = -4.2 - 18.2 * (0.5 - 0.5 * math.cos(min(1.0, phase * 1.25) * math.pi))
            bar_n = 14
            fill = int(round((f + 1) / float(frames) * bar_n))
            b_full = ("█" if utf8 else "#") * fill
            b_empty = ("░" if utf8 else ".") * (bar_n - fill)
            hud = (
                f"  {_fg(STEEL, 'AZ')} {_fg(ICE, f'{az_deg:03d}°')}  "
                f"{_fg(MUTED, '|')}  {_fg(STEEL, 'TM10')} {_fg(ICE, '2.45 GHz')}  "
                f"{_fg(MUTED, '|')}  {_fg(AMBER, 'S11')} {_fg(ICE, f'{s11:5.1f} dB')}  "
                f"{_fg(AMBER, b_full)}{_fg(MUTED, b_empty)}"
            )
            buf = [f"\033[{hud_rows}A"]
            for line in rows:
                buf.append(f"\r  {line}\033[K\n")
            buf.append(f"\r{hud}\033[K\n")
            _write("".join(buf))
            time.sleep(delay)
    finally:
        _write(SHOW_CURSOR)


def _s11_trace(frames=16, width=52, delay=0.028):
    """Sweep a framed VNA S11 return-loss curve locking onto a 2.45 GHz notch."""
    utf8 = _supports_utf8()
    dot = "●" if utf8 else "*"
    hch = "─" if utf8 else "-"
    w = min(width, _term_width() - 16)
    if w < 24:
        return
    _write(HIDE_CURSOR)
    try:
        _write("\n")
        for f in range(frames):
            draw = int(round((f + 1) / float(frames) * w))
            out = []
            for i in range(w):
                if i < draw:
                    # Sharp notch at 52% (2.45 GHz resonance)
                    u = (i / float(w - 1) - 0.52) / 0.085
                    notch = math.exp(-u * u)
                    if notch > 0.72:
                        ch = "v" if not utf8 else "▼"
                        out.append(_fg(AMBER, ch))
                    elif notch > 0.35:
                        out.append(_fg(STEEL, "_" if not utf8 else "▄"))
                    elif notch > 0.14:
                        out.append(_fg(STEEL, "-" if not utf8 else "─"))
                    else:
                        out.append(_fg(MUTED, hch))
                elif i == draw and draw < w:
                    out.append(_fg(ICE, dot))
                else:
                    out.append(" ")
            db = -3.0 - 19.4 * max(0.0, 1.0 - abs(draw / float(w) - 0.52) / 0.18)
            _write(f"\033[1A\r  {_fg(MUTED, 'S11')} [{''.join(out)}] {_fg(AMBER, f'{db:5.1f} dB')}\033[K\n")
            time.sleep(delay)
    finally:
        _write(SHOW_CURSOR)


def banner(title="AEDT Link", subtitle="Python + PyAEDT setup for ANSYS Electronics Desktop"):
    """Play 3D rotating patch intro, laser-swept wordmark, and S11 resonance trace."""
    if not enabled():
        return
    utf8 = _supports_utf8()
    tw = _term_width()
    use_wordmark = title.strip().lower() == "aedt link"

    antenna_intro(frames=34, delay=0.042)

    _write(HIDE_CURSOR + "\n")
    try:
        if use_wordmark:
            art = WORDMARK if (utf8 and tw >= 68) else WORDMARK_ASCII
            rows = len(art)
            _write("\n" * rows)
            for f in range(14):
                phase = f / 13.0
                buf = [f"\033[{rows}A"]
                for r_i, line in enumerate(art):
                    colored = _color_text(line, SPECULAR_STOPS, phase=phase - r_i * 0.04)
                    buf.append(f"\r  {BOLD}{colored}\033[K\n")
                _write("".join(buf))
                time.sleep(0.038)
        else:
            prefix = "  "
            for i, ch in enumerate(title):
                rgb = _palette(i / max(1, len(title) - 1), SPECULAR_STOPS)
                prefix += f"{BOLD}{_fg(rgb, ch)}"
                _write(f"\r{prefix}{_fg(AMBER, '_')}")
                time.sleep(0.03)
            _write(f"\r{prefix} \n")

        rule_len = min(66, tw - 4)
        rule_ch = "─" if utf8 else "-"
        _write(f"  {_color_text(rule_ch * rule_len, [MUTED, STEEL, AMBER, MUTED], phase=0.0)}\n")
        if subtitle:
            _write(f"  {_fg(ICE, subtitle)}\n")
        _s11_trace(frames=16, width=min(50, tw - 20), delay=0.024)
        _write("\n")
    finally:
        _write(SHOW_CURSOR)


class Spinner:
    """Animated signal-bar spinner with live elapsed timer settling on [ OK ] / [FAIL]."""

    BARS_UTF8 = ("▏", "▎", "▍", "▌", "▋", "▊", "▉", "█", "▉", "▊", "▋", "▌", "▍", "▎")
    BARS_ASCII = ("|   ", "=|  ", "==| ", "===|", " ===", "  ==", "   =", "    ")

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
        utf8 = _supports_utf8()
        glyphs = self.BARS_UTF8 if utf8 else self.BARS_ASCII
        i = 0
        _write(HIDE_CURSOR)
        while not self._stop.is_set():
            elapsed = time.monotonic() - self._t0
            if utf8:
                bar = []
                for k in range(4):
                    idx = (i - k * 2) % len(glyphs)
                    c = _palette(k / 3.0, [STEEL, ICE, AMBER])
                    bar.append(_fg(c, glyphs[idx]))
                tag = f"[{''.join(bar)}]"
            else:
                tag = f"[{_fg(STEEL, glyphs[i % len(glyphs)])}]"
            _write(f"\r  {tag} {self.label} {_fg(MUTED, f'{elapsed:4.1f}s')}\033[K")
            i += 1
            time.sleep(0.07)

    def __exit__(self, exc_type, _exc, _tb):
        if not enabled():
            return False
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1.0)
        elapsed = time.monotonic() - self._t0
        ok = self._ok and exc_type is None
        tag = _fg(GREEN, "[ OK ]") if ok else _fg(RED, "[FAIL]")
        _write(f"\r  {tag} {self.label} {_fg(MUTED, f'({elapsed:.1f}s)')}\033[K\n{SHOW_CURSOR}")
        return False


def ready(text="PyAEDT is ready"):
    """Animated RF signal-lock finale converging cleanly onto '((( PyAEDT is ready )))'."""
    final = f"((( {text} )))"
    if not enabled():
        print(final)
        return
    utf8 = _supports_utf8()
    block_on = "█" if utf8 else "#"
    block_off = "░" if utf8 else "."
    meter_w = 16
    _write("\n" + HIDE_CURSOR)
    try:
        steps = [
            f"    . {text} .    ",
            f"   (  {text}  )   ",
            f"  ((  {text}  ))  ",
            f" (((  {text}  ))) ",
            f"  (( {text} ))   ",
            f" ((( {text} )))   ",
        ]
        for i in range(12):
            s = steps[min(i, len(steps) - 1)]
            fill = min(meter_w, int(round((i + 1) / 10.0 * meter_w)))
            meter = _fg(GREEN if fill == meter_w else STEEL, block_on * fill) + _fg(MUTED, block_off * (meter_w - fill))
            state = _fg(GREEN, "LOCKED") if fill == meter_w else _fg(AMBER, "TUNING")
            colored = _color_text(s, [STEEL, ICE, AMBER, GREEN], phase=i * 0.11)
            _write(f"\r  {BOLD}{colored}{RESET}  {state} {meter}\033[K")
            time.sleep(0.085)
        _write("\n\n")
    finally:
        _write(SHOW_CURSOR)


def demo():
    """Run a full visual preview of all terminal animations."""
    if not enabled():
        print("AEDT Link")
        print("[ OK ] Detecting ANSYS Electronics Desktop")
        print("[ OK ] Preparing Python environment (.venv)")
        print("[ OK ] Connecting to HFSS")
        print("((( PyAEDT is ready )))")
        return
    banner("AEDT Link", "Interactive terminal demo  ·  python fx.py")
    for label, secs in (
        ("Detecting ANSYS Electronics Desktop", 1.1),
        ("Preparing Python environment (.venv)", 1.2),
        ("Launching HFSS & building patch antenna", 1.2),
    ):
        with Spinner(label):
            time.sleep(secs)
    ready("PyAEDT is ready")


if __name__ == "__main__":
    demo()
