"""
AEDT Link - Python and PyAEDT setup for ANSYS Electronics Desktop (AEDT).

Modes:
  python quickstart.py --setup [--yes]     System report, storage guide, permission-gated install
  python quickstart.py --menu              Interactive launcher (demo, script, live, Jupyter, repair)
  python quickstart.py [--check] [--version 2025.1] [--student] [--headless] [--reset]
"""
import argparse
import glob
import os
import platform
import re
import shutil
import subprocess
import sys
import urllib.request
import venv
import webbrowser

try:
    import fx
except Exception:
    fx = None

HERE = os.path.dirname(os.path.abspath(__file__))
VENV_DIR = os.path.join(HERE, ".venv")
LOG_PATH = os.path.join(HERE, "quickstart_log.txt")
ANSYS_URL = "https://www.ansys.com/academic/students/ansys-electronics-desktop-student"


# ------------------------------------------------------------------ logging
class Tee:
    def __init__(self, *streams):
        self.streams = streams

    def write(self, s):
        for st in self.streams:
            try:
                st.write(s)
                st.flush()
            except Exception:
                pass

    def flush(self):
        pass


def banner(msg):
    print("\n" + "=" * 62 + f"\n  {msg}\n" + "=" * 62)


def run(cmd):
    """Run a command, stream its output to screen + log, return (code, full_output)."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", errors="replace", env=env)
    out = []
    for line in p.stdout:
        print(line, end="")
        out.append(line)
    p.wait()
    return p.returncode, "".join(out)


# ---------------------------------------------------------------- detect AEDT
def detect_aedt():
    """Return list of (version, is_student, path), newest first."""
    found = {}
    for key, val in os.environ.items():
        m = re.fullmatch(r"(ANSYSEM|ANSYSEMSV)_ROOT(\d{2})(\d)", key)
        if m and os.path.isdir(val):
            # PyAEDT keys installed versions by env var prefix (ANSYSEMSV_ROOT* -> SV),
            # so passing student_version=True for ANSYSEM_ROOT* fails its version check.
            found[(f"20{m.group(2)}.{m.group(3)}", m.group(1) == "ANSYSEMSV")] = val
    patterns = []
    for drive in ("C:", "D:", "E:"):
        patterns += [
            drive + r"\Program Files\AnsysEM\v*\Win64",
            drive + r"\Program Files\ANSYS Inc\v*\Win64",
            drive + r"\Program Files\ANSYS Inc\v*\AnsysEM",
            drive + r"\Program Files\ANSYS Inc\ANSYS Student\v*\AnsysEM",
            drive + r"\Program Files\ANSYS Inc\ANSYS Student\v*\AnsysEMSV",
        ]
    patterns += [
        "/opt/AnsysEM/v*/Linux64",
        "/usr/local/AnsysEM/v*/Linux64",
        os.path.expanduser("~/AnsysEM/v*/Linux64"),
    ]
    for pat in patterns:
        for p in glob.glob(pat):
            m = re.search(r"v(\d{2})(\d)", p)
            if m:
                found.setdefault((f"20{m.group(1)}.{m.group(2)}", "student" in p.lower()), p)
    return sorted(((v, s, p) for (v, s), p in found.items()), reverse=True)


# ------------------------------------------------------------------ venv
def venv_python():
    sub, exe = ("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")
    return os.path.join(VENV_DIR, sub, exe)


def venv_healthy():
    if not os.path.exists(venv_python()):
        return False
    try:
        return subprocess.run([venv_python(), "--version"], capture_output=True).returncode == 0
    except Exception:
        return False


def pyaedt_installed():
    if not venv_healthy():
        return False
    return subprocess.run([venv_python(), "-c", "import ansys.aedt.core"],
                          capture_output=True).returncode == 0


# ------------------------------------------------------------- pre-flight
def internet_ok():
    try:
        urllib.request.urlopen("https://pypi.org/simple/pip/", timeout=8)
        return True
    except Exception:
        return False


def preflight(installs):
    """Return list of (level, name, detail). Levels: OK, WARN, FAIL."""
    res = []
    add = lambda lvl, name, det="": res.append((lvl, name, det))
    low = HERE.lower()

    # OS
    if os.name == "nt":
        add("OK", "Windows")
    else:
        add("WARN", "Operating system", "AEDT student edition + this tool are meant for Windows")

    # Python
    v = sys.version_info
    ver = f"{v.major}.{v.minor}.{v.micro}"
    if v < (3, 10):
        add("FAIL", f"Python {ver}", "too old - install Python 3.12 from python.org (tick 'Add to PATH')")
    else:
        add("OK", f"Python {ver}")

    # Folder problems
    if ".zip" in low or re.search(r"[\\/]temp(?:[\\/]|$)", low):
        add("FAIL", "Running from inside a ZIP / temp folder",
            "right-click the ZIP -> Extract All, then run 1_SETUP.bat from the extracted folder")
    else:
        add("OK", "Folder location")
    if not HERE.isascii():
        add("WARN", "Folder path has non-English characters",
            "move the folder to something simple like C:\\pyaedt-quickstart")
    if "onedrive" in low:
        add("WARN", "Folder is inside OneDrive",
            "sync can lock files - move it to C:\\pyaedt-quickstart")
    if len(HERE) > 120:
        add("WARN", "Folder path is very long", "move it closer to the drive root")

    # Disk space - check HERE (.venv) and best ANSYS drive
    try:
        free_here = shutil.disk_usage(HERE).free / 1e9
        drives = _all_drives_info()
        best = _recommended_ansys_drive(drives)
        free_ansys = best[1] if best else max((f for _, f, _ in drives), default=free_here)
        if free_here < 1.5:
            add("FAIL", f"Disk space HERE ({free_here:.1f} GB free)", "need 1.5 GB free for .venv")
        else:
            add("OK", f"Disk space HERE ({free_here:.1f} GB free)")
        if free_ansys < 20:
            add("WARN", f"Disk space ANSYS ({free_ansys:.1f} GB free)", "need ~20 GB free for ANSYS Student")
        else:
            add("OK", f"Disk space ANSYS ({free_ansys:.1f} GB free)")
    except Exception:
        pass

    # PyAEDT / internet
    if pyaedt_installed():
        add("OK", "PyAEDT already installed")
    else:
        if internet_ok():
            add("OK", "Internet (PyAEDT will be downloaded)")
        else:
            add("FAIL", "No internet / pypi.org blocked",
                "connect to Wi-Fi or a mobile hotspot (college proxies sometimes block pip)")

    # AEDT
    if installs:
        v0, s0, p0 = installs[0]
        add("OK", f"ANSYS AEDT {v0}{' (student)' if s0 else ''} found", p0)
        if tuple(map(int, v0.split("."))) < (2022, 2):
            add("WARN", f"AEDT {v0} is old", "PyAEDT works best with AEDT 2022 R2 or newer")
    else:
        add("MISSING", "ANSYS Electronics Desktop NOT installed",
            "free Student edition: " + ANSYS_URL)
        res.extend(_ansys_readiness_checks())
    return res


def print_table(rows):
    banner("Pre-flight check")
    for lvl, name, det in rows:
        tag = {"OK": "[ OK ]", "WARN": "[WARN]", "FAIL": "[FAIL]", "MISSING": "[ !! ]"}[lvl]
        print(f" {tag} {name}" + (f"\n         -> {det}" if det else ""))


# ----------------------------------------------------------- ANSYS readiness (shown when AEDT is missing)


def _is_64bit_windows():
    if os.name != "nt":
        return False
    machine = platform.machine()
    if machine.endswith("64"):
        return True
    if os.environ.get("PROCESSOR_ARCHITEW6432"):
        return True
    return os.environ.get("PROCESSOR_ARCHITECTURE", "").endswith("64")


def _best_drive_free_gb():
    best = 0.0
    if os.name == "nt":
        import string

        for d in string.ascii_uppercase:
            root = d + ":\\"
            if os.path.exists(root):
                try:
                    best = max(best, shutil.disk_usage(root).free / 1e9)
                except Exception:
                    pass
    else:
        try:
            best = shutil.disk_usage(HERE).free / 1e9
        except Exception:
            pass
    return best


def _total_ram_gb():
    if os.name != "nt":
        return None
    try:
        import ctypes

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        ms = MEMORYSTATUSEX()
        ms.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):
            return ms.ullTotalPhys / 1e9
    except Exception:
        pass
    return None


def _ansys_readiness_checks():
    """Rows printed under the ANSYS-missing message: 'Can this laptop run ANSYS?'."""
    res = []
    add = lambda lvl, name, det="": res.append((lvl, name, det))

    if _is_64bit_windows():
        add("OK", "Can this laptop run ANSYS? - 64-bit Windows", platform.machine())
    else:
        add("WARN", "Can this laptop run ANSYS? - 64-bit Windows",
            "ANSYS needs 64-bit Windows")

    best = _best_drive_free_gb()
    if best >= 20:
        add("OK", "Can this laptop run ANSYS? - free disk space",
            f"{best:.1f} GB free on the best drive")
    else:
        add("WARN", "Can this laptop run ANSYS? - free disk space",
            f"Only {best:.1f} GB free on the best drive; ANSYS Student needs about 20 GB")

    ram = _total_ram_gb()
    if ram is None:
        add("WARN", "Can this laptop run ANSYS? - RAM", "Could not read total RAM")
    elif ram >= 8:
        add("OK", "Can this laptop run ANSYS? - RAM", f"{ram:.1f} GB total RAM")
    else:
        add("WARN", "Can this laptop run ANSYS? - RAM",
            f"Only {ram:.1f} GB total RAM; ANSYS works best with 8 GB or more")

    return res


def _all_drives_info():
    """Return list of (root, free_gb, total_gb) for accessible drives."""
    out = []
    if os.name == "nt":
        import string

        for d in string.ascii_uppercase:
            root = d + ":\\"
            if os.path.exists(root):
                try:
                    u = shutil.disk_usage(root)
                    out.append((root, u.free / 1e9, u.total / 1e9))
                except Exception:
                    pass
    else:
        try:
            u = shutil.disk_usage(HERE)
            out.append((os.path.abspath(os.sep), u.free / 1e9, u.total / 1e9))
        except Exception:
            pass
    return out


def _recommended_ansys_drive(drives):
    """Return (root, free_gb) for the best drive with >= 20 GB free, or None."""
    eligible = [(root, free) for root, free, _ in drives if free >= 20.0]
    if not eligible:
        return None
    return max(eligible, key=lambda x: x[1])


def _os_label():
    bits = "64-bit" if (_is_64bit_windows() or sys.maxsize > 2**32) else "32-bit"
    if os.name == "nt":
        try:
            build = sys.getwindowsversion().build
            ver = "Windows 11" if build >= 22000 else f"Windows {platform.release()}"
        except Exception:
            ver = f"Windows {platform.release()}"
        return f"{ver} ({bits})"
    return f"{platform.system()} {platform.release()} ({bits})"


def _print_system_report(installs):
    banner("System specifications & storage")
    ram = _total_ram_gb()
    cpus = os.cpu_count() or "?"
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    print(f"  OS:       {_os_label()}")
    print(f"  CPU:      {cpus} logical cores")
    if ram is None:
        print("  RAM:      unknown (ANSYS needs 8 GB min, 16 GB recommended)")
    else:
        note = "OK" if ram >= 8 else "LOW - 8 GB+ recommended"
        rec = "16 GB+ recommended for large solves" if 8 <= ram < 16 else ""
        extra = f" [{note}{', ' + rec if rec else ''}]"
        print(f"  RAM:      {ram:.1f} GB total{extra}")
    print(f"  Python:   {py_ver} ({sys.executable})")
    print(f"  Folder:   {HERE}")
    print(f"  Projects: {projects_dir()}")

    drives = _all_drives_info()
    if drives:
        here_drive = os.path.splitdrive(os.path.abspath(HERE))[0].upper() + "\\" if os.name == "nt" else os.path.abspath(os.sep)
        best = _recommended_ansys_drive(drives)
        print("\n  Storage by drive:")
        for root, free, total in drives:
            tags = []
            if root.upper() == here_drive.upper():
                tags.append("tool / .venv ~1.5 GB")
            if best and root == best[0]:
                tags.append("recommended for ANSYS")
            tag_str = f"  <- {', '.join(tags)}" if tags else ""
            print(f"    {root:<6} {free:6.1f} GB free / {total:6.1f} GB total{tag_str}")
        if not best:
            print("    [WARN] No drive has 20 GB+ free. ANSYS Student needs ~20 GB free space.")
    return drives


def setup_plan(installs, *, reset=False):
    """Return list of dicts describing missing/rebuilt components and disk needs."""
    plan = []
    if reset or not pyaedt_installed():
        action = "Rebuild .venv & install PyAEDT" if reset else "Create .venv & install PyAEDT"
        plan.append({
            "name": action,
            "size": "~150 MB download, ~1.5 GB disk",
            "location": VENV_DIR,
            "auto": True,
        })
    if not installs:
        drives = _all_drives_info()
        best = _recommended_ansys_drive(drives)
        loc = f"{best[0]}Program Files\\ANSYS Inc (recommended)" if (os.name == "nt" and best) else "drive with 20 GB+ free"
        plan.append({
            "name": "ANSYS Electronics Desktop Student (manual installer)",
            "size": "~17 GB download, ~20 GB free disk",
            "location": loc,
            "auto": False,
        })
    return plan


def _ask_yes_no(prompt, default=False, assume_yes=False):
    if assume_yes or os.environ.get("CI"):
        return True
    try:
        ans = input(prompt).strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    if not ans:
        return default
    return ans in ("y", "yes")


def run_setup(args):
    """Combined check + permission-gated install flow (used by 1_SETUP.bat)."""
    if fx is not None:
        fx.banner("AEDT Link", "System check & setup")
    installs = detect_aedt()
    _print_system_report(installs)
    rows = preflight(installs)
    print_table(rows)

    if any(l == "FAIL" for l, _, _ in rows):
        print("\nFix the [FAIL] items above before installing, then run 1_SETUP.bat again.")
        sys.exit(1)

    if getattr(args, "check", False):
        print("\nCheck finished (no changes made).")
        return

    plan = setup_plan(installs, reset=args.reset)
    if not plan:
        print("\nEverything is already installed and ready.")
        print("Next step: double-click 2_LAUNCH.bat")
        return

    banner("Installation plan")
    for idx, item in enumerate(plan, 1):
        mode = "automatic" if item["auto"] else "manual download"
        print(f"  {idx}. {item['name']} ({mode})")
        print(f"     Storage:  {item['size']}")
        print(f"     Location: {item['location']}")

    auto_items = [p for p in plan if p["auto"]]
    if auto_items:
        print()
        if not _ask_yes_no("Install PyAEDT into .venv now? [y/N]: ", default=False, assume_yes=args.yes):
            print("Cancelled. Nothing was installed.")
            sys.exit(0)
        banner("Installing Python environment + PyAEDT")
        if not ensure_env(args.reset):
            sys.exit(1)

    if not installs:
        banner("ANSYS Electronics Desktop required")
        print("Free Student edition requires a free Ansys account and manual install.")
        print("Download page:", ANSYS_URL)
        if not os.environ.get("CI") and not args.yes:
            if _ask_yes_no("Open the download page in your browser now? [y/N]: ", default=False):
                try:
                    webbrowser.open(ANSYS_URL)
                except Exception:
                    print("Open this link manually:", ANSYS_URL)
        print("\nAfter ANSYS finishes installing, run 2_LAUNCH.bat.")
        sys.exit(2)

    print("\nSetup complete.")
    print("Next step: double-click 2_LAUNCH.bat")


def _run_demo(args, installs):
    if not installs and not args.version:
        print("No ANSYS Electronics Desktop installation found.")
        print("Run 1_SETUP.bat first to check requirements and see the download link.")
        return 2
    if args.version:
        match = [i for i in installs if i[0] == args.version]
        ver, student, _ = match[0] if match else (args.version, args.student, "")
    else:
        ver, student, _ = installs[0]
    student = student or args.student
    banner(f"Connecting to AEDT {ver}{' (student)' if student else ''}")
    proj_dir = projects_dir()
    print("Projects folder:", proj_dir)
    demo_path = os.path.join(HERE, "_demo_run.py")
    with open(demo_path, "w", encoding="utf-8") as f:
        f.write(DEMO)
    code, out = run([venv_python(), demo_path, ver, "1" if student else "0",
                     "1" if args.headless else "0", proj_dir])
    if code != 0:
        diagnose(out)
        return 1
    print("\nSUCCESS - PyAEDT is connected to AEDT.")
    if fx is not None:
        fx.ready("PyAEDT is ready")
    return 0


def _launch_jupyter():
    vpy = venv_python()
    check = subprocess.run([vpy, "-c", "import jupyterlab"], capture_output=True)
    if check.returncode != 0:
        print("\nJupyterLab is not installed in .venv (~150 MB download, ~350 MB disk).")
        if not _ask_yes_no("Install JupyterLab into .venv now? [y/N]: ", default=False):
            print("Cancelled.")
            return 0
        code, _ = run([vpy, "-m", "pip", "install", "jupyterlab"])
        if code != 0:
            print("JupyterLab install failed. Check your internet connection and retry.")
            return 1
    scripts_dir = os.path.join(HERE, "scripts")
    return subprocess.call([vpy, "-m", "jupyterlab", scripts_dir])


def run_menu(args):
    """Single numbered launcher menu (used by 2_LAUNCH.bat)."""
    if not venv_healthy() or not pyaedt_installed():
        print("Environment (.venv + PyAEDT) is not ready yet.")
        print("Run 1_SETUP.bat first.")
        sys.exit(1)

    while True:
        installs = detect_aedt()
        status = f"AEDT {installs[0][0]}{' (student)' if installs[0][1] else ''}" if installs else "AEDT not detected"
        banner(f"AEDT Link - Launcher ({status})")
        print("  1. Connect to AEDT & build patch-antenna demo")
        print("  2. Run a Python script (.py)")
        print("  3. Live interactive session (hfss ready)")
        print("  4. Attach to already-open AEDT (live session)")
        print("  5. Open JupyterLab (scripts\\03_notebook_demo.ipynb)")
        print("  6. System check & setup (1_SETUP.bat)")
        print("  7. Repair environment (rebuild .venv)")
        print("  0. Exit")
        try:
            choice = input("\nSelect an option [1]: ").strip() or "1"
        except (EOFError, KeyboardInterrupt):
            print()
            return

        if choice == "0":
            return
        if choice == "1":
            _run_demo(args, installs)
            return
        if choice == "2":
            try:
                path = input("Path to .py script (or drag & drop here): ").strip().strip('"')
            except (EOFError, KeyboardInterrupt):
                print()
                return
            if not path:
                continue
            if not os.path.isfile(path):
                print(f"File not found: {path}")
                continue
            rc = subprocess.call([venv_python(), path])
            sys.exit(rc)
        if choice in ("3", "4"):
            live_script = os.path.join(HERE, "scripts", "00_live.py")
            cmd = [venv_python(), "-i", live_script]
            if choice == "4":
                cmd.append("--attach")
            if args.version:
                cmd += ["--version", args.version]
            if args.student:
                cmd.append("--student")
            if args.headless:
                cmd.append("--headless")
            sys.exit(subprocess.call(cmd))
        if choice == "5":
            sys.exit(_launch_jupyter())
        if choice == "6":
            run_setup(argparse.Namespace(yes=False, reset=False))
            return
        if choice == "7":
            if _ask_yes_no("Delete and rebuild .venv now? [y/N]: ", default=False):
                ok = ensure_env(reset=True)
                sys.exit(0 if ok else 1)
            continue
        print("Please enter a number from 0 to 7.")


# ----------------------------------------------------------- env + install
def ensure_env(reset=False):
    if reset and os.path.isdir(VENV_DIR):
        print("Removing old environment (.venv) ...")
        shutil.rmtree(VENV_DIR, ignore_errors=True)
    if os.path.isdir(VENV_DIR) and not venv_healthy():
        print("Existing .venv is broken - rebuilding it ...")
        shutil.rmtree(VENV_DIR, ignore_errors=True)
    if not venv_healthy():
        banner("Creating private Python environment (.venv)")
        try:
            if fx is not None:
                with fx.Spinner("Creating private Python environment (.venv)"):
                    venv.create(VENV_DIR, with_pip=True)
            else:
                venv.create(VENV_DIR, with_pip=True)
        except Exception as e:
            print(f"\nFailed to create .venv: {e}")
            print("Check: disk space, permissions, antivirus not blocking")
            return False
    if pyaedt_installed():
        print("PyAEDT already installed - skipping download.")
        return True
    banner("Installing PyAEDT (1-3 minutes, needs internet)")
    net = ["--retries", "5", "--timeout", "60"]
    code, _ = run([venv_python(), "-m", "pip", "install", "--upgrade", "pip"] + net)
    if code != 0:
        print("pip upgrade failed - continuing anyway")
    code, out = run([venv_python(), "-m", "pip", "install", "pyaedt"] + net)
    if code != 0 or not pyaedt_installed():
        print("\nPyAEDT install FAILED. Likely causes:\n"
              "  - Internet dropped / college firewall -> use a mobile hotspot and run again\n"
              "  - Very new or very old Python -> install Python 3.12 and run again\n"
              "  - Antivirus blocking pip -> pause it briefly\n"
              "  - Then run 1_SETUP.bat --reset to start clean")
        return False
    return True


def projects_dir():
    """Return a permanent folder for saved AEDT projects (never Temp)."""
    candidates = []
    if os.name == "nt":
        userprofile = os.environ.get("USERPROFILE") or os.path.expanduser("~")
        candidates.append(os.path.join(userprofile, "Documents", "PyAEDT_Projects"))
    else:
        candidates.append(os.path.join(os.path.expanduser("~"), "Documents", "PyAEDT_Projects"))
    fallback = os.path.join(HERE, "projects")

    for path in candidates:
        low = path.lower()
        if "onedrive" in low or not path.isascii() or re.search(r"[\\/]temp(?:[\\/]|$)", low):
            continue
        try:
            os.makedirs(path, exist_ok=True)
            return path
        except Exception:
            pass

    os.makedirs(fallback, exist_ok=True)
    return fallback


# ------------------------------------------------------------- demo script
DEMO = r'''
import os, sys, time
version, student, headless = sys.argv[1], sys.argv[2] == "1", sys.argv[3] == "1"
proj_dir = sys.argv[4] if len(sys.argv) > 4 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "projects")
os.makedirs(proj_dir, exist_ok=True)

try:
    from ansys.aedt.core import Hfss          # PyAEDT >= 0.9
except ImportError:
    from pyaedt import Hfss                   # older PyAEDT

# unique project name every run -> never collides with old files / lock files
proj = os.path.join(proj_dir, "PyAEDT_Demo_" + time.strftime("%Y%m%d_%H%M%S") + ".aedt")
kw = dict(project=proj, design="PatchAntenna", solution_type="Modal",
          version=version, non_graphical=headless, student_version=student,
          close_on_exit=False)

def launch(new):
    try:
        return Hfss(new_desktop=new, **kw)
    except TypeError:
        return Hfss(new_desktop_session=new, **kw)

print("Starting AEDT - this can take 30-120 seconds, please wait ...")
try:
    hfss = launch(True)
except Exception as e:
    print("Could not start a new AEDT session (%s)\nTrying to attach to an already-open AEDT ..." % e)
    hfss = launch(False)

print("CONNECTED to AEDT", getattr(hfss, "aedt_env_variable", None) or hfss.aedt_version_id)

hfss.modeler.model_units = "mm"
sub = hfss.modeler.create_box([-20, -20, 0], [40, 40, 1.6], name="Substrate", material="FR4_epoxy")
patch = hfss.modeler.create_rectangle("XY", [-14, -9, 1.6], [28, 18], name="Patch")
hfss.assign_perfecte_to_sheets(patch, "Patch_PEC")
print("Model created: substrate + patch")

hfss.save_project()
print("Project saved:", hfss.project_file)
try:
    hfss.release_desktop(close_projects=False, close_desktop=False)   # PyAEDT >= 1.12: keep AEDT open
except TypeError:
    hfss.release_desktop(close_projects=False, close_on_exit=False)   # older PyAEDT
print("DONE - look at the AEDT window!")
'''

# known error text -> plain-English fix
DIAGNOSIS = [
    (r"license|licen[cs]ing|LICENSE", "License problem. Open AEDT manually once, accept the license, "
     "then run again. Student edition? try 2_LAUNCH.bat --student"),
    (r"pythoncom|win32com|pywintypes", "Windows COM component missing. Run: .venv\\Scripts\\pip install pywin32  then retry."),
    (r"ModuleNotFoundError|ImportError", "Environment is damaged. Run 1_SETUP.bat --reset"),
    (r"not a valid executable",
     "AEDT executable was not found at the expected path. Reinstall or repair ANSYS, or try 2_LAUNCH.bat --version 2025.1"),
    (r"version.*not (found|installed)|ANSYSEM_ROOT|AEDT.*not.*found",
     "AEDT version mismatch. Try 2_LAUNCH.bat --version 2025.1 (use YOUR installed version)"),
    (r"already running|\bports?\b|grpc|timeout|timed out|Failed to connect",
     "AEDT is busy or hung. Close ALL AEDT windows (also in Task Manager: 'ansysedt.exe') and run again."),
    (r"Permission|Access is denied", "Permission problem. Move the folder to C:\\pyaedt-quickstart and retry."),
]


def diagnose(text):
    # Drop benign startup lines so 'gRPC port' / 'ANSYSEM_ROOT*' don't trigger false hits.
    benign_prefixes = (
        "PyAEDT INFO:",
        "CONNECTED to AEDT",
        "Starting AEDT -",
        "[info]",
    )
    filtered = "\n".join(
        line for line in text.splitlines()
        if not line.startswith(benign_prefixes)
    )
    hits = [adv for pat, adv in DIAGNOSIS if re.search(pat, filtered, re.I)]
    banner("What probably went wrong")
    for h in hits or ["Unknown error. Send quickstart_log.txt (in this folder) to your instructor."]:
        print(" *", h)
    print("\nFull log saved to:", LOG_PATH)


# --------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="only run pre-flight checks")
    ap.add_argument("--setup", action="store_true", help="system report, storage guide, and permission-gated install")
    ap.add_argument("--yes", "-y", action="store_true", help="auto-confirm prompts in --setup")
    ap.add_argument("--menu", action="store_true", help="open interactive launcher menu")
    ap.add_argument("--version", help="AEDT version, e.g. 2025.1 (default: newest found)")
    ap.add_argument("--student", action="store_true", help="force student edition")
    ap.add_argument("--headless", action="store_true", help="no AEDT window")
    ap.add_argument("--reset", action="store_true", help="delete .venv and start clean")
    args = ap.parse_args()

    if args.setup:
        run_setup(args)
        return
    if args.menu:
        run_menu(args)
        return

    if fx is not None:
        fx.banner("AEDT Link", "Python + PyAEDT setup for ANSYS Electronics Desktop")
        with fx.Spinner("Detecting ANSYS Electronics Desktop"):
            installs = detect_aedt()
    else:
        installs = detect_aedt()
    rows = preflight(installs)
    print_table(rows)

    if any(l == "FAIL" for l, _, _ in rows):
        print("\nFix the [FAIL] items above, then run again.")
        sys.exit(1)
    if args.check:
        print("\nCheck finished." + (" Everything ready!" if installs else
              " Python side is fine - install ANSYS (link above) before class."))
        return

    aedt_missing = not installs and not args.version
    if aedt_missing:
        banner("ANSYS Electronics Desktop is not installed")
        print("The free Student edition is ~17 GB and the download takes 1-2 hours,\n"
              "so install it BEFORE the session. Opening the download page now.\n"
              "(Free account required; it is a normal installer: Next, Next, Finish.)")
        if os.environ.get("CI"):
            print("(CI mode: skipped opening browser -> " + ANSYS_URL + ")")
        else:
            try:
                webbrowser.open(ANSYS_URL)
            except Exception:
                print("Open this link manually:", ANSYS_URL)
        print("\nMeanwhile I will still set up PyAEDT so you are ready.")

    banner("Preparing Python + PyAEDT")
    if not ensure_env(args.reset):
        sys.exit(1)

    if aedt_missing:
        banner("Almost done")
        print("PyAEDT is ready. After ANSYS finishes installing, double-click 2_LAUNCH.bat.")
        if fx is not None:
            fx.ready("PyAEDT is ready")
        sys.exit(2)

    if args.version:
        match = [i for i in installs if i[0] == args.version]
        ver, student, _ = match[0] if match else (args.version, args.student, "")
    else:
        ver, student, _ = installs[0]
    student = student or args.student
    banner(f"Connecting to AEDT {ver}{' (student)' if student else ''}")

    proj_dir = projects_dir()
    print("Projects folder:", proj_dir)
    demo_path = os.path.join(HERE, "_demo_run.py")
    with open(demo_path, "w", encoding="utf-8") as f:
        f.write(DEMO)
    code, out = run([venv_python(), demo_path, ver, "1" if student else "0",
                     "1" if args.headless else "0", proj_dir])
    if code != 0:
        diagnose(out)
        sys.exit(1)
    print("\nSUCCESS - PyAEDT is connected to AEDT.")
    if fx is not None:
        fx.ready("PyAEDT is ready")


def _rotate_log():
    """Keep last 5 runs, each max ~100 KB."""
    try:
        if os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > 100_000:
            for i in range(4, 0, -1):
                src = f"{LOG_PATH}.{i}"
                dst = f"{LOG_PATH}.{i+1}"
                if os.path.exists(src):
                    os.replace(src, dst)
            os.replace(LOG_PATH, f"{LOG_PATH}.1")
    except Exception:
        pass


if __name__ == "__main__":
    _rotate_log()
    log = open(LOG_PATH, "w", encoding="utf-8")
    sys.stdout = Tee(sys.__stdout__, log)
    sys.stderr = sys.stdout
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:
        import traceback
        traceback.print_exc()
        print("\nUnexpected error. Send quickstart_log.txt to your instructor.")
        sys.exit(1)
