<p align="center">
  <img src="assets/banner.svg" alt="AEDT Link" width="100%" />
</p>
<p align="center">
  <img src="assets/hero_patch.gif" alt="Rotating 3D HFSS patch antenna" width="560" />
</p>

# AEDT Link

Sets up Python and [PyAEDT](https://aedt.docs.pyansys.com/) on Windows and opens a small HFSS patch-antenna project to confirm ANSYS Electronics Desktop (AEDT) is reachable. It detects your installed AEDT version automatically.

## Before you start

| Requirement | Details |
|---|---|
| **ANSYS Electronics Desktop** | Free Student edition (~17 GB, 1-2 h download): [Ansys Student download](https://www.ansys.com/academic/students/ansys-electronics-desktop-student) |
| **First-time AEDT launch** | Open AEDT once from the Start menu, accept the license prompt, then close it |
| **Python 3.10+** | Optional - `RUN_ME.bat` installs Python 3.12 via `winget` if missing |

## Usage

1. Click **Code -> Download ZIP**, then right-click the ZIP and choose **Extract All**.
2. Optionally double-click `CHECK_FIRST.bat` to verify Python, disk space, network, and AEDT detection.
3. Double-click `RUN_ME.bat`.
4. If Windows SmartScreen appears, choose **More info -> Run anyway**.
5. AEDT opens with a simple substrate + copper patch model and stays open.

### Options

Pass flags to `RUN_ME.bat` or `python quickstart.py`:

| Flag | Purpose |
|---|---|
| `--check` | Run pre-flight checks only (no venv or install) |
| `--version 2025.1` | Target a specific installed AEDT version |
| `--student` | Force `student_version=True` when launching via PyAEDT |
| `--headless` | Run AEDT without opening its GUI |
| `--reset` | Delete `.venv` and rebuild from scratch |

## Running your own scripts

```bat
.venv\Scripts\python your_script.py
```

## Visuals & console FX

- **README banner** (`assets/banner.svg`): pure SVG/SMIL animation with no scripts so GitHub renders it directly. Edit the `<text>` line marked `<!-- Edit the title text below to rename the banner -->` to change the name.
- **3D antenna preview** (`assets/hero_patch.gif`): 60-frame turntable render matching the `40 × 40 mm` FR4 substrate and `28 × 18 mm` copper patch created by `quickstart.py`.
- **Console animation** (`fx.py`): radio waves, colour-gradient typed title, `[ OK ]` spinners, and the final `((( PyAEDT is ready )))` line. Runs automatically when you double-click `RUN_ME.bat` and turns itself off when output is redirected, in `CI`, or when `NO_COLOR` is set. Run `python fx.py` to preview it.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `ANSYS Electronics Desktop NOT installed` | Install the Student edition from the link above and run `RUN_ME.bat` again (PyAEDT is already set up) |
| `Python is not installed` | Let the automatic install finish, close the window, and run `RUN_ME.bat` again |
| `Running from inside a ZIP / temp folder` | Extract the ZIP first, then run from the extracted folder |
| `No internet / pypi.org blocked` | Switch to a mobile hotspot (campus proxies sometimes block PyPI) |
| Wrong AEDT version selected | Run `RUN_ME.bat --version 2025.1` (match your installed version) |
| `Student Version is not installed` | Some Student installs register under `ANSYSEM_ROOT*` rather than `ANSYSEMSV_ROOT*`; omit `--student` and retry |
| Launch hangs or fails to connect | Close all AEDT windows (and kill `ansysedt.exe` in Task Manager), then retry |
| Anything else | Run `RUN_ME.bat --reset` and share `quickstart_log.txt` |

## Development

Unit tests (no ANSYS install required):

```bat
python -m pytest
```

To test the no-Python first-run experience in Windows Sandbox, see [sandbox/README.md](sandbox/README.md).
