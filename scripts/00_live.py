"""Open an interactive Python session with `hfss` already connected to AEDT.

Launched by 2_LAUNCH.bat (option 3/4, `python -i scripts/00_live.py`).
Flags:  --version 2025.1   --student   --headless   --attach
"""
import argparse
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import quickstart  # noqa: E402


def _parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Interactive PyAEDT HFSS session")
    ap.add_argument("--version", help="AEDT version, e.g. 2025.1 (default: newest found)")
    ap.add_argument("--student", action="store_true", help="force student_version=True")
    ap.add_argument("--headless", action="store_true", help="no AEDT window")
    ap.add_argument("--attach", action="store_true", help="attach to an already-open AEDT (new_desktop=False)")
    return ap.parse_args(argv)


def _pick_install(args, installs):
    if args.version:
        match = [i for i in installs if i[0] == args.version]
        ver, student, _ = match[0] if match else (args.version, args.student, "")
    elif installs:
        ver, student, _ = installs[0]
    else:
        return None
    return ver, (student or args.student)


def main(argv=None):
    args = _parse_args(argv)
    installs = quickstart.detect_aedt()
    picked = _pick_install(args, installs)
    if picked is None:
        print("No ANSYS Electronics Desktop installation found.")
        print("Install AEDT first (run 1_SETUP.bat for details), then try again.")
        sys.exit(2)

    ver, student = picked
    proj_dir = quickstart.projects_dir()
    proj = os.path.join(proj_dir, "PyAEDT_Live_" + time.strftime("%Y%m%d_%H%M%S") + ".aedt")

    try:
        from ansys.aedt.core import Hfss
    except ImportError:
        from pyaedt import Hfss

    new_desktop = not args.attach
    print(f"Connecting to AEDT {ver}{' (student)' if student else ''} "
          f"({'new session' if new_desktop else 'attaching to open window'}) ...")
    print(f"Project file: {proj}")

    kw = dict(
        project=proj,
        design="LiveDesign",
        solution_type="Modal",
        version=ver,
        non_graphical=args.headless,
        student_version=student,
        close_on_exit=False,
    )
    try:
        hfss = Hfss(new_desktop=new_desktop, **kw)
    except TypeError:
        hfss = Hfss(new_desktop_session=new_desktop, **kw)

    print("\nReady! The `hfss` variable is connected.")
    print("Try:  hfss.modeler.create_box([0, 0, 0], [10, 10, 1.6], name='Sub', material='FR4_epoxy')")
    print("Save: hfss.save_project()")
    print("To detach and keep AEDT open:")
    print("  hfss.release_desktop(close_projects=False, close_desktop=False)")
    print("To reconnect in a new terminal later:")
    print(f"  2_LAUNCH.bat (option 4), or: .venv\\Scripts\\python -i scripts\\00_live.py --attach --version {ver}{' --student' if student else ''}\n")
    return hfss


if __name__ == "__main__":
    try:
        hfss = main()
    except SystemExit as exc:
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(exc.code if isinstance(exc.code, int) else 1)
