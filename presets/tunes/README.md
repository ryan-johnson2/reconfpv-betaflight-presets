# Tunes

Per-quad PID/filter tunes, promoted from the tuning workspace (`../../tuning/`) once a version is called done.
Each keeps the `#$` header plus the measured result in `#$ DISCUSSION`, so the reasoning travels with the numbers.
A tune sets filters, PIDs and the motor/RPM-filter prerequisites only. Rates come from `presets/rates`,
everything else from `presets/defaults` and `presets/osd`.

| File | Quad | Flown | Source |
|---|---|---|---|
| `betafpv-air65-ii-race-freestyle.txt` | BetaFPV Air65 II Race (BETAFPVG473_V2, BMI270, 0702 30000KV, GF 1207) | v5, 2026-12-23, Betaflight 2026.12.1 | `tuning/snapshots/air65/2026-12-23_1549_final-v5_diff-all.txt` |

Apply order on a fresh board: baseline defaults, the board's own per-quad settings (ports, alignment, scales,
VTX table), the tune, a rates file, an OSD file.
