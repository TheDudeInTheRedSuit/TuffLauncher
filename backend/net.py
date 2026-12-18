"""Small HTTP helpers built on urllib, so we need no extra packages."""

import hashlib
import json
import ssl
import urllib.parse
import urllib.request
from pathlib import Path

import certifi

# Modrinth asks every app to identify itself with a unique User-Agent.
USER_AGENT = "TheGuyInTheRedSuit/TuffLauncher/0.1.0"
TIMEOUT_SECONDS = 30

# Use certifi's list of trusted certificates. Python's default looks wherever
# OpenSSL was installed on the computer that BUILT the app, which won't exist
# on a friend's computer, so every download would fail there.
_SSL = ssl.create_default_context(cafile=certifi.where())


class DownloadError(Exception):
    pass


def _request(url: str, data: bytes | None = None, headers: dict | None = None):
    all_headers = {"User-Agent": USER_AGENT}
    all_headers.update(headers or {})
    return urllib.request.Request(url, data=data, headers=all_headers)


def get_json(url: str, params: dict | None = None):
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(_request(url), timeout=TIMEOUT_SECONDS, context=_SSL) as response:
        return json.load(response)


def post_json(url: str, body):
    data = json.dumps(body).encode()
    request = _request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS, context=_SSL) as response:
        return json.load(response)


def download(url: str, destination: Path, sha512: str | None = None, sha1: str | None = None,
             on_progress=None) -> Path:
    """Download to a temporary .part file, check the hash, then move it into
    place. That way a half-finished or corrupt download never looks real."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".part")
    hasher512, hasher1 = hashlib.sha512(), hashlib.sha1()

    with urllib.request.urlopen(_request(url), timeout=TIMEOUT_SECONDS, context=_SSL) as response, \
            open(partial, "wb") as out:
        total = int(response.headers.get("Content-Length") or 0)
        done = 0
        while chunk := response.read(256 * 1024):
            out.write(chunk)
            hasher512.update(chunk)
            hasher1.update(chunk)
            done += len(chunk)
            if on_progress and total:
                on_progress(done / total)

    if sha512 and hasher512.hexdigest() != sha512.lower():
        partial.unlink(missing_ok=True)
        raise DownloadError(f"{destination.name} failed its SHA-512 check")
    if sha1 and hasher1.hexdigest() != sha1.lower():
        partial.unlink(missing_ok=True)
        raise DownloadError(f"{destination.name} failed its SHA-1 check")

    partial.replace(destination)
    return destination


def _file_hash(path: Path, hasher) -> str:
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            hasher.update(chunk)
    return hasher.hexdigest()


def file_sha512(path: Path) -> str:
    return _file_hash(path, hashlib.sha512())


def file_sha1(path: Path) -> str:
    return _file_hash(path, hashlib.sha1())
