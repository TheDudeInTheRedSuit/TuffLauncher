"""Updating an instance's content, and moving it to a new Minecraft version.

For each installed file Modrinth knows, ask Modrinth for the newest version
that fits (one request per content type), then swap the old file for the new
one. Old files are moved to the instance's tuff-backups folder rather than
deleted, so nothing is lost.

Moving to a new Minecraft version also changes the loader version, and turns
off mods that have no version for the new Minecraft yet (so the game still
starts). Resource packs and shaders usually keep working across versions, so
they're updated if possible and otherwise left alone.

Modpack instances work differently: the pack itself is updated as a whole
(by installing the new pack version), and only files you added yourself,
outside the pack, are updated one by one.
"""

import os
import shutil

from . import content, instances, modpack, modrinth, net, versions

TYPES = ("mod", "resourcepack", "shader")


class UpdateError(Exception):
    pass


# ---------- modpacks ----------

def _pack(instance_id: str) -> dict | None:
    """The Modrinth modpack this instance was made from, if we can update it
    (packs imported from a file Modrinth doesn't know can't be)."""
    record = modpack.load_record(instance_id)
    return record if record and record.get("project_id") else None


def _added_by_you(instance_id: str, pack: dict | None):
    """A test for 'is this file yours, not the pack's?'. Without a pack,
    everything is yours."""
    if not pack:
        return lambda item: True
    game = instances.game_dir(instance_id)
    paths = modpack.pack_paths(pack)
    return lambda item: not modpack.is_pack_file(game, item["path"], paths)


def _newer_pack(pack: dict, mc: str) -> dict | None:
    """The newest release of the pack for this Minecraft version, if it's
    newer than the installed one. Staying on the same Minecraft version
    matters: worlds opened in a newer version can't go back."""
    newest = modrinth.best_version(pack["project_id"], mc, None)
    if not newest or newest["id"] == pack.get("version_id"):
        return None
    if pack.get("version_id"):
        installed = modrinth.get_version(pack["version_id"])
        if newest.get("date_published", "") <= installed.get("date_published", ""):
            return None
    return newest


# ---------- finding new versions of single files ----------

def _loader_filter(content_type: str, loader: str) -> str | None:
    """Only mods are tied to a loader."""
    return loader if content_type == "mod" and loader != "vanilla" else None


def _prefer_release(version: dict, project_id: str, mc: str, loader: str | None) -> dict:
    """Modrinth's bulk answer is the newest version even if it's a beta.
    Use the newest full release instead when there is one."""
    if version.get("version_type") == "release":
        return version
    return modrinth.best_version(project_id, mc, loader) or version


def _newest_versions(instance_id: str, mc: str, loader: str, include) -> list[tuple[dict, dict | None]]:
    """(installed item, newest fitting version or None) for every file that
    passes include(item). Files Modrinth doesn't know get None too."""
    pairs = []
    for content_type in TYPES:
        items = [i for i in content.installed_items(instance_id, content_type) if include(i)]
        known = [i for i in items if i["on_modrinth"]]
        filter_loader = _loader_filter(content_type, loader)
        newest = modrinth.newest_for_files([i["sha512"] for i in known], mc, filter_loader)
        for item in items:
            version = newest.get(item["sha512"])
            if version:
                version = _prefer_release(version, item["project_id"], mc, filter_loader)
            pairs.append((item, version))
    return pairs


def _file_updates(instance_id: str, include) -> list[tuple[dict, dict]]:
    """Newer versions for the instance's current Minecraft version. A version
    only counts if it was published after the installed one, so a beta you
    picked on purpose isn't 'updated' back to an older release."""
    info = instances.get_instance(instance_id)
    pairs = _newest_versions(instance_id, info["mc_version"], info["loader"], include)
    candidates = [(item, v) for item, v in pairs if v and v["id"] != item["version_id"]]
    if not candidates:
        return []
    current = modrinth.versions_by_hash([item["sha512"] for item, _ in candidates])
    updates = []
    for item, new in candidates:
        old = current.get(item["sha512"])
        if old is None or new.get("date_published", "") > old.get("date_published", ""):
            updates.append((item, new))
    return updates


def _describe(item: dict, version: dict) -> dict:
    """What the page needs to show about one update."""
    return {"type": item["type"], "file": item["file"], "title": item["title"],
            "icon_url": item["icon_url"], "current": item["version_number"],
            "new": version.get("version_number")}


def check(instance_id: str) -> list[dict]:
    """Everything that has an update: the modpack (if any) and your files."""
    pack = _pack(instance_id)
    result = []
    if pack:
        newer = _newer_pack(pack, instances.get_instance(instance_id)["mc_version"])
        if newer:
            result.append({"type": "modpack", "file": None, "title": pack["name"], "icon_url": None,
                           "current": pack.get("version_number"), "new": newer.get("version_number")})
    include = _added_by_you(instance_id, pack)
    return result + [_describe(item, version) for item, version in _file_updates(instance_id, include)]


# ---------- swapping files ----------

class _Backup:
    """A tuff-backups folder that's only created if something goes in it."""

    def __init__(self, instance_id: str, label: str):
        self.instance_id, self.label, self.folder = instance_id, label, None

    def keep(self, path):
        if self.folder is None:
            self.folder = instances.backup_folder(self.instance_id, self.label)
        target = self.folder / path.parent.name / path.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(target))
        return target


def _replace(instance_id: str, item: dict, version: dict, backup: _Backup) -> None:
    """Swap one installed file for a new version, keeping it enabled or disabled."""
    file = modrinth.primary_file(version)
    if not file:
        raise UpdateError(f"{item['title']} has no file to download")
    new_name = os.path.basename(file["filename"])  # never trust a path from the internet
    if not item["enabled"]:
        new_name += content.DISABLED
    target = item["path"].parent / new_name

    # Move the old file aside first (the new one might have the same name),
    # and put it back if the download fails.
    saved = backup.keep(item["path"])
    try:
        net.download(file["url"], target, sha512=file["hashes"].get("sha512"), sha1=file["hashes"].get("sha1"))
    except Exception:
        shutil.move(str(saved), str(item["path"]))
        raise
    project = {"title": item["title"], "icon_url": item["icon_url"]}
    content.remember(instance_id, target, file["hashes"].get("sha512"), version, project)


def _install_new_dependencies(instance_id: str, mod_versions: list[dict], report) -> list[str]:
    """New versions of mods sometimes need extra mods. Install any missing."""
    needed = []
    for version in mod_versions:
        needed += [pid for pid, _ in content._required_dependency_ids(version)]
    if not needed:
        return []
    result = content.install(instance_id, "mod", list(dict.fromkeys(needed)), report, strict=False)
    return result["installed"]


def _new_result() -> dict:
    return {"pack": None, "mc_version": None, "updated": [], "disabled": [], "failed": [], "added": [],
            "instance": None}


def _rebase(plan: dict, old_game, new_game) -> None:
    """On the Modrinth App, changing versions moves the instance to a new
    folder. Point the plan's files at their new place."""
    if old_game == new_game:
        return
    for key in ("update", "disable", "unknown"):
        for entry in plan.get(key, []):
            item = entry[0] if isinstance(entry, tuple) else entry
            item["path"] = new_game / item["path"].relative_to(old_game)


def _apply(instance_id: str, plan: dict, backup: _Backup, result: dict, report) -> None:
    """Carry out a plan: update the files in plan['update'], and turn off
    the mods in plan['disable'] and plan['unknown']."""
    mod_versions = []
    for n, (item, version) in enumerate(plan["update"]):
        report(f"Updating {item['title']} ({n + 1}/{len(plan['update'])})", n / max(len(plan["update"]), 1))
        try:
            _replace(instance_id, item, version, backup)
            result["updated"].append(item["title"])
            if item["type"] == "mod":
                mod_versions.append(version)
        except Exception:
            if plan.get("disable_failures") and item["type"] == "mod" and item["enabled"]:
                content.set_enabled(instance_id, "mod", item["file"], False)
                result["disabled"].append(item["title"])
            else:
                result["failed"].append(item["title"])

    for item in plan.get("disable", []) + plan.get("unknown", []):
        if item["enabled"]:
            content.set_enabled(instance_id, "mod", item["file"], False)
            result["disabled"].append(item["title"])

    result["added"] += _install_new_dependencies(instance_id, mod_versions, report)


# ---------- moving files to another Minecraft version ----------

def _version_plan(instance_id: str, new_mc: str, loader: str, include) -> dict:
    """Sort your files by what happens to them on new_mc."""
    plan = {"update": [], "ready": [], "disable": [], "unknown": [], "keep": [], "disable_failures": True}
    for item, version in _newest_versions(instance_id, new_mc, loader, include):
        if version and version["id"] == item["version_id"]:
            plan["ready"].append(item)              # this exact file already supports it
        elif version:
            plan["update"].append((item, version))
        elif item["type"] != "mod":
            plan["keep"].append(item)               # packs/shaders usually still work
        elif not item["on_modrinth"]:
            plan["unknown"].append(item)            # can't check, so turn off to be safe
        else:
            plan["disable"].append(item)            # no version for the new Minecraft yet
    return plan


# ---------- update everything ----------

def update_all(instance_id: str, report) -> dict:
    result = _new_result()
    info = instances.get_instance(instance_id)
    backup = _Backup(instance_id, "before-update")
    pack = _pack(instance_id)

    # 1. A modpack instance gets the newest pack version (for the same
    #    Minecraft version) first. That updates all of the pack's own files.
    if pack:
        report("Checking for a new version of the modpack…")
        newer = _newer_pack(pack, info["mc_version"])
        if newer:
            instance_id = modpack.install_from_modrinth(instance_id, pack["project_id"], report, newer)["instance"]
            result["pack"] = f"{pack['name']} {newer.get('version_number')}"
            pack = _pack(instance_id)

    # 2. Then the files you added yourself.
    report("Checking for updates…")
    plan = {"update": _file_updates(instance_id, _added_by_you(instance_id, pack))}
    _apply(instance_id, plan, backup, result, report)
    report("Done", 1)
    result["instance"] = instance_id
    return result


# ---------- moving to a new Minecraft version ----------

def _change_plan(instance_id: str, new_mc: str) -> dict:
    """Everything that will happen when moving to new_mc."""
    info = instances.get_instance(instance_id)
    pack = _pack(instance_id)
    plan = {"info": info, "pack": pack, "pack_version": None, "loader_version": None}

    if pack:
        # The pack decides the loader. Use its newest release for new_mc.
        plan["pack_version"] = modrinth.best_version(pack["project_id"], new_mc, None)
        if not plan["pack_version"]:
            raise UpdateError(f"{pack['name']} doesn't have a version for Minecraft {new_mc} yet")
    elif info["loader"] != "vanilla":
        plan["loader_version"] = versions.default_loader_version(info["loader"], new_mc)
        if not plan["loader_version"]:
            raise UpdateError(f"{info['loader_name']} isn't available for Minecraft {new_mc} yet")

    # With a pack, the loader can't change (packs don't switch loader), so
    # checking your files against the current loader is right.
    plan.update(_version_plan(instance_id, new_mc, info["loader"], _added_by_you(instance_id, pack)))
    return plan


def plan_version_change(instance_id: str, new_mc: str) -> dict:
    """A preview for the page: what will happen if we move to new_mc."""
    plan = _change_plan(instance_id, new_mc)
    titles = lambda items: [i["title"] for i in items]
    pack = plan["pack"]
    return {
        "mc_version": new_mc,
        "loader_name": plan["info"]["loader_name"],
        "loader_version": plan["loader_version"],
        "pack": {"name": pack["name"], "current": pack.get("version_number"),
                 "new": plan["pack_version"].get("version_number")} if pack else None,
        "update": [_describe(item, version) for item, version in plan["update"]],
        "ready": titles(plan["ready"]),
        "disable": titles(plan["disable"]),
        "unknown": titles(plan["unknown"]),
        "keep": titles(plan["keep"]),
    }


def change_version(instance_id: str, new_mc: str, report) -> dict:
    report("Checking your mods…")
    plan = _change_plan(instance_id, new_mc)
    info = plan["info"]
    result = _new_result()
    result["mc_version"] = new_mc

    old_game = instances.game_dir(instance_id)
    if plan["pack"]:
        # Installing the pack version for new_mc sets the Minecraft and loader versions.
        installed = modpack.install_from_modrinth(instance_id, plan["pack"]["project_id"], report, plan["pack_version"])
        instance_id = installed["instance"]
        result["pack"] = f"{plan['pack']['name']} {plan['pack_version'].get('version_number')}"
    else:
        # Keep a copy of Prism's old version list too, in case you want to go back.
        pack_file = instances.instance_dir(instance_id) / "mmc-pack.json"
        if pack_file.exists():
            folder = instances.backup_folder(instance_id, f"before-{new_mc}")
            shutil.copyfile(pack_file, folder / "mmc-pack.json")
        instance_id = instances.write_components(instance_id, new_mc, info["loader"], plan["loader_version"], report)

    _rebase(plan, old_game, instances.game_dir(instance_id))
    backup = _Backup(instance_id, f"before-{new_mc}")
    _apply(instance_id, plan, backup, result, report)
    result["instance"] = instance_id
    report("Done", 1)
    return result


# ---------- picking an exact version ----------

def install_version(instance_id: str, content_type: str, version_id: str, report) -> dict:
    """Install one exact version of a project. If the project is already in
    the instance, swap the installed file for this version (switching
    versions); otherwise install it fresh, with its dependencies."""
    report("Getting version details…")
    version = modrinth.get_version(version_id)
    installed = next((i for i in content.installed_items(instance_id, content_type)
                      if i["project_id"] == version["project_id"]), None)
    result = {"version": version.get("version_number"), "switched": False, "added": []}

    if installed is None:
        done = content.install(instance_id, content_type, [version["project_id"]], report,
                               chosen={version["project_id"]: version})
        result["added"] = done["installed"][1:]  # the first one is the project itself
        result["title"] = done["installed"][0] if done["installed"] else None
        return result

    result["title"] = installed["title"]
    if installed["version_id"] == version_id:
        return result  # already on that version
    report(f"Switching {installed['title']} to {version.get('version_number')}…")
    _replace(instance_id, installed, version, _Backup(instance_id, "before-switch"))
    result["switched"] = True
    if content_type == "mod":
        result["added"] = _install_new_dependencies(instance_id, [version], report)
    report("Done", 1)
    return result
