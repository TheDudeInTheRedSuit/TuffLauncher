"""Mod presets: named sets of Modrinth mods (like "Sodium + Mod Menu") you can
start a new instance from, or add to an existing one.

A preset only stores which projects to install, not versions, so the same
preset works for any Minecraft version or loader. The right version of each
mod, and its dependencies, are picked when the preset is installed.

Stored in presets.json in the data folder:
    [{"id", "name", "mods": [{"project_id", "title", "icon_url"}]}]
"""

import json
import threading
import uuid

from . import content, paths

_lock = threading.Lock()


class PresetError(Exception):
    pass


def _file():
    return paths.data_dir() / "presets.json"


def list_presets() -> list[dict]:
    try:
        return json.loads(_file().read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _save(presets: list[dict]) -> None:
    temp = _file().with_suffix(".tmp")
    temp.write_text(json.dumps(presets, indent=1))
    temp.replace(_file())


def _find(presets: list[dict], preset_id: str) -> dict:
    preset = next((p for p in presets if p["id"] == preset_id), None)
    if preset is None:
        raise PresetError("That preset no longer exists")
    return preset


def get(preset_id: str) -> dict:
    return _find(list_presets(), preset_id)


def create(name: str, mods: list[dict] | None = None) -> dict:
    name = name.strip()
    if not name:
        raise PresetError("Give the preset a name")
    with _lock:
        presets = list_presets()
        preset = {"id": uuid.uuid4().hex[:10], "name": name, "mods": mods or []}
        presets.append(preset)
        _save(presets)
        return preset


def create_from_instance(instance_id: str, name: str) -> dict:
    """A preset holding every Modrinth mod currently in an instance."""
    mods = [{"project_id": m["project_id"], "title": m["title"], "icon_url": m["icon_url"]}
            for m in content.list_content(instance_id, "mod") if m["project_id"]]
    if not mods:
        raise PresetError("That instance has no mods from Modrinth")
    return create(name, mods)


def rename(preset_id: str, name: str) -> dict:
    if not name.strip():
        raise PresetError("The name can't be empty")
    with _lock:
        presets = list_presets()
        preset = _find(presets, preset_id)
        preset["name"] = name.strip()
        _save(presets)
        return preset


def delete(preset_id: str) -> None:
    with _lock:
        _save([p for p in list_presets() if p["id"] != preset_id])


def add_mod(preset_id: str, mod: dict) -> dict:
    with _lock:
        presets = list_presets()
        preset = _find(presets, preset_id)
        if not any(m["project_id"] == mod["project_id"] for m in preset["mods"]):
            preset["mods"].append({"project_id": mod["project_id"], "title": mod.get("title"),
                                   "icon_url": mod.get("icon_url")})
            _save(presets)
        return preset


def remove_mod(preset_id: str, project_id: str) -> dict:
    with _lock:
        presets = list_presets()
        preset = _find(presets, preset_id)
        preset["mods"] = [m for m in preset["mods"] if m["project_id"] != project_id]
        _save(presets)
        return preset


def install(instance_id: str, preset_ids: list[str], report) -> dict:
    """Install every mod from these presets (and their dependencies).
    Mods with no version for this instance are skipped and reported."""
    project_ids = []
    for preset_id in preset_ids:
        for mod in get(preset_id)["mods"]:
            if mod["project_id"] not in project_ids:
                project_ids.append(mod["project_id"])
    if not project_ids:
        return {"installed": [], "installed_ids": [], "missing": []}
    return content.install(instance_id, "mod", project_ids, report, strict=False)
