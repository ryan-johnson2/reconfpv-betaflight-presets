# Tunes

Per-quad PID/filter tunes, promoted from the tuning workspace (`../../tuning/`) once a version is called done.
Each keeps the `#$` header plus the measured result in `#$ DISCUSSION`, so the reasoning travels with the numbers.
A tune sets filters, PIDs and the motor/RPM-filter prerequisites only. Rates come from `presets/rates`,
everything else from `presets/defaults` and `presets/osd`. Board-specific lines (craft name, board yaw,
props-out, VTX table, meter scales) are not presets; they live in each quad's snapshot in the tuning workspace.

| File | Quad | Flown | Source |
|---|---|---|---|
| `betafpv-air65-ii-race-freestyle.txt` | FS01, Air65 II Race (BETAFPVG473_V2, BMI270, 0702 30000KV, GF 1207) | v5, 2026-12-23, Betaflight 2026.12.1 | `tuning/snapshots/air65/2026-12-23_1549_final-v5_diff-all.txt` |
| `betafpv-air65-ii-race-racing.txt` | RC01, same hardware, indoor racing | v4, 2026-12-23, Betaflight 2026.12.1 | `tuning/snapshots/air65race/2026-12-23_1814_final-v4_diff-all.txt` |

Both share the same filter stack (gyro lowpass 600, two Q4 dynamic notches 150-600, RPM filter 3 harmonics,
D-term 150-300 dynamic plus 300 static). Racing adds roll P 34, pitch P 43, feedforward 105/110/95, a static
D-term notch at 212 Hz and yaw lowpass 500.

Every line of each file was checked against its as-flown `diff all`; values the diff omits were confirmed as
2026.12.1 defaults against the fresh-flash `dump all` in `tuning/snapshots/air65race/`.

Apply order on a fresh board: `defaults/reconfpv-baseline.txt`, the board's own lines, the tune, a rates file, an
OSD file, then calibrate the accelerometer.
