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


def test_detect_aedt_env_prefix_controls_student_flag(monkeypatch, tmp_path):
    _clear_aedt_env(monkeypatch)
    monkeypatch.setattr(quickstart.glob, "glob", lambda _pat: [])

    sv_dir = tmp_path / "ANSYS Student" / "v261" / "AnsysEM"
    sv_dir.mkdir(parents=True)
    monkeypatch.setenv("ANSYSEM_ROOT261", str(sv_dir))

    installs = quickstart.detect_aedt()
    assert installs == [("2026.1", False, str(sv_dir))]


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


def test_diagnose_ignores_benign_startup_lines(capsys):
    log = (
        "PyAEDT INFO: Starting new AEDT gRPC session on port 59865.\n"
        "CONNECTED to AEDT ANSYSEM_ROOT261\n"
        "completely unrelated kaboom 42\n"
    )
    quickstart.diagnose(log)
    out = capsys.readouterr().out
    assert "AEDT version mismatch" not in out
    assert "AEDT is busy or hung" not in out
    assert "send quickstart_log.txt" in out.lower()


def test_diagnose_unknown_fallback(capsys):
    quickstart.diagnose("completely unrelated kaboom 42")
    out = capsys.readouterr().out
    assert "What probably went wrong" in out
    assert "send quickstart_log.txt" in out.lower()


# ------------------------------------------------------------ DEMO script
def test_demo_compiles():
    code = compile(quickstart.DEMO, "_demo_run.py", "exec")
    assert code is not None
    assert "patch.material_name" not in quickstart.DEMO
    assert "gettempdir" not in quickstart.DEMO
    assert "close_on_exit=False" in quickstart.DEMO


# ------------------------------------------------------------ projects_dir & post-connect tools
def test_projects_dir_default_under_userprofile(monkeypatch, tmp_path):
    monkeypatch.setattr(quickstart, "HERE", str(tmp_path / "repo"))
    monkeypatch.setenv("USERPROFILE", r"C:\FakeUsers\student")
    monkeypatch.setattr(quickstart.os.path, "expanduser", lambda _p: r"C:\FakeUsers\student")
    created = []
    monkeypatch.setattr(quickstart.os, "makedirs", lambda path, exist_ok=True: created.append(path))

    p = quickstart.projects_dir()
    assert p == os.path.join(r"C:\FakeUsers\student", "Documents", "PyAEDT_Projects")
    assert created == [p]


@pytest.mark.parametrize("bad_profile", [r"C:\Users\OneDriveUser", "C:\\Users\\tëst", r"C:\Users\x\Temp\y"])
def test_projects_dir_falls_back_on_bad_profile(monkeypatch, tmp_path, bad_profile):
    repo_dir = tmp_path / "repo"
    monkeypatch.setattr(quickstart, "HERE", str(repo_dir))
    monkeypatch.setenv("USERPROFILE", bad_profile)
    monkeypatch.setattr(quickstart.os.path, "expanduser", lambda _p: bad_profile)

    p = quickstart.projects_dir()
    assert Path(p) == repo_dir / "projects"
    assert Path(p).is_dir()


def test_live_script_exits_2_when_aedt_missing(monkeypatch):
    import importlib.util

    live_path = ROOT / "scripts" / "00_live.py"
    spec = importlib.util.spec_from_file_location("live_script", live_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    monkeypatch.setattr(quickstart, "detect_aedt", lambda: [])
    with pytest.raises(SystemExit) as exc:
        mod.main([])
    assert exc.value.code == 2


def test_notebook_and_vscode_settings_valid():
    import json

    nb = json.loads((ROOT / "scripts" / "03_notebook_demo.ipynb").read_text(encoding="utf-8"))
    assert nb["nbformat"] == 4
    code_cells = [c for c in nb["cells"] if c["cell_type"] == "code"]
    assert len(code_cells) >= 1
    for i, cell in enumerate(code_cells):
        src = "".join(cell["source"])
        compile(src, f"cell_{i}.py", "exec")
        assert "patch.material_name" not in src

    vscode = json.loads((ROOT / ".vscode" / "settings.json").read_text(encoding="utf-8"))
    assert ".venv/Scripts/python.exe" in vscode["python.defaultInterpreterPath"]


# ------------------------------------------------------------ setup report & plan
def test_recommended_ansys_drive():
    drives = [("C:\\", 12.5, 250.0), ("D:\\", 85.0, 500.0), ("E:\\", 40.0, 100.0)]
    assert quickstart._recommended_ansys_drive(drives) == ("D:\\", 85.0)
    assert quickstart._recommended_ansys_drive([("C:\\", 10.0, 250.0)]) is None


def test_setup_plan_missing_and_ready(monkeypatch):
    monkeypatch.setattr(quickstart, "_all_drives_info", lambda: [("D:\\", 80.0, 500.0)])
    monkeypatch.setattr(quickstart, "pyaedt_installed", lambda: False)

    plan = quickstart.setup_plan([])
    assert len(plan) == 2
    assert plan[0]["auto"] is True
    assert "PyAEDT" in plan[0]["name"]
    assert plan[1]["auto"] is False
    assert "D:\\" in plan[1]["location"] or "20 GB" in plan[1]["location"]

    monkeypatch.setattr(quickstart, "pyaedt_installed", lambda: True)
    assert quickstart.setup_plan([("2026.1", False, r"D:\fake")]) == []


def test_run_setup_respects_user_decline(monkeypatch, capsys):
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr(quickstart, "detect_aedt", lambda: [("2026.1", False, r"D:\fake")])
    monkeypatch.setattr(quickstart, "pyaedt_installed", lambda: False)
    monkeypatch.setattr(quickstart, "internet_ok", lambda: True)
    monkeypatch.setattr(quickstart, "_all_drives_info", lambda: [("D:\\", 80.0, 500.0)])
    monkeypatch.setattr(quickstart, "preflight", lambda _i: [("OK", "Windows", "")])
    called = {"ensure": False}
    monkeypatch.setattr(quickstart, "ensure_env", lambda reset=False: called.__setitem__("ensure", True) or True)
    monkeypatch.setattr("builtins.input", lambda _p: "n")

    with pytest.raises(SystemExit) as exc:
        quickstart.run_setup(SimpleNamespace(yes=False, reset=False))
    assert exc.value.code == 0
    assert called["ensure"] is False
    assert "Nothing was installed" in capsys.readouterr().out


def test_run_setup_honors_check_flag_without_installing(monkeypatch, capsys):
    monkeypatch.setenv("CI", "true")
    monkeypatch.setattr(quickstart, "detect_aedt", lambda: [])
    monkeypatch.setattr(quickstart, "pyaedt_installed", lambda: False)
    monkeypatch.setattr(quickstart, "_all_drives_info", lambda: [("C:\\", 50.0, 250.0)])
    monkeypatch.setattr(quickstart, "preflight", lambda _i: [("OK", "Windows", "")])
    called = {"ensure": False}
    monkeypatch.setattr(quickstart, "ensure_env", lambda reset=False: called.__setitem__("ensure", True) or True)

    quickstart.run_setup(SimpleNamespace(yes=True, reset=False, check=True))
    assert called["ensure"] is False
    assert "no changes made" in capsys.readouterr().out.lower()


def test_diagnose_keeps_real_errors_starting_with_env_or_grpc(capsys):
    log = (
        "PyAEDT INFO: Starting new AEDT gRPC session on port 59865.\n"
        "[info] gRPC server started on port 59865 of local host.\n"
        "ANSYSEM_ROOT251 is not set or invalid\n"
        "gRPC server failed to start on port 50051\n"
    )
    quickstart.diagnose(log)
    out = capsys.readouterr().out
    assert "AEDT version mismatch" in out
    assert "AEDT is busy or hung" in out


def test_fx_emits_no_ansi_when_disabled():
    import subprocess

    r = subprocess.run(
        [sys.executable, "-c", "import fx; fx.banner(); fx.ready()"],
        cwd=str(ROOT),
        env=dict(os.environ, CI="true", NO_COLOR="1"),
        capture_output=True,
    )
    assert r.returncode == 0
    assert b"\x1b" not in r.stdout


def test_demo_release_desktop_matches_installed_signature():
    try:
        from ansys.aedt.core import Hfss
        import inspect
    except ImportError:
        pytest.skip("PyAEDT not installed")
    params = set(inspect.signature(Hfss.release_desktop).parameters)
    if "close_desktop" in params:
        assert "close_desktop" in quickstart.DEMO
    elif "close_on_exit" in params:
        assert "close_on_exit" in quickstart.DEMO
    else:
        pytest.fail(f"release_desktop signature has neither close_desktop nor close_on_exit: {params}")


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


# ------------------------------------------------------------ "Can this laptop run ANSYS?" checks


def _stub_readiness(monkeypatch, *, bits64=True, free_gb=50.0, ram_gb=16.0):
    monkeypatch.setattr(quickstart, "_is_64bit_windows", lambda: bits64)
    monkeypatch.setattr(quickstart, "_best_drive_free_gb", lambda: free_gb)
    monkeypatch.setattr(quickstart, "_total_ram_gb", lambda: ram_gb)


def test_preflight_aedt_missing_includes_readiness_checks(monkeypatch):
    _stub_preflight_deps(monkeypatch)
    _stub_readiness(monkeypatch)
    monkeypatch.setattr(quickstart, "HERE", r"C:\pyaedt-quickstart")

    rows = quickstart.preflight([])
    missing = _find_rows(rows, "not installed")
    assert missing and missing[0][0] == "MISSING"

    ready = [r for r in rows if r[1].startswith("Can this laptop run ANSYS?")]
    assert len(ready) == 3, f"Expected 3 readiness rows, got {rows}"
    assert all(r[0] == "OK" for r in ready), f"Expected all OK, got {ready}"


@pytest.mark.parametrize(
    "bits64,free_gb,ram_gb,expect_warn",
    [
        (False, 50.0, 16.0, "64-bit Windows"),
        (True, 5.0, 16.0, "free disk space"),
        (True, 50.0, 4.0, "RAM"),
    ],
)
def test_preflight_readiness_warns(monkeypatch, bits64, free_gb, ram_gb, expect_warn):
    _stub_preflight_deps(monkeypatch)
    _stub_readiness(monkeypatch, bits64=bits64, free_gb=free_gb, ram_gb=ram_gb)
    monkeypatch.setattr(quickstart, "HERE", r"C:\pyaedt-quickstart")

    rows = quickstart.preflight([])
    warns = [r for r in rows if r[0] == "WARN" and r[1].startswith("Can this laptop run ANSYS?")]
    assert any(expect_warn in r[1] for r in warns), (
        f"Expected WARN containing {expect_warn!r}, got {rows}"
    )


def test_is_64bit_windows_reads_machine(monkeypatch):
    monkeypatch.setattr(quickstart.os, "name", "nt")
    monkeypatch.setattr(quickstart.platform, "machine", lambda: "AMD64")
    monkeypatch.setattr(quickstart.os.environ, "get", lambda key, default="": default)
    assert quickstart._is_64bit_windows() is True

    monkeypatch.setattr(quickstart.platform, "machine", lambda: "x86")
    assert quickstart._is_64bit_windows() is False
