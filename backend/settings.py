"""TuffLauncher's own settings, stored as settings.json in the data folder."""

import json
import threading
import uuid

from . import paths

DEFAULT_THEME = {
    "background": "#2b2b2b",  # dark grey
    "text": "#ffffff",        # white
    "accent": "#c8c8c8",      # light grey
}

# Home items are what the main screen shows. Each one has a type:
#   {"type": "server",   "name", "address", "instance"}
#   {"type": "world",    "name", "world", "instance"}   (world = save folder name)
#   {"type": "instance", "instance"}
HOME_TYPES = ("server", "world", "instance")

_lock = threading.Lock()


def _defaults() -> dict:
    return {
        "theme": dict(DEFAULT_THEME),
        "home": [],
        # Copy your saved Minecraft settings and configs into new instances
        "apply_defaults_to_new": True,
    }


def load() -> dict:
    settings = _defaults()
    try:
        saved = json.loads(paths.settings_file().read_text())
        settings.update(saved)
    except (FileNotFoundError, json.JSONDecodeError):
        pass  # first run, or a broken file: start from the defaults
    return settings


def save(settings: dict) -> None:
    # Write to a temp file then rename, so a crash can't leave half a file.
    target = paths.settings_file()
    temp = target.with_suffix(".tmp")
    temp.write_text(json.dumps(settings, indent=2))
    temp.replace(target)


def set_value(key: str, value) -> None:
    """Change a simple on/off setting."""
    if key not in ("apply_defaults_to_new",):
        raise ValueError(f"Unknown setting {key!r}")
    with _lock:
        settings = load()
        settings[key] = value
        save(settings)


def set_theme(theme: dict) -> dict:
    with _lock:
        settings = load()
        settings["theme"] = {key: theme.get(key, DEFAULT_THEME[key]) for key in DEFAULT_THEME}
        save(settings)
        return settings["theme"]


def reset_theme() -> dict:
    return set_theme(DEFAULT_THEME)


def add_home_item(item: dict) -> dict:
    if item.get("type") not in HOME_TYPES:
        raise ValueError("Unknown home item type")
    if not item.get("instance"):
        raise ValueError("Pick an instance for this item")
    if item["type"] == "server" and not item.get("address", "").strip():
        raise ValueError("A server needs an address")
    if item["type"] == "world" and not item.get("world"):
        raise ValueError("Pick a world")

    with _lock:
        settings = load()
        item = {**item, "id": uuid.uuid4().hex[:12]}
        settings["home"].append(item)
        save(settings)
        return item


def remove_home_item(item_id: str) -> None:
    with _lock:
        settings = load()
        settings["home"] = [i for i in settings["home"] if i.get("id") != item_id]
        save(settings)


def move_home_item(item_id: str, direction: int) -> None:
    """Move an item up (-1) or down (+1) in the home list."""
    with _lock:
        settings = load()
        items = settings["home"]
        index = next((n for n, i in enumerate(items) if i.get("id") == item_id), None)
        if index is None:
            return
        target = index + direction
        if 0 <= target < len(items):
            items[index], items[target] = items[target], items[index]
            save(settings)


def forget_instance(instance_id: str) -> None:
    """Drop home items that point at an instance that was deleted."""
    with _lock:
        settings = load()
        settings["home"] = [i for i in settings["home"] if i.get("instance") != instance_id]
        save(settings)
