# Architecture

SmartOptix has two architectures, and this document keeps them apart:

- **A. The designed system**, as described in the team's technical report: a fully decentralized
  fleet of trucks and drones. It is a design, and the recovered materials contain no code for it.
- **B. The delivered code** in this repository: a SUMO simulation of truck–drone last-mile
  delivery with centralized assignment strategies, and an ESP32 prototype that runs a three-node
  auction over ESP-NOW.

§C maps one onto the other.

---

## A. Designed system (technical report)

### A.1 Principles (report §3.1)

- **Zero infrastructure.** All computation runs on board. There are no roadside units, no cloud
  and no global coordinator.
- **V2V-only awareness.** A vehicle only knows neighbours within 150–250 m. The design tolerates
  20–40 % packet loss and short radio blackouts.
- **Emergent coordination.** Load balancing and congestion avoidance come from local rules. There
  is no global optimiser and no shared map.

Each agent runs a perception → decision → communication loop every 80–150 ms.

![System-level architecture (report Fig. 1)](images/report/system-architecture.jpg)

### A.2 Agent software (report §3.4)

The onboard stack has four layers: application, middleware, communication and hardware
abstraction. The hardware abstraction layer covers both sensors and SUMO bindings. The report
lists seven modules:

| Module | Role |
| --- | --- |
| State manager | Position, energy, neighbour set, pheromones, fairness credit |
| Feasibility checker | Mass, capacity, energy and deadline constraints |
| Auction engine | Hybrid bid cost for each feasible task or task group |
| GSWG consensus | Gossip min-consensus that agrees on one winner per task |
| DLLR router | Picks the next road edge from geometry and pheromones |
| Pheromone engine | Urgency, congestion, repulsion and energy fields (dLPF/UDW) |
| AVBR manager | Adapts the broadcast rate to channel load and neighbour density |

Three packet types are defined: state (42 B), bid (38 B) and winner (26 B).

![Onboard agent architecture (report Fig. 2)](images/report/agent-architecture.jpg)

### A.3 Protocols (report §4–§7)

- **AVBR (adaptive broadcast).** Each agent estimates its local channel load from packet counts
  and losses. It lengthens its broadcast interval when the load is high and shortens it when the
  load is low. Bids and winner messages have priority over state packets.
- **Hybrid auction cost.** A weighted sum of five terms: distance to pickup, local urgency
  pheromone, inverse energy, inverse fairness credit and inverse deadline slack.
- **Digital pheromones (dLPF).** Four fields (urgency, congestion, repulsion, energy) evaporate
  and diffuse between neighbouring nodes. *Urgency Diffusion Waves* (UDW) boost urgency around
  new tasks so that vehicles are drawn towards them.
- **DLLR routing.** Micro-layer: at each junction, choose the outgoing edge with the lowest cost
  (progress towards the goal plus congestion and repulsion). Meso-layer: the traffic pattern that
  emerges from many vehicles applying this rule.
- **Package handling.** Capability sets: drones carry light parcels only, trucks carry light,
  medium and heavy ones. All parcels of one owner form an **atomic group** that is auctioned as a
  single task. A vehicle that fails a task cancels it by gossip, which triggers a re-auction.
- **GSWG min-consensus.** Every vehicle keeps a winner estimate per task and replaces it with the
  smallest bid heard from its neighbours, with ties broken by vehicle ID. The report states
  convergence in at most *D* + log₂ *n* rounds (*D* = graph diameter).

| Pheromone fields (Fig. 3) | DLLR routing (Fig. 4) | Auction and GSWG consensus (Fig. 5) |
| --- | --- | --- |
| ![Pheromone fields](images/report/pheromone-fields.jpg) | ![DLLR routing](images/report/dllr-routing.jpg) | ![GSWG consensus](images/report/gswg-consensus.jpg) |

### A.4 Designed hardware (report §3.3)

- **Compute:** a Raspberry Pi 4-class board (quad-core Cortex-A72, 4 GB RAM) within a 5–8 W
  budget.
- **Sensors:** GPS (±1.5 m, 10 Hz), a 6-axis IMU (100 Hz) and a battery monitor.
- **Radio:** ITS-G5 / IEEE 802.11p at 5.9 GHz, 150–250 m range.
- **Power:** drones on a 4S LiPo (10–14 min endurance); trucks on Li-ion or hybrid power.

None of this hardware was built. The prototype that exists is described in
[HARDWARE.md](HARDWARE.md).

---

## B. Delivered code

### B.1 Components

```mermaid
flowchart LR
    CLI["CLI or interactive menu<br/>main()"] --> RS["run_simulation()"]
    RS <-->|"TraCI: step, truck positions"| SUMO[("SUMO 1.29<br/>Tunis OSM network")]
    RS --> OPT["OptimizationAlgorithms<br/>Greedy, Genetic, Hungarian,<br/>Dynamic, Manual"]
    RS --> DR["Drone objects<br/>2 per truck, 18 in total"]
    DR -->|"log_delivery()"| PM["PerformanceMetrics"]
    PM --> OUT["CSV, JSON summary,<br/>4-panel PNG"]
    RS -.->|"--3d"| VIZ["Visualizer3DManager"]
    VIZ -.-> HTML["live_3d_view.html<br/>reloads itself"]
```

| File | Responsibility |
| --- | --- |
| `simulation/dynamic_simulation.py` | Scenario constants, the five assignment strategies, the drone model, metrics, the simulation loop and the CLI. |
| `simulation/visualization_3d_plotly.py` | Optional 3D view: trucks on the ground, drones at altitude by state, delivery points. |
| `simulation/sumo/` | Road network (netconvert from an OSM extract of Tunis), 9 truck routes from a depot, vehicle types and the SUMO configuration. |
| `firmware/vehicle_node/` | ESP32 node: auction state machine, ESP-NOW messaging, LCD and LED output. |

### B.2 Simulation loop

```mermaid
flowchart TD
    A["Start SUMO through TraCI"] --> B["Assign deliveries with the chosen strategy<br/>(Dynamic starts empty)"]
    B --> C["Create one drone per assigned delivery"]
    C --> D{"Trucks still in SUMO<br/>or drones in the air?"}
    D -- no --> H["Write CSV, JSON summary and plots"]
    D -- yes --> E["simulationStep()"]
    E --> F["Read truck positions.<br/>A truck that finished its route stays parked."]
    F --> G{"Dynamic mode, and step 1<br/>or a multiple of 100?"}
    G -- yes --> G2["Give each pending delivery to the nearest<br/>truck on the road with a free drone"]
    G -- no --> I["Update every drone with its truck's position"]
    G2 --> I
    I --> D
```

One simulation step is one second of SUMO time. A run of the Tunis scenario takes 1,057 steps,
about 4 s headless on the test machine.

### B.3 Drone model

```mermaid
stateDiagram-v2
    [*] --> ON_TRUCK
    ON_TRUCK --> FLYING_TO_DELIVERY: target known and energy >= 50
    FLYING_TO_DELIVERY --> RETURNING_TO_TRUCK: within 10 m of target (delivery logged)
    RETURNING_TO_TRUCK --> ON_TRUCK: within 10 m of truck (recharged to 100)
```

- Flight is a straight line at 5 m per step and costs 0.1 energy units per step.
- The target is the middle shape point of the delivery edge's first lane (`<edge>_0`).
- The report's five states map onto three states plus two instantaneous events: *delivery
  completed* and *recharging*.
- Each drone carries one delivery. It launches from its truck's current position.

### B.4 Assignment strategies

Each strategy maps 18 delivery edges to 9 trucks, with two deliveries per truck.

| Strategy | Method | Notes |
| --- | --- | --- |
| Manual ("None") | Fixed table from the original code | Baseline. Matches the truck routes in `routes.rou.xml`. |
| Greedy | Trucks are served in order. Starting from the depot, each truck takes the nearest free delivery, then the one nearest to that. | Fast, locally optimal. Early trucks get the closest deliveries. |
| Genetic | Population 20, 50 generations. Keeps the best half; children take each truck's deliveries from a random parent, then are repaired. Mutation swaps two deliveries between trucks (rate 0.2). Fitness = total route length + 100 × standard deviation of route lengths. | Seedable. Fixed during recovery to always return a valid partition. |
| Hungarian | `scipy.optimize.linear_sum_assignment`, solved twice (one delivery per truck per round) | Each round is optimal; the whole is not. |
| Dynamic | No plan up front. At step 1 and every 100 steps, pending deliveries go to the nearest truck on the road with free capacity. | Position-aware. Rewritten during recovery: the original created no drones. |

### B.5 Firmware auction

Three ESP32 boards run the same program and differ only in `VEHICLE_ID`. Every 10 s each board
runs one auction round:

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> BIDDING: 10 s timer / send BID
    BIDDING --> WAITING
    WAITING --> WINNER: own bid lowest (all 3 bids, or 3 s timeout)
    WAITING --> LOSER: another bid lower
    WAITING --> WINNER: WINNER message names me
    WAITING --> LOSER: WINNER message names another node
    WINNER --> RESET: after 3 s (LED on, task count + 1)
    LOSER --> RESET: after 3 s
    RESET --> IDLE
```

- **Bid** = random value in [10, 50) + 2.5 × tasks already won. The second term is a fairness
  penalty: a node that has won often bids higher.
- Each node computes the minimum of the bids it holds and broadcasts the winner. A node that is
  still waiting adopts the first winner announcement it hears. In a fully connected three-node
  network, this is the one-hop, one-round case of the report's min-consensus.
- **Packet:** `{int senderID; float bid; char messageType[20]}`, 28 bytes. The type is `BID` or
  `WINNER`; for `WINNER`, the bid field carries the winner's ID.

Wiring, build and flashing are covered in [HARDWARE.md](HARDWARE.md).

---

## C. Design versus code

| Report concept | Status in this repository |
| --- | --- |
| Decentralized agents, V2V only (§3.1) | **Prototype only.** The ESP32 nodes coordinate peer to peer. The simulation's assignment is centralized. |
| Auction winner by min-consensus (§7.1) | **Prototype only.** One-hop, one-round version on three boards. |
| Hybrid auction cost (§5.1) | **Partial.** The firmware bid has a fairness term; its base cost is random. The distance, urgency, energy and deadline terms are not implemented. |
| Multi-hop GSWG gossip (§7.2) | Not implemented. |
| Pheromones dLPF/UDW (§5.2), DLLR routing (§5.3) | Not implemented. Trucks follow routes precomputed by `duarouter`. |
| AVBR (§4) | Not implemented. Auctions run on a fixed 10 s period. |
| Capability sets, atomic orders, re-auctioning (§6) | Not implemented. |
| Three packet types, 42/38/26 B (§3.4.3) | One 28-byte packet type. |
| Raspberry Pi 4 + ITS-G5/802.11p (§3.3) | Not built. The prototype uses ESP32 + ESP-NOW (2.4 GHz Wi-Fi). |
| Simulation platform (§9) | **Implemented**, with the differences listed in [TECHNICAL_ASSESSMENT.md](TECHNICAL_ASSESSMENT.md#2-gap-between-the-report-and-the-code). |
