# Calibration of the grid-leak detector (`_coarse_checks.grid_leak`) — 2026-11-25

Method: 2 frames per second, scaled to 160×90 grey. For each frame: the edge strength exactly across the middle column
(and the middle row) divided by the median edge strength at the other columns (rows). Flagged when BOTH axes are ≥6 and
the absolute difference on the centre line is ≥6 grey levels (MQ2-03: a 2×2 sheet has an edge exactly on the centre line
of both axes).

| Set | Kind | Clips | Flagged | Largest min(column, row) ratio |
|---|---|---|---|---|
| synthetic xstack 2×2 clip (fixture) | known positive | 1 | 1/1 | 13–53 |
| synthetic testsrc2 clips (fixture) | negative | 30 | 0/30 | — (the old threshold 3 wrongly flagged 1 frozen frame: ratio 3.2) |
| real H3 clips (R4 A/B set) | negative | 14 | 0/14 | 1.3–3.5 |
| real assembled MV (R3, template A ballad, 124 frames) | negative | 1 | 0 | 2.0 |
| R2 comparison grids (chained clips) | negative (not a 2×2 at the frame centre) | 2 | 0 | 2.1–2.8 |

Missing: no real rendered clip with a leak to measure recall yet (leaks are rare). Under MQ1-41 this detector is not a
score yet — a flag only means "open the contact sheet and look". When a real leaked clip turns up, add it to this table
and tune the threshold.
