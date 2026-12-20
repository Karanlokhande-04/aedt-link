# PyAEDT Quickstart

One-click connection from Python to **ANSYS Electronics Desktop (AEDT / HFSS)** using [PyAEDT](https://aedt.docs.pyansys.com/).
No file paths to edit - it finds your ANSYS install automatically.

## Step 0 - do this BEFORE the session
| Need | How |
|---|---|
| **ANSYS Electronics Desktop Student** (free, ~17 GB, 1-2 h download) | https://www.ansys.com/academic/students/ansys-electronics-desktop-student |
| Open AEDT once | Start it from the Start menu, accept the license, close it |
| Python 3.10+ | Not needed to pre-install - `RUN_ME.bat` installs it automatically if missing |

## Run
1. Click **Code -> Download ZIP**, then **right-click the ZIP -> Extract All**.
2. (Optional) Double-click **`CHECK_FIRST.bat`** - shows what is ready / missing.
3. Double-click **`RUN_ME.bat`**.
4. If Windows SmartScreen warns: **More info -> Run anyway**.
5. AEDT opens and a small patch-antenna model appears.

## Troubleshooting
| Symptom | Fix |
|---|---|
| "ANSYS not installed" | Install the free Student edition (link above), run again. PyAEDT is already set up. |
| "Python not found" | Allow the automatic install, then close the window and run `RUN_ME.bat` again |
| "Running from inside a ZIP" | Extract the ZIP first |
| "No internet / pypi blocked" | Use a mobile hotspot |
| Wrong version picked | `RUN_ME.bat --version 2025.1` |
| Student edition not detected | `RUN_ME.bat --student` |
| Connection hangs / fails | Close all AEDT windows (and `ansysedt.exe` in Task Manager), run again |
| Anything weird | `RUN_ME.bat --reset`, then send **`quickstart_log.txt`** to the instructor |

## Your own scripts
```
.venv\Scripts\python your_script.py
```
