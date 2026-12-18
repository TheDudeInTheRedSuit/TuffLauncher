"""A small client for the parts of the Modrinth API we use.
Docs: https://docs.modrinth.com/api/
"""

import json

from . import net

API = "https://api.modrinth.com/v2"


def loaders_for(loader: str) -> list[str]:
    """Which Modrinth loader tags work on an instance. Quilt runs most
    Fabric mods, so Quilt instances accept both."""
    if loader == "quilt":
        return ["quilt", "fabric"]
    return [loader]


def search(query: str, project_type: str = "mod", mc_version: str | None = None,
           loader: str | None = None, offset: int = 0, limit: int = 20) -> dict:
    """Search Modrinth. mc_version and loader narrow the results when given.
    The loader only matters for mods; packs and shaders don't use it."""
    # Facets: the outer list is AND, each inner list is OR.
    facets = [[f"project_type:{project_type}"]]
    if mc_version:
        facets.append([f"versions:{mc_version}"])
    if loader and loader != "vanilla" and project_type == "mod":
        facets.append([f"categories:{name}" for name in loaders_for(loader)])
    params = {"query": query, "facets": json.dumps(facets), "offset": offset, "limit": limit,
              "index": "relevance" if query else "downloads"}
    result = net.get_json(f"{API}/search", params)
    return {
        "total": result.get("total_hits", 0),
        "hits": [{
            "project_id": hit["project_id"],
            "slug": hit.get("slug"),
            "title": hit.get("title"),
            "description": hit.get("description"),
            "author": hit.get("author"),
            "downloads": hit.get("downloads", 0),
            "icon_url": hit.get("icon_url") or None,
            "client_side": hit.get("client_side"),
        } for hit in result.get("hits", [])],
    }


def compatible_versions(project_id: str, mc_version: str | None, loader: str | None) -> list[dict]:
    """Versions of a project that fit, newest first. None means 'any'."""
    params = {}
    if loader:
        params["loaders"] = json.dumps(loaders_for(loader))
    if mc_version:
        params["game_versions"] = json.dumps([mc_version])
    return net.get_json(f"{API}/project/{project_id}/version", params)


def best_version(project_id: str, mc_version: str | None, loader: str | None) -> dict | None:
    """Prefer the newest full release, and fall back to betas only if needed."""
    options = compatible_versions(project_id, mc_version, loader)
    return next((v for v in options if v.get("version_type") == "release"), options[0] if options else None)


def get_version(version_id: str) -> dict:
    return net.get_json(f"{API}/version/{version_id}")


def is_compatible(version: dict, mc_version: str, loader: str | None) -> bool:
    if mc_version not in version.get("game_versions", []):
        return False
    return loader is None or bool(set(version.get("loaders", [])) & set(loaders_for(loader)))


def get_project(project_id: str) -> dict:
    return net.get_json(f"{API}/project/{project_id}")


def versions_by_hash(hashes: list[str]) -> dict:
    """Identify installed files: maps each SHA-512 Modrinth knows to its version."""
    if not hashes:
        return {}
    return net.post_json(f"{API}/version_files", {"hashes": hashes, "algorithm": "sha512"})


def get_projects(project_ids: list[str]) -> list[dict]:
    if not project_ids:
        return []
    return net.get_json(f"{API}/projects", {"ids": json.dumps(sorted(set(project_ids)))})


def primary_file(version: dict) -> dict:
    files = version.get("files", [])
    return next((f for f in files if f.get("primary")), files[0] if files else None)
