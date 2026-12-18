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

## Files

| File | What it does |
| --- | --- |
| `main.py` | Opens the window and defines the `Api` the page calls |
| `backend/paths.py` | Where everything is stored |
| `backend/prism.py` | Downloads, configures and starts Prism (always with `--dir`) |
| `backend/instances.py` | Creates and edits Prism instances |
| `backend/versions.py` | Minecraft and loader versions (from Prism's meta server) |
| `backend/modrinth.py` | Modrinth API client |
| `backend/mods.py` | Lists, toggles, deletes and installs mods (with dependencies) |
| `backend/tasks.py` | Runs slow jobs in the background and reports progress |
| `backend/settings.py` | Colours and the home screen list |
| `backend/cfgfile.py` | Reads/writes Prism's `.cfg` files |
| `ui/` | The page: `index.html`, `style.css`, `app.js` |

## Credits

Uses Prism Launcher (GPL-3.0), downloaded from its official GitHub releases, and Modrinth.
TuffLauncher is not affiliated with Prism Launcher, Modrinth, Mojang or Microsoft.
