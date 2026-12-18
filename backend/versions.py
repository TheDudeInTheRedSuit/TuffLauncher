"""Minecraft and mod loader version lists.

We read them from Prism's own metadata server, the same lists Prism uses,
so any version we offer is one Prism knows how to install.
"""

import json
import time

from . import net, paths

META_URL = "https://meta.prismlauncher.org/v1"

# Our short loader names -> the component id Prism uses in mmc-pack.json.
LOADER_UIDS = {
    "fabric": "net.fabricmc.fabric-loader",
    "quilt": "org.quiltmc.quilt-loader",
    "forge": "net.minecraftforge",
    "neoforge": "net.neoforged",
}
LOADER_NAMES = {"vanilla": "Vanilla", "fabric": "Fabric", "quilt": "Quilt",
                "forge": "Forge", "neoforge": "NeoForge"}

CACHE_SECONDS = 60 * 30
_memory_cache: dict[str, tuple[float, dict]] = {}


def _index(uid: str) -> dict:
    """Fetch a component's version index. Kept in memory for a while, and on
    disk so the app still works (with older lists) when offline."""
    cached = _memory_cache.get(uid)
    if cached and time.time() - cached[0] < CACHE_SECONDS:
        return cached[1]

    disk_copy = paths.cache_dir() / f"meta-{uid}.json"
    try:
        data = net.get_json(f"{META_URL}/{uid}/index.json")
        disk_copy.write_text(json.dumps(data))
    except OSError:
        if not disk_copy.exists():
            raise
        data = json.loads(disk_copy.read_text())

    _memory_cache[uid] = (time.time(), data)
    return data


def minecraft_versions(include_snapshots: bool = False) -> list[dict]:
    versions = _index("net.minecraft")["versions"]
    wanted = [v for v in versions if include_snapshots or v.get("type") == "release"]
    return [{"version": v["version"], "type": v.get("type", "release")} for v in wanted]


def _has_intermediary(mc_version: str) -> bool:
    """Fabric and Quilt only work on versions that have Fabric's
    'intermediary' mappings."""
    versions = _index("net.fabricmc.intermediary")["versions"]
    return any(v["version"] == mc_version for v in versions)


def _made_for(version: dict, mc_version: str) -> bool:
    return any(r.get("uid") == "net.minecraft" and r.get("equals") == mc_version
               for r in version.get("requires", []))


def loader_versions(loader: str, mc_version: str) -> list[dict]:
    """Loader versions that work with this Minecraft version, newest first.
    An empty list means the loader doesn't support that Minecraft version."""
    if loader == "vanilla":
        return []
    uid = LOADER_UIDS[loader]
    versions = _index(uid)["versions"]

    if loader in ("fabric", "quilt"):
        # These loaders work with any Minecraft version that has intermediary.
        if not _has_intermediary(mc_version):
            return []
        matching = versions
    else:
        matching = [v for v in versions if _made_for(v, mc_version)]

    return [{"version": v["version"], "recommended": bool(v.get("recommended")),
             "type": v.get("type", "release")} for v in matching]


def default_loader_version(loader: str, mc_version: str) -> str | None:
    """The recommended version if there is one, else the newest stable one."""
    options = loader_versions(loader, mc_version)
    if not options:
        return None
    for test in (lambda v: v["recommended"], lambda v: v["type"] == "release", lambda v: True):
        match = next((v for v in options if test(v)), None)
        if match:
            return match["version"]
    return None
