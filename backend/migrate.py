"""Switching between Prism and the Modrinth App as the backend.

Switching copies every instance from the launcher you're leaving to the one
you're going to, so the new one has everything: mods, worlds, configs,
settings, icon, memory. Copies remember where they came from
(tufflauncher-link.json), so switching back and forth updates the earlier
copy instead of making another one.

Creating an instance in the Modrinth App needs one confirm click in its
window (see modrinth_app.py). Copying to Prism needs nothing.
"""

import json
import shutil
from pathlib import Path

from . import instances, modrinth_app, modrinth_instances, paths, prism, settings

LINK_FILE = "tufflauncher-link.json"
# Folders copied exactly, so mods you removed are removed in the copy too.
MIRRORED = ("mods", "resourcepacks", "shaderpacks")
# Not copied: launcher-specific, rebuilt automatically, or just clutter.
SKIPPED = {"logs", "crash-reports", "tuff-backups", ".DS_Store", LINK_FILE, "tufflauncher-content.json",
           instances.PACK_RECORD}


class SwitchError(Exception):
    pass


# ---------- copying files ----------

def _copy_game_folder(source: Path, target: Path) -> None:
    """Copy the game folder across. The source wins: it's the launcher you
    were just using. Worlds and other files only ever get added or updated."""
    target.mkdir(parents=True, exist_ok=True)
    for item in source.iterdir():
        if item.name in SKIPPED:
            continue
        destination = target / item.name
        if item.is_dir():
            if item.name in MIRRORED and destination.exists():
                shutil.rmtree(destination)
            shutil.copytree(item, destination, dirs_exist_ok=True)
        else:
            shutil.copy2(item, destination)


def _read_link(folder: Path) -> dict:
    try:
        return json.loads((folder / LINK_FILE).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _write_link(folder: Path, **link) -> None:
    (folder / LINK_FILE).write_text(json.dumps(link))


def _icon_file(info: dict) -> Path | None:
    """The instance's picture as a file we can copy, if it has one."""
    if not info.get("icon"):
        return None
    import base64
    header, _, data = info["icon"].partition(",")
    suffix = ".png" if "png" in header else ".jpg" if "jpeg" in header else ".webp" if "webp" in header else ".gif"
    temp = paths.cache_dir() / f"migrate-icon{suffix}"
    temp.write_bytes(base64.b64decode(data))
    return temp


def _same_versions(a: dict, b: dict) -> bool:
    return (a["mc_version"], a["loader"], a["loader_version"]) == (b["mc_version"], b["loader"], b["loader_version"])


def _carry_over(info: dict, target_id: str) -> None:
    """Name, memory, Java arguments and picture."""
    s = info["settings"]
    instances.update_settings(target_id, name=info["name"], min_memory=s["min_memory"], max_memory=s["max_memory"],
                              override_memory=s["override_memory"], jvm_args=s["jvm_args"])
    icon = _icon_file(info)
    if icon:
        instances.set_icon(target_id, str(icon))
        icon.unlink(missing_ok=True)


# ---------- one instance each way ----------

def _to_modrinth(prism_id: str, report) -> str:
    with settings.using_backend("prism"):
        info = instances.get_instance(prism_id)
        source_game = instances.game_dir(prism_id)
        source_dir = instances.instance_dir(prism_id)
    with settings.using_backend("modrinth"):
        target = _read_link(source_dir).get("modrinth")
        try:
            existing = instances.get_instance(target) if target else None
        except Exception:
            existing = None  # the earlier copy was deleted
        if existing and not _same_versions(existing, info):
            target = instances.write_components(target, info["mc_version"], info["loader"],
                                                info["loader_version"], report)
        elif not existing:
            target = instances.create_instance(info["name"], info["mc_version"], info["loader"],
                                               info["loader_version"], report=report)["id"]
        target_dir = instances.instance_dir(target)
        report(f"Copying {info['name']}…")
        _copy_game_folder(source_game, target_dir)
        if (source_dir / instances.PACK_RECORD).exists():
            shutil.copy2(source_dir / instances.PACK_RECORD, target_dir / instances.PACK_RECORD)
        _carry_over(info, target)
        _write_link(target_dir, prism=prism_id)
    _write_link(source_dir, modrinth=target)
    return target


def _to_prism(modrinth_id: str, report) -> str:
    with settings.using_backend("modrinth"):
        info = instances.get_instance(modrinth_id)
        source_dir = instances.instance_dir(modrinth_id)
    with settings.using_backend("prism"):
        target = _read_link(source_dir).get("prism")
        try:
            existing = instances.get_instance(target) if target else None
        except Exception:
            existing = None
        if existing:
            instances.write_components(target, info["mc_version"], info["loader"], info["loader_version"])
        else:
            target = instances.create_instance(info["name"], info["mc_version"], info["loader"],
                                               info["loader_version"])["id"]
        report(f"Copying {info['name']}…")
        _copy_game_folder(source_dir, instances.game_dir(target))
        target_dir = instances.instance_dir(target)
        if (source_dir / instances.PACK_RECORD).exists():
            shutil.copy2(source_dir / instances.PACK_RECORD, target_dir / instances.PACK_RECORD)
        _carry_over(info, target)
        _write_link(target_dir, modrinth=modrinth_id)
    _write_link(source_dir, prism=target)
    return target


# ---------- switching ----------

def _ensure_modrinth_ready(report) -> None:
    if not modrinth_app.is_installed():
        modrinth_app.install(on_progress=lambda f: report("Downloading the Modrinth App…", f))
    if modrinth_app.other_copy_running():
        raise SwitchError("Your own Modrinth App is open. Quit it first, because only one can run at a time.")
    if not modrinth_app.database_path().exists():
        # First start: the app sets up its database. Wait for it.
        report("Starting the Modrinth App for the first time…")
        modrinth_app.start()
        import time
        for _ in range(60):
            if modrinth_app.database_path().exists():
                break
            time.sleep(1)
        time.sleep(3)  # let it finish setting up its tables
    modrinth_app.apply_our_settings()


def switch(target: str, report) -> dict:
    current = settings.backend()
    if target not in ("prism", "modrinth"):
        raise SwitchError(f"Unknown launcher {target!r}")
    if target == current:
        return {"backend": target, "copied": []}

    if target == "modrinth":
        _ensure_modrinth_ready(report)
        with settings.using_backend("prism"):
            sources = instances.list_instances()
        move = _to_modrinth
    else:
        report("Getting Prism Launcher ready…")
        prism.ensure_ready(on_progress=lambda f: report("Downloading Prism Launcher…", f))
        with settings.using_backend("modrinth"):
            sources = instances.list_instances()
        move = _to_prism

    mapping, copied = {}, []
    for n, info in enumerate(sources):
        report(f"Copying {info['name']} ({n + 1}/{len(sources)})…", n / max(len(sources), 1))
        mapping[info["id"]] = move(info["id"], report)
        copied.append(info["name"])

    _remap_home(mapping)
    settings.set_value("backend", target)
    report("Done", 1)
    return {"backend": target, "copied": copied}


def _remap_home(mapping: dict) -> None:
    """Home screen items point at instance ids, which differ between launchers."""
    data = settings.load()
    for item in data["home"]:
        if item.get("instance") in mapping:
            item["instance"] = mapping[item["instance"]]
    settings.save(data)


def cleanup() -> None:
    """Finish deleting old Modrinth copies, if the app is closed."""
    try:
        with settings.using_backend("modrinth"):
            modrinth_instances.cleanup()
    except Exception:
        pass  # try again next time
