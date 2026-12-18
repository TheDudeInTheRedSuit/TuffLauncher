# TuffLauncher

A personal Minecraft launcher. TuffLauncher builds and manages instances and mods;
[Prism Launcher](https://prismlauncher.org) runs in the background to handle Microsoft
sign-in, Java and starting the game.

## Run it

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py
```

`TUFF_DEBUG=1` enables the web inspector. `TUFF_DATA_DIR=/some/folder` uses a separate
data folder (handy for testing without touching your real instances).

## Building the apps

```sh
.venv/bin/pip install pyinstaller pillow
.venv/bin/pyinstaller --noconfirm TuffLauncher.spec   # -> dist/TuffLauncher.app on macOS
```

PyInstaller only builds for the system it runs on. To get all three, push a tag
(`git tag v0.1.0 && git push --tags`) or run the **Build** workflow from the Actions tab.
GitHub builds `TuffLauncher-macOS.zip`, `TuffLauncher-Windows.exe` and
`TuffLauncher-Linux-x86_64.AppImage` (see `.github/workflows/build.yml`).

## Files

| File | What it does |
| --- | --- |
| `main.py` | Opens the window and defines the `Api` the page calls |
| `backend/paths.py` | Where everything is stored |
| `backend/prism.py` | Downloads, configures and starts Prism (always with `--dir`) |
| `backend/instances.py` | Creates and edits Prism instances |
| `backend/versions.py` | Minecraft and loader versions (from Prism's meta server) |
| `backend/modrinth.py` | Modrinth API client |
| `backend/content.py` | Mods, resource packs and shaders: list, toggle, delete, install (with dependencies) |
| `backend/updates.py` | Updates installed content, and moves instances to a new Minecraft version |
| `backend/modpack.py` | Installs Modrinth modpacks (`.mrpack`) into new or existing instances |
| `backend/defaults.py` | Your default Minecraft settings (`options.txt`) and config folder |
| `backend/presets.py` | Mod presets: named sets of mods to start instances from |
| `backend/blocks.py` | Block textures for the icon maker, read from the Minecraft client jar |
| `backend/tasks.py` | Runs slow jobs in the background and reports progress |
| `backend/settings.py` | Colours and the home screen list |
| `backend/cfgfile.py` | Reads/writes Prism's `.cfg` files |
| `ui/` | The page: `index.html`, `style.css`, `app.js` |

## Credits

Uses Prism Launcher (GPL-3.0), downloaded from its official GitHub releases, and Modrinth.
TuffLauncher is not affiliated with Prism Launcher, Modrinth, Mojang or Microsoft.
