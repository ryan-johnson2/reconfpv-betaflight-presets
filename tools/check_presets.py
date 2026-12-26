#!/usr/bin/env python3
"""Sanity-check every preset under presets/.

- #$ header passes the official indexer's rules (tools/build_index.py): required fields, known keys, no duplicated single-value keys
- every non-comment line is a Betaflight CLI command we expect in a preset (set, feature, aux, beacon, beeper,
  profile, rateprofile, battery_profile, osd_profile, serial, vtxtable, map, rxrange, led, mode_color, color)
- no `save`, `defaults`, `exit`, `dump`, `diff` (bfcli handles save/exit itself and refuses the rest)
- osd_*_pos values decode to a position inside the canvas declared by a "# canvas WxH" comment (30x16 for MAX7456; osd_canvas_* settings no longer exist in 2026.12)
Exit code 1 on any problem.
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from osd_layouts import decode  # noqa: E402
from build_index import PresetError, parse_header  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
ALLOWED = {"set", "feature", "aux", "beacon", "beeper", "profile", "rateprofile", "battery_profile", "osd_profile",
           "serial", "vtxtable", "map", "rxrange", "led", "mode_color", "color", "adjrange", "rxfail", "resource",
           "timer", "dma", "mixer", "smix", "servo", "vtx"}
FORBIDDEN = {"save", "defaults", "exit", "dump", "diff", "bl", "dfu", "reboot"}


def check(path: pathlib.Path) -> list[str]:
    problems = []
    try:
        parse_header(path)   # same rules as the official indexer
    except PresetError as e:
        problems.append(f"header: {e}")
    cols, rows = 30, 16
    for ln, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        s = raw.strip()
        if s.startswith("#$"):
            continue
        cm = re.match(r"#\s*canvas\s+(\d+)x(\d+)\s*$", s)
        if cm:
            cols, rows = int(cm.group(1)), int(cm.group(2))
            continue
        if not s or s.startswith("#") or s.startswith("//"):
            continue
        if "#" in s:
            problems.append(f"{ln}: trailing comment on a command line (the CLI does not strip it): {s}")
        word = s.split()[0]
        if word in FORBIDDEN:
            problems.append(f"{ln}: forbidden command {word}")
        elif word not in ALLOWED:
            problems.append(f"{ln}: unexpected command {word}")
        m = re.match(r"set\s+(\w+)\s*=\s*(\S+)", s)
        if m:
            name, val = m.group(1), m.group(2)
            if name == "osd_displayport_device" and val == "MAX7456":
                cols, rows = 30, 16
            elif name in ("osd_canvas_width", "osd_canvas_height"):
                problems.append(f"{ln}: {name} no longer exists in Betaflight 2026.12 (the goggles announce the canvas); "
                                "declare it with a '# canvas WxH' comment instead")
            elif name.startswith("osd_") and name.endswith("_pos"):
                x, y, vis = decode(int(val))
                if vis and not (x < cols and y < rows):
                    problems.append(f"{ln}: {name} at x={x} y={y} is outside the {cols}x{rows} canvas")
    return problems


def main() -> int:
    files = sorted((ROOT / "presets").rglob("*.txt"))
    bad = 0
    for f in files:
        probs = check(f)
        rel = f.relative_to(ROOT)
        if probs:
            bad += 1
            print(f"FAIL {rel}")
            for p in probs:
                print(f"     {p}")
        else:
            print(f"ok   {rel}")
    print(f"{len(files) - bad}/{len(files)} presets ok")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
