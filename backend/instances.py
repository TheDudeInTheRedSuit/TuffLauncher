"""Create, read, edit and delete Prism instances.

An instance is a folder in prism-data/instances/. Its folder name is its id,
which is what we pass to `prismlauncher --launch`. Inside:
    instance.cfg      name, icon, memory and other settings
    mmc-pack.json     Minecraft version and mod loader
    minecraft/        the game folder (mods/, saves/, config/ ...)
"""

import base64
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

from . import cfgfile, paths, versions


class InstanceError(Exception):
    pass


# ---------- folders ----------

def instance_dir(instance_id: str) -> Path:
    folder = (paths.instances_dir() / instance_id).resolve()
    # Ids come from the page, so make sure one can't point outside instances/.
    if folder.parent != paths.instances_dir().resolve() or not folder.is_dir():
        raise InstanceError(f"No instance called {instance_id!r}")
    return folder


def game_dir(instance_id: str) -> Path:
    """Prism uses .minecraft if it exists (older instances), else minecraft."""
    root = instance_dir(instance_id)
    old_style = root / ".minecraft"
    return old_style if old_style.is_dir() else root / "minecraft"


def mods_dir(instance_id: str) -> Path:
    folder = game_dir(instance_id) / "mods"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


# ---------- reading ----------

def _read_pack(root: Path) -> dict:
    """Pull the Minecraft version and loader out of mmc-pack.json."""
    try:
        components = json.loads((root / "mmc-pack.json").read_text())["components"]
    except (FileNotFoundError, json.JSONDecodeError, KeyError):
        return {"mc_version": None, "loader": "vanilla", "loader_version": None}

    by_uid = {c.get("uid"): c.get("version") for c in components}
    loader, loader_version = "vanilla", None
    for name, uid in versions.LOADER_UIDS.items():
        if uid in by_uid:
            loader, loader_version = name, by_uid[uid]
    return {"mc_version": by_uid.get("net.minecraft"), "loader": loader, "loader_version": loader_version}


def _icon_file(icon_key: str) -> Path | None:
    if not icon_key:
        return None
    return next((p for p in paths.icons_dir().glob(f"{icon_key}.*") if p.is_file()), None)


def image_data_url(path: Path | None) -> str | None:
    """The page can't load files from disk, so images are sent inline."""
    if path is None or not path.exists():
        return None
    kind = mimetypes.guess_type(path.name)[0] or "image/png"
    return f"data:{kind};base64,{base64.b64encode(path.read_bytes()).decode()}"


def _summary(root: Path) -> dict:
    cfg = cfgfile.read(root / "instance.cfg")
    pack = _read_pack(root)
    return {
        "id": root.name,
        "name": cfg.get("name") or root.name,
        "icon": image_data_url(_icon_file(cfg.get("iconKey", ""))),
        "last_played": int(cfg.get("lastLaunchTime") or 0),   # ms, written by Prism
        "time_played": int(cfg.get("totalTimePlayed") or 0),  # seconds
        **pack,
        "loader_name": versions.LOADER_NAMES.get(pack["loader"], pack["loader"]),
    }


def list_instances() -> list[dict]:
    found = [_summary(p) for p in paths.instances_dir().iterdir()
             if p.is_dir() and (p / "instance.cfg").exists()]
    return sorted(found, key=lambda i: i["name"].lower())


def get_instance(instance_id: str) -> dict:
    root = instance_dir(instance_id)
    cfg = cfgfile.read(root / "instance.cfg")
    info = _summary(root)
    info["settings"] = {
        "min_memory": int(cfg.get("MinMemAlloc") or 512),
        "max_memory": int(cfg.get("MaxMemAlloc") or 4096),
        "override_memory": cfg.get("OverrideMemory") == "true",
        "jvm_args": cfg.get("JvmArgs", ""),
    }
    return info


# ---------- creating ----------

def _make_id(name: str) -> str:
    """Turn a display name into a safe, unique folder name."""
    base = re.sub(r"[^A-Za-z0-9 _.-]", "", name).strip(" .") or "instance"
    candidate, n = base, 2
    while (paths.instances_dir() / candidate).exists():
        candidate, n = f"{base} {n}", n + 1
    return candidate


def _pack_components(mc_version: str, loader: str, loader_version: str | None) -> list[dict]:
    components = [{"uid": "net.minecraft", "version": mc_version, "important": True}]
    if loader in ("fabric", "quilt"):
        # Fabric-style loaders need intermediary mappings matching the game version.
        components.append({"uid": "net.fabricmc.intermediary", "version": mc_version, "dependencyOnly": True})
    if loader != "vanilla":
        components.append({"uid": versions.LOADER_UIDS[loader], "version": loader_version})
    return components


def create_instance(name: str, mc_version: str, loader: str = "vanilla",
                    loader_version: str | None = None, icon_path: str | None = None) -> dict:
    name = name.strip()
    if not name:
        raise InstanceError("Give the instance a name")
    if not mc_version:
        raise InstanceError("Pick a Minecraft version")
    if loader not in versions.LOADER_NAMES:
        raise InstanceError(f"Unknown loader {loader!r}")
    if loader != "vanilla" and not loader_version:
        loader_version = versions.default_loader_version(loader, mc_version)
        if not loader_version:
            raise InstanceError(f"{versions.LOADER_NAMES[loader]} isn't available for Minecraft {mc_version}")

    instance_id = _make_id(name)
    root = paths.instances_dir() / instance_id
    (root / "minecraft" / "mods").mkdir(parents=True)

    pack = {"formatVersion": 1, "components": _pack_components(mc_version, loader, loader_version)}
    (root / "mmc-pack.json").write_text(json.dumps(pack, indent=4))
    cfgfile.update(root / "instance.cfg", {"InstanceType": "OneSix", "name": name, "iconKey": "default"})

    if icon_path:
        set_icon(instance_id, icon_path)
    return get_instance(instance_id)


# ---------- editing ----------

def update_settings(instance_id: str, name: str | None = None, min_memory: int | None = None,
                    max_memory: int | None = None, override_memory: bool | None = None,
                    jvm_args: str | None = None) -> dict:
    root = instance_dir(instance_id)
    changes = {}
    if name is not None:
        if not name.strip():
            raise InstanceError("The name can't be empty")
        changes["name"] = name.strip()
    if override_memory is not None:
        changes["OverrideMemory"] = bool(override_memory)
    if min_memory is not None and max_memory is not None:
        if int(min_memory) > int(max_memory):
            raise InstanceError("Minimum memory can't be more than maximum memory")
        changes["MinMemAlloc"], changes["MaxMemAlloc"] = int(min_memory), int(max_memory)
    if jvm_args is not None:
        changes["OverrideJavaArgs"] = bool(jvm_args.strip())
        changes["JvmArgs"] = jvm_args.strip()
    cfgfile.update(root / "instance.cfg", changes)
    return get_instance(instance_id)


def set_icon(instance_id: str, image_path: str) -> dict:
    """Copy the image into Prism's icons folder so Prism shows it too.
    A fresh key each time stops Prism showing an old cached picture."""
    root = instance_dir(instance_id)
    source = Path(image_path)
    if not source.is_file():
        raise InstanceError("That image doesn't exist")

    old = _icon_file(cfgfile.read(root / "instance.cfg").get("iconKey", ""))
    key = f"tuff-{uuid.uuid4().hex[:8]}"
    shutil.copyfile(source, paths.icons_dir() / f"{key}{source.suffix.lower()}")
    cfgfile.update(root / "instance.cfg", {"iconKey": key})
    if old and old.name.startswith("tuff-"):
        old.unlink(missing_ok=True)  # only delete icons we created
    return get_instance(instance_id)


def delete_instance(instance_id: str) -> None:
    root = instance_dir(instance_id)
    icon = _icon_file(cfgfile.read(root / "instance.cfg").get("iconKey", ""))
    shutil.rmtree(root)
    if icon and icon.name.startswith("tuff-"):
        icon.unlink(missing_ok=True)


# ---------- worlds ----------

def list_worlds(instance_id: str) -> list[dict]:
    saves = game_dir(instance_id) / "saves"
    if not saves.is_dir():
        return []
    worlds = [p for p in saves.iterdir() if (p / "level.dat").exists()]
    worlds.sort(key=lambda p: (p / "level.dat").stat().st_mtime, reverse=True)
    return [{"folder": p.name, "icon": image_data_url(p / "icon.png")} for p in worlds]


def world_icon(instance_id: str, folder: str) -> str | None:
    try:
        world = (game_dir(instance_id) / "saves" / folder).resolve()
    except InstanceError:
        return None
    if world.parent != (game_dir(instance_id) / "saves").resolve():
        return None
    return image_data_url(world / "icon.png")


# ---------- opening folders ----------

def open_in_file_manager(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    if sys.platform == "darwin":
        subprocess.Popen(["open", str(folder)])
    elif sys.platform == "win32":
        os.startfile(folder)  # only exists on Windows
    else:
        subprocess.Popen(["xdg-open", str(folder)])
