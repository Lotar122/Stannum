"""Load the TOML spec and check the fields the emitters depend on."""
import sys
import tomllib
from pathlib import Path

LANGS = ("rs", "cpp")

def load(path: Path) -> dict:
    spec = tomllib.loads(path.read_text(encoding="utf-8"))
    for key in ("include", "struct", "enum", "function"):
        spec.setdefault(key, [])

    seen = set()
    for kind in ("struct", "enum"):
        for item in spec[kind]:
            if item["name"] in seen:
                sys.exit(f"spec: duplicate type name {item['name']!r}")
            seen.add(item["name"])

    for fn in spec["function"]:
        if fn.get("from") not in LANGS:
            sys.exit(f'spec: function {fn.get("name")!r} needs from = "rs" or "cpp"')
    for inc in spec["include"]:
        if inc.get("for") not in LANGS:
            sys.exit(f'spec: include needs for = "rs" or "cpp": {inc!r}')
    return spec

def includes(spec, lang):
    return [inc for inc in spec["include"] if inc["for"] == lang]