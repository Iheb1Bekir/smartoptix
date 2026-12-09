# SmartOptix — Project execution plan

This is the working brief for turning the recovered TSYP 13 material into a public engineering
showcase. It is written as a prompt that a maintainer, or an AI assistant, can follow from start
to finish. It is based on the inventory in
[`docs/MATERIALS_INVENTORY.md`](docs/MATERIALS_INVENTORY.md), not on a generic template.

---

## 1. Context

You are curating **SmartOptix**, the entry of a three-person student team (IEEE Student Branch of
ISIMA) in the **IEEE RAS/VTS Challenge of TSYP 13**. TSYP is the IEEE Tunisian Students & Young
Professionals Congress; the challenge finals took place on 22 December 2025.

The challenge asked for a delivery fleet that coordinates **without infrastructure, cloud or global
map**, using only short-range, lossy vehicle-to-vehicle (V2V) links. The team answered with two
deliverables, and the repository must keep them clearly apart.

1. **A design**, described in the 21-page technical report: hybrid-cost distributed auctions,
   digital pheromone fields (dLPF and UDW), Gossip-Stabilized Winner Graph (GSWG) consensus,
   Dual-Layer Local Routing (DLLR) and Adaptive V2V Broadcast Rate (AVBR).
2. **Working artefacts**, which are what this repository contains:
   - `simulation/`: a SUMO/TraCI truck-drone delivery simulation on the real road network of Tunis.
     Nine trucks act as mobile depots and launch drones for 18 deliveries. Five centralized
     assignment strategies can be compared: Greedy, Genetic, Hungarian, Dynamic and manual. The
     simulation logs metrics, exports CSV and plots, and has an optional live 3D Plotly view.
   - `firmware/vehicle_node/`: ESP32 (Arduino/PlatformIO) firmware for a three-node ESP-NOW
     auction prototype. Each node bids "random base cost + fairness penalty", the lowest bid wins,
     the winner is broadcast, and a 16×2 I²C LCD and an LED show the state.

## 2. Objectives

1. Present the project honestly and attractively to recruiters, professors and developers.
2. Make the simulation **run reproducibly** without interactive prompts or a GUI, and fix its
   verified bugs.
3. Keep and explain the firmware. Make it robust where the fix is small and clearly correct.
4. Document the architecture, the hardware, the test evidence and the gap between the report and
   the code.
5. Publish: the GitHub repository, a project website (GitHub Pages) and a LinkedIn post that points
   to both. Each publishing step is confirmed by the owner first.

## 3. Scope

**In scope:** code quality and correctness of `dynamic_simulation.py`,
`visualization_3d_plotly.py` and `main.cpp`; a command-line interface; tests; documentation; media
curation; README; website; LinkedIn post text.

**Out of scope:**
- Re-implementing the report's decentralized algorithms. That would be new research, not a
  recovery, and the report's numbers would still not be the team's.
- Adding frameworks for show.
- Committing large videos or the report PDF.
- Anything from the unrelated projects found next to the firmware.

## 4. Constraints

- Never invent features, results, numbers, team members or individual contributions. Quote the
  report's figures only as **reported in the report**, and never as reproduced.
- Preserve history. The first commit imports the originals verbatim, and every later change is a
  separate, reviewable commit. No force-push, no branch deletion.
- Keep downloads in `../tsyp13-materials/` (outside the repo) and treat them as untrusted.
- No secrets, no private paths, no personal data beyond the names on the team slide.
- Videos stay on the team's Drive folder, which is already shared by link. Only small GIFs and
  stills are committed.
- Push, Pages activation, repo description/topics and every LinkedIn action wait for the owner's
  explicit OK. Deleting the old LinkedIn post is irreversible, so it gets its own confirmation.

## 5. Target repository layout

```
.
├── README.md                     showcase entry point
├── PROJECT_EXECUTION_PLAN.md     this brief
├── LICENSE                       MIT (approved by the owner)
├── CONTRIBUTING.md               how to run, test and propose changes
├── docs/
│   ├── MATERIALS_INVENTORY.md    what exists, where it went, what is missing
│   ├── TECHNICAL_ASSESSMENT.md   state, weaknesses, verified bugs, improvements
│   ├── ARCHITECTURE.md           report design + architecture of the delivered code
│   ├── HARDWARE.md               ESP32 node: parts, wiring, protocol, build/flash
│   ├── TEST_REPORT.md            what ran, what passed, what could not be tested
│   ├── index.html, site.css      project website (GitHub Pages from `main` /docs)
│   └── images/                   report figures, screenshots, GIFs, result charts
├── simulation/
│   ├── dynamic_simulation.py     SUMO/TraCI simulation (CLI + interactive menu)
│   ├── visualization_3d_plotly.py
│   ├── examples/visualizer_demo.py
│   ├── sumo/                     network, OSM source, routes, trips, vehicle types, config
│   ├── results/                  original 2025 results + re-runs after the fixes
│   ├── tests/                    pytest suite (unit + SUMO integration)
│   └── requirements.txt
└── firmware/vehicle_node/        PlatformIO project (platformio.ini, src/main.cpp)
```

## 6. Work plan

1. **Inventory**: list every source, open every file, and map it to the repo (done in
   `docs/MATERIALS_INVENTORY.md`).
2. **Assess**: run the original code, check its outputs, and write
   `docs/TECHNICAL_ASSESSMENT.md`. Record only bugs that were verified by running code or by
   checking the team's own result files.
3. **Fix and improve the simulation**, keeping the behaviour shown in the videos:
   - Dynamic mode creates no drones, so nothing is ever delivered. Make it assign deliveries to
     trucks as they appear, by position, with the 2-per-truck capacity.
   - The genetic algorithm's crossover produces duplicate and missing deliveries (the team's
     Genetic run delivered 10 unique destinations out of 18). Make every child a valid partition.
   - The Hungarian step reports only the last round's cost. Report the total.
   - Add a CLI (`--algorithm`, `--nogui`, `--no-3d`, `--seed`, `--max-steps`, `--output-dir`,
     `--no-show`). Keep the interactive menu when no arguments are given.
   - Make the algorithms testable without SUMO by injecting positions. Replace bare `except:`
     with specific exceptions. Move the SUMO files into `sumo/`.
4. **Firmware**: build it with PlatformIO. Fix the deadlock when a peer's bid is lost (bid
   timeout) and the unchecked packet length. Keep the behaviour and the pin usage.
5. **Tests**: unit tests for the algorithms, the drone state machine and the metrics. An
   integration test runs SUMO headless for every algorithm. Write `docs/TEST_REPORT.md`.
6. **Media**: report figures, stills from the pitch and demos, a short SUMO GIF, and result
   charts regenerated after the fixes.
7. **README**: title, badges, overview, problem, solution, features, architecture diagrams,
   hardware, how it works, setup and run, demo, results (verified versus reported), repo
   structure, team, challenges, future work, acknowledgments, licence.
8. **Website** (`docs/index.html`, served by GitHub Pages from `main` `/docs`): one responsive static page in the project's identity (black and white
   with bold type, as in the pitch deck). Sections: hero, problem, approach, architecture,
   simulation demo, hardware prototype, results, team, links. Include Open Graph tags so the
   LinkedIn link preview shows a proper card. Make it accessible: semantic HTML, contrast,
   keyboard focus and `prefers-reduced-motion`.
9. **Publish**: review the diff and scan for secrets, then get the owner's OK. Then push the
   branch, merge to `main`, enable GitHub Pages and set the description and topics.
10. **LinkedIn relaunch**: draft a new post from the owner's original text (corrected and
    shortened, linking the website and the repo, crediting both teammates, with no new claims).
    After the owner confirms the text, publish it from the owner's signed-in browser session.
    Then, after a separate confirmation, delete the old post. Never delete before the new post is
    live.

## 7. Documentation strategy

- **README**: a five-minute read for recruiters; the details live in `docs/`.
- **`ARCHITECTURE.md`**: two clearly separated parts: (A) the design in the report and (B) the
  architecture of the code that exists, with Mermaid diagrams.
- **`TECHNICAL_ASSESSMENT.md`**: candid. What works, what does not, what was fixed, and what
  remains.
- **`TEST_REPORT.md`**: exact commands, environment, pass/fail counts, and the hardware tests that
  could not be done without the boards.

## 8. UX/UI work

- **Repository**: scannable README with a table of contents, badges, one hero image, and
  collapsible details for long sections.
- **Simulation CLI**: non-interactive flags, clear progress output, deterministic seeds, readable
  errors when SUMO is missing, and results written to a chosen folder.
- **Website**: the project's identity, a clear hierarchy, mobile-first layout, visible focus
  states, alt text on every image, no auto-playing heavy media, and fast load (static,
  no framework).

## 9. Risks

| Risk | Mitigation |
| --- | --- |
| Readers mistake the report's numbers for reproduced results | Separate "Verified in this repo" from "Reported in the challenge report" everywhere. |
| Missing code (phase-2 grid sim, terminal demo, Blender scene) | Listed as missing. Videos linked, code not claimed. Ask the team for it. |
| SUMO version drift (the network was built with SUMO 1.25) | Pin `eclipse-sumo` in `requirements.txt` and test headless. |
| Firmware cannot be tested on real boards here | Compile-only verification, and say so explicitly. |
| Irreversible LinkedIn deletion | New post first, deletion last, explicit confirmation for each. |

## 10. Deliverables

The organised repository; the improved, tested code; the README; this plan; the materials
inventory, technical assessment, architecture and hardware docs; curated media; the website; the
test report; the publication status; the LinkedIn post (published after confirmation); and a
short final report.
