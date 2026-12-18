"""Block pictures for the instance icon maker.

We don't ship Minecraft's textures with TuffLauncher. Instead we copy the
few we need out of the Minecraft game file (the "client jar") on this
computer: Prism downloads one the first time you play. If there isn't one
yet, we download the latest from Mojang's official servers, take the
textures, and delete it again.

The textures are cached in cache/blocks/ so this only happens once.
"""

import base64
import json
import zipfile
from pathlib import Path

from . import net, paths

TEXTURE_FOLDER = "assets/minecraft/textures/block/"
VERSION_MANIFEST = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"

# (id, name, top texture, left texture, right texture, top tint)
# The icon shows a block from above, so we see its top and two sides.
# Grass tops are grey in the game files (the game tints them), so we tint too.
BLOCKS = [
    ("tuff", "Tuff", "tuff", "tuff", "tuff", None),
    ("grass_block", "Grass Block", "grass_block_top", "grass_block_side", "grass_block_side", "#7cbd6b"),
    ("dirt", "Dirt", "dirt", "dirt", "dirt", None),
    ("stone", "Stone", "stone", "stone", "stone", None),
    ("cobblestone", "Cobblestone", "cobblestone", "cobblestone", "cobblestone", None),
    ("mossy_cobblestone", "Mossy Cobblestone", "mossy_cobblestone", "mossy_cobblestone", "mossy_cobblestone", None),
    ("deepslate", "Deepslate", "deepslate_top", "deepslate", "deepslate", None),
    ("oak_log", "Oak Log", "oak_log_top", "oak_log", "oak_log", None),
    ("oak_planks", "Oak Planks", "oak_planks", "oak_planks", "oak_planks", None),
    ("cherry_log", "Cherry Log", "cherry_log_top", "cherry_log", "cherry_log", None),
    ("cherry_planks", "Cherry Planks", "cherry_planks", "cherry_planks", "cherry_planks", None),
    ("bricks", "Bricks", "bricks", "bricks", "bricks", None),
    ("mud_bricks", "Mud Bricks", "mud_bricks", "mud_bricks", "mud_bricks", None),
    ("sand", "Sand", "sand", "sand", "sand", None),
    ("gravel", "Gravel", "gravel", "gravel", "gravel", None),
    ("crafting_table", "Crafting Table", "crafting_table_top", "crafting_table_front", "crafting_table_side", None),
    ("furnace", "Furnace", "furnace_top", "furnace_front", "furnace_side", None),
    ("bookshelf", "Bookshelf", "oak_planks", "bookshelf", "bookshelf", None),
    ("tnt", "TNT", "tnt_top", "tnt_side", "tnt_side", None),
    ("jukebox", "Jukebox", "jukebox_top", "jukebox_side", "jukebox_side", None),
    ("pumpkin", "Jack o'Lantern", "pumpkin_top", "jack_o_lantern", "pumpkin_side", None),
    ("melon", "Melon", "melon_top", "melon_side", "melon_side", None),
    ("hay_block", "Hay Bale", "hay_block_top", "hay_block_side", "hay_block_side", None),
    ("bee_nest", "Bee Nest", "bee_nest_top", "bee_nest_front", "bee_nest_side", None),
    ("honeycomb_block", "Honeycomb", "honeycomb_block", "honeycomb_block", "honeycomb_block", None),
    ("moss_block", "Moss", "moss_block", "moss_block", "moss_block", None),
    ("snow_block", "Snow", "snow", "snow", "snow", None),
    ("blue_ice", "Blue Ice", "blue_ice", "blue_ice", "blue_ice", None),
    ("diamond_ore", "Diamond Ore", "diamond_ore", "diamond_ore", "diamond_ore", None),
    ("diamond_block", "Diamond Block", "diamond_block", "diamond_block", "diamond_block", None),
    ("emerald_block", "Emerald Block", "emerald_block", "emerald_block", "emerald_block", None),
    ("gold_block", "Gold Block", "gold_block", "gold_block", "gold_block", None),
    ("iron_block", "Iron Block", "iron_block", "iron_block", "iron_block", None),
    ("redstone_block", "Redstone Block", "redstone_block", "redstone_block", "redstone_block", None),
    ("lapis_block", "Lapis Block", "lapis_block", "lapis_block", "lapis_block", None),
    ("copper_block", "Copper Block", "copper_block", "copper_block", "copper_block", None),
    ("amethyst_block", "Amethyst", "amethyst_block", "amethyst_block", "amethyst_block", None),
    ("netherite_block", "Netherite Block", "netherite_block", "netherite_block", "netherite_block", None),
    ("ancient_debris", "Ancient Debris", "ancient_debris_top", "ancient_debris_side", "ancient_debris_side", None),
    ("obsidian", "Obsidian", "obsidian", "obsidian", "obsidian", None),
    ("crying_obsidian", "Crying Obsidian", "crying_obsidian", "crying_obsidian", "crying_obsidian", None),
    ("netherrack", "Netherrack", "netherrack", "netherrack", "netherrack", None),
    ("crimson_nylium", "Crimson Nylium", "crimson_nylium", "crimson_nylium_side", "crimson_nylium_side", None),
    ("magma_block", "Magma", "magma", "magma", "magma", None),
    ("glowstone", "Glowstone", "glowstone", "glowstone", "glowstone", None),
    ("shroomlight", "Shroomlight", "shroomlight", "shroomlight", "shroomlight", None),
    ("sea_lantern", "Sea Lantern", "sea_lantern", "sea_lantern", "sea_lantern", None),
    ("prismarine", "Prismarine", "prismarine", "prismarine", "prismarine", None),
    ("sculk", "Sculk", "sculk", "sculk", "sculk", None),
    ("end_stone", "End Stone", "end_stone", "end_stone", "end_stone", None),
    ("quartz_block", "Quartz", "quartz_block_top", "quartz_block_side", "quartz_block_side", None),
    ("slime_block", "Slime", "slime_block", "slime_block", "slime_block", None),
]

# Every texture file the blocks above use.
TEXTURES = sorted({name for block in BLOCKS for name in block[2:5]})


class BlockError(Exception):
    pass


def _folder() -> Path:
    folder = paths.cache_dir() / "blocks"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _have_all() -> bool:
    return all((_folder() / f"{name}.png").exists() for name in TEXTURES)


def _local_client_jar() -> Path | None:
    """The newest client jar Prism has downloaded, if any."""
    root = paths.prism_data_dir() / "libraries" / "com" / "mojang" / "minecraft"
    jars = list(root.glob("*/minecraft-*-client.jar")) if root.is_dir() else []
    return max(jars, key=lambda p: p.stat().st_mtime, default=None)


def _download_client_jar(report) -> Path:
    """Download the latest release's client jar from Mojang."""
    manifest = net.get_json(VERSION_MANIFEST)
    latest = manifest["latest"]["release"]
    entry = next(v for v in manifest["versions"] if v["id"] == latest)
    client = net.get_json(entry["url"])["downloads"]["client"]
    target = paths.cache_dir() / f"minecraft-{latest}-client.jar"
    net.download(client["url"], target, sha1=client["sha1"],
                 on_progress=lambda f: report("Downloading block pictures from Mojang…", f))
    return target


def _extract(jar: Path) -> None:
    with zipfile.ZipFile(jar) as zf:
        for name in TEXTURES:
            try:
                data = zf.read(f"{TEXTURE_FOLDER}{name}.png")
            except KeyError:
                continue  # an older jar might not have every block; skip it
            (_folder() / f"{name}.png").write_bytes(data)


def ensure_textures(report=lambda message, fraction=None: None) -> None:
    if _have_all():
        return
    jar = _local_client_jar()
    if jar:
        _extract(jar)
    if _have_all():
        return
    # Nothing local (or it was missing some): get the newest from Mojang.
    downloaded = _download_client_jar(report)
    try:
        _extract(downloaded)
    finally:
        downloaded.unlink(missing_ok=True)


def _data_url(name: str) -> str | None:
    path = _folder() / f"{name}.png"
    if not path.exists():
        return None
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def block_list() -> list[dict]:
    """Every block whose textures we have, with the pictures inline."""
    ensure_textures()
    result = []
    for block_id, name, top, left, right, tint in BLOCKS:
        faces = {"top": _data_url(top), "left": _data_url(left), "right": _data_url(right)}
        if all(faces.values()):
            result.append({"id": block_id, "name": name, "tint_top": tint, **faces})
    if not result:
        raise BlockError("Couldn't load any block pictures")
    return result
