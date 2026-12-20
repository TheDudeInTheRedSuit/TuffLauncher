"""Instances when the Modrinth App is the backend.

The same functions as the Prism half of instances.py, so the rest of
TuffLauncher doesn't need to know which launcher is in use. A Modrinth
instance's id (in TuffLauncher) is its folder name in modrinth-data/profiles/,
and that folder IS the game folder (Prism has a minecraft/ folder inside).
"""

import shutil
from pathlib import Path

from . import modrinth_app, settings, versions

LOADER_NAMES = versions.LOADER_NAMES


def instance_dir(instance_id: str) -> Path:
    from .instances import InstanceError
    base = modrinth_app.profiles_dir().resolve()
    folder = (base / instance_id).resolve()
    if folder.parent != base or not folder.is_dir():
        raise InstanceError(f"No instance called {instance_id!r}")
    return folder


def game_dir(instance_id: str) -> Path:
    return instance_dir(instance_id)


def _summary(row: dict) -> dict:
    from .instances import _modpack, image_data_url
    icon = Path(row["icon_path"]) if row.get("icon_path") else None
    loader = row.get("loader") or "vanilla"
    folder = modrinth_app.profiles_dir() / row["path"]
    return {
        "id": row["path"],
        "name": row["name"],
        "icon": image_data_url(icon) if icon and icon.exists() else None,
        "last_played": (row.get("last_played") or 0) * 1000,  # stored in seconds
        "time_played": row.get("time_played") or 0,
        "modpack": _modpack(folder),
        "mc_version": row.get("game_version"),
        "loader": loader,
        "loader_version": row.get("loader_version"),
        "loader_name": LOADER_NAMES.get(loader, loader),
        "installing": row.get("install_stage") != "installed",
    }


def list_instances() -> list[dict]:
    retired = {entry["id"] for entry in settings.load().get("modrinth_cleanup", [])}
    rows = [r for r in modrinth_app.list_rows()
            if r["id"] not in retired and (modrinth_app.profiles_dir() / r["path"]).is_dir()]
    return sorted((_summary(r) for r in rows), key=lambda i: i["name"].lower())


def get_instance(instance_id: str) -> dict:
    instance_dir(instance_id)  # checks the id is a real folder
    row = modrinth_app.row_for(instance_id)
    info = _summary(row)
    overrides = modrinth_app.launch_overrides(row["id"])
    memory = overrides.get("memory") or {}
    info["settings"] = {
        "min_memory": 512,  # the Modrinth App only has a maximum
        "max_memory": int(memory.get("maximum") or 4096),
        "override_memory": bool(memory),
        "jvm_args": " ".join(overrides.get("extra_launch_args") or []),
        "only_max_memory": True,
    }
    return info


def update_settings(instance_id: str, name=None, min_memory=None, max_memory=None,
                    override_memory=None, jvm_args=None) -> dict:
    row = modrinth_app.row_for(instance_id)
    if name is not None and name.strip() and name.strip() != row["name"]:
        modrinth_app.rename(row["id"], name.strip())
    overrides = modrinth_app.launch_overrides(row["id"])
    if override_memory is not None:
        if override_memory and max_memory:
            overrides["memory"] = {"maximum": int(max_memory)}
        else:
            overrides.pop("memory", None)
    if jvm_args is not None:
        args = jvm_args.split()
        if args:
            overrides["extra_launch_args"] = args
        else:
            overrides.pop("extra_launch_args", None)
    if overrides != modrinth_app.launch_overrides(row["id"]):
        modrinth_app.set_launch_overrides(row["id"], overrides)
    return get_instance(instance_id)


def set_icon(instance_id: str, image_path: str) -> dict:
    modrinth_app.set_icon(modrinth_app.row_for(instance_id)["id"], Path(image_path))
    return get_instance(instance_id)


def delete_instance(instance_id: str) -> None:
    row = modrinth_app.row_for(instance_id)
    modrinth_app.delete(row["id"], instance_dir(instance_id))


def _default_loader_version(loader: str, mc: str, loader_version: str | None) -> str | None:
    if loader == "vanilla" or loader_version:
        return loader_version
    found = versions.default_loader_version(loader, mc)
    if not found:
        raise ValueError(f"{LOADER_NAMES[loader]} isn't available for Minecraft {mc}")
    return found


def create_instance(name: str, mc_version: str, loader: str = "vanilla", loader_version: str | None = None,
                    icon_path: str | None = None, icon_data: str | None = None, report=None) -> dict:
    from .instances import set_icon_from_data_url
    report = report or (lambda message, fraction=None: None)
    loader_version = _default_loader_version(loader, mc_version, loader_version)
    instance_id = modrinth_app.create_instance(name.strip(), mc_version, loader, loader_version, report)
    if icon_path:
        set_icon(instance_id, icon_path)
    elif icon_data:
        set_icon_from_data_url(instance_id, icon_data)
    return get_instance(instance_id)


# ---------- changing Minecraft or loader version ----------

def write_components(instance_id: str, mc_version: str, loader: str, loader_version: str | None,
                     report=None) -> str:
    """Only the Modrinth App can install a different Minecraft or loader
    version, so: have it create a fresh instance with the new versions, move
    everything from the old folder into it, and retire the old one.
    Returns the (new) instance id."""
    current = modrinth_app.row_for(instance_id)
    if (current["game_version"], current["loader"] or "vanilla", current["loader_version"]) == \
            (mc_version, loader, loader_version):
        return instance_id  # nothing to change

    old_folder = instance_dir(instance_id)
    new_id = modrinth_app.create_instance(current["name"], mc_version, loader, loader_version,
                                          report or (lambda m, f=None: None))
    move_contents(old_folder, instance_dir(new_id))

    new_row = modrinth_app.row_for(new_id)
    if current.get("icon_path"):
        with modrinth_app._db(write=True) as db:
            db.execute("UPDATE instances SET icon_path = ? WHERE id = ?", (current["icon_path"], new_row["id"]))
    if modrinth_app.launch_overrides(current["id"]):
        modrinth_app.set_launch_overrides(new_row["id"], modrinth_app.launch_overrides(current["id"]))
    retire(current)
    settings.rename_instance(instance_id, new_id)
    return new_id


def move_contents(source: Path, target: Path) -> None:
    """Move every file and folder from source into target. What's being moved
    wins over anything already there (the new instance is nearly empty)."""
    for item in source.iterdir():
        destination = target / item.name
        if destination.is_dir() and not destination.is_symlink():
            shutil.rmtree(destination)
        elif destination.exists() or destination.is_symlink():
            destination.unlink()
        shutil.move(str(item), str(destination))


def retire(row: dict) -> None:
    """The old copy after a version change. Rename it so it's obvious in the
    Modrinth App, and delete it once the app is closed (see cleanup)."""
    modrinth_app.rename(row["id"], f"{row['name']} (old copy, removing)")
    pending = settings.load().get("modrinth_cleanup", [])
    pending.append({"id": row["id"], "path": row["path"]})
    settings.set_value("modrinth_cleanup", pending)


def cleanup() -> None:
    """Delete retired instances, if the Modrinth App is closed."""
    pending = settings.load().get("modrinth_cleanup", [])
    if not pending or modrinth_app.our_copy_running() or not modrinth_app.database_path().exists():
        return
    for entry in pending:
        modrinth_app.delete(entry["id"], modrinth_app.profiles_dir() / entry["path"])
    settings.set_value("modrinth_cleanup", [])
