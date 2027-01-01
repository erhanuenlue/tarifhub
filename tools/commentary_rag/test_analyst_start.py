"""Exercise the launcher with a private root and a fake uv, without a download."""

import hashlib
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
NAME = ROOT.name + "-" + hashlib.sha256(os.fsencode(ROOT)).hexdigest()[:8]
STUB = """#!/bin/bash
set -eu
echo "$1" >> "$HOME/log"
case "$1" in
sync)
    [[ " $* " == *" --frozen --extra ai --extra dev --extra trace "* ]]
    [[ ! -e "$HOME/fail" ]] || { echo noisy >&2; exit 1; }
    v=$UV_PROJECT_ENVIRONMENT
    mkdir -p "$v/bin" "$v/lib/python3.13/site-packages/"{a,b}.dist-info
    touch "$v/pyvenv.cfg" "$v/lib/python3.13/site-packages/"{a,b}.dist-info/RECORD
    echo '#!/bin/bash' > "$v/bin/python"
    echo '[[ "$*" == *analyst_api* && ! -f "$UV_PROJECT_ENVIRONMENT/broken" ]]' >> "$v/bin/python"
    touch "$v/bin/uvicorn"
    chmod +x "$v/bin/"{python,uvicorn}
    ;;
run)
    [[ " $* " == *" --no-sync "* ]]
    command -v pdftotext > "$HOME/found" || true
    ;;
*) exit 2 ;;
esac
"""


@pytest.fixture()
def launch(tmp_path):
    stub = tmp_path / "uv"
    stub.write_text(STUB)
    stub.chmod(0o755)
    root = tmp_path / "envs"
    root.mkdir()

    def invoke(*args, root=root):
        return subprocess.run(
            ["bash", "scripts/analyst", *(args or ["python", "-V"])],
            cwd=ROOT,
            env=dict(
                HOME=str(tmp_path),
                PATH=f"{tmp_path}:/usr/bin:/bin",
                TARIFHUB_VENV_ROOT=str(root),
            ),
            capture_output=True,
            text=True,
        )

    return invoke, root / NAME, tmp_path / "log"


@pytest.mark.parametrize(
    "damage",
    [
        "pyvenv.cfg",
        "bin/python",
        "bin/uvicorn",
        "lib/python3.13/site-packages/b.dist-info/RECORD",
        "broken",
    ],
)
def test_healthy_then_one_repair(launch, damage):
    invoke, venv, log = launch
    assert invoke().returncode == 0
    assert invoke().returncode == 0
    assert log.read_text().splitlines() == ["sync", "run", "run"]
    if damage == "broken":
        (venv / damage).touch()
    else:
        (venv / damage).unlink()
    assert invoke().returncode == 0
    assert log.read_text().splitlines()[-2:] == ["sync", "run"]
    assert log.read_text().count("sync") == 2


def test_failed_sync_has_one_action(launch, tmp_path):
    invoke, _, log = launch
    (tmp_path / "fail").touch()
    result = invoke()
    assert result.returncode and log.read_text() == "sync\n"
    assert len(result.stderr.splitlines()) == 1
    assert "scripts/analyst repair" in result.stderr


def test_an_environment_without_its_cfg_is_kept_beside_the_new_one(launch):
    """A missing cfg makes even an environment the script built ineligible for deletion."""
    invoke, venv, _ = launch
    assert invoke().returncode == 0
    (venv / "keep").write_text("mine")
    files = {p.relative_to(venv) for p in venv.rglob("*")} - {Path("pyvenv.cfg")}
    (venv / "pyvenv.cfg").unlink()
    assert invoke().returncode == 0
    (kept,) = venv.parent.glob(NAME + ".damaged.*")
    assert {p.relative_to(kept) for p in kept.rglob("*")} == files
    assert (kept / "keep").read_text() == "mine"
    assert (venv / "pyvenv.cfg").exists() and not (venv / "keep").exists()


def test_refuse_a_relative_root(launch):
    invoke, _, log = launch
    name = "relative-venv-root"
    result = invoke(root=name)
    assert result.returncode and "absolute TARIFHUB_VENV_ROOT" in result.stderr
    assert not (ROOT / name).exists() and not log.exists()


@pytest.mark.parametrize("unsafe", ["linked environment", "linked cfg", "unmarked"])
def test_refuse_symlink_escape_and_unmarked_directory(launch, tmp_path, unsafe):
    invoke, venv, log = launch
    if unsafe == "linked environment":
        (tmp_path / "pyvenv.cfg").touch()
        venv.symlink_to(tmp_path)
    else:
        venv.mkdir()
    if unsafe == "linked cfg":
        (tmp_path / "other.cfg").touch()
        (venv / "pyvenv.cfg").symlink_to(tmp_path / "other.cfg")
    sentinel = venv / "keep"
    sentinel.touch()
    assert invoke().returncode
    assert sentinel.exists() and not log.exists()


def test_missing_sqlite_database_names_step_two(launch):
    invoke, _, log = launch
    result = invoke("start")
    assert result.returncode and "step 2" in result.stderr
    assert len(result.stderr.splitlines()) == 1
    assert not log.exists() or "run" not in log.read_text()


def test_the_poppler_of_the_guide_comes_before_any_other(launch, tmp_path):
    """docs/agents/change-analyst.md and the notebook's preparation put it there; a new terminal does not know that."""
    invoke, _, _ = launch
    other = tmp_path / "pdftotext"
    guide = tmp_path / ".local/share/tarifhub/poppler/env/bin/pdftotext"
    guide.parent.mkdir(parents=True)
    for program in (other, guide):
        program.write_text("#!/bin/bash\n")
        program.chmod(0o755)
    assert invoke().returncode == 0
    assert (tmp_path / "found").read_text().strip() == str(guide)
    guide.unlink()
    assert invoke().returncode == 0
    assert (tmp_path / "found").read_text().strip() == str(other)
