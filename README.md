<div align="center">

# SmartOptix

**Decentralized truck–drone last-mile delivery.**
Our team's entry in the IEEE RAS/VTS Challenge at TSYP 13, presented at the finals stage on
22 December 2025.

[![tests](https://github.com/Iheb1Bekir/smartoptix/actions/workflows/tests.yml/badge.svg)](https://github.com/Iheb1Bekir/smartoptix/actions/workflows/tests.yml)
![Python 3.13](https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white)
![SUMO 1.29](https://img.shields.io/badge/SUMO-1.29-0B7A75)
![ESP32 · PlatformIO](https://img.shields.io/badge/ESP32-PlatformIO-F5822A?logo=espressif&logoColor=white)
[![License: MIT](https://img.shields.io/badge/license-MIT-black)](LICENSE)

[**Project website**](https://iheb1bekir.github.io/smartoptix/) ·
[Architecture](docs/ARCHITECTURE.md) ·
[Hardware](docs/HARDWARE.md) ·
[Technical assessment](docs/TECHNICAL_ASSESSMENT.md) ·
[Test report](docs/TEST_REPORT.md)

<img src="docs/images/results/tunis-network-map.png" alt="Road network of central Tunis with nine truck routes leaving a depot and twenty delivery points" width="760">

<sub>The simulated scenario: nine trucks leave a depot in Tunis; drones fly the last leg to 18
delivery points.</sub>

</div>

---

## Contents

- [Overview](#overview)
- [The problem](#the-problem)
- [The approach](#the-approach)
- [What is in this repository](#what-is-in-this-repository)
- [Architecture](#architecture)
- [Results](#results)
- [Quick start](#quick-start)
- [Demo](#demo)
- [Repository structure](#repository-structure)
- [Team](#team)
- [Challenges and lessons](#challenges-and-lessons)
- [Future work](#future-work)
- [Acknowledgments](#acknowledgments)
- [License](#license)

## Overview

SmartOptix is a design for a delivery fleet of **trucks and drones that coordinate without a
central server**. Vehicles auction tasks among themselves, agree on winners over lossy
vehicle-to-vehicle (V2V) links, and route with "digital pheromones", as ant colonies do.

The project was built for the **IEEE Robotics and Automation Society (RAS) / Vehicular
Technology Society (VTS) Challenge** at TSYP 13. It has three parts:

1. a **technical report** that specifies the decentralized protocols;
2. a **SUMO traffic simulation** of a truck–drone fleet on the real road network of Tunis,
   comparing five task-assignment strategies;
3. an **ESP32 hardware prototype**: three boards that auction tasks over ESP-NOW with no
   access point or server.

This repository holds the simulation and the firmware. They were recovered in December 2026,
fixed, tested and documented.

## The problem

Last-mile delivery is the most expensive step of logistics, especially in dense cities. Mixed
fleets help, with trucks acting as mobile depots and drones flying the final leg. Coordinating
such a fleet is hard:

- **A central dispatcher is a single point of failure.** It also needs infrastructure that may
  not be there.
- **V2V radio links are unreliable.** The design assumes 20–40 % packet loss.
- **Allocation must happen in real time**, as tasks, traffic and batteries change.
- **The approach must scale** from a handful of vehicles to dozens.

## The approach

The report designs a fleet in which every vehicle runs the same agent loop, every 80–150 ms:

| Mechanism | Idea |
| --- | --- |
| **Hybrid-cost auctions** | Each vehicle bids on a task with a cost that mixes distance, urgency, battery level, fairness and deadline slack. |
| **GSWG min-consensus** | Gossip-based agreement on the lowest bid, robust to packet loss, so every task gets exactly one winner. |
| **Digital pheromones (dLPF / UDW)** | Urgency, congestion, repulsion and energy fields that evaporate and diffuse through the road network. |
| **DLLR routing** | At each junction, choose the edge that makes progress while avoiding congestion. |
| **AVBR** | Adaptive broadcast rate, to keep the radio channel usable under load. |
| **Atomic orders** | All parcels of one customer are auctioned as one task, so an order is never split. |

## What is in this repository

| Part | What it does | Status |
| --- | --- | --- |
| [`simulation/`](simulation/) | SUMO + TraCI simulation: 9 trucks, 18 drones, 18 deliveries in Tunis. Five assignment strategies: Greedy, Genetic, Hungarian, Dynamic and Manual. Energy-aware drone model, metrics, CSV/JSON/plots and an optional live 3D view. | **Working.** 43 automated tests. |
| [`firmware/vehicle_node/`](firmware/vehicle_node/) | ESP32 node: ESP-NOW auction between three boards, with a fairness penalty, a 16×2 LCD and a winner LED. | **Builds** for all three vehicles. Not re-tested on boards. |
| Report protocols (GSWG, pheromones, DLLR, AVBR) | The decentralized layer above. | **Design only.** No code for it exists in the project materials. |

> **Honest scope.** The simulation compares *centralized* assignment strategies, and the
> prototype demonstrates the *auction* idea on three boards. The full decentralized protocol
> stack exists only in the report. [ARCHITECTURE.md §C](docs/ARCHITECTURE.md#c-design-versus-code)
> maps every report concept to its status.

## Architecture

<p align="center">
<img src="docs/images/report/system-architecture.jpg" alt="SmartOptix system-level architecture from the technical report" width="720">
<br><sub>System-level architecture (technical report, Fig. 1).</sub>
</p>

How the delivered simulation fits together:

```mermaid
flowchart LR
    CLI["CLI or interactive menu"] --> RS["run_simulation()"]
    RS <-->|"TraCI"| SUMO[("SUMO<br/>Tunis network")]
    RS --> OPT["5 assignment<br/>strategies"]
    RS --> DR["Drones<br/>energy + state machine"]
    DR --> PM["Metrics"] --> OUT["CSV · JSON · plots"]
    RS -.->|"--3d"| VIZ["Live 3D view (HTML)"]
```

More in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): the agent design, the protocols, the
simulation loop, and the drone and firmware state machines. The ESP32 wiring and build steps are
in [docs/HARDWARE.md](docs/HARDWARE.md).

## Results

### Verified: simulation, after the fixes

Seed 42, headless SUMO 1.29, 1,057 steps of 1 s each. Reproduce with the commands in
[Quick start](#quick-start).

| Strategy | Deliveries | Total drone distance | Avg. delivery time | Last delivery at |
| --- | ---: | ---: | ---: | ---: |
| Dynamic | 18 / 18 | **14.65 km** | **162.8 s** | 412 s |
| Hungarian | 18 / 18 | 16.77 km | 186.3 s | 382 s |
| Genetic | 18 / 18 | 16.77 km | 186.3 s | **373 s** |
| Greedy | 18 / 18 | 16.77 km | 186.3 s | 404 s |
| Manual (baseline) | 18 / 18 | 17.31 km | 192.3 s | 392 s |

<p align="center">
<img src="docs/images/results/algorithm-comparison.png" alt="Total drone distance and time of last delivery for each strategy" width="760">
</p>

- **Dynamic**, which assigns deliveries to trucks already on the road, flies 15 % less than the
  manual baseline and 13 % less than the static optimisers.
- Greedy, Hungarian and Genetic fly the same total distance because drones launch at the depot,
  so the strategy only changes the *order* of deliveries.
  [The assessment](docs/TECHNICAL_ASSESSMENT.md#4-weaknesses-that-remain-documented-not-changed)
  explains why, and how to make the comparison sharper.

### Verified: bugs found in the original code

Re-running the code as submitted showed that two strategies did not deliver everything:

<p align="center">
<img src="docs/images/results/delivery-coverage.png" alt="Unique destinations served per strategy before and after the fixes: Genetic went from 9 to 18 and Dynamic from 0 to 18" width="640">
</p>

Eight bugs were fixed: four reproduced by running the code, four confirmed by reading it. They
include the Genetic crossover, the Dynamic mode, drones freezing when their truck finished its
route, and a firmware deadlock on packet loss. The list
and the evidence are in [TECHNICAL_ASSESSMENT.md](docs/TECHNICAL_ASSESSMENT.md#3-verified-bugs-all-fixed).

### Reported in the technical report (not reproduced here)

The report (§10) gives these figures for the full decentralized design. The code in this
repository does not implement that design, so it cannot reproduce them:

| Metric | Reported |
| --- | --- |
| On-time delivery rate (OTDR) | 92.3 %, against 83.4 % and 67.1 % for the two baselines |
| Jain fairness index | 0.92 |
| Auction convergence | 4.2 s |
| Consensus stability at 20–40 % packet loss | 95.4 % |
| Routing stretch | 1.11 |
| Scaling from 15 to 60 vehicles | OTDR 92.3 % → 86.7 % |

## Quick start

**Simulation.** Python 3.13 was tested. SUMO is installed by pip, so there is nothing else to set
up.

```bash
git clone https://github.com/Iheb1Bekir/smartoptix.git
cd smartoptix
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r simulation/requirements-dev.txt

python simulation/dynamic_simulation.py                  # original interactive menu + SUMO-GUI
python simulation/dynamic_simulation.py -a dynamic --nogui --seed 42 --no-show
python simulation/dynamic_simulation.py -a genetic --3d  # live 3D view in the browser
pytest                                                   # 43 tests, about 20 s
```

Results go to `simulation/results/latest/`: a CSV per delivery, a JSON summary and a 4-panel
plot. Run `python simulation/dynamic_simulation.py --help` for all options.

**Firmware.** See [docs/HARDWARE.md](docs/HARDWARE.md) for the wiring.

```bash
pip install platformio
pio run -d firmware/vehicle_node -e vehicle1 -e vehicle2 -e vehicle3
pio run -d firmware/vehicle_node -e vehicle1 -t upload    # one environment per board
```

## Demo

**Videos (Google Drive):** [▶ Pitch, 3 min 14 s](https://drive.google.com/file/d/1NEy_UI-4uAwEFsHkyQwIjCtBxLX2U4bw/view) · [▶ SUMO run on the Tunis network, 2 min 41 s](https://drive.google.com/file/d/1nyf7X8yHELGTkAAxQwvM8xz0wJOFPfh6/view)

| **Simulated scenario** (rendered from the SUMO files) | **Pitch: architecture** |
| --- | --- |
| <img src="docs/images/results/tunis-network-map.png" alt="Truck routes and delivery points on the Tunis road network" width="400"> | <img src="docs/images/demo/pitch-architecture-slide.jpg" alt="Architecture slide from the pitch video" width="400"> |
| **Phase-2 grid simulation** \* | **Mission-control terminal demo** \* |
| <img src="docs/images/demo/phase2-grid-sim.gif" alt="Animated grid simulation: vehicles move between a central hub and task points on a 60 by 60 grid" width="400"> | <img src="docs/images/demo/mission-control-terminal.jpg" alt="Terminal dashboard with truck, network and drone panels" width="400"> |
| **Pitch: pheromone routing** | **3D town scene (Blender)** \* |
| <img src="docs/images/demo/pitch-pheromone-routing.jpg" alt="Pheromone routing slide from the pitch video" width="400"> | <img src="docs/images/demo/blender-town.jpg" alt="3D town scene with a delivery van" width="400"> |

<sub>\* From the team's demo videos. The source code or scene files for these demos are not in
the recovered materials, so they are shown for context only.</sub>

## Repository structure

```
.
├── simulation/
│   ├── dynamic_simulation.py       simulation, 5 strategies, drone model, metrics, CLI
│   ├── visualization_3d_plotly.py  optional live 3D view
│   ├── sumo/                       Tunis network (OSM), routes, vehicle types, SUMO config
│   ├── results/                    original 2025 results, original-code re-run, fixed runs
│   ├── tests/                      pytest: algorithms, drone, metrics, CLI, SUMO integration
│   ├── tools/make_figures.py       regenerates the charts in docs/images/results/
│   └── examples/visualizer_demo.py
├── firmware/vehicle_node/          ESP32 PlatformIO project (3 vehicle environments)
├── docs/
│   ├── index.html                  project website (GitHub Pages)
│   ├── ARCHITECTURE.md             designed system vs delivered code, with diagrams
│   ├── HARDWARE.md                 parts, wiring, protocol, build and flash
│   ├── TECHNICAL_ASSESSMENT.md     state, verified bugs, fixes, limitations, next steps
│   ├── TEST_REPORT.md              what was tested, results, what was not tested
│   ├── MATERIALS_INVENTORY.md      every source found during the recovery, and what is missing
│   └── images/                     report figures, demo stills, result charts
├── PROJECT_EXECUTION_PLAN.md       the plan used for the recovery
├── CONTRIBUTING.md
└── LICENSE                         MIT
```

## Team

IEEE Student Branch of ISIMA. Names and backgrounds are as given on the team slide of the pitch.

| Member | Background |
| --- | --- |
| Mohamed Ali Jaadari | Information systems student |
| Iheb Bekir | IoT and embedded systems student |
| Mariem Saadouli | IoT and embedded systems student |

## Challenges and lessons

- **Communication reliability.** Consensus has to work when 20–40 % of packets are lost. On the
  prototype, a single lost bid used to freeze a node, which led to the timeout fix.
- **Real-time task allocation.** Assigning tasks while trucks are moving (Dynamic mode) gave the
  best drone distance, but it was also the strategy that silently failed in the original code.
- **Scalability, and no single point of control.** These drove the decentralized design and are
  the main reason the report favours local rules over global optimisation.
- **From design to evidence.** The report's metrics come from a design that was never fully
  coded. This repository keeps *verified* and *reported* numbers apart, and every verified number
  can be reproduced with one command.

## Future work

- Implement the decentralized layer in the simulation: per-vehicle auctions over a range-limited,
  lossy V2V graph, then measure OTDR and fairness against the report.
- Launch drones near their destinations and re-route trucks to their assigned deliveries.
- Run the firmware on three boards with induced packet loss, and port the decision logic to the
  designed platform (Raspberry Pi class + 802.11p).
- Explore 5G-based V2X, which the team named as the next step.

## Acknowledgments

Thanks to the organisers of the IEEE RAS/VTS Challenge and of TSYP 13, and to the IEEE Student
Branch of ISIMA. Simulation built on [Eclipse SUMO](https://eclipse.dev/sumo/) and
[OpenStreetMap](https://www.openstreetmap.org/copyright) data (© OpenStreetMap contributors,
ODbL).

## License

[MIT](LICENSE) © 2025 Mohamed Ali Jaadari, Iheb Bekir, Mariem Saadouli.
