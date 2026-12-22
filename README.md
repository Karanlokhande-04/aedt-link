<p align="center">
  <img src="assets/banner.svg" alt="AEDT Link" width="100%" />
</p>
<p align="center">
  <img src="assets/hero_patch.gif" alt="Rotating 3D HFSS patch antenna" width="560" />
</p>

# AEDT Link

Sets up Python and [PyAEDT](https://aedt.docs.pyansys.com/) on Windows and opens an HFSS patch-antenna project to confirm ANSYS Electronics Desktop (AEDT) is reachable. There are only **two** files to double-click:

1. **`1_SETUP.bat`** — checks your PC specs & storage per drive, shows what is missing (with sizes and install locations), asks your permission, and installs requirements.
2. **`2_LAUNCH.bat`** — opens one simple menu to launch the demo, run any `.py` script, start a live `hfss` session, attach to an open AEDT, open JupyterLab, or repair `.venv`.

## Requirements

| Requirement | Storage / Details |
|---|---|
| **OS** | Windows 10/11 (64-bit) |
| **RAM** | 8 GB minimum (16 GB recommended for larger solves) |
| **Python 3.10+** | ~25 MB download, ~100 MB disk — `1_SETUP.bat` asks before installing Python 3.12 via `winget` |
| **PyAEDT (`.venv`)** | ~150 MB download, ~1.5 GB disk — installed inside this folder's `.venv` |
| **ANSYS Electronics Desktop** | Free Student edition: ~17 GB download, ~20 GB free disk recommended ([Ansys Student download](https://www.ansys.com/academic/students/ansys-electronics-desktop-student)). `1_SETUP.bat` recommends the best drive on your PC. Open AEDT once and accept the license before connecting. |

## Usage

1. Click **Code -> Download ZIP**, then right-click the ZIP and choose **Extract All**.
2. Double-click **`1_SETUP.bat`**. Read the system report and plan, then type `y` to install. (If Windows SmartScreen appears, choose **More info -> Run anyway**.)
3. Double-click **`2_LAUNCH.bat`** and pick an option:
   - `1` — Connect to AEDT and build the patch-antenna demo
   - `2` — Run a Python script (you can also drag a `.py` file directly onto `2_LAUNCH.bat`)
   - `3` — Live interactive prompt (`hfss` already connected)
   - `4` — Attach to an already-open AEDT window
   - `5` — Open JupyterLab (`scripts\03_notebook_demo.ipynb`)
   - `6` — Re-run system check & setup
   - `7` — Repair environment (rebuild `.venv`)

### Command-line flags

Pass flags to `1_SETUP.bat`, `2_LAUNCH.bat`, or `python quickstart.py`:

| Flag | Purpose |
|---|---|
| `--setup` | Full system specs, per-drive storage report, and permission-gated install |
| `--yes` | Skip confirmation prompts in `--setup` (for automation/CI) |
| `--menu` | Open the interactive launcher menu |
| `--check` | Run pre-flight checks only (no venv or install) |
| `--version 2025.1` | Target a specific installed AEDT version |
| `--student` | Force `student_version=True` when launching via PyAEDT |
| `--headless` | Run AEDT without opening its GUI |
| `--reset` | Delete `.venv` and rebuild from scratch |

## After connecting

You only need `1_SETUP.bat` once. After that, put your scripts in `scripts/` and launch them with `2_LAUNCH.bat` (drag-and-drop onto `2_LAUNCH.bat`, menu option `2`, or `.venv\Scripts\python scripts\my_script.py`). Plain `python` in a new terminal uses system Python and fails with `ModuleNotFoundError: ansys`.

Projects are saved to `%USERPROFILE%\Documents\PyAEDT_Projects` (never Windows `Temp`). If `Documents` is inside OneDrive or has non-ASCII characters, it falls back to `projects\` inside this folder.

### What happens on close or crash

| Situation | What happens | What to do |
|---|---|---|
| Script ends normally (`close_desktop=False` / `close_on_exit=False`) | AEDT stays open, Python link ends | Reconnect with `2_LAUNCH.bat` option `4` (or `new_desktop=False`) |
| Terminal closed mid-script | Link ends; AEDT may stay open or close; unsaved work can be lost | Save often; re-run the script |
| AEDT window closed while connected | Next PyAEDT call raises an error | Restart AEDT and the script |
| AEDT crashed or was killed | Leftover `ansysedt.exe` and `.lock` files | End `ansysedt.exe` in Task Manager; reopen with `remove_lock=True` |
| `non_graphical=True` and terminal closed | Hidden AEDT process may keep running | Check Task Manager for `ansysedt.exe` |
| Same project name opened twice | "Project already open" conflict | Use unique timestamped names (as the demo does) |
| Two scripts connected to one AEDT | Conflicts | Keep one active connection at a time |
| Laptop sleeps | Link may drop | Restart AEDT and the script |
| Terminal closed during `analyze()` | Solve may be interrupted | Leave the terminal open until solving finishes |

*(Closing a Jupyter browser tab leaves the kernel running; closing the terminal running `2_LAUNCH.bat` option `5` stops it.)*

## Troubleshooting

| Symptom | Fix |
|---|---|
| `ANSYS Electronics Desktop required` | Install the Student edition on the drive recommended by `1_SETUP.bat`, then run `2_LAUNCH.bat` |
| `Python not installed` | Type `y` when `1_SETUP.bat` offers to install Python 3.12 via `winget`, close the window, and run `1_SETUP.bat` again |
| `Running from inside a ZIP / temp folder` | Extract the ZIP first, then run from the extracted folder |
| `No internet / pypi.org blocked` | Switch to a mobile hotspot (campus proxies sometimes block PyPI) |
| Wrong AEDT version selected | Run `2_LAUNCH.bat --version 2025.1` (match your installed version) |
| `Student Version is not installed` | Some Student installs register under `ANSYSEM_ROOT*` rather than `ANSYSEMSV_ROOT*`; omit `--student` and retry |
| Launch hangs or fails to connect | Close all AEDT windows (and kill `ansysedt.exe` in Task Manager), then retry |
| Anything else | Run `1_SETUP.bat --reset` and share `quickstart_log.txt` |

## Development

Unit tests (no ANSYS install required):

```bat
python -m pytest
```

To test the no-Python first-run experience in Windows Sandbox, see [sandbox/README.md](sandbox/README.md).
