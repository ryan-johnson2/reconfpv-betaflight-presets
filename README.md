# reconfpv-betaflight-presets

RECONFPV's Betaflight presets: rates, OSD layouts, baseline defaults and (soon) per-quad tunes, as plain
Betaflight CLI files. Everything is applied from the terminal with the `bfcli.py` tool in the tuning
workspace; the Betaflight app is only used for flashing.

## Layout

| Path | What |
|---|---|
| `presets/rates/freestyle.txt` | Actual 200 / 650 / 0.20 on all axes, written to rateprofile 0 |
| `presets/rates/race.txt` | Actual 200 / 530 / 0.20 roll and pitch, 170 / 450 / 0.20 yaw, written to rateprofile 0 |
| `presets/osd/freestyle.txt`, `race.txt` | OSD layouts; the display is an exclusive option inside each file, see table below |
| `presets/defaults/reconfpv-baseline.txt` | Board-agnostic defaults applied after every fresh flash |
| `presets/tunes/betafpv-air65-ii-race-freestyle.txt` | Air65 II Race freestyle tune (quad FS01), v5 as flown 2026-12-23 |
| `presets/tunes/betafpv-air65-ii-race-racing.txt` | Air65 II Race indoor racing tune (quad RC01), v4 as flown 2026-12-23 |
| `presets/tunes/hdzero-aio5-air65-ii-race.txt` | HDZ WR default: HDZero AIO5 / Air65 II / 0702 28000KV indoor racing tune, v2 as flown 2026-12-26 |
| `tools/osd_layouts.py` | The OSD layouts as data; regenerates every `presets/osd/**` file and `docs/osd-previews.md` |
| `tools/osdpos.py` | Encode/decode `osd_*_pos` integers (`osdpos.py 2081` -> x=1 y=1) |
| `tools/check_presets.py` | Header, command and canvas sanity check for all presets |
| `tools/build_index.py` | Builds `index.json` + `index_hash.txt` for the Configurator's custom preset source |
| `docs/osd-previews.md` | ASCII preview of every OSD layout with the element coordinates |

### OSD displays (the `Display` option in each OSD preset)

| Option | Canvas | Use for |
|---|---|---|
| Analog 4:3 | 30x13 (MAX7456, NTSC) | Analog 4:3 camera. Row 0 and the outer columns are avoided |
| Analog 16:9 | 30x13 (MAX7456, NTSC) | Analog 16:9 camera. Identical to 4:3 today (the overlay is in the video frame), kept separate so it can diverge |
| HDZero 16:9 modes | 50x18 | HDZero in 720p60 16:9 modes (Eco, Lux, Nano Lite) |
| HDZero 4:3 modes | 50x18, inset to columns 7..42 | HDZero in 4:3 modes: Nano 90 at 540p90, or 960x720 |
| DJI O3 / O4 | 53x20 | DJI O3 / O4 air unit via MSP DisplayPort |

Each OSD preset sets OSD profile 1, explicitly hides every element Betaflight 2026.12 knows about that the layout
does not use, then the chosen Display option sets the device, the canvas and the positions. Analog 4:3 is the
default choice. The HD options set the MSP DisplayPort device and HD positions only: Betaflight 2026.12 has no
`osd_canvas_width/height` settings (the goggles announce the canvas, 50x18 for HDZero, 53x20 default), so each option
declares its canvas in a `# canvas WxH` comment that `tools/check_presets.py` reads. Pick an HD option only on a board
built with HD OSD.
The UART that carries MSP DisplayPort is per board and is not in these files.

Freestyle shows pack voltage over average cell voltage top-left, pilot name top-centre, RSSI dBm over link
quality top-right, and warnings bottom-centre. Race shows
pilot name top-centre, average cell voltage top-left, armed timer top-right, then warnings above VTX
band:channel:power centred at the bottom. Previews: [`docs/osd-previews.md`](docs/osd-previews.md).

## Applying a preset

From the tuning workspace (sibling folder `tuning/`), which snapshots the board first, refuses to save if any
line is rejected, saves, reconnects and verifies:

```
python bfcli.py apply ../reconfpv-betaflight/presets/rates/freestyle.txt -t air65
python bfcli.py apply ../reconfpv-betaflight/presets/osd/freestyle.txt -t air65                       # default display: analog 4:3
python bfcli.py apply ../reconfpv-betaflight/presets/osd/freestyle.txt -t air65 --option "HDZero 16:9"
python bfcli.py apply ../reconfpv-betaflight/presets/osd/freestyle.txt --list-options
python bfcli.py apply ../reconfpv-betaflight/presets/defaults/reconfpv-baseline.txt -t air65
```

Lines starting with `#` are comments and are skipped. `#$ OPTION` blocks are sent when checked in the file or
picked with `--option`; in an exclusive group picking one turns the others off. A fresh board gets: flash, `defaults/reconfpv-baseline.txt`,
its own board lines (craft name, board yaw, props-out, VTX table, meter scales, from the quad's last snapshot in
the tuning workspace), the tune, a rates file, an OSD file, then an accelerometer calibration.

## Using it in the Betaflight Configurator

Presets tab, Preset Sources, Add New Source:

| Field | Value |
|---|---|
| Name | anything, e.g. `RECONFPV` |
| URL | `https://github.com/ryan-johnson2/reconfpv-betaflight-presets` |
| Branch | `main` |

The Configurator reads `index.json` from the repo root, so the repo has to be public and the index has to be
current. `tools/build_index.py` rebuilds `index.json` and `index_hash.txt` with the same rules as the official
firmware-presets indexer (header validation, sha256 per file, priorities). Run it after any preset change; the
GitHub Action fails a push whose index is stale.

## File format

Every preset starts with a `#$` header in the format of the official
[betaflight/firmware-presets](https://github.com/betaflight/firmware-presets) repo: TITLE, FIRMWARE_VERSION,
CATEGORY and STATUS are required; KEYWORDS, AUTHOR, DESCRIPTION (repeatable), DISCUSSION and WARNING (one line
each) are used here. The indexer rejects an unknown key, a duplicated single-line key, or a category outside
TUNE, RATES, OSD, VTX, LEDS, MODES, FILTERS, RC_LINK, BNF, OTHER.

## OSD position encoding

`osd_<element>_pos = (x mod 32) + 1024 * (x // 32) + 32 * y + 2048`, with x the column from 0 at the left,
y the row from 0 at the top, and 2048 the "visible in OSD profile 1" flag (4096 for profile 2, 8192 for
profile 3). Without a profile flag the element is hidden. Verified against `src/main/osd/osd.h` on the
Betaflight master branch, December 2026.

## Editing the OSD layouts

Change `LAYOUTS` (which elements, which corner) or `CANVASES` (grid size and safe margins) in
`tools/osd_layouts.py`, then:

```
python tools/osd_layouts.py
python tools/check_presets.py
python tools/build_index.py
```

## Status

- Rates: both sets are the ones flown. Each writes rateprofile 0, so a quad carries one or the other.
- OSD: first baseline, not yet flown; the analog layout matches the positions that are on the Air65 II now.
- Defaults: taken from the Air65 II Race on Betaflight 2026.12.1.
- Tunes: Air65 II Race freestyle (FS01, v5) and racing (RC01, v4), each verified line by line against its final snapshot and the 2026.12.1 fresh-flash dump.
