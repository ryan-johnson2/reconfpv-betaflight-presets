#!/usr/bin/env python3
"""Encode or decode Betaflight osd_*_pos values.

  python tools/osdpos.py 2081            -> x=1 y=1 visible
  python tools/osdpos.py 1 1             -> 2081
  python tools/osdpos.py 40 7 --hidden   -> 1256
  python tools/osdpos.py --file presets/osd/dji/race.txt   -> decode every osd_*_pos line in a preset
"""
import argparse
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from osd_layouts import decode, encode  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("values", nargs="*", type=int, help="one value to decode, or x y to encode")
    ap.add_argument("--hidden", action="store_true", help="encode without the profile-1 visibility flag")
    ap.add_argument("--file", help="decode every osd_*_pos line in this preset file")
    a = ap.parse_args()
    if a.file:
        for line in pathlib.Path(a.file).read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*set\s+(osd_\w+_pos)\s*=\s*(\d+)", line)
            if m:
                x, y, vis = decode(int(m.group(2)))
                if vis:
                    print(f"{m.group(1):36s} x={x:2d} y={y:2d}")
        return 0
    if len(a.values) == 1:
        x, y, vis = decode(a.values[0])
        print(f"x={x} y={y} {'visible' if vis else 'hidden'}")
    elif len(a.values) == 2:
        print(encode(a.values[0], a.values[1], visible=not a.hidden))
    else:
        ap.print_help()
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
