"""Bridge layer to reuse Hound project/audit outputs."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


def repo_root() -> Path:
    """Return repository root from this module location."""
    return Path(__file__).resolve().parent.parent


HOUND_ENTRYPOINT = repo_root() / "hound" / "hound.py"
VENV_PYTHON = repo_root() / ".venv" / "bin" / "python"
LOCAL_HOUND_HOME = repo_root() / ".hound"
DEFAULT_HOUND_HOME = Path(os.getenv("HOUND_HOME", str(LOCAL_HOUND_HOME)))
DEFAULT_PROJECTS_DIR = DEFAULT_HOUND_HOME / "projects"


@dataclass
class CommandResult:
    """Result wrapper for shell command execution."""

    cmd: list[str]
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0


def _run_hound(args: list[str], cwd: Path | None = None) -> CommandResult:
    """Execute Hound CLI command through the vendored hound.py entrypoint."""
    override = os.getenv("HOUND_PYTHON", "").strip()
    if override:
        python_cmd = override
    else:
        python_cmd = str(VENV_PYTHON if VENV_PYTHON.exists() else Path(sys.executable))
    if not _python_is_compatible(python_cmd):
        msg = (
            "Hound requires Python >= 3.10, but the selected interpreter is older. "
            "Install Python 3.10+ and create a compatible .venv."
        )
        return CommandResult(
            cmd=[python_cmd, str(HOUND_ENTRYPOINT), *args],
            returncode=2,
            stdout="",
            stderr=msg,
        )
    cmd = [python_cmd, str(HOUND_ENTRYPOINT), *args]
    DEFAULT_HOUND_HOME.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.setdefault("HOUND_HOME", str(DEFAULT_HOUND_HOME))
    env["HOME"] = str(repo_root())
    proc = subprocess.run(
        cmd,
        cwd=str(cwd or repo_root()),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    return CommandResult(
        cmd=cmd,
        returncode=proc.returncode,
        stdout=proc.stdout,
        stderr=proc.stderr,
    )


def hound_available() -> bool:
    """Check whether local Hound entrypoint exists."""
    return HOUND_ENTRYPOINT.exists()


def _python_is_compatible(python_cmd: str) -> bool:
    """Return whether interpreter version is compatible with hound."""
    probe = subprocess.run(
        [python_cmd, "-c", "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}')"],
        text=True,
        capture_output=True,
        check=False,
    )
    if probe.returncode != 0:
        return False
    try:
        major_str, minor_str = probe.stdout.strip().split(".", 1)
        major = int(major_str)
        minor = int(minor_str)
    except (ValueError, TypeError):
        return False
    return (major, minor) >= (3, 10)


def create_project(project_name: str, source_path: Path) -> CommandResult:
    """Create a Hound project."""
    return _run_hound(["project", "create", project_name, str(source_path)])


def build_graph_auto(project_name: str, files: list[str] | None = None) -> CommandResult:
    """Run Hound graph build auto mode."""
    args = ["graph", "build", project_name, "--auto"]
    if files:
        args.extend(["--files", ",".join(files)])
    return _run_hound(args)


def run_audit(project_name: str, mode: str = "sweep", iterations: int | None = None) -> CommandResult:
    """Run a Hound autonomous audit phase."""
    args = ["agent", "audit", project_name, "--mode", mode]
    if iterations is not None and iterations > 0:
        args.extend(["--iterations", str(iterations)])
    return _run_hound(args)


def load_hypotheses(project_name: str, projects_dir: Path | None = None) -> list[dict]:
    """Load Hound hypotheses for a project."""
    base = Path(projects_dir or DEFAULT_PROJECTS_DIR)
    hyp_path = base / project_name / "hypotheses.json"
    if not hyp_path.exists():
        return []
    try:
        with open(hyp_path, encoding="utf-8") as handle:
            data = json.load(handle)
        hypotheses = data.get("hypotheses") or {}
        if isinstance(hypotheses, dict):
            return [dict(item, id=hid) for hid, item in hypotheses.items()]
        return []
    except (json.JSONDecodeError, OSError, TypeError):
        return []
