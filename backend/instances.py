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
import time
import uuid
from pathlib import Path

from . import cfgfile, net, paths, settings, versions

# Written by modpack.py when a Modrinth modpack is installed into an instance.
PACK_RECORD = "tufflauncher-pack.json"


class InstanceError(Exception):
    pass


# ---------- Prism or the Modrinth App? ----------
# Each public function below first checks which launcher is in use. The
# Modrinth App versions live in modrinth_instances.py.

def on_modrinth() -> bool:
    return settings.backend() == "modrinth"


def _modrinth():
    from . import modrinth_instances  # imported late: it imports this module too
    return modrinth_instances


# ---------- folders ----------

def instance_dir(instance_id: str) -> Path:
    if on_modrinth():
        return _modrinth().instance_dir(instance_id)
    folder = (paths.instances_dir() / instance_id).resolve()
    # Ids come from the page, so make sure one can't point outside instances/.
    if folder.parent != paths.instances_dir().resolve() or not folder.is_dir():
        raise InstanceError(f"No instance called {instance_id!r}")
    return folder


def game_dir(instance_id: str) -> Path:
    """Prism uses .minecraft if it exists (older instances), else minecraft."""
    if on_modrinth():
        return _modrinth().game_dir(instance_id)
    root = instance_dir(instance_id)
    old_style = root / ".minecraft"
    return old_style if old_style.is_dir() else root / "minecraft"


def inside(base: Path, relative: str) -> Path:
    """Join a path that came from outside (a modpack, the page) onto base,
    refusing anything that would land outside base, like '../../x'."""
    target = (base / relative).resolve()
    if not target.is_relative_to(base.resolve()) or target == base.resolve():
        raise InstanceError(f"Refused an unsafe file path: {relative}")
    return target


def backup_folder(instance_id: str, label: str) -> Path:
    """A fresh folder for copies of things we are about to replace."""
    stamp = time.strftime("%Y-%m-%d_%H-%M-%S")
    folder = instance_dir(instance_id) / "tuff-backups" / f"{stamp}-{label}"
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


def _modpack(root: Path) -> dict | None:
    """Name and version of the Modrinth modpack in this instance, if any."""
    try:
        record = json.loads((root / PACK_RECORD).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    return {"name": record.get("name"), "version": record.get("version_number"),
            "project_id": record.get("project_id")}


def _summary(root: Path) -> dict:
    cfg = cfgfile.read(root / "instance.cfg")
    pack = _read_pack(root)
    return {
        "id": root.name,
        "name": cfg.get("name") or root.name,
        "icon": image_data_url(_icon_file(cfg.get("iconKey", ""))),
        "last_played": int(cfg.get("lastLaunchTime") or 0),   # ms, written by Prism
        "time_played": int(cfg.get("totalTimePlayed") or 0),  # seconds
        "modpack": _modpack(root),
        **pack,
        "loader_name": versions.LOADER_NAMES.get(pack["loader"], pack["loader"]),
    }


def list_instances() -> list[dict]:
    if on_modrinth():
        return _modrinth().list_instances()
    found = [_summary(p) for p in paths.instances_dir().iterdir()
             if p.is_dir() and (p / "instance.cfg").exists()]
    return sorted(found, key=lambda i: i["name"].lower())


def get_instance(instance_id: str) -> dict:
    if on_modrinth():
        return _modrinth().get_instance(instance_id)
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


def write_components(instance_id: str, mc_version: str, loader: str, loader_version: str | None,
                     report=None) -> str:
    """Set the Minecraft and loader versions. Returns the instance id, which
    can change on the Modrinth App (see modrinth_instances.write_components).
    For Prism: (re)write mmc-pack.json; Prism fills in anything else it
    needs, like LWJGL, the next time it loads the instance."""
    if on_modrinth():
        return _modrinth().write_components(instance_id, mc_version, loader, loader_version, report)
    pack = {"formatVersion": 1, "components": _pack_components(mc_version, loader, loader_version)}
    (instance_dir(instance_id) / "mmc-pack.json").write_text(json.dumps(pack, indent=4))
    return instance_id


def create_instance(name: str, mc_version: str, loader: str = "vanilla",
                    loader_version: str | None = None, icon_path: str | None = None,
                    icon_data: str | None = None, report=None) -> dict:
    """report is only used by the Modrinth App, which takes a while."""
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
    if on_modrinth():
        return _modrinth().create_instance(name, mc_version, loader, loader_version, icon_path, icon_data, report)

    instance_id = _make_id(name)
    root = paths.instances_dir() / instance_id
    (root / "minecraft" / "mods").mkdir(parents=True)

    cfgfile.update(root / "instance.cfg", {"InstanceType": "OneSix", "name": name, "iconKey": "default"})
    write_components(instance_id, mc_version, loader, loader_version)

    if icon_path:
        set_icon(instance_id, icon_path)
    elif icon_data:
        set_icon_from_data_url(instance_id, icon_data)
    return get_instance(instance_id)


# ---------- editing ----------

def update_settings(instance_id: str, name: str | None = None, min_memory: int | None = None,
                    max_memory: int | None = None, override_memory: bool | None = None,
                    jvm_args: str | None = None) -> dict:
    if on_modrinth():
        return _modrinth().update_settings(instance_id, name, min_memory, max_memory, override_memory, jvm_args)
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
    if on_modrinth():
        return _modrinth().set_icon(instance_id, image_path)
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


def set_icon_from_url(instance_id: str, url: str) -> None:
    suffix = Path(url.split("?")[0]).suffix.lower() or ".png"
    temp = paths.cache_dir() / f"icon-{uuid.uuid4().hex[:8]}{suffix}"
    net.download(url, temp)
    try:
        set_icon(instance_id, str(temp))
    finally:
        temp.unlink(missing_ok=True)


def set_icon_from_data_url(instance_id: str, data_url: str) -> dict:
    """Save a picture made in the page (the icon maker draws it on a canvas
    and sends it as a 'data:image/png;base64,...' string)."""
    header, _, encoded = data_url.partition(",")
    if not header.startswith("data:image/png;base64"):
        raise InstanceError("The icon must be a PNG image")
    temp = paths.cache_dir() / f"icon-{uuid.uuid4().hex[:8]}.png"
    temp.write_bytes(base64.b64decode(encoded))
    try:
        return set_icon(instance_id, str(temp))
    finally:
        temp.unlink(missing_ok=True)


def delete_instance(instance_id: str) -> None:
    if on_modrinth():
        return _modrinth().delete_instance(instance_id)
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
