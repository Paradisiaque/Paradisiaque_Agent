"""Configuration loading for Paradisiaque."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover - fallback path
    try:
        import tomli as tomllib  # type: ignore[import-not-found]
    except ModuleNotFoundError:  # pragma: no cover - no TOML parser available
        tomllib = None  # type: ignore[assignment]


@dataclass
class ParadisiaqueConfig:
    """Runtime config values."""

    data_dir: Path
    ledger_path: Path
    reports_dir: Path
    min_crucial_confidence: float = 0.6


def load_config(root: Path, config_path: Path | None = None) -> ParadisiaqueConfig:
    """Load config from TOML file with defaults."""
    data_dir = root / ".paradisiaque"
    min_crucial_confidence = 0.6

    selected = config_path or root / "paradisiaque.toml"
    if selected.exists() and tomllib is not None:
        try:
            with open(selected, "rb") as handle:
                data = tomllib.load(handle)
            runtime = data.get("runtime", {}) if isinstance(data, dict) else {}
            if isinstance(runtime.get("data_dir"), str) and runtime["data_dir"].strip():
                data_dir = Path(runtime["data_dir"]).expanduser().resolve()
            if runtime.get("min_crucial_confidence") is not None:
                min_crucial_confidence = float(runtime["min_crucial_confidence"])
        except (OSError, tomllib.TOMLDecodeError, ValueError, TypeError):
            pass

    data_dir.mkdir(parents=True, exist_ok=True)
    reports_dir = data_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    ledger_path = data_dir / "memory_ledger.json"
    return ParadisiaqueConfig(
        data_dir=data_dir,
        ledger_path=ledger_path,
        reports_dir=reports_dir,
        min_crucial_confidence=max(0.0, min(min_crucial_confidence, 1.0)),
    )
