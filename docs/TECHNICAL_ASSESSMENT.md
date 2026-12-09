# Technical assessment

This assessment covers the state of the recovered SmartOptix code as submitted to TSYP 13
(December 2025) and the changes made during the recovery (December 2026). Bugs 1–4 in §3 were
**reproduced**, by running the original code or by checking the team's own result files. Bugs
5–8 were confirmed by reading the code; the firmware ones could not be run on boards. Each
row says which kind of evidence applies.

## 1. What exists

| Component | Language / stack | Size | State as recovered |
| --- | --- | --- | --- |
| `simulation/dynamic_simulation.py` | Python 3, SUMO TraCI, NumPy, SciPy, Matplotlib | 819 lines | Runs. Interactive only, GUI only. Four of five strategies work; see bugs. |
| `simulation/visualization_3d_plotly.py` | Plotly | 278 lines | Opens one static snapshot instead of a live view. |
| `simulation/sumo/` | SUMO scenario | 19 MB network | Valid. Built with SUMO 1.25 from an OpenStreetMap extract of Tunis. 9 trucks, depot edge `11187684#7`. |
| `firmware/vehicle_node/` | C++ (Arduino-ESP32, PlatformIO) | 438 lines | Builds. Three-node ESP-NOW auction with an LCD and an LED. |
| Tests, CI, docs, licence | none | none | Nothing besides a one-line README. |

## 2. Gap between the report and the code

The technical report describes a **fully decentralized** fleet: hybrid-cost auctions, GSWG gossip
consensus, digital pheromone fields (dLPF/UDW), DLLR routing and AVBR broadcast control. Its §10
reports 92.3 % OTDR, 0.92 Jain fairness, 4.2 s auction convergence, 95.4 % consensus stability and
a routing stretch of 1.11.

None of these mechanisms appear in any recovered code:
- The SUMO simulation uses **centralized** assignment: one optimiser assigns every delivery before,
  or during, the run.
- The firmware implements a **three-node, single-hop auction**: no gossip, no pheromones, no
  routing.
- No code computes OTDR, Jain fairness, consensus latency or routing stretch.

**Consequence:** the report's §10 figures are presented in this repository as *reported by the
team* and never as reproduced results. The part of the design that has working code is the
auction idea, which the firmware runs on real radios.

The report's §9 (the simulation platform) does match the code on its four layers, the five
assignment strategies, the drone energy model and the four result plots. It differs on three
points:
- §9.2 describes a 5 km × 5 km Manhattan-style grid. The code uses an OpenStreetMap extract of
  Tunis.
- §9.3 says the Hungarian method guarantees a global optimum. The code solves two successive
  rounds, so each round is optimal but the whole is not.
- The stress scenarios of §9.5–9.6 are not in the code: Poisson task arrivals, load bursts,
  packet loss, road blocks and fleet scaling.

## 3. Verified bugs (all fixed)

| # | Bug | Evidence | Fix |
| --- | --- | --- | --- |
| 1 | **Dynamic mode never delivers.** Its initial assignment is empty, so no drone is ever created; the periodic re-routing only re-targets existing drones. | Re-run with SUMO 1.29: "Created 0 drones", "No delivery data to save". The team's materials also contain no Dynamic results. | Deliveries are assigned while the trucks drive: at step 1 and every 100 steps, each pending delivery goes to the nearest truck on the road with free drone capacity, and a drone is created for it. |
| 2 | **Genetic algorithm loses deliveries.** Crossover copies each truck's pair from a random parent, which duplicates some deliveries and drops others. The repair step only fills empty slots. The fitness function then *rewards* duplicates of nearby points. | The team's own `simulation_results_Genetic.csv` covers 10 unique destinations of 18; the re-run covers 9. | Children are repaired into a valid partition: duplicate genes are skipped and missing deliveries go to trucks with free capacity. A test checks validity over 25 seeds. |
| 3 | **Drones freeze when their truck leaves the network.** Drones are only updated while their truck is in SUMO, so a drone still flying when its truck ends its route never delivers. | After fix #2, the Genetic run (seed 42) gave `truck5_drone1` a 1.5 km leg: launched, never delivered (17/18). The original runs avoided this by chance. | A finished truck stays parked at its last position, and the loop continues until no drone is airborne. |
| 4 | **Crash on non-UTF-8 consoles.** The emoji output raises `UnicodeEncodeError` when stdout is not UTF-8, for example when output is redirected on Windows. | Reproduced: every redirected run exited with code 1 before SUMO started. | `stdout`/`stderr` are reconfigured with `errors="replace"`. |
| 5 | **The "real-time" 3D view is a snapshot.** `fig.show()` is called once, and Plotly's browser renderer writes a static page, so later updates never reach it. | Inherent to `plotly.io` browser rendering. No reload or update path existed in the code. | The view renders to a local HTML page that reloads itself. The last frame stays on disk. |
| 6 | **Wrong Hungarian cost.** The printed "Total cost" is computed from the last round's matrix only. | Code inspection and the run log. | The cost is accumulated over both rounds. |
| 7 | **Firmware deadlock on packet loss.** A node waits in `WAITING` until all three bids arrive. One lost ESP-NOW packet blocks it forever. | Code path: no timeout exists in `checkAuctionResults()`. Not reproduced on hardware (no boards available). | A 3 s bid timeout decides with the bids received so far. |
| 8 | **Firmware: uninitialised `esp_now_peer_info_t`, unchecked packet length.** Garbage in unused peer fields can make `esp_now_add_peer` fail; a short packet would be read past its end. | Code inspection (Espressif's examples zero the struct). | `memset` before use; `len` is checked against `sizeof(struct_message)`. |

## 4. Weaknesses that remain (documented, not changed)

- **Assignment barely matters to drone distance.** Drones take off as soon as their truck enters
  the network, at the depot. Greedy, Hungarian and Genetic therefore fly exactly the same total
  distance (16.8 km). Only the order changes, which shifts the time of the last delivery
  (373–404 s). The trucks' SUMO routes were generated for the manual assignment, and the
  optimisers do not re-route them. A launch-near-destination policy plus truck re-routing (via
  TraCI `setVia`) would make the comparison meaningful. This is listed as future work because it
  changes the model.
- **"Hungarian" is round-wise optimal, not globally optimal** for two drones per truck. The menu
  text and docs now say so.
- **Fixed scenario:** 9 trucks, 18 of 20 delivery points, 2 drones per truck. There are no
  deadlines, priorities, package masses or Poisson arrivals, although §9.5 of the report describes
  them.
- **Simple drone model:** straight-line flight at 5 m per step, 0.1 energy units per step, no
  wind, no altitude, no airspace limits.
- **Firmware protocol:**
  - Auctions are not synchronised between boards: each runs its own 10 s timer. A late bid can
    still be wiped by the next reset.
  - The bid is a random base cost plus a fairness term, not a task cost.
  - After a bid timeout (fix #7), two nodes that missed each other's bids can both declare
    themselves the winner. The original code hung forever in the same situation.
  - The address table has entries for vehicles 2 and 3 only. With the default broadcast address
    every node hears every other node. If the entries are replaced by real unicast MACs, vehicles
    2 and 3 never send to vehicle 1. Keep the broadcast default, or add a vehicle 1 entry.
  - It demonstrates the auction-and-announce pattern, not the report's multi-hop GSWG consensus.

## 5. Improvements made

- Repository reorganised around the real architecture (`simulation/`, `firmware/`, `docs/`).
  History is preserved: the first commit is the verbatim import.
- Simulation CLI (`--algorithm --nogui --3d --seed --max-steps --output-dir --no-show`). The
  original interactive menu is kept. Results carry a JSON summary.
- Deterministic runs (`--seed`). The algorithms are testable without SUMO, because positions can
  be injected.
- 43 automated tests, including headless SUMO runs of all five strategies.
- Firmware: per-vehicle PlatformIO environments, pinned platform, and the robustness fixes above.
- Documentation: inventory, plan, this assessment, architecture, hardware and test report.
  Curated media, a figure script, and a project website (`docs/index.html`).

## 6. Recommended next steps

1. Recover the missing code from the team: the phase-2 grid simulation and the Ubuntu
   mission-control demo.
2. Implement the report's decentralized layer in the simulation: per-vehicle auctions over a
   range-limited, lossy V2V graph. Then measure OTDR and Jain fairness so that §10 can be
   reproduced or corrected.
3. Change the drone launch policy (launch near the destination) and re-route trucks to their
   assigned deliveries.
4. Run the firmware on three boards with induced packet loss, and record the timeout behaviour.
