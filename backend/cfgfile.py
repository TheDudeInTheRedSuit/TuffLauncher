"""Read and write Prism's .cfg files (instance.cfg, prismlauncher.cfg).

They are Qt "INI" files: a [General] header, then key=value lines. Qt wraps
values with commas or quotes in double quotes, so we do the same.
"""

from pathlib import Path

_NEEDS_QUOTES = set(',;="\\#') | {"\t"}


def _decode(raw: str) -> str:
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] == '"':
        return raw[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    return raw


def _encode(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    text = str(value)
    if any(ch in _NEEDS_QUOTES for ch in text) or text != text.strip():
        return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return text


def read(path: Path) -> dict[str, str]:
    values = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith(("[", "#", ";")):
            key, raw = line.split("=", 1)
            values[key.strip()] = _decode(raw)
    return values


def update(path: Path, changes: dict) -> None:
    """Change some keys and keep every other line exactly as it was, so we
    never lose settings Prism wrote that we don't know about."""
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    if "[General]" not in lines:
        lines.insert(0, "[General]")

    remaining = dict(changes)
    for n, line in enumerate(lines):
        key = line.split("=", 1)[0].strip() if "=" in line else None
        if key in remaining:
            lines[n] = f"{key}={_encode(remaining.pop(key))}"

    insert_at = lines.index("[General]") + 1
    lines[insert_at:insert_at] = [f"{k}={_encode(v)}" for k, v in remaining.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
