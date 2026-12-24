#!/usr/bin/env python3
"""Generate the OSD presets under presets/osd/ and the ASCII previews in docs/osd-previews.md.

Edit LAYOUTS / CANVASES below, run `python tools/osd_layouts.py`, commit the result.

Betaflight stores every element position as one integer (osd.h, 2026.12):
    N = (x mod 32) + 1024 * (x // 32) + 32 * y + 2048      # 2048 = visible in OSD profile 1
x is the column (0 = left), y the row (0 = top). An element with no profile flag is hidden.
"""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OSD_DIR = ROOT / "presets" / "osd"
PREVIEW = ROOT / "docs" / "osd-previews.md"

PROFILE_1 = 2048


def encode(x: int, y: int, visible: bool = True) -> int:
    if not (0 <= x <= 63 and 0 <= y <= 31):
        raise ValueError(f"position out of range: x={x} y={y}")
    return (x % 32) + 1024 * (x // 32) + 32 * y + (PROFILE_1 if visible else 0)


def decode(n: int) -> tuple[int, int, bool]:
    x = (n & 0x1F) | ((n & 0x400) >> 5)
    y = (n >> 5) & 0x1F
    return x, y, bool(n & PROFILE_1)


# ---------------------------------------------------------------------------
# Canvases: grid size and the safe area the layout is allowed to use.
# left/right/top/bottom are inclusive column/row limits.
# ---------------------------------------------------------------------------
CANVASES = {
    "analog-4x3": dict(
        title="Analog 4:3 (MAX7456, NTSC 30x13)",
        cols=30, rows=13, left=1, right=28, top=1, bottom=12,
        device=[
            "set osd_displayport_device = MAX7456",
            "set vcd_video_system = NTSC",
        ],
        notes=[
            "NTSC camera: 13 rows. A PAL camera gives 16 rows; move the bottom-row items to y = 15.",
            "Row 0 and column 0/29 are often clipped by analog goggles, so the layout stays inside 1..28 x 1..12.",
            "The MAX7456 burns the OSD into the video, so 4:3 and 16:9 cameras share one grid. This file and",
            "analog-16x9 are identical today and are kept separate so they can diverge.",
        ],
    ),
    "analog-16x9": dict(
        title="Analog 16:9 (MAX7456, NTSC 30x13)",
        cols=30, rows=13, left=1, right=28, top=1, bottom=12,
        device=[
            "set osd_displayport_device = MAX7456",
            "set vcd_video_system = NTSC",
        ],
        notes=[
            "Same grid as analog-4x3 (the overlay is burned into the video frame). Kept as its own file so a",
            "16:9 camera layout can be moved independently later.",
        ],
    ),
    "hdzero-16x9": dict(
        title="HDZero 16:9 modes (720p60: Eco, Lux, Nano Lite) 50x18",
        cols=50, rows=18, left=1, right=48, top=1, bottom=16,
        device=[
            "set osd_displayport_device = MSP",
            "set vcd_video_system = HD",
            "set osd_canvas_width = 50",
            "set osd_canvas_height = 18",
        ],
        notes=[
            "HDZero goggles announce a 50x18 canvas. These lines are rejected on an analog-only firmware build",
            "(no osd_canvas_* settings there); apply this file only to a board built with HD OSD.",
            "The VTX UART must be set to MSP DisplayPort separately (serial <n> ... with MSP enabled, or",
            "`set displayport_msp_serial = <n>` on older firmware); that is per board and not in this preset.",
        ],
    ),
    "hdzero-4x3": dict(
        title="HDZero 4:3 modes (540p90 Nano 90, 960x720) 50x18",
        cols=50, rows=18, left=7, right=42, top=1, bottom=16,
        device=[
            "set osd_displayport_device = MSP",
            "set vcd_video_system = HD",
            "set osd_canvas_width = 50",
            "set osd_canvas_height = 18",
        ],
        notes=[
            "4:3 video is pillarboxed in the 16:9 goggle display: the picture covers roughly columns 6..43 of",
            "the 50-column canvas. The layout stays inside 7..42 so every element sits over the image, not on",
            "the black bars. If the goggles scale the OSD to the video instead, the layout simply looks more inset.",
        ],
    ),
    "dji": dict(
        title="DJI O3 / O4 (MSP DisplayPort, 53x20)",
        cols=53, rows=20, left=1, right=51, top=1, bottom=18,
        device=[
            "set osd_displayport_device = MSP",
            "set vcd_video_system = HD",
            "set osd_canvas_width = 53",
            "set osd_canvas_height = 20",
        ],
        notes=[
            "DJI goggles with an O3/O4 air unit render the Betaflight 53x20 HD canvas (the goggles must be",
            "set to 'custom OSD' with the Betaflight font loaded). Same UART note as HDZero.",
        ],
    ),
}

# ---------------------------------------------------------------------------
# Layouts: element, anchor, column offset, row offset.
# Anchors: TL TC TR (top row) and BL BC BR (bottom row). Offsets move the element
# from the anchor: +dy goes down from the top row, up from the bottom row.
# WIDTHS are approximate character counts, used for right-alignment and centering.
# ---------------------------------------------------------------------------
WIDTHS = {
    "vbat": 6,            # battery icon + 4.20V
    "avg_cell_voltage": 6,
    "rssi_dbm": 5,        # icon + -72
    "link_quality": 6,    # icon + 2:100 (CRSF shows rf mode:lq)
    "tim_1": 6,           # icon + MM:SS
    "tim_2": 6,
    "pilot_name": 8,      # RECONFPV
    "warnings": 12,
    "mah_drawn": 5,
    "flymode": 5,
    "throttle": 4,
    "craft_name": 8,
    "vtx_channel": 7,     # R:1:400
}

LABELS = {
    "vbat": "VBAT", "rssi_dbm": "DBM", "link_quality": "LQ", "tim_2": "TIME", "tim_1": "TIME1",
    "pilot_name": "PILOT", "warnings": "WARNINGS", "mah_drawn": "MAH", "avg_cell_voltage": "CELL",
    "flymode": "MODE", "throttle": "THR", "craft_name": "CRAFT", "vtx_channel": "VTX",
}

LAYOUTS = {
    "freestyle": dict(
        title="RECONFPV freestyle OSD",
        description=(
            "Freestyle layout: battery voltage and RSSI dBm top-left, pilot name top-centre, link quality "
            "top-right, armed timer bottom-left, warnings bottom-centre, mAh used bottom-right. Everything else hidden."
        ),
        items=[
            ("vbat", "TL", 0, 0),
            ("rssi_dbm", "TL", 0, 1),
            ("pilot_name", "TC", 0, 0),
            ("link_quality", "TR", 0, 0),
            ("tim_2", "BL", 0, 0),
            ("warnings", "BC", 0, 0),
            ("mah_drawn", "BR", 0, 0),
        ],
    ),
    "race": dict(
        title="RECONFPV race OSD",
        description=(
            "Race layout: pilot name top-centre, average cell voltage top-left, armed timer top-right, warnings on the "
            "second-to-last row and VTX band:channel:power on the last row, both centred. Everything else hidden."
        ),
        items=[
            ("pilot_name", "TC", 0, 0),
            ("avg_cell_voltage", "TL", 0, 0),
            ("tim_2", "TR", 0, 0),
            ("warnings", "BC", 0, 1),
            ("vtx_channel", "BC", 0, 0),
        ],
    ),
}

# Every osd_*_pos element known to Betaflight 2026.12 (from an Air65 II `dump all`). Elements not placed by a
# layout are written hidden (no profile flag) at this default coordinate so a stale element never lingers.
ALL_ELEMENTS = """
vbat rssi link_quality link_tx_power rssi_dbm rsnr tim_1 tim_2 remaining_time_estimate flymode anti_gravity
g_force throttle vtx_channel crosshairs ah_sbar ah current mah_drawn wh_drawn motor_diag craft_name pilot_name
gps_speed gps_lon gps_lat gps_sats home_dir home_dist flight_dist compass_bar altitude pid_roll pid_pitch pid_yaw
debug debug2 power pidrate_profile warnings avg_cell_voltage pit_ang rol_ang battery_usage disarmed nheading
up_down_reference ready_mode esc_tmp esc_rpm esc_rpm_freq rtc_date_time adjustment_range flip_arrow core_temp
log_status stick_overlay_left stick_overlay_right rate_profile_name pid_profile_name battery_profile_name
profile_name rcchannels camera_frame efficiency total_flights aux sys_goggle_voltage sys_vtx_voltage sys_bitrate
sys_delay sys_distance sys_lq sys_goggle_dvr sys_vtx_dvr sys_warnings sys_vtx_temp sys_fan_speed custom_serial_text
""".split()


def place(canvas: dict, items: list) -> dict[str, tuple[int, int]]:
    out = {}
    for name, anchor, dx, dy in items:
        w = WIDTHS[name]
        if anchor[0] == "T":
            y = canvas["top"] + dy
        else:
            y = canvas["bottom"] - dy
        if anchor[1] == "L":
            x = canvas["left"] + dx
        elif anchor[1] == "R":
            x = canvas["right"] - w + 1 + dx
        else:
            x = (canvas["cols"] - w) // 2 + dx
        if not (canvas["left"] <= x and x + w - 1 <= canvas["right"]) or not (canvas["top"] <= y <= canvas["bottom"]):
            raise ValueError(f"{name} at x={x} y={y} leaves the safe area of {canvas['title']}")
        out[name] = (x, y)
    return out


def hidden_default(canvas: dict) -> int:
    # Betaflight's own default: (midCol - 5, midRow), no profile flag.
    mid_col = canvas["cols"] // 2
    mid_row = canvas["rows"] // 2
    return encode(mid_col - 5, mid_row, visible=False)


def preset_text(canvas_key: str, canvas: dict, layout_key: str, layout: dict, placed: dict) -> str:
    lines = [
        f"#$ TITLE: {layout['title']} - {canvas['title']}",
        "#$ FIRMWARE_VERSION: 2026.12",
        "#$ CATEGORY: OSD",
        "#$ STATUS: COMMUNITY",
        f"#$ KEYWORDS: reconfpv, osd, {layout_key}, {canvas_key.replace('-', ', ')}",
        "#$ AUTHOR: RECONFPV",
        f"#$ DESCRIPTION: {layout['description']}",
        f"#$ DESCRIPTION: Canvas {canvas['cols']}x{canvas['rows']}, safe area columns {canvas['left']}..{canvas['right']}, rows {canvas['top']}..{canvas['bottom']}.",
        "#$ DISCUSSION: Generated by tools/osd_layouts.py in the reconfpv-betaflight repo. Edit the script, not this file.",
        "",
        "# Position value = (x mod 32) + 1024*(x//32) + 32*y + 2048 (2048 = shown in OSD profile 1).",
    ]
    for n in canvas["notes"]:
        lines.append(f"# {n}")
    lines += ["", "# Display device"] + canvas["device"] + ["set osd_profile = 1", "", "# Shown elements"]
    for name, (x, y) in placed.items():
        lines.append(f"# {name}: x={x} y={y}")
        lines.append(f"set osd_{name}_pos = {encode(x, y)}")
    lines += ["", "# Hidden elements"]
    hidden = hidden_default(canvas)
    for name in ALL_ELEMENTS:
        if name not in placed:
            lines.append(f"set osd_{name}_pos = {hidden}")
    lines.append("")
    return "\n".join(lines)


def preview(canvas: dict, placed: dict) -> str:
    grid = [["." for _ in range(canvas["cols"])] for _ in range(canvas["rows"])]
    # mark the safe area edge faintly
    for y in range(canvas["rows"]):
        for x in range(canvas["cols"]):
            inside = canvas["left"] <= x <= canvas["right"] and canvas["top"] <= y <= canvas["bottom"]
            grid[y][x] = "." if inside else " "
    for name, (x, y) in placed.items():
        label = LABELS.get(name, name.upper())[: WIDTHS[name]].ljust(WIDTHS[name], "#")
        for i, ch in enumerate(label):
            grid[y][x + i] = ch
    header = "    " + "".join(str(x % 10) for x in range(canvas["cols"]))
    rows = [f"{y:2d} |" + "".join(r) + "|" for y, r in enumerate(grid)]
    return "\n".join([header] + rows)


def main() -> int:
    md = [
        "# OSD layout previews",
        "",
        "Generated by `python tools/osd_layouts.py`. Dots are the safe area, blanks are the margin the layout",
        "avoids, `#` pads a label to the element's approximate width. Column numbers run along the top (last digit).",
        "",
    ]
    for canvas_key, canvas in CANVASES.items():
        md += [f"## {canvas['title']}", ""]
        for n in canvas["notes"]:
            md.append(n)
        md.append("")
        for layout_key, layout in LAYOUTS.items():
            placed = place(canvas, layout["items"])
            folder = OSD_DIR / canvas_key
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"{layout_key}.txt"
            path.write_text(preset_text(canvas_key, canvas, layout_key, layout, placed), encoding="utf-8", newline="\n")
            print(f"wrote {path.relative_to(ROOT)}")
            md += [f"### {layout_key}  (`presets/osd/{canvas_key}/{layout_key}.txt`)", "", "```"]
            md.append(preview(canvas, placed))
            md += ["```", ""]
            md.append("| element | x | y | value |")
            md.append("|---|---|---|---|")
            for name, (x, y) in placed.items():
                md.append(f"| osd_{name}_pos | {x} | {y} | {encode(x, y)} |")
            md.append("")
    PREVIEW.write_text("\n".join(md), encoding="utf-8", newline="\n")
    print(f"wrote {PREVIEW.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
