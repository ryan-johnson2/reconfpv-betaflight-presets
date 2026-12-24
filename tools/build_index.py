#!/usr/bin/env python3
"""Build index.json and index_hash.txt for the Betaflight Configurator's custom preset source feature.

Reproduces the behaviour of the official indexer (github.com/betaflight/firmware-presets, indexer/): it scans
presets/ recursively for *.txt files, validates every `#$` header, and writes one entry per preset with its
sha256. Run from anywhere: `python tools/build_index.py`. Exit code 1 (and no index written) on any error.

Also exposes parse_header() for tools/check_presets.py.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PRESETS_DIR = ROOT / "presets"

# The settings object is embedded in index.json; the Configurator uses it to parse the preset files.
# Key order matters, so it is written out as an ordered dict literal.
SETTINGS = {
    "MetapropertyDirective": "#$",
    "PresetCategories": {k: k for k in ["TUNE", "RATES", "OSD", "VTX", "LEDS", "MODES", "FILTERS", "RC_LINK", "BNF", "OTHER"]},
    "PresetCategoriesPriorities": {
        "TUNE": 1000000000000, "RATES": 10000, "OSD": 0, "VTX": 1000000, "LEDS": 0, "MODES": 0,
        "RC_SMOOTHING": 100000000, "FILTERS": 100, "RC_LINK": 10000000000, "BNF": 0, "OTHER": 0,
    },
    "MetadataTypes": {k: k for k in ["STRING", "STRING_ARRAY", "PRESET_CATEGORY", "FILE_PATH", "BOOLEAN", "WORDS_ARRAY",
                                     "FILE_PATH_ARRAY", "PRESET_STATUS", "PRIORITY", "PARSER"]},
    "OptionsDirectives": {
        "OPTION_DIRECTIVE": "option",
        "BEGIN_OPTION_DIRECTIVE": "option begin",
        "END_OPTION_DIRECTIVE": "option end",
        "OPTION_CHECKED": "(checked)",
        "OPTION_UNCHECKED": "(unchecked)",
        "BEGIN_OPTION_GROUP_DIRECTIVE": "option_group begin",
        "END_OPTION_GROUP_DIRECTIVE": "option_group end",
        "EXCLUSIVE_OPTION_GROUP": "(exclusive)",
    },
    "PresetStatusEnum": ["OFFICIAL", "COMMUNITY", "EXPERIMENTAL"],
    "ParserEnum": ["TEXT", "MARKED"],
    "presetsDir": "presets",
    "presetsFileEncoding": "utf-8",
    "presetsFileMetadata": {
        "title": {"type": "STRING", "optional": False},
        "firmware_version": {"type": "STRING_ARRAY", "optional": False},
        "category": {"type": "PRESET_CATEGORY", "optional": False},
        "status": {"type": "PRESET_STATUS", "optional": False},
        "author": {"type": "STRING", "optional": True},
        "description": {"type": "STRING_ARRAY", "optional": True},
        "include": {"type": "FILE_PATH_ARRAY", "optional": True},
        "keywords": {"type": "WORDS_ARRAY", "optional": True},
        "hidden": {"type": "BOOLEAN", "optional": True},
        "discussion": {"type": "STRING", "optional": True},
        "warning": {"type": "STRING", "optional": True},
        "disclaimer": {"type": "STRING", "optional": True},
        "include_warning": {"type": "FILE_PATH_ARRAY", "optional": True},
        "include_disclaimer": {"type": "FILE_PATH_ARRAY", "optional": True},
        "priority": {"type": "PRIORITY", "optional": True},
        "force_options_review": {"type": "BOOLEAN", "optional": True},
        "parser": {"type": "PARSER", "optional": True},
    },
}

META = SETTINGS["presetsFileMetadata"]
INDEXED_KEYS = ["title", "firmware_version", "category", "status", "author", "keywords", "hidden", "force_options_review"]


class PresetError(Exception):
    pass


def _bool(value: str, line: int, key: str) -> bool:
    v = value.strip().lower()
    if v in ("true", "yes"):
        return True
    if v in ("false", "no"):
        return False
    raise PresetError(f"line {line}: '{key}' expects true/false, got {value!r}")


def parse_header(path: pathlib.Path) -> dict:
    """Validate a preset file the way the official indexer does and return its metadata (keys in file order)."""
    meta: dict = {}
    errors: list[str] = []
    option_open = False
    group_open = False
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s.startswith("#$"):
            continue
        body = s[2:].strip()
        low = body.lower()
        od = SETTINGS["OptionsDirectives"]
        if low.startswith(od["BEGIN_OPTION_DIRECTIVE"]):
            rest = body[len(od["BEGIN_OPTION_DIRECTIVE"]):].strip()
            if option_open:
                errors.append(f"line {n}: nested option")
            if not (rest.lower().startswith(od["OPTION_CHECKED"]) or rest.lower().startswith(od["OPTION_UNCHECKED"])):
                errors.append(f"line {n}: option must say (CHECKED) or (UNCHECKED)")
            if ":" not in rest or not rest.split(":", 1)[1].strip():
                errors.append(f"line {n}: option needs ': <name>'")
            option_open = True
            continue
        if low.startswith(od["END_OPTION_DIRECTIVE"]):
            if not option_open:
                errors.append(f"line {n}: OPTION END without BEGIN")
            option_open = False
            continue
        if low.startswith(od["BEGIN_OPTION_GROUP_DIRECTIVE"]):
            if ":" not in body:
                errors.append(f"line {n}: option group needs ': <name>'")
            group_open = True
            continue
        if low.startswith(od["END_OPTION_GROUP_DIRECTIVE"]):
            group_open = False
            continue
        if ":" not in body:
            errors.append(f"line {n}: '#$' line without a colon")
            continue
        key, value = body.split(":", 1)
        key = key.strip().lower()
        value = value.strip()
        if key not in META:
            errors.append(f"line {n}: unknown property '{key}'")
            continue
        t = META[key]["type"]
        if t in ("STRING_ARRAY", "FILE_PATH_ARRAY"):
            if not value:
                errors.append(f"line {n}: empty '{key}'")
            if t == "FILE_PATH_ARRAY" and not (ROOT / value).is_file():
                errors.append(f"line {n}: include path not found: {value}")
            meta.setdefault(key, []).append(value)
            continue
        if key in meta:
            errors.append(f"line {n}: duplicated property '{key}'")
        if t == "STRING":
            if not value:
                errors.append(f"line {n}: empty '{key}'")
            meta[key] = value
        elif t == "PRESET_CATEGORY":
            if value.upper() not in SETTINGS["PresetCategories"]:
                errors.append(f"line {n}: unknown category {value!r}")
            meta[key] = value.upper()
        elif t == "PRESET_STATUS":
            if value.upper() not in SETTINGS["PresetStatusEnum"]:
                errors.append(f"line {n}: unknown status {value!r}")
            meta[key] = value.upper()
        elif t == "WORDS_ARRAY":
            meta[key] = [w.strip() for w in value.split(",") if w.strip()]
        elif t == "BOOLEAN":
            try:
                meta[key] = _bool(value, n, key)
            except PresetError as e:
                errors.append(str(e))
        elif t == "PRIORITY":
            try:
                meta[key] = int(value)
            except ValueError:
                errors.append(f"line {n}: priority must be an integer")
        elif t == "PARSER":
            if value.upper() not in SETTINGS["ParserEnum"]:
                errors.append(f"line {n}: unknown parser {value!r}")
            meta[key] = value.upper()
    if option_open:
        errors.append("OPTION BEGIN without END")
    if group_open:
        errors.append("OPTION_GROUP BEGIN without END")
    for key, spec in META.items():
        if not spec["optional"] and not meta.get(key):
            errors.append(f"missing required property '{key}'")
    if errors:
        raise PresetError("; ".join(errors))
    meta["_hash"] = hashlib.sha256(raw).hexdigest()
    return meta


def scan(folder: pathlib.Path):
    """Yield preset files in readdir-like order (sorted names, directories recursed in place)."""
    for entry in sorted(folder.iterdir(), key=lambda p: p.name):
        if entry.name.startswith("."):
            continue
        if entry.is_dir():
            yield from scan(entry)
        elif entry.is_file() and entry.name.lower().endswith(".txt"):
            yield entry


def build() -> dict:
    presets = []
    uniq = {"firmware_version": [], "category": [], "author": [], "keywords": []}

    def add_unique(field: str, values):
        seen = {v.casefold() for v in uniq[field]}
        for v in values:
            if v.casefold() not in seen:
                uniq[field].append(v)
                seen.add(v.casefold())

    failures = []
    for path in scan(PRESETS_DIR):
        rel = path.relative_to(ROOT).as_posix()
        try:
            meta = parse_header(path)
        except PresetError as e:
            failures.append(f"{rel}: {e}")
            continue
        entry = {"fullPath": rel, "hash": meta.pop("_hash")}
        for key in meta:
            if key in INDEXED_KEYS:
                entry[key] = meta[key]
        entry["priority"] = meta.get("priority", SETTINGS["PresetCategoriesPriorities"][meta["category"]])
        presets.append(entry)
        add_unique("firmware_version", meta["firmware_version"])
        add_unique("category", [meta["category"]])
        if "author" in meta:
            add_unique("author", [meta["author"]])
        add_unique("keywords", meta.get("keywords", []))
    if failures:
        raise PresetError("\n".join(failures))
    for field in uniq:
        uniq[field].sort(key=str.casefold)
    return {"majorVersion": 1, "minorVersion": 0, "settings": SETTINGS, "uniqueValues": uniq, "presets": presets}


def main() -> int:
    try:
        index = build()
    except PresetError as e:
        print("index NOT written, fix these first:\n" + str(e))
        return 1
    text = json.dumps(index, indent=2, ensure_ascii=False)
    (ROOT / "index.json").write_text(text, encoding="utf-8", newline="\n")
    (ROOT / "index_hash.txt").write_text(hashlib.sha256(text.encode("utf-8")).hexdigest(), encoding="utf-8", newline="\n")
    print(f"index.json: {len(index['presets'])} presets, categories {index['uniqueValues']['category']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
