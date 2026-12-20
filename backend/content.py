"""The content inside an instance: mods, resource packs and shader packs.
List them, enable/disable, delete and install from Modrinth.

Disabling works the same way as in Prism: the file is renamed from
`name.jar` to `name.jar.disabled`, so the game skips it.

To show each file's Modrinth name and icon we hash the file and ask Modrinth
which version has that hash. Answers are saved in tufflauncher-content.json in
the instance folder so we only ask once per file.
"""

import json
import os
import threading
import time
from pathlib import Path

from . import instances, modrinth, net

# Modrinth project type -> folder inside the game folder, and file endings.
TYPES = {
    "mod": {"folder": "mods", "endings": (".jar", ".zip"), "name": "mod"},
    "resourcepack": {"folder": "resourcepacks", "endings": (".zip",), "name": "resource pack"},
    "shader": {"folder": "shaderpacks", "endings": (".zip",), "name": "shader pack"},
}

DISABLED = ".disabled"
CACHE_NAME = "tufflauncher-content.json"
RECHECK_UNKNOWN_SECONDS = 24 * 60 * 60  # files Modrinth didn't know: ask again daily

_lock = threading.Lock()


class ContentError(Exception):
    pass


def _type_info(content_type: str) -> dict:
    if content_type not in TYPES:
        raise ContentError(f"Unknown content type {content_type!r}")
    return TYPES[content_type]


def content_dir(instance_id: str, content_type: str) -> Path:
    folder = instances.game_dir(instance_id) / _type_info(content_type)["folder"]
    folder.mkdir(parents=True, exist_ok=True)
    return folder


# ---------- the per-instance cache ----------

def _cache_path(instance_id: str) -> Path:
    return instances.instance_dir(instance_id) / CACHE_NAME


def _load_cache(instance_id: str) -> dict:
    try:
        cache = json.loads(_cache_path(instance_id).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        cache = {}
    # hashes:   "folder/file name" -> {size, mtime, sha512}, so unchanged files aren't rehashed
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


def _cache_key(path: Path) -> str:
    return f"{path.parent.name}/{_base_name(path.name)}"


def _files(instance_id: str, content_type: str) -> list[Path]:
    endings = _type_info(content_type)["endings"]
    folder = content_dir(instance_id, content_type)
    return sorted(p for p in folder.iterdir() if p.is_file() and _base_name(p.name).endswith(endings))


def _safe_path(instance_id: str, content_type: str, file_name: str) -> Path:
    """File names come from the page: refuse anything that isn't a plain
    file directly inside this instance's content folder."""
    folder = content_dir(instance_id, content_type).resolve()
    path = (folder / file_name).resolve()
    if path.parent != folder or not path.is_file():
        raise ContentError(f"Can't find {file_name!r}")
    return path


def _hash_of(path: Path, cache: dict) -> str:
    stat = path.stat()
    key = _cache_key(path)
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
    """A readable name for files Modrinth doesn't know: 'my-mod-1.2.jar' -> 'my-mod-1.2'."""
    return os.path.splitext(_base_name(file_name))[0]


# ---------- listing, toggling, deleting ----------

def installed_items(instance_id: str, content_type: str) -> list[dict]:
    """Every file of this type with its hash and what Modrinth says it is.
    Used by the list below and by updates.py."""
    with _lock:
        cache = _load_cache(instance_id)
        files = _files(instance_id, content_type)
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
            "type": content_type,
            "path": path,
            "sha512": digests[path.name],
            "file": path.name,
            "enabled": not path.name.endswith(DISABLED),
            "title": info.get("title") or _pretty_file_name(path.name),
            "icon_url": info.get("icon_url"),
            "project_id": info.get("project_id"),
            "version_id": info.get("version_id"),
            "version_number": info.get("version_number"),
            "on_modrinth": bool(info.get("project_id")),
        })
    return sorted(result, key=lambda m: m["title"].lower())


def list_content(instance_id: str, content_type: str) -> list[dict]:
    # The page doesn't need the path or hash.
    return [{k: v for k, v in item.items() if k not in ("path", "sha512")}
            for item in installed_items(instance_id, content_type)]


def installed_project_ids(instance_id: str) -> set[str]:
    """Modrinth projects already in this instance (any type), from the cache
    only, so it's fast. Files not looked up yet are missed until the list loads."""
    cache = _load_cache(instance_id)
    current = {_cache_key(p) for t in TYPES for p in _files(instance_id, t)}
    ids = set()
    for key, entry in cache["hashes"].items():
        info = cache["projects"].get(entry["sha512"]) or {}
        if key in current and info.get("project_id"):
            ids.add(info["project_id"])
    return ids


def set_enabled(instance_id: str, content_type: str, file_name: str, enabled: bool) -> str:
    path = _safe_path(instance_id, content_type, file_name)
    if (not path.name.endswith(DISABLED)) == enabled:
        return path.name
    new_name = _base_name(path.name) if enabled else path.name + DISABLED
    path.rename(path.with_name(new_name))
    return new_name


def delete(instance_id: str, content_type: str, file_name: str) -> None:
    _safe_path(instance_id, content_type, file_name).unlink()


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


def _choose_version(content_type: str, project_id: str, pinned_version_id: str | None,
                    mc: str, loader: str) -> dict | None:
    """Use the exact version a mod asks for if it fits this instance,
    otherwise the best version that does."""
    if pinned_version_id:
        pinned = modrinth.get_version(pinned_version_id)
        if modrinth.is_compatible(pinned, mc, loader if content_type == "mod" else None):
            return pinned
    return modrinth.best_version(project_id, mc, loader if content_type == "mod" else None)


def _plan(instance_id: str, content_type: str, project_ids: list[str], strict: bool,
          chosen: dict[str, dict] | None = None):
    """Work out every version to download: the chosen projects plus (for
    mods) their required dependencies, and theirs, skipping anything already
    installed. strict=True (one project picked in Browse) turns problems into
    errors; strict=False (a preset) skips them and reports them instead.
    chosen maps a project id to an exact version the player picked; it's
    used as-is, even if Modrinth doesn't list it for this Minecraft version.
    Returns (versions to install, ids of projects with no compatible version)."""
    info = instances.get_instance(instance_id)
    mc, loader = info["mc_version"], info["loader"]
    if content_type == "mod" and loader == "vanilla":
        raise ContentError("This is a vanilla instance. Create one with a mod loader to add mods.")

    already = installed_project_ids(instance_id)
    if strict and project_ids[0] in already:
        raise ContentError(f"That {TYPES[content_type]['name']} is already installed")

    queue: list[tuple[str, str | None]] = [(pid, None) for pid in project_ids]
    planned: dict[str, dict] = {}
    missing: list[str] = []
    while queue:
        pid, pinned = queue.pop(0)
        if pid in planned or pid in already or pid in missing:
            continue
        version = (chosen or {}).get(pid) or _choose_version(content_type, pid, pinned, mc, loader)
        if version is None:
            if strict and pid in project_ids:
                where = f"{info['loader_name']} {mc}" if content_type == "mod" else f"Minecraft {mc}"
                raise ContentError(f"No version of this {TYPES[content_type]['name']} works with {where}")
            missing.append(pid)
            continue
        planned[pid] = version
        if content_type == "mod":
            queue.extend(_required_dependency_ids(version))
    return list(planned.values()), missing


def install(instance_id: str, content_type: str, project_ids: list[str],
            report=lambda message, fraction=None: None, strict: bool = True,
            chosen: dict[str, dict] | None = None) -> dict:
    report("Working out dependencies…")
    to_install, missing = _plan(instance_id, content_type, project_ids, strict, chosen)

    projects = {p["id"]: p for p in modrinth.get_projects([v["project_id"] for v in to_install] + missing)}
    folder = content_dir(instance_id, content_type)
    installed = []
    for n, version in enumerate(to_install):
        project = projects.get(version["project_id"], {})
        title = project.get("title", version.get("name", "file"))
        file = modrinth.primary_file(version)
        if not file:
            continue
        file_name = os.path.basename(file["filename"])  # never trust a path from the internet

        def progress(fraction, n=n):
            report(f"Downloading {title} ({n + 1}/{len(to_install)})", (n + fraction) / len(to_install))

        progress(0)
        net.download(file["url"], folder / file_name, sha512=file["hashes"].get("sha512"),
                     sha1=file["hashes"].get("sha1"), on_progress=progress)
        installed.append({"project_id": version["project_id"], "title": title})
        remember(instance_id, folder / file_name, file["hashes"].get("sha512"), version, project)

    report("Done", 1)
    return {
        "installed": [i["title"] for i in installed],
        "installed_ids": [i["project_id"] for i in installed],
        "missing": [projects[pid]["title"] for pid in missing if pid in projects],
    }


def remember(instance_id: str, path: Path, sha512: str, version: dict, project: dict) -> None:
    """Save what we just installed so the list shows it without asking Modrinth again."""
    with _lock:
        cache = _load_cache(instance_id)
        stat = path.stat()
        cache["hashes"][_cache_key(path)] = {"size": stat.st_size, "mtime": stat.st_mtime, "sha512": sha512}
        cache["projects"][sha512] = _project_info(version, project)
        _save_cache(instance_id, cache)
