"""The mods inside an instance: list, enable/disable, delete and install.

Disabling works the same way as in Prism: the file is renamed from
`name.jar` to `name.jar.disabled`, so the game skips it.

To show each mod's Modrinth name and icon we hash the file and ask Modrinth
which version has that hash. Answers are saved in tufflauncher-mods.json in the
instance folder so we only ask once per file.
"""

import json
import os
import threading
import time
from pathlib import Path

from . import instances, modrinth, net

DISABLED = ".disabled"
CACHE_NAME = "tufflauncher-mods.json"
RECHECK_UNKNOWN_SECONDS = 24 * 60 * 60  # files Modrinth didn't know: ask again daily

_lock = threading.Lock()


class ModError(Exception):
    pass


# ---------- the per-instance cache ----------

def _cache_path(instance_id: str) -> Path:
    return instances.instance_dir(instance_id) / CACHE_NAME


def _load_cache(instance_id: str) -> dict:
    try:
        cache = json.loads(_cache_path(instance_id).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        cache = {}
    # hashes:   file name -> {size, mtime, sha512}, so we don't rehash unchanged files
    # projects: sha512 -> Modrinth info, or {"unknown": time} if Modrinth didn't know it
    cache.setdefault("hashes", {})
    cache.setdefault("projects", {})
    return cache


def _save_cache(instance_id: str, cache: dict) -> None:
    _cache_path(instance_id).write_text(json.dumps(cache, indent=1))


# ---------- looking at files ----------

def _base_name(file_name: str) -> str:
    """`sodium.jar.disabled` and `sodium.jar` are the same mod."""
    return file_name[:-len(DISABLED)] if file_name.endswith(DISABLED) else file_name


def _mod_files(instance_id: str) -> list[Path]:
    folder = instances.mods_dir(instance_id)
    return sorted(p for p in folder.iterdir()
                  if p.is_file() and _base_name(p.name).endswith((".jar", ".zip")))


def _safe_mod_path(instance_id: str, file_name: str) -> Path:
    """File names come from the page: refuse anything that isn't a plain
    file directly inside this instance's mods folder."""
    folder = instances.mods_dir(instance_id).resolve()
    path = (folder / file_name).resolve()
    if path.parent != folder or not path.is_file():
        raise ModError(f"Can't find mod file {file_name!r}")
    return path


def _hash_of(path: Path, cache: dict) -> str:
    stat = path.stat()
    key = _base_name(path.name)
    known = cache["hashes"].get(key)
    if known and known["size"] == stat.st_size and known["mtime"] == stat.st_mtime:
        return known["sha512"]
    digest = net.file_sha512(path)
    cache["hashes"][key] = {"size": stat.st_size, "mtime": stat.st_mtime, "sha512": digest}
    return digest


def _project_info(version: dict, project: dict | None) -> dict:
    project = project or {}
    return {
        "project_id": version.get("project_id"),
        "version_id": version.get("id"),
        "version_number": version.get("version_number"),
        "title": project.get("title"),
        "icon_url": project.get("icon_url") or None,
        "slug": project.get("slug"),
    }


def _identify_unknown(hashes: list[str], cache: dict) -> None:
    """Ask Modrinth about hashes we haven't identified yet, in one batch."""
    now = time.time()

    def needs_lookup(digest):
        entry = cache["projects"].get(digest)
        return entry is None or ("unknown" in entry and now - entry["unknown"] > RECHECK_UNKNOWN_SECONDS)

    todo = [h for h in hashes if needs_lookup(h)]
    if not todo:
        return
    found = modrinth.versions_by_hash(todo)
    projects = {p["id"]: p for p in modrinth.get_projects([v["project_id"] for v in found.values()])}
    for digest in todo:
        version = found.get(digest)
        cache["projects"][digest] = (_project_info(version, projects.get(version["project_id"]))
                                     if version else {"unknown": now})


def _pretty_file_name(file_name: str) -> str:
    """A readable name for mods Modrinth doesn't know: 'my-mod-1.2.jar' -> 'my-mod-1.2'."""
    return os.path.splitext(_base_name(file_name))[0]


# ---------- public functions ----------

def list_mods(instance_id: str) -> list[dict]:
    with _lock:
        cache = _load_cache(instance_id)
        files = _mod_files(instance_id)
        digests = {path.name: _hash_of(path, cache) for path in files}
        try:
            _identify_unknown(list(digests.values()), cache)
        except OSError:
            pass  # offline: show file names, try again next time
        _save_cache(instance_id, cache)

    result = []
    for path in files:
        info = cache["projects"].get(digests[path.name]) or {}
        result.append({
            "file": path.name,
            "enabled": not path.name.endswith(DISABLED),
            "title": info.get("title") or _pretty_file_name(path.name),
            "icon_url": info.get("icon_url"),
            "project_id": info.get("project_id"),
            "version_number": info.get("version_number"),
            "slug": info.get("slug"),
            "on_modrinth": bool(info.get("project_id")),
        })
    return sorted(result, key=lambda m: m["title"].lower())


def installed_project_ids(instance_id: str) -> set[str]:
    """Modrinth projects already in this instance, from the cache only (fast)."""
    cache = _load_cache(instance_id)
    current = {_base_name(p.name) for p in _mod_files(instance_id)}
    ids = set()
    for name, entry in cache["hashes"].items():
        info = cache["projects"].get(entry["sha512"]) or {}
        if name in current and info.get("project_id"):
            ids.add(info["project_id"])
    return ids


def set_enabled(instance_id: str, file_name: str, enabled: bool) -> str:
    path = _safe_mod_path(instance_id, file_name)
    is_enabled = not path.name.endswith(DISABLED)
    if is_enabled == enabled:
        return path.name
    new_name = _base_name(path.name) if enabled else path.name + DISABLED
    path.rename(path.with_name(new_name))
    return new_name


def delete_mod(instance_id: str, file_name: str) -> None:
    _safe_mod_path(instance_id, file_name).unlink()


# ---------- installing with dependencies ----------

def _required_dependency_ids(version: dict) -> list[tuple[str, str | None]]:
    """(project_id, pinned version_id or None) for each required dependency."""
    deps = []
    for dep in version.get("dependencies", []):
        if dep.get("dependency_type") != "required":
            continue
        project_id, version_id = dep.get("project_id"), dep.get("version_id")
        if not project_id and version_id:
            project_id = modrinth.get_version(version_id)["project_id"]
        if project_id:
            deps.append((project_id, version_id))
    return deps


def _choose_version(project_id: str, pinned_version_id: str | None, mc: str, loader: str) -> dict | None:
    """Use the exact version a mod asks for if it fits this instance,
    otherwise the best version that does."""
    if pinned_version_id:
        pinned = modrinth.get_version(pinned_version_id)
        if modrinth.is_compatible(pinned, mc, loader):
            return pinned
    return modrinth.best_version(project_id, mc, loader)


def plan_install(instance_id: str, project_id: str) -> tuple[list[dict], list[str]]:
    """Work out every version to download: the mod plus its required
    dependencies (and theirs), skipping anything already installed.
    Returns (versions to install, dependency ids we couldn't satisfy)."""
    info = instances.get_instance(instance_id)
    mc, loader = info["mc_version"], info["loader"]
    if loader == "vanilla":
        raise ModError("This is a vanilla instance. Create one with a mod loader to add mods.")

    already = installed_project_ids(instance_id)
    if project_id in already:
        raise ModError("That mod is already installed")

    queue: list[tuple[str, str | None]] = [(project_id, None)]
    planned: dict[str, dict] = {}
    missing: list[str] = []
    while queue:
        pid, pinned = queue.pop(0)
        if pid in planned or pid in already:
            continue
        version = _choose_version(pid, pinned, mc, loader)
        if version is None:
            if pid == project_id:
                raise ModError(f"No version of this mod works with {info['loader_name']} {mc}")
            missing.append(pid)
            continue
        planned[pid] = version
        queue.extend(_required_dependency_ids(version))
    return list(planned.values()), missing


def install(instance_id: str, project_id: str, report=lambda message, fraction=None: None) -> dict:
    report("Working out dependencies…")
    to_install, missing = plan_install(instance_id, project_id)

    projects = {p["id"]: p for p in modrinth.get_projects([v["project_id"] for v in to_install])}
    if missing:
        missing_names = [p["title"] for p in modrinth.get_projects(missing)]
    else:
        missing_names = []

    folder = instances.mods_dir(instance_id)
    installed = []
    for n, version in enumerate(to_install):
        project = projects.get(version["project_id"], {})
        title = project.get("title", version.get("name", "mod"))
        file = modrinth.primary_file(version)
        if not file:
            continue
        file_name = os.path.basename(file["filename"])  # never trust a path from the internet

        def progress(fraction, n=n):
            report(f"Downloading {title} ({n + 1}/{len(to_install)})", (n + fraction) / len(to_install))

        progress(0)
        net.download(file["url"], folder / file_name, sha512=file["hashes"].get("sha512"),
                     sha1=file["hashes"].get("sha1"), on_progress=progress)
        installed.append(title)
        _remember(instance_id, folder / file_name, file["hashes"].get("sha512"), version, project)

    report("Done", 1)
    return {"installed": installed, "missing": missing_names}


def _remember(instance_id: str, path: Path, sha512: str, version: dict, project: dict) -> None:
    """Save what we just installed so the list shows it without asking Modrinth again."""
    with _lock:
        cache = _load_cache(instance_id)
        stat = path.stat()
        cache["hashes"][path.name] = {"size": stat.st_size, "mtime": stat.st_mtime, "sha512": sha512}
        cache["projects"][sha512] = _project_info(version, project)
        _save_cache(instance_id, cache)
