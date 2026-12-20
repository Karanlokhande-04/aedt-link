"""
AEDT Link - one-click connection between Python and ANSYS Electronics Desktop (AEDT).

  1. Pre-flight checks (Python, disk, internet, folder problems, AEDT install)
  2. Creates a private virtual environment (.venv) and installs PyAEDT
  3. Launches AEDT, builds a tiny HFSS patch-antenna model, leaves AEDT open
  4. Everything is written to quickstart_log.txt so a student can send it to you for help

Usage:  python quickstart.py [--check] [--version 2025.1] [--student] [--headless] [--reset]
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
            drive + r"\Program Files\ANSYS Inc\v*\AnsysEM",
            drive + r"\Program Files\ANSYS Inc\ANSYS Student\v*\AnsysEM",
            drive + r"\Program Files\ANSYS Inc\ANSYS Student\v*\AnsysEMSV",
        ]
    patterns.append("/opt/AnsysEM/v*/Linux64")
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
            "right-click the ZIP -> Extract All, then run RUN_ME.bat from the extracted folder")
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

    # Disk space
    try:
        free = shutil.disk_usage(HERE).free / 1e9
        if free < 1.5:
            add("FAIL", f"Disk space ({free:.1f} GB free)", "need at least 1.5 GB free")
        else:
            add("OK", f"Disk space ({free:.1f} GB free)")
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
        if fx is not None:
            with fx.Spinner("Creating private Python environment (.venv)"):
                venv.create(VENV_DIR, with_pip=True)
        else:
            venv.create(VENV_DIR, with_pip=True)
    if pyaedt_installed():
        print("PyAEDT already installed - skipping download.")
        return True
    banner("Installing PyAEDT (1-3 minutes, needs internet)")
    net = ["--retries", "5", "--timeout", "60"]
    run([venv_python(), "-m", "pip", "install", "--upgrade", "pip"] + net)  # non-fatal
    code, out = run([venv_python(), "-m", "pip", "install", "pyaedt"] + net)
    if code != 0 or not pyaedt_installed():
        print("\nPyAEDT install FAILED. Likely causes:\n"
              "  - Internet dropped / college firewall -> use a mobile hotspot and run again\n"
              "  - Very new or very old Python -> install Python 3.12 and run again\n"
              "  - Antivirus blocking pip -> pause it briefly\n"
              "  - Then run RUN_ME.bat --reset to start clean")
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
     "then run again. Student edition? use RUN_ME.bat --student"),
    (r"pythoncom|win32com|pywintypes", "Windows COM component missing. Run: .venv\\Scripts\\pip install pywin32  then retry."),
    (r"ModuleNotFoundError|ImportError", "Environment is damaged. Run RUN_ME.bat --reset"),
    (r"not a valid executable",
     "AEDT executable was not found at the expected path. Reinstall or repair ANSYS, or try RUN_ME.bat --version 2025.1"),
    (r"version.*not (found|installed)|ANSYSEM_ROOT|AEDT.*not.*found",
     "AEDT version mismatch. Try RUN_ME.bat --version 2025.1 (use YOUR installed version)"),
    (r"already running|\bports?\b|grpc|timeout|timed out|Failed to connect",
     "AEDT is busy or hung. Close ALL AEDT windows (also in Task Manager: 'ansysedt.exe') and run again."),
    (r"Permission|Access is denied", "Permission problem. Move the folder to C:\\pyaedt-quickstart and retry."),
]


def diagnose(text):
    # Drop benign startup lines so 'gRPC port' / 'ANSYSEM_ROOT*' don't trigger false hits.
    filtered = "\n".join(
        line for line in text.splitlines()
        if not line.startswith(("PyAEDT INFO:", "CONNECTED to AEDT"))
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
    ap.add_argument("--version", help="AEDT version, e.g. 2025.1 (default: newest found)")
    ap.add_argument("--student", action="store_true", help="force student edition")
    ap.add_argument("--headless", action="store_true", help="no AEDT window")
    ap.add_argument("--reset", action="store_true", help="delete .venv and start clean")
    args = ap.parse_args()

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
        print("PyAEDT is ready. After ANSYS finishes installing, double-click RUN_ME.bat again.")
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


if __name__ == "__main__":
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
