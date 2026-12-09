# Test and validation report

What was run during the recovery (December 2026), what passed, and what could not be tested.
Every result below can be repeated with the command given next to it.

## 1. Environment

| | |
| --- | --- |
| OS | Windows 11 Home (build 26300) |
| Python | 3.13.5 in a virtual environment |
| Simulation stack | eclipse-sumo / traci / sumolib 1.29.0 (pip), NumPy 2.5, SciPy 1.18, Matplotlib 3.11, Plotly 7.2 |
| Tests | pytest 9.2 |
| Firmware toolchain | PlatformIO Core 6.2.0 (pip), platform `espressif32@6.12.0`, Arduino-ESP32 core 2.0.x |
| CI | GitHub Actions on `ubuntu-latest`, Python 3.13: `pytest` and the three firmware builds, after each push to `main` and on pull requests |

## 2. Summary

| Check | Command | Result |
| --- | --- | --- |
| Automated tests | `pytest` | **43 passed** in 17 s |
| Headless runs, five strategies | see §4 | **18/18 deliveries** for every strategy |
| Original code under SUMO 1.29 | see §5 | Genetic 9/18 destinations, Dynamic 0/18: bugs confirmed |
| Firmware builds | `pio run -e vehicle1 -e vehicle2 -e vehicle3` | **3/3 succeeded**. RAM 13.5 %, flash 57.9 % |
| Linux (CI) | `tests` workflow, run 48376746555, commit `10d3947` | **Passed**: pytest job and firmware job |
| Website | local server, 1024 px and 375 px wide | All 9 images load, no horizontal overflow |
| Live website | `curl` the published page and its assets | Page, stylesheet and images return HTTP 200; the Open Graph image is set |
| Documentation links | script over all Markdown files and the site | All relative links resolve |

## 3. Automated tests (`simulation/tests/`)

| File | Tests | What they check |
| --- | ---: | --- |
| `test_algorithms.py` | 31 | All five strategies return a valid partition: 18 deliveries, each exactly once, 2 per truck. Greedy picks the nearest delivery first. Hungarian's first round matches a brute-force optimum. Genetic is valid over 25 seeds (regression test for the crossover bug), reproducible with a seed, and better than the average random assignment. Dynamic respects capacity and prefers the nearest truck. These tests use injected positions and do not need SUMO. |
| `test_drone_and_metrics.py` | 6 | A full drone cycle (launch, 95 m flight, delivery, return, recharge) with its exact energy cost. No launch to an unknown edge or with low energy. Summary values. CSV, JSON and PNG outputs. CLI parsing. The 3D view page reloads itself and references `plotly.min.js`. |
| `test_sumo_integration.py` | 6 | One headless SUMO run per strategy: 18 deliveries to 18 unique destinations, all output files present, seed recorded. `--max-steps 50` stops early and returns an empty summary. Skipped automatically if SUMO is not installed. |

## 4. Simulation runs after the fixes

```bash
for a in none greedy genetic hungarian dynamic; do
  python simulation/dynamic_simulation.py -a $a --nogui --seed 42 --no-show --output-dir simulation/results/fixed-seed42
done
```

| Strategy | Deliveries | Unique destinations | Total drone distance | Avg. delivery time | Last delivery |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dynamic | 18 | 18 | 14,650 m | 162.78 s | 412 s |
| Genetic | 18 | 18 | 16,765 m | 186.28 s | 373 s |
| Greedy | 18 | 18 | 16,765 m | 186.28 s | 404 s |
| Hungarian | 18 | 18 | 16,765 m | 186.28 s | 382 s |
| Manual (none) | 18 | 18 | 17,310 m | 192.33 s | 392 s |

Every run lasts 1,057 steps of 1 s and takes about 4 s of wall time. The files are in
`simulation/results/fixed-seed42/`. Running Genetic twice with the same seed gives the same
assignment.

## 5. Baseline: the original code

The code as submitted (commit `c35dc46`) was run under SUMO 1.29 through a small wrapper that
left the script unchanged. The wrapper started headless `sumo` instead of `sumo-gui` and used a
non-interactive plot backend; the menu choice was piped in. Python was started with `-X utf8`,
because the original crashes on non-UTF-8 output (bug #4).

| Strategy | Unique destinations | Total drone distance | Note |
| --- | ---: | ---: | --- |
| Manual (none) | 18 / 18 | 17,310 m | Same as after the fixes |
| Greedy | 18 / 18 | 16,765 m | Same as after the fixes |
| Hungarian | 18 / 18 | 16,765 m | Same as after the fixes |
| Genetic | **9 / 18** | 17,115 m | Duplicated deliveries (bug #2). The team's own 2025 CSV shows 10/18. |
| Dynamic | **0 / 18** | — | "Created 0 drones" (bug #1) |

The CSVs are in `simulation/results/original-code-sumo-1.29/`. Dynamic wrote no file, because
nothing was delivered.

## 6. Firmware

```bash
cd firmware/vehicle_node
pio run -e vehicle1 -e vehicle2 -e vehicle3
```

All three environments build without warnings from the project sources. RAM: 44,268 of
327,680 bytes (13.5 %). Flash: 758,581 of 1,310,720 bytes (57.9 %). The code as submitted also
built, before the patches.

## 7. Not tested

| Item | Why | How to test it |
| --- | --- | --- |
| Firmware on real ESP32 boards | No boards were available. The timeout, packet-length and peer fixes are verified by build and by code reading only. | Flash three boards. Watch the serial output. Unplug one board during an auction: the others must decide after 3 s. |
| Interactive `sumo-gui` runs | Needs a person at the screen. The same simulation loop runs headless in the tests. | `python simulation/dynamic_simulation.py`, then pick a strategy. |
| Live 3D view in a browser during a run | The page writer is unit-tested, but the auto-refresh was not watched in a real browser for a full run. | `python simulation/dynamic_simulation.py -a dynamic --3d` |
| `simulation/examples/visualizer_demo.py` | Example script from the original materials, not part of the pipeline. | Run it, and check that the page opens. |
| Interactive menu input | The menu is the original code path. The tests exercise the CLI instead. | Run without arguments and answer the prompts. |
| macOS | Only Windows 11 was available locally, and CI runs on Ubuntu. | Run `pytest` on a Mac. |
