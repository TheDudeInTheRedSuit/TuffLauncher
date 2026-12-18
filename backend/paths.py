"""Where TuffLauncher keeps its files on each operating system.

Layout inside the data folder:
    settings.json      TuffLauncher's own settings (colours, home list)
    prism/             the Prism Launcher program we downloaded
    prism-data/        Prism's data folder (passed with --dir), holds
                       instances/, icons/, accounts.json, prismlauncher.cfg
    cache/             downloaded files we can throw away (version lists)
"""

import os
import sys
from pathlib import Path

APP_NAME = "TuffLauncher"


def data_dir() -> Path:
    """The per-user folder where everything lives, created on first use.
    Set TUFF_DATA_DIR to use a different folder (handy for testing)."""
    if os.environ.get("TUFF_DATA_DIR"):
        folder = Path(os.environ["TUFF_DATA_DIR"])
    elif sys.platform == "darwin":
        folder = Path.home() / "Library" / "Application Support" / APP_NAME
    elif sys.platform == "win32":
        folder = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / APP_NAME
    else:
        folder = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / APP_NAME
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def settings_file() -> Path:
    return data_dir() / "settings.json"


def prism_program_dir() -> Path:
    return data_dir() / "prism"


def prism_data_dir() -> Path:
    """Prism's own root. Passing this with --dir means we never touch a
    Prism install the user already has."""
    folder = data_dir() / "prism-data"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def instances_dir() -> Path:
    folder = prism_data_dir() / "instances"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def icons_dir() -> Path:
    folder = prism_data_dir() / "icons"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def cache_dir() -> Path:
    folder = data_dir() / "cache"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def ui_dir() -> Path:
    """The ui/ folder. PyInstaller unpacks bundled files to sys._MEIPASS."""
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return root / "ui"
