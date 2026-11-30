import os
from pathlib import Path


def _xdg(var: str, fallback: str) -> Path:
    return Path(os.environ.get(var) or Path.home() / fallback)


def config_dir() -> Path:
    path = _xdg("XDG_CONFIG_HOME", ".config") / "maccy-linux"
    path.mkdir(parents=True, exist_ok=True)
    return path


def data_dir() -> Path:
    path = _xdg("XDG_DATA_HOME", ".local/share") / "maccy-linux"
    path.mkdir(parents=True, exist_ok=True)
    return path
