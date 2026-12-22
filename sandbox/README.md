# Windows Sandbox test

1. Enable **Windows Sandbox** (Windows 10/11 Pro or Enterprise): open *Turn Windows features on or off*, tick **Windows Sandbox**, click OK, and reboot.
2. Open `sandbox/pyaedt-test.wsb` in Notepad and replace `REPLACE_WITH_PATH_TO_PYAEDT_QUICKSTART` with the full path to this folder (`.wsb` requires an absolute path).
3. Double-click `sandbox/pyaedt-test.wsb` to launch a clean Windows PC with no Python installed.
4. It maps this folder read-only to `C:\pyaedt-src`, copies it to `C:\pyaedt-quickstart` (skipping `.venv`, `.git`, and `__pycache__`), and runs `1_SETUP.bat` in a visible window.
5. Closing the Sandbox discards everything automatically; re-open the `.wsb` anytime for another clean run.
