"""Unit tests for quickstart.py (no real ANSYS AEDT install required)."""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import quickstart  # noqa: E402


# ------------------------------------------------------------ helpers
def _clear_aedt_env(monkeypatch):
    for key in list(os.environ):
        if key.upper().startswith(("ANSYSEM_ROOT", "ANSYSEMSV_ROOT")):
            monkeypatch.delenv(key, raising=False)


def _stub_preflight_deps(monkeypatch, *, internet=True, pyaedt=False, free_gb=50.0):
    monkeypatch.setattr(quickstart, "internet_ok", lambda: internet)
    monkeypatch.setattr(quickstart, "pyaedt_installed", lambda: pyaedt)
    monkeypatch.setattr(
        quickstart.shutil,
        "disk_usage",
        lambda _path: SimpleNamespace(
            total=int(free_gb * 2e9),
            used=int(free_gb * 1e9),
            free=int(free_gb * 1e9),
        ),
    )


def _find_rows(rows, keyword):
    kw = keyword.lower()
    return [r for r in rows if kw in r[1].lower() or kw in r[2].lower()]


# ------------------------------------------------------------ detect_aedt
def test_detect_aedt_env_vars_and_ordering(monkeypatch, tmp_path):
    _clear_aedt_env(monkeypatch)
    monkeypatch.setattr(quickstart.glob, "glob", lambda _pat: [])

    dir_251 = tmp_path / "aedt_251"
    dir_252_sv = tmp_path / "aedt_252_sv"
    dir_251.mkdir()
    dir_252_sv.mkdir()
    missing_dir = tmp_path / "does_not_exist"

    monkeypatch.setenv("ANSYSEM_ROOT251", str(dir_251))
    monkeypatch.setenv("ANSYSEMSV_ROOT252", str(dir_252_sv))
    monkeypatch.setenv("ANSYSEM_ROOT241", str(missing_dir))  # ignored: not a dir

    installs = quickstart.detect_aedt()

    assert installs == [
        ("2025.2", True, str(dir_252_sv)),
        ("2025.1", False, str(dir_251)),
    ]


def test_detect_aedt_student_detected_from_path(monkeypatch, tmp_path):
    _clear_aedt_env(monkeypatch)
    monkeypatch.setattr(quickstart.glob, "glob", lambda _pat: [])

    sv_dir = tmp_path / "ANSYS Student" / "v261" / "AnsysEM"
    sv_dir.mkdir(parents=True)
    monkeypatch.setenv("ANSYSEM_ROOT261", str(sv_dir))

    installs = quickstart.detect_aedt()
    assert installs == [("2026.1", True, str(sv_dir))]


def test_detect_aedt_folder_scan_fallback(monkeypatch):
    _clear_aedt_env(monkeypatch)

    fake_hits = {
        r"C:\Program Files\ANSYS Inc\v*\AnsysEM": [
            r"C:\Program Files\ANSYS Inc\v232\AnsysEM",
            r"C:\Program Files\ANSYS Inc\v241\AnsysEM",
        ],
        r"C:\Program Files\ANSYS Inc\ANSYS Student\v*\AnsysEMSV": [
            r"C:\Program Files\ANSYS Inc\ANSYS Student\v251\AnsysEMSV",
        ],
        "/opt/AnsysEM/v*/Linux64": [
            "/opt/AnsysEM/v222/Linux64",
        ],
    }
    monkeypatch.setattr(quickstart.glob, "glob", lambda pat: fake_hits.get(pat, []))

    installs = quickstart.detect_aedt()

    assert installs == [
        ("2025.1", True, r"C:\Program Files\ANSYS Inc\ANSYS Student\v251\AnsysEMSV"),
        ("2024.1", False, r"C:\Program Files\ANSYS Inc\v241\AnsysEM"),
        ("2023.2", False, r"C:\Program Files\ANSYS Inc\v232\AnsysEM"),
        ("2022.2", False, "/opt/AnsysEM/v222/Linux64"),
    ]


def test_detect_aedt_empty_when_nothing_found(monkeypatch):
    _clear_aedt_env(monkeypatch)
    monkeypatch.setattr(quickstart.glob, "glob", lambda _pat: [])
    assert quickstart.detect_aedt() == []


# ------------------------------------------------------------ preflight
@pytest.mark.parametrize(
    "bad_path",
    [
        r"C:\Users\student\Downloads\pyaedt-quickstart.zip\pyaedt-quickstart",
        r"C:\Users\student\AppData\Local\Temp\1\pyaedt-quickstart",
        "/home/student/temp/pyaedt-quickstart",
    ],
)
def test_preflight_zip_or_temp_fails(monkeypatch, bad_path):
    _stub_preflight_deps(monkeypatch)
    monkeypatch.setattr(quickstart, "HERE", bad_path)

    rows = quickstart.preflight([("2025.1", False, r"C:\fake\aedt")])
    matches = _find_rows(rows, "zip")
    assert matches, f"Expected ZIP/temp FAIL row for {bad_path}, got {rows}"
    assert matches[0][0] == "FAIL"


def test_preflight_onedrive_warns(monkeypatch):
    _stub_preflight_deps(monkeypatch)
    monkeypatch.setattr(quickstart, "HERE", r"C:\Users\student\OneDrive\Desktop\pyaedt")

    rows = quickstart.preflight([("2025.1", False, r"C:\fake\aedt")])
    matches = _find_rows(rows, "onedrive")
    assert matches and matches[0][0] == "WARN"


def test_preflight_non_ascii_warns(monkeypatch):
    _stub_preflight_deps(monkeypatch)
    monkeypatch.setattr(quickstart, "HERE", "C:\\Users\\tëst\\pyaedt")

    rows = quickstart.preflight([("2025.1", False, r"C:\fake\aedt")])
    matches = _find_rows(rows, "non-english")
    assert matches and matches[0][0] == "WARN"


def test_preflight_aedt_missing(monkeypatch):
    _stub_preflight_deps(monkeypatch)
    monkeypatch.setattr(quickstart, "HERE", r"C:\pyaedt-quickstart")

    rows = quickstart.preflight([])
    matches = _find_rows(rows, "not installed")
    assert matches and matches[0][0] == "MISSING"


def test_preflight_aedt_older_than_2022_2_warns(monkeypatch):
    _stub_preflight_deps(monkeypatch)
    monkeypatch.setattr(quickstart, "HERE", r"C:\pyaedt-quickstart")

    old_rows = quickstart.preflight([("2022.1", False, r"C:\fake\v221")])
    old_matches = _find_rows(old_rows, "is old")
    assert old_matches and old_matches[0][0] == "WARN"

    ok_rows = quickstart.preflight([("2022.2", False, r"C:\fake\v222")])
    assert not _find_rows(ok_rows, "is old")


# ------------------------------------------------------------ diagnose
@pytest.mark.parametrize(
    "sample_error,expected_substr",
    [
        ("ANSYS Licensing error: cannot check out hfss_desktop license", "License problem"),
        ("pywintypes.com_error: (-2147221005, 'Invalid class string', None, None)", "Windows COM component missing"),
        ("ModuleNotFoundError: No module named 'ansys'", "Environment is damaged"),
        ("AEDT version 2025.1 not found; check ANSYSEM_ROOT251", "AEDT version mismatch"),
        ("ValueError: The path C:\\fake\\ansysedt.exe is not a valid executable.", "AEDT executable was not found"),
        ("Failed to connect to gRPC server on port 50051 (timed out)", "AEDT is busy or hung"),
        ("PermissionError: [WinError 5] Access is denied", "Permission problem"),
    ],
)
def test_diagnose_known_patterns(capsys, sample_error, expected_substr):
    quickstart.diagnose(sample_error)
    out = capsys.readouterr().out
    assert "What probably went wrong" in out
    assert expected_substr in out


def test_diagnose_importerror_does_not_false_match_port(capsys):
    quickstart.diagnose("ImportError: cannot import name 'Hfss'")
    out = capsys.readouterr().out
    assert "Environment is damaged" in out
    assert "AEDT is busy or hung" not in out


def test_diagnose_unknown_fallback(capsys):
    quickstart.diagnose("completely unrelated kaboom 42")
    out = capsys.readouterr().out
    assert "What probably went wrong" in out
    assert "send quickstart_log.txt" in out.lower()


# ------------------------------------------------------------ DEMO script
def test_demo_compiles():
    code = compile(quickstart.DEMO, "_demo_run.py", "exec")
    assert code is not None


# ------------------------------------------------------------ venv_healthy / ensure_env
def test_venv_healthy_detects_empty_and_corrupted(monkeypatch, tmp_path):
    venv_dir = tmp_path / ".venv"
    monkeypatch.setattr(quickstart, "VENV_DIR", str(venv_dir))

    # Missing completely
    assert quickstart.venv_healthy() is False

    # Empty directory
    venv_dir.mkdir()
    assert quickstart.venv_healthy() is False

    # Fake non-working python binary
    py_path = Path(quickstart.venv_python())
    py_path.parent.mkdir(parents=True, exist_ok=True)
    py_path.write_text("not a real python executable", encoding="utf-8")
    assert quickstart.venv_healthy() is False


def test_ensure_env_rebuilds_corrupted_venv(monkeypatch, tmp_path):
    venv_dir = tmp_path / ".venv"
    monkeypatch.setattr(quickstart, "VENV_DIR", str(venv_dir))

    # Create a corrupted .venv with a sentinel file
    venv_dir.mkdir()
    sentinel = venv_dir / "corrupt_marker.txt"
    sentinel.write_text("broken", encoding="utf-8")
    py_path = Path(quickstart.venv_python())
    py_path.parent.mkdir(parents=True, exist_ok=True)
    py_path.write_text("broken", encoding="utf-8")

    assert quickstart.venv_healthy() is False

    # Stub pip install so the test is fast and offline, while letting real venv.create rebuild
    installed_state = {"done": False}
    monkeypatch.setattr(quickstart, "pyaedt_installed", lambda: installed_state["done"])

    def fake_run(cmd):
        if "pyaedt" in cmd:
            installed_state["done"] = True
        return 0, "ok"

    monkeypatch.setattr(quickstart, "run", fake_run)

    assert quickstart.ensure_env(reset=False) is True
    assert not sentinel.exists()
    assert quickstart.venv_healthy() is True
