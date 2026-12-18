"""Your default Minecraft settings and mod configs.

Saved copies live in the data folder:
    defaults/options.txt   Minecraft's settings (video, controls, keybinds...)
    defaults/config/       the config folder most mods keep their settings in
    defaults/info.json     where and when each one was saved from

New instances get them automatically, and any instance can be reset to them.
"""

import json
import shutil
import time
from pathlib import Path

from . import instances, paths

OPTIONS = "options.txt"
CONFIG = "config"


class DefaultsError(Exception):
    pass


def folder() -> Path:
    path = paths.data_dir() / "defaults"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _info_path() -> Path:
    return folder() / "info.json"


def _load_info() -> dict:
    try:
        return json.loads(_info_path().read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save_info(info: dict) -> None:
    _info_path().write_text(json.dumps(info, indent=1))


def status() -> dict:
    """What's saved, for the settings page."""
    info = _load_info()
    options_file = folder() / OPTIONS
    config_dir = folder() / CONFIG
    return {
        "options": {
            "saved": options_file.exists(),
            "count": len(read_options()) if options_file.exists() else 0,
            **info.get("options", {}),
        },
        "config": {
            "saved": config_dir.is_dir(),
            "count": sum(1 for p in config_dir.rglob("*") if p.is_file()) if config_dir.is_dir() else 0,
            **info.get("config", {}),
        },
    }


# ---------- options.txt: one "key:value" per line ----------

def parse_options(text: str) -> dict[str, str]:
    values = {}
    for line in text.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            values[key] = value
    return values


def format_options(values: dict[str, str]) -> str:
    return "".join(f"{key}:{value}\n" for key, value in values.items())


def read_options() -> dict[str, str]:
    path = folder() / OPTIONS
    return parse_options(path.read_text(encoding="utf-8")) if path.exists() else {}


def write_options(values: dict[str, str]) -> None:
    """Save edits made in the settings page."""
    if not (folder() / OPTIONS).exists():
        raise DefaultsError("Save Minecraft settings from an instance first")
    clean = {str(k).strip(): str(v).strip() for k, v in values.items() if str(k).strip()}
    (folder() / OPTIONS).write_text(format_options(clean), encoding="utf-8")


# ---------- saving from an instance ----------

def save_from_instance(instance_id: str, options: bool, config: bool) -> dict:
    game = instances.game_dir(instance_id)
    name = instances.get_instance(instance_id)["name"]
    info = _load_info()
    stamp = {"from": name, "when": int(time.time())}

    if options:
        source = game / OPTIONS
        if not source.exists():
            raise DefaultsError(f"{name} has no Minecraft settings yet. Play it once first.")
        shutil.copyfile(source, folder() / OPTIONS)
        info["options"] = stamp
    if config:
        source = game / CONFIG
        if not source.is_dir():
            raise DefaultsError(f"{name} has no config folder yet. Play it once with mods first.")
        target = folder() / CONFIG
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(source, target)
        info["config"] = stamp

    _save_info(info)
    return status()


def clear(kind: str) -> dict:
    if kind == "options":
        (folder() / OPTIONS).unlink(missing_ok=True)
    elif kind == "config" and (folder() / CONFIG).exists():
        shutil.rmtree(folder() / CONFIG)
    info = _load_info()
    info.pop(kind, None)
    _save_info(info)
    return status()


# ---------- applying to an instance ----------

def _merge_options(target: Path) -> None:
    """Put our saved values on top of the instance's options.txt. Keys we
    don't have saved stay as they are. The 'version' key is the instance's
    own (it tells the game which format the file is in), so keep it."""
    current = parse_options(target.read_text(encoding="utf-8")) if target.exists() else {}
    saved = read_options()
    if "version" in current:
        saved.pop("version", None)
    current.update(saved)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(format_options(current), encoding="utf-8")


def _copy_config(target: Path, overwrite: bool) -> None:
    source = folder() / CONFIG
    for file in source.rglob("*"):
        if not file.is_file():
            continue
        destination = target / file.relative_to(source)
        if destination.exists() and not overwrite:
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, destination)


def apply_to_instance(instance_id: str, options: bool = True, config: bool = True,
                      overwrite_config: bool = True, backup: bool = True) -> None:
    """Copy the saved defaults into an instance. With backup=True the files
    being replaced are copied to the instance's tuff-backups folder first."""
    game = instances.game_dir(instance_id)
    game.mkdir(parents=True, exist_ok=True)
    have_options = options and (folder() / OPTIONS).exists()
    have_config = config and (folder() / CONFIG).is_dir()
    if not (have_options or have_config):
        raise DefaultsError("There are no saved defaults to apply")

    if backup and ((have_options and (game / OPTIONS).exists()) or (have_config and (game / CONFIG).is_dir())):
        saved_copy = instances.backup_folder(instance_id, "before-defaults")
        if have_options and (game / OPTIONS).exists():
            shutil.copyfile(game / OPTIONS, saved_copy / OPTIONS)
        if have_config and (game / CONFIG).is_dir():
            shutil.copytree(game / CONFIG, saved_copy / CONFIG)

    if have_options:
        _merge_options(game / OPTIONS)
    if have_config:
        _copy_config(game / CONFIG, overwrite_config)


def has_any() -> bool:
    return (folder() / OPTIONS).exists() or (folder() / CONFIG).is_dir()
