# Materials inventory

This file lists every source of SmartOptix material that was found during the recovery of this
project (December 2026), what each item is, how it was inspected, and where it ended up in this
repository. Items that could not be found are listed at the end.

**Project identity.** The material consistently names the project **SmartOptix** (report title,
pitch video, firmware header, SUMO file names). The simulation package was shipped as
`SmartOptixx_Tunis`. It was the entry of a three-person team from the IEEE Student Branch of
ISIMA in the **IEEE RAS/VTS Challenge of TSYP 13** (finals on 22 December 2025).

## 1. Sources searched

| Source | Result |
| --- | --- |
| Author's projects folder | Nothing related to TSYP 13. |
| GitHub `Iheb1Bekir` (public repos) | `RAS-VTS-challenge-tsyp-` (this repository, renamed `smartoptix` in December 2026): a single commit with a one-line README. |
| Author's local PlatformIO workspace | ESP32 firmware of the vehicle node (see §3). |
| Author's local downloads (WeTransfer, 18 Dec 2025) | Identical copy of the Drive sub-folder "New folder (7)". |
| Project Google Drive folder "tsyp vts ras final" (shared by link) | Report, pitch video, demo videos, simulation package. |
| Public LinkedIn post about the project | Context only: finals date, team credits, mention of SUMO and Blender demos. |

## 2. Google Drive folder

Sizes are taken from the downloaded files. "Inspected" means the file was opened: PDFs were
converted to text and their figures extracted, and videos were sampled into frame sheets with
`ffmpeg`. Every item listed here was opened.

| Item | Size | What it is | Where it went |
| --- | --- | --- | --- |
| `final_report_submission (2).pdf` | 4.9 MB, 21 pages | *SmartOptix Technical Report, IEEE RAS/VTS Challenge*: problem formulation, architecture, protocols (auctions, pheromones, GSWG, DLLR, AVBR), simulation platform (§9) and reported results (§10). Latest version. | Summarised in [`ARCHITECTURE.md`](ARCHITECTURE.md). Its five figures are in [`docs/images/report/`](images/report). The PDF itself is not committed. |
| `finaaaaaal.pdf` | 4.9 MB | An earlier version of the same report, without the §9 simulation-platform chapter. | Not used (superseded). |
| `presentation.mp4` | 21.2 MB, 3 min 14 s, 1080p | Pitch video: title, team, problem, solution, architecture, pheromone routing, fleets and orders, SUMO demo ("vid 1"), Python grid demo ("vid 2"), reported metrics. | Stills in `docs/images/`. The team slide is the source of the credits in the README. |
| `Enregistrement de l'écran 2025-12-18 221658.mp4` | 7.2 MB, 29 s | Ubuntu terminal demo "Truck-Drone Delivery System v2.0": mission-control dashboard, truck simulator, network monitor and two drone panels with simulated MAVLink/PX4 telemetry (`~/truck_drone_delivery`). | Still in `docs/images/`. **Its source code is not in the materials.** |
| `Enregistrement de l'écran 2025-12-18 234540.mp4` | 2.9 MB, 6 s | A 3D town scene with a delivery van; the LinkedIn post calls these the Blender demos. | One still in `docs/images/demo/blender-town.jpg`. The `.blend` scene is not in the materials. |
| `New folder (7)/SmartOptixx_Tunis (2).zip` | 5.2 MB, 27 entries | The simulation package (see §2.1). | `simulation/` |
| `New folder (7)/sumo.mp4` | 56.3 MB, 2 min 41 s | Screen recording: `dynamic_simulation.py` algorithm menu, a Genetic run, SUMO-GUI on the Tunis network, console delivery logs. | Not committed (56 MB). The repository shows a map rendered from the scenario files instead (`docs/images/results/tunis-network-map.png`). |
| `New folder (7)/phase 2 using py sim.mp4` | 12.9 MB, 58 s | Matplotlib window "SmartOptix Simulation (Step N)": a 60 × 60 grid with a central hub, vehicles with an energy budget picking up tasks. | Still in `docs/images/`. **Its source code is not in the materials.** |
| `New folder (7)/simulation_results_{None,Greedy,Hungarian,Genetic}.png/.csv` | ≈ 0.4 MB each | Outputs of the original runs of `dynamic_simulation.py` (18 Dec 2025). | `simulation/results/original-2025-12-18/` |
| `New folder (7)/simulation_results.png` (and `.csv` in the zip) | ≈ 0.4 MB | Output of an earlier run of the manual assignment, written before results carried the algorithm name. | Not imported: its metrics match the `None` run. |

### 2.1 Contents of `SmartOptixx_Tunis (2).zip`

| File | Status |
| --- | --- |
| `dynamic_simulation.py` (819 lines) | Main application, imported. |
| `visualization_3d_plotly.py` | Optional 3D Plotly view, imported. |
| `test_plotly.py` | Manual smoke test of the 3D view, imported (later renamed `examples/visualizer_demo.py`). |
| `smartoptix.sumocfg`, `smartoptix.net.xml` (18.9 MB), `routes.rou.xml`, `trips.xml`, `vehicle_type.xml` | SUMO scenario, imported. The network was generated with `netconvert` from `smartoptix_map.osm`; the routes were generated with `duarouter` from `trips.xml`. |
| `smartoptix_map.osm` (12.4 MB) | OpenStreetMap extract of the Tunis area, imported as the source of the network. |
| `simulation_results_*.csv/png` | Original results, imported (see above). |
| `dynamic_simulation. py` (note the space) | Older duplicate of the main script (760 lines). Not imported. |
| `fix_formatting.py` | One-off helper that rewrote the indentation of the duplicate above. Not imported. |
| `routes` (no extension) | Template with placeholder edge IDs (`edge1`, `edge2`, …). The scenario does not use it. Not imported. |
| `routes.rou.alt.xml` | `duarouter` by-product (route alternatives). Can be regenerated. Not imported. |
| `__pycache__/` | Compiled Python files (CPython 3.13). Not imported. |

## 3. Local workspace of the author

| Item | What it is | Where it went |
| --- | --- | --- |
| `tsypvtsras/src/main.cpp`, `tsypvtsras/platformio.ini` | ESP32 firmware "SMART OPTIX – Decentralized Logistics System, Vehicle Node": ESP-NOW auction between three vehicles, with a 16×2 I²C LCD and a status LED. | `firmware/vehicle_node/` |
| Other files in `tsypvtsras/` | Unrelated work kept in the same folder: an E-LearnX web platform (Node.js, with its own `.env`, which was not opened), a restaurant website, course exercises, an audit-log simulation, and PyBullet warehouse/AGV simulations written between February and August 2026. | Not part of SmartOptix. Left untouched. |
| PlatformIO project `tsyp` | Empty PlatformIO template plus an unrelated cipher script. | Not used. |
| Unreal Engine project `tsyp` | Third-person template created on 21 Dec 2024, a year before TSYP 13. | Not used. |

## 4. Missing or not recovered

These items appear in the videos, the report or the LinkedIn post, but are not in any recovered
source. The repository does not claim them.

1. **Source of the "phase 2" Python grid simulation** (seen in `phase 2 using py sim.mp4` and in
   the pitch video as "vid 2"). It was recorded on a teammate's computer.
2. **Source of the Ubuntu "Truck-Drone Delivery System v2.0" terminal demo** (`~/truck_drone_delivery`).
3. **The Blender scene** used for the 3D town demo.
4. **Photos, schematics or wiring notes of the ESP32 prototype.** The pin usage documented in
   [`HARDWARE.md`](HARDWARE.md) is derived from the firmware alone.
5. **Implementation of the report's decentralized algorithms:** GSWG consensus, dLPF/UDW pheromone
   fields, DLLR routing and AVBR. None of the recovered code implements them. The recovered
   simulation uses centralized assignment algorithms (Greedy, Genetic, Hungarian, Dynamic,
   manual), and the firmware implements a simplified three-node auction. The figures of §10 of
   the report (92.3 % OTDR, 0.92 fairness, 4.2 s convergence, …) therefore **cannot be reproduced
   from this repository**. See [`TECHNICAL_ASSESSMENT.md`](TECHNICAL_ASSESSMENT.md).
