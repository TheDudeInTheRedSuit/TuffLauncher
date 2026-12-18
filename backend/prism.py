"""Download, configure and start Prism Launcher.

Prism does the hard parts for us: Microsoft sign-in, downloading Java and
actually starting Minecraft. We only ever talk to it through its command line,
always with --dir pointing at our own folder.
"""

import json
import os
import platform
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from . import cfgfile, net, paths

PRISM_VERSION = "12.0.0"
RELEASE_URL = f"https://github.com/PrismLauncher/PrismLauncher/releases/download/{PRISM_VERSION}/"

# Written into prismlauncher.cfg so Prism's first-run wizard has nothing to ask
# except sign-in. Checked against Application::createSetupWizard() in 12.0.0.
FIRST_RUN_SETTINGS = {
    "Language": "en_US",
    "ApplicationTheme": "dark",
    "IconTheme": "flat_white",
    "AutomaticJavaDownload": "true",
    "AutomaticJavaSwitch": "true",
    "UserAskedAboutAutomaticJavaDownload": "true",
}


class PrismError(Exception):
    pass


# ---------- which file to download for this computer ----------

def _is_arm() -> bool:
    return platform.machine().lower() in ("arm64", "aarch64")


def release_asset_name() -> str:
    if sys.platform == "darwin":
        return f"PrismLauncher-macOS-{PRISM_VERSION}.zip"
    if sys.platform == "win32":
        if _is_arm():
            return f"PrismLauncher-Windows-MSVC-arm64-Portable-{PRISM_VERSION}.zip"
        return f"PrismLauncher-Windows-MSVC-Portable-{PRISM_VERSION}.zip"
    arch = "aarch64" if _is_arm() else "x86_64"
    return f"PrismLauncher-Linux-{arch}.AppImage"


def executable_path() -> Path:
    folder = paths.prism_program_dir()
    if sys.platform == "darwin":
        return folder / "Prism Launcher.app" / "Contents" / "MacOS" / "prismlauncher"
    if sys.platform == "win32":
        return folder / "prismlauncher.exe"
    return folder / "PrismLauncher.AppImage"


# ---------- installing ----------

def _version_marker() -> Path:
    return paths.prism_program_dir() / "tuff-installed-version.txt"


def is_installed() -> bool:
    """Installed means: the program is there AND we finished installing the
    version we pin. The marker is written last, so a crash mid-install
    just means we install again next time."""
    marker = _version_marker()
    return executable_path().exists() and marker.exists() and marker.read_text().strip() == PRISM_VERSION


def install(on_progress=None) -> None:
    """Download Prism from its official GitHub release and unpack it."""
    folder = paths.prism_program_dir()
    if folder.exists():
        shutil.rmtree(folder)  # an old or broken copy: start clean
    folder.mkdir(parents=True)

    asset = release_asset_name()
    download_path = paths.cache_dir() / asset
    net.download(RELEASE_URL + asset, download_path, on_progress=on_progress)

    if sys.platform == "darwin":
        _unpack_mac(download_path, folder)
    elif sys.platform == "win32":
        _unpack_windows(download_path, folder)
    else:
        _place_appimage(download_path)

    download_path.unlink(missing_ok=True)
    if not executable_path().exists():
        raise PrismError("Prism downloaded, but its program file wasn't where we expected")
    _version_marker().write_text(PRISM_VERSION)


def _unpack_mac(archive: Path, folder: Path) -> None:
    # ditto keeps the symlinks and permissions inside the .app bundle.
    # Python's zipfile drops them and the app won't start.
    subprocess.run(["ditto", "-x", "-k", str(archive), str(folder)], check=True)
    # Files downloaded by an app get "quarantined" by macOS, which can block
    # Prism from starting. Removing the flag is what "Open anyway" does.
    subprocess.run(["xattr", "-dr", "com.apple.quarantine", str(folder)], check=False)


def _unpack_windows(archive: Path, folder: Path) -> None:
    with zipfile.ZipFile(archive) as zf:
        zf.extractall(folder)
    # Some releases put everything inside one sub-folder. Flatten it so
    # prismlauncher.exe always sits directly in our folder.
    if not executable_path().exists():
        found = next(folder.rglob("prismlauncher.exe"), None)
        if found:
            for item in found.parent.iterdir():
                shutil.move(str(item), str(folder / item.name))


def _place_appimage(download_path: Path) -> None:
    target = executable_path()
    shutil.move(str(download_path), str(target))
    target.chmod(0o755)


# ---------- Prism's own settings file ----------

def _cfg_path() -> Path:
    return paths.prism_data_dir() / "prismlauncher.cfg"


def ensure_config() -> None:
    """Add our first-run settings to prismlauncher.cfg without overwriting
    anything Prism (or the player) already set."""
    cfg = _cfg_path()
    existing = cfgfile.read(cfg)
    missing = {key: value for key, value in FIRST_RUN_SETTINGS.items() if key not in existing}
    if missing:
        cfgfile.update(cfg, missing)


def ensure_ready(on_progress=None) -> None:
    if not is_installed():
        install(on_progress)
    ensure_config()


# ---------- starting Prism ----------

# Set by our packaged app's own Qt (Linux) or AppImage. Prism is a Qt app
# too, and would try to load our copies of Qt's files instead of its own.
_OUR_QT_VARIABLES = ("QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH", "QML2_IMPORT_PATH",
                     "QTWEBENGINEPROCESS_PATH", "QTWEBENGINE_RESOURCES_PATH", "QTWEBENGINE_LOCALES_PATH")


def _clean_environment() -> dict:
    """PyInstaller changes LD_LIBRARY_PATH on Linux, which breaks other
    programs we start. It saves the original as LD_LIBRARY_PATH_ORIG."""
    env = dict(os.environ)
    if sys.platform.startswith("linux") and getattr(sys, "frozen", False):
        original = env.pop("LD_LIBRARY_PATH_ORIG", None)
        if original is None:
            env.pop("LD_LIBRARY_PATH", None)
        else:
            env["LD_LIBRARY_PATH"] = original
        for name in _OUR_QT_VARIABLES:
            env.pop(name, None)
    return env


def _app_bundle() -> Path:
    return paths.prism_program_dir() / "Prism Launcher.app"


def _start(args: list[str], background: bool = False) -> None:
    """Start Prism with our data folder. background=True keeps Prism from
    taking focus (only matters on macOS, see below)."""
    prism_args = ["--dir", str(paths.prism_data_dir()), *args]
    log_path = paths.data_dir() / "prism-output.log"

    if sys.platform == "darwin":
        # Start through macOS's `open` so we can use -g (don't activate).
        # If Prism becomes the active app, macOS can send it a "you were
        # activated again" event, and Prism answers that by opening its main
        # window (Application::clickedOnDock). Starting in the background
        # avoids that. -n starts a fresh copy; if Prism is already running,
        # that copy hands the launch over to it and quits.
        command = ["open", "-n", "-a", str(_app_bundle()),
                   "--stdout", str(log_path), "--stderr", str(log_path), "--args", *prism_args]
        if background:
            command.insert(1, "-g")
        subprocess.run(command, check=True)
        return

    command = [str(executable_path()), *prism_args]
    log = open(log_path, "w")
    options = {"stdout": log, "stderr": subprocess.STDOUT, "stdin": subprocess.DEVNULL,
               "env": _clean_environment()}
    # Detach so Prism (and the game) keep running if TuffLauncher closes.
    if sys.platform == "win32":
        options["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        options["start_new_session"] = True
    subprocess.Popen(command, **options)


def launch(instance_id: str, server: str | None = None, world: str | None = None) -> None:
    args = ["--launch", instance_id]
    if server:
        args += ["--server", server]
    elif world:
        args += ["--world", world]
    # Signed in: Prism has nothing to show, so keep it in the background.
    # Not signed in: Prism needs to show its sign-in prompt, so let it come forward.
    _start(args, background=signed_in_account() is not None)


def open_window() -> None:
    """Open Prism's own window. With no account yet, Prism's first-run
    wizard shows its Microsoft sign-in page, which is how players sign in."""
    _start([])


# ---------- who is signed in ----------

def signed_in_account() -> dict | None:
    """Read only the public profile (name and UUID) of the active account
    from Prism's accounts.json. Tokens in that file are never read out,
    stored or sent anywhere."""
    accounts_file = paths.prism_data_dir() / "accounts.json"
    try:
        accounts = json.loads(accounts_file.read_text()).get("accounts", [])
    except (FileNotFoundError, json.JSONDecodeError):
        return None

    profiles = [a for a in accounts if a.get("profile", {}).get("name")]
    if not profiles:
        return None
    active = next((a for a in profiles if a.get("active")), profiles[0])
    profile = active["profile"]
    return {"name": profile["name"], "uuid": profile.get("id", "")}
