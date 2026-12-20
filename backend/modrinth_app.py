"""The Modrinth App as TuffLauncher's backend (instead of Prism).

How it fits together:
  * We download our own copy of the Modrinth App (pinned to one version)
    into modrinth/, and run it with THESEUS_CONFIG_DIR pointing at
    modrinth-data/, so it never touches a Modrinth App you already have.
  * The Modrinth App keeps instances in a SQLite database (app.db). Its
    layout changes often, which is why the version is pinned: everything
    here was checked against Modrinth App 0.25.0's source code.
  * Only the Modrinth App can install Minecraft for an instance, and nothing
    outside it can start that. But it does accept .mrpack files, which it
    imports AND installs. So to create an instance (or move one to another
    Minecraft version) we hand it a tiny .mrpack with just the versions,
    then move files in. The Modrinth window asks you to confirm that once.
  * Playing uses its launch link: modrinth://launch/instance/<id>.

Inside TuffLauncher, a Modrinth instance's id is its folder name in
modrinth-data/profiles/, just like Prism instances use their folder name.
"""

import json
import os
import platform
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import time
import urllib.parse
import uuid
import zipfile
from contextlib import contextmanager
from pathlib import Path

from . import net, paths

APP_VERSION = "0.25.0"
DOWNLOAD_BASE = f"https://launcher-files.modrinth.com/versions/{APP_VERSION}"


class ModrinthAppError(Exception):
    pass


# ---------- folders ----------

def program_dir() -> Path:
    return paths.data_dir() / "modrinth"


def data_dir() -> Path:
    folder = paths.data_dir() / "modrinth-data"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def profiles_dir() -> Path:
    folder = data_dir() / "profiles"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def database_path() -> Path:
    return data_dir() / "app.db"


# ---------- which file to download ----------

def _arch() -> str:
    return "aarch64" if platform.machine().lower() in ("arm64", "aarch64") else "x86_64"


def _download_name() -> str:
    if sys.platform == "darwin":
        return "macos/Modrinth%20App.app.tar.gz"
    if sys.platform == "win32":
        arch = "arm64" if _arch() == "aarch64" else "x64"
        return f"windows/Modrinth%20App_{APP_VERSION}_{arch}-setup.nsis.zip"
    arch = "aarch64" if _arch() == "aarch64" else "amd64"
    return f"linux/Modrinth%20App_{APP_VERSION}_{arch}.AppImage.tar.gz"


def app_bundle() -> Path:
    """macOS only: the .app folder."""
    return program_dir() / "Modrinth App.app"


def executable_path() -> Path:
    folder = program_dir()
    if sys.platform == "darwin":
        return app_bundle() / "Contents" / "MacOS" / "Modrinth App"
    if sys.platform == "win32":
        return folder / "Modrinth App.exe"
    return folder / "ModrinthApp.AppImage"


# ---------- installing ----------

def _marker() -> Path:
    return program_dir() / "tuff-installed-version.txt"


def is_installed() -> bool:
    marker = _marker()
    return executable_path().exists() and marker.exists() and marker.read_text().strip() == APP_VERSION


def install(on_progress=None) -> None:
    """Download the pinned Modrinth App from Modrinth's own servers."""
    folder = program_dir()
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)

    download = paths.cache_dir() / urllib.parse.unquote(_download_name().split("/")[-1])
    net.download(f"{DOWNLOAD_BASE}/{_download_name()}", download, on_progress=on_progress)
    try:
        if sys.platform == "win32":
            _install_windows(download, folder)
        else:
            # tar keeps the symlinks and permissions the app needs.
            with tarfile.open(download) as archive:
                archive.extractall(folder, filter="tar")
            if sys.platform == "darwin":
                # Same as "Open anyway": files downloaded by an app get quarantined.
                subprocess.run(["xattr", "-dr", "com.apple.quarantine", str(folder)], check=False)
            else:
                appimage = next(folder.glob("*.AppImage"))
                appimage.rename(executable_path())
                executable_path().chmod(0o755)
    finally:
        download.unlink(missing_ok=True)

    if not executable_path().exists():
        raise ModrinthAppError("The Modrinth App downloaded, but its program wasn't where we expected")
    _marker().write_text(APP_VERSION)


def _install_windows(download: Path, folder: Path) -> None:
    """Windows only comes as an installer. /S installs silently and /D picks
    the folder (both are standard for this kind of installer)."""
    with zipfile.ZipFile(download) as zf:
        zf.extractall(folder / "setup")
    setup = next((folder / "setup").glob("*.exe"))
    subprocess.run([str(setup), "/S", f"/D={folder}"], check=True)
    shutil.rmtree(folder / "setup", ignore_errors=True)


# ---------- starting it ----------

def _environment() -> dict:
    env = dict(os.environ)
    env["THESEUS_CONFIG_DIR"] = str(data_dir())
    return env


def start(argument: str | None = None, background: bool = False) -> None:
    """Start our Modrinth App (or hand an argument to it if it's running).
    The argument is a modrinth:// link or a path to a .mrpack file."""
    args = [argument] if argument else []
    if sys.platform == "darwin":
        # -n: a fresh copy, which passes its argument to a running one and
        # quits. --env: our data folder. -g: don't jump in front of you.
        command = ["open", "-n", "-a", str(app_bundle()), "--env", f"THESEUS_CONFIG_DIR={data_dir()}"]
        if background:
            command.insert(1, "-g")
        if args:
            command += ["--args", *args]
        subprocess.run(command, check=True)
        return
    options = {"env": _environment(), "stdin": subprocess.DEVNULL,
               "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if sys.platform == "win32":
        options["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        options["start_new_session"] = True
        from .prism import _clean_environment  # same Linux clean-up as for Prism
        options["env"] = {**_clean_environment(), "THESEUS_CONFIG_DIR": str(data_dir())}
    subprocess.Popen([str(executable_path()), *args], **options)


def other_copy_running() -> bool:
    """True if a Modrinth App that isn't ours is running. It would grab our
    launch requests, because the app only allows one copy at a time."""
    if sys.platform == "win32":
        return False  # not checked on Windows
    try:
        output = subprocess.run(["ps", "-axo", "command"], capture_output=True, text=True).stdout
    except OSError:
        return False
    ours = str(program_dir())
    return any(("Modrinth App" in line or "ModrinthApp" in line) and ours not in line
               and "tufflauncher" not in line.lower() for line in output.splitlines())


def our_copy_running() -> bool:
    """Is TuffLauncher's own Modrinth App open right now?"""
    if sys.platform == "win32":
        return False  # not checked on Windows
    try:
        output = subprocess.run(["ps", "-axo", "command"], capture_output=True, text=True).stdout
    except OSError:
        return False
    return str(program_dir()) in output


# ---------- the database ----------
# Every query below matches Modrinth App 0.25.0's tables. Reading is safe
# while the app is open. Writes are kept to small single-row changes.

@contextmanager
def _db(write: bool = False):
    if not database_path().exists():
        raise ModrinthAppError("The Modrinth App hasn't been started yet. Open it once from Settings.")
    mode = "rw" if write else "ro"
    db = sqlite3.connect(f"file:{database_path()}?mode={mode}", uri=True, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        if write:
            db.execute("PRAGMA foreign_keys = ON")  # so deleting an instance removes its rows too
        yield db
        if write:
            db.commit()
    finally:
        db.close()


_INSTANCE_QUERY = """
    SELECT i.id, i.path, i.name, i.icon_path, i.install_stage, i.last_played,
           i.submitted_time_played + i.recent_time_played AS time_played,
           cs.game_version, cs.loader, cs.loader_version
    FROM instances i
    LEFT JOIN instance_content_sets cs ON cs.id = i.applied_content_set_id
"""


def list_rows() -> list[dict]:
    if not database_path().exists():
        return []
    with _db() as db:
        return [dict(row) for row in db.execute(_INSTANCE_QUERY)]


def row_for(path: str) -> dict:
    with _db() as db:
        row = db.execute(_INSTANCE_QUERY + " WHERE i.path = ?", (path,)).fetchone()
    if row is None:
        raise ModrinthAppError(f"No Modrinth instance called {path!r}")
    return dict(row)


# Memory and Java settings are stored in SQLite's binary JSON format, which
# needs SQLite 3.45 or newer (some Linux Pythons ship an older one).
_JSONB_OK = tuple(int(n) for n in sqlite3.sqlite_version.split(".")[:2]) >= (3, 45)


def launch_overrides(instance_db_id: str) -> dict:
    if not _JSONB_OK:
        return {}
    with _db() as db:
        row = db.execute("SELECT json(overrides) FROM instance_launch_overrides WHERE instance_id = ?",
                         (instance_db_id,)).fetchone()
    return json.loads(row[0]) if row and row[0] else {}


def set_launch_overrides(instance_db_id: str, overrides: dict) -> None:
    if not _JSONB_OK:
        raise ModrinthAppError("Memory and Java settings need a newer SQLite on this computer. "
                               "Change them in the Modrinth App instead.")
    with _db(write=True) as db:
        db.execute("""INSERT INTO instance_launch_overrides (instance_id, overrides) VALUES (?, jsonb(?))
                      ON CONFLICT (instance_id) DO UPDATE SET overrides = excluded.overrides""",
                   (instance_db_id, json.dumps(overrides)))


def rename(instance_db_id: str, name: str) -> None:
    with _db(write=True) as db:
        db.execute("UPDATE instances SET name = ?, modified = ? WHERE id = ?", (name, int(time.time()), instance_db_id))


def set_icon(instance_db_id: str, image: Path) -> None:
    """Copy the picture into the Modrinth App's icon cache and point the instance at it."""
    folder = data_dir() / "caches" / "icons"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"tuff-{uuid.uuid4().hex[:10]}{image.suffix.lower() or '.png'}"
    shutil.copyfile(image, target)
    with _db(write=True) as db:
        db.execute("UPDATE instances SET icon_path = ?, modified = ? WHERE id = ?",
                   (str(target), int(time.time()), instance_db_id))


def delete(instance_db_id: str, folder: Path) -> None:
    """Remove an instance. Only while our Modrinth App is closed, because the
    app keeps locks and file watchers on open instances."""
    if our_copy_running():
        raise ModrinthAppError("Quit the Modrinth App first, then try again")
    with _db(write=True) as db:
        db.execute("DELETE FROM instances WHERE id = ?", (instance_db_id,))
    shutil.rmtree(folder, ignore_errors=True)


def signed_in_account() -> dict | None:
    """Only the public name and UUID. The token columns are never read."""
    if not database_path().exists():
        return None
    with _db() as db:
        row = db.execute("SELECT username, uuid FROM minecraft_users ORDER BY active DESC LIMIT 1").fetchone()
    return {"name": row["username"], "uuid": row["uuid"]} if row else None


def apply_our_settings() -> None:
    """Hide the Modrinth window while the game runs, don't download updates
    by itself (we're pinned to one version), and no telemetry."""
    if not database_path().exists():
        return
    with _db(write=True) as db:
        db.execute("UPDATE settings SET hide_on_process_start = 1, auto_download_updates = 0, telemetry = 0")


# ---------- creating instances (through the app's own .mrpack import) ----------

_PACK_LOADER_KEYS = {"fabric": "fabric-loader", "quilt": "quilt-loader", "forge": "forge", "neoforge": "neoforge"}


def _write_pack(name: str, mc: str, loader: str, loader_version: str | None) -> Path:
    """A .mrpack with nothing in it but the name and versions."""
    dependencies = {"minecraft": mc}
    if loader != "vanilla":
        dependencies[_PACK_LOADER_KEYS[loader]] = loader_version
    index = {"formatVersion": 1, "game": "minecraft", "versionId": "tufflauncher", "name": name,
             "summary": "Created by TuffLauncher", "files": [], "dependencies": dependencies}
    pack = paths.cache_dir() / f"tufflauncher-{uuid.uuid4().hex[:8]}.mrpack"
    with zipfile.ZipFile(pack, "w") as zf:
        zf.writestr("modrinth.index.json", json.dumps(index))
    return pack


def create_instance(name: str, mc: str, loader: str, loader_version: str | None, report,
                    timeout_minutes: int = 15) -> str:
    """Make the Modrinth App create and install an instance. Returns its
    folder name once it's fully installed. You have to confirm the import
    in the Modrinth window, so this waits for that."""
    before = {row["id"] for row in list_rows()}
    pack = _write_pack(name, mc, loader, loader_version)
    try:
        report(f"Confirm \"{name}\" in the Modrinth App window (click Install)…")
        start(str(pack))
        deadline = time.time() + timeout_minutes * 60
        new = None
        while time.time() < deadline:
            time.sleep(2)
            fresh = [row for row in list_rows() if row["id"] not in before and row["name"] == name]
            if fresh:
                new = fresh[0]
                if new["install_stage"] == "installed":
                    return new["path"]
                report(f"The Modrinth App is installing Minecraft {mc} for \"{name}\"…")
        raise ModrinthAppError("Timed out waiting for the Modrinth App. Did you confirm the install?")
    finally:
        pack.unlink(missing_ok=True)


# ---------- launching ----------

def launch(instance_path: str, server: str | None = None, world: str | None = None) -> None:
    row = row_for(instance_path)
    if row["install_stage"] != "installed":
        raise ModrinthAppError("The Modrinth App is still installing this instance. Try again in a moment.")
    if other_copy_running():
        raise ModrinthAppError("Your own Modrinth App is open. Quit it first, because only one can run at a time.")
    query = {}
    if server:
        query["server"] = server
    elif world:
        query["singleplayer_world"] = world
    link = f"modrinth://launch/instance/{urllib.parse.quote(row['id'], safe='')}"
    if query:
        link += "?" + urllib.parse.urlencode(query)
    apply_our_settings()
    start(link, background=True)


def open_window() -> None:
    if other_copy_running():
        raise ModrinthAppError("Your own Modrinth App is open. Quit it first, because only one can run at a time.")
    start()
