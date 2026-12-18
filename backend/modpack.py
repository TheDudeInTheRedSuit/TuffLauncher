"""Install Modrinth modpacks (.mrpack files).

A .mrpack is a zip containing:
    modrinth.index.json   the Minecraft/loader versions, plus a list of files
                          to download (path, hashes, download URLs)
    overrides/            files copied straight into the game folder (configs...)
    client-overrides/     the same, but only for the client (applied after)

We remember what we installed in tufflauncher-pack.json, so updating or
switching packs only removes files the pack put there, never the player's.
"""

import json
import shutil
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from . import instances, modrinth, net, paths

# .mrpack dependency names -> our loader names
LOADERS = {"fabric-loader": "fabric", "quilt-loader": "quilt", "forge": "forge", "neoforge": "neoforge"}
OVERRIDE_FOLDERS = ("overrides/", "client-overrides/")  # later ones win
PARALLEL_DOWNLOADS = 6


class ModpackError(Exception):
    pass


# ---------- reading a pack ----------

def read_index(mrpack: Path) -> dict:
    try:
        with zipfile.ZipFile(mrpack) as zf:
            index = json.loads(zf.read("modrinth.index.json"))
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError):
        raise ModpackError("That file isn't a valid Modrinth modpack (.mrpack)")
    if index.get("game") != "minecraft":
        raise ModpackError("That modpack isn't for Minecraft")
    return index


def pack_versions(index: dict) -> tuple[str, str, str | None]:
    """(minecraft version, loader, loader version) from the pack's dependencies."""
    deps = index.get("dependencies", {})
    if "minecraft" not in deps:
        raise ModpackError("The modpack doesn't say which Minecraft version it needs")
    for key, loader in LOADERS.items():
        if key in deps:
            return deps["minecraft"], loader, deps[key]
    return deps["minecraft"], "vanilla", None


# ---------- the record of what we installed ----------

def _record_path(instance_id: str) -> Path:
    return instances.instance_dir(instance_id) / instances.PACK_RECORD


def _load_record(instance_id: str) -> dict | None:
    try:
        return json.loads(_record_path(instance_id).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None


# ---------- installing ----------

def _remove_old_pack_files(game: Path, record: dict, keep: set[str]) -> None:
    """Delete downloaded files from the previous pack version that the new
    one doesn't have. Overrides (configs) are left alone."""
    for rel in record.get("files", {}):
        if rel in keep:
            continue
        try:
            instances.inside(game, rel).unlink(missing_ok=True)
        except instances.InstanceError:
            pass


def _back_up_mods(instance_id: str, game: Path) -> None:
    """Turning a normal instance into a modpack: move its mods aside rather
    than mixing them with the pack's (they're often for another version)."""
    mods = game / "mods"
    if mods.is_dir() and any(mods.iterdir()):
        backup = instances.backup_folder(instance_id, "mods-before-modpack")
        shutil.move(str(mods), str(backup / "mods"))


def _files_to_download(index: dict, game: Path) -> list[tuple[dict, Path]]:
    wanted = []
    for entry in index.get("files", []):
        if entry.get("env", {}).get("client") == "unsupported":
            continue  # server-only file
        wanted.append((entry, instances.inside(game, entry["path"])))
    return wanted


def _download_one(entry: dict, target: Path) -> None:
    hashes = entry.get("hashes", {})
    if target.exists() and hashes.get("sha1") and net.file_sha1(target) == hashes["sha1"]:
        return  # already have exactly this file
    errors = []
    for url in entry.get("downloads", []):
        try:
            net.download(url, target, sha512=hashes.get("sha512"), sha1=hashes.get("sha1"))
            return
        except Exception as error:
            errors.append(error)
    raise ModpackError(f"Couldn't download {entry['path']}: {errors[-1] if errors else 'no download link'}")


def _download_all(files: list[tuple[dict, Path]], report) -> None:
    if not files:
        return
    done = 0
    with ThreadPoolExecutor(PARALLEL_DOWNLOADS) as pool:
        jobs = [pool.submit(_download_one, entry, target) for entry, target in files]
        for job in as_completed(jobs):
            job.result()  # raises if that download failed
            done += 1
            report(f"Downloading files ({done}/{len(files)})", done / len(files) * 0.9)


def _apply_overrides(zf: zipfile.ZipFile, game: Path, old_overrides: dict) -> dict:
    """Copy override files into the game folder. If the player changed a file
    we put there last time, keep their version. Returns {path: sha1}."""
    written = {}
    for folder in OVERRIDE_FOLDERS:
        for member in zf.infolist():
            if member.is_dir() or not member.filename.startswith(folder):
                continue
            rel = member.filename[len(folder):]
            target = instances.inside(game, rel)
            if target.exists() and rel in old_overrides and net.file_sha1(target) != old_overrides[rel]:
                continue  # the player edited it since we installed it
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(member) as source, open(target, "wb") as out:
                shutil.copyfileobj(source, out)
            written[rel] = net.file_sha1(target)
    return written


def install_into(instance_id: str, mrpack: Path, report, source: dict | None = None) -> dict:
    """Make this instance match the modpack: versions, files and overrides."""
    index = read_index(mrpack)
    mc, loader, loader_version = pack_versions(index)
    game = instances.game_dir(instance_id)
    game.mkdir(parents=True, exist_ok=True)
    record = _load_record(instance_id)

    report("Preparing…")
    files = _files_to_download(index, game)
    if record:
        _remove_old_pack_files(game, record, keep={entry["path"] for entry, _ in files})
    else:
        _back_up_mods(instance_id, game)

    instances.write_components(instance_id, mc, loader, loader_version)
    _download_all(files, report)

    report("Copying configs…", 0.95)
    with zipfile.ZipFile(mrpack) as zf:
        overrides = _apply_overrides(zf, game, (record or {}).get("overrides", {}))

    new_record = {
        "name": index.get("name"),
        "version_number": index.get("versionId"),
        "project_id": (source or {}).get("project_id"),
        "version_id": (source or {}).get("version_id"),
        "files": {entry["path"]: entry.get("hashes", {}).get("sha1") for entry, _ in files},
        "overrides": overrides,
    }
    _record_path(instance_id).write_text(json.dumps(new_record, indent=1))
    report("Done", 1)
    return {"instance": instance_id, "name": index.get("name")}


def create_from_file(mrpack: Path, report) -> str:
    """A brand new instance from a .mrpack file. Returns the instance id."""
    index = read_index(mrpack)
    mc, loader, loader_version = pack_versions(index)
    created = instances.create_instance(index.get("name") or mrpack.stem, mc, loader, loader_version)
    try:
        install_into(created["id"], mrpack, report)
    except Exception:
        instances.delete_instance(created["id"])  # don't leave half an instance behind
        raise
    return created["id"]


def download_from_modrinth(project_id: str, report) -> tuple[Path, dict]:
    """Download the newest release of a Modrinth modpack into the cache."""
    version = modrinth.best_version(project_id, None, None)
    if not version:
        raise ModpackError("That modpack has no downloadable versions")
    file = modrinth.primary_file(version)
    target = paths.cache_dir() / f"{project_id}-{version['id']}.mrpack"
    report("Downloading the modpack…")
    net.download(file["url"], target, sha512=file["hashes"].get("sha512"),
                 on_progress=lambda f: report("Downloading the modpack…", f * 0.1))
    return target, {"project_id": project_id, "version_id": version["id"]}


def install_from_modrinth(instance_id: str, project_id: str, report) -> dict:
    """Turn an existing instance into a Modrinth modpack (or update it)."""
    mrpack, source = download_from_modrinth(project_id, report)
    try:
        result = install_into(instance_id, mrpack, report, source)
        try:
            icon = modrinth.get_project(project_id).get("icon_url")
            if icon:
                instances.set_icon_from_url(instance_id, icon)
        except OSError:
            pass  # a missing picture isn't worth failing the install over
        return result
    finally:
        mrpack.unlink(missing_ok=True)
