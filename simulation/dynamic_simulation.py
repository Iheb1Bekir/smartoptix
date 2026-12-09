"""
SmartOptix - SUMO truck-drone delivery simulation on the road network of Tunis.

Trucks drive real routes inside SUMO and act as mobile depots. Each truck carries
drones that fly the last leg to a delivery point and come back to recharge.
Deliveries are assigned to trucks by one of five strategies so that they can be
compared:

    Greedy     nearest-delivery chaining from the depot
    Genetic    evolutionary search over truck/delivery partitions
    Dynamic    position-aware assignment while the trucks are driving
    Hungarian  two rounds of optimal linear-sum assignment
    None       the original hand-written assignment

Run ``python dynamic_simulation.py`` for the interactive menu used in the
TSYP 13 demo, or pass options for a non-interactive run::

    python dynamic_simulation.py --algorithm hungarian --nogui --no-show

``python dynamic_simulation.py --help`` lists every option.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import shutil
import sys
from copy import deepcopy
from math import sqrt

import numpy as np
from scipy.optimize import linear_sum_assignment

try:  # SUMO's Python client. Only needed to run the simulation itself.
    import traci
    from traci.exceptions import TraCIException
except ImportError:  # pragma: no cover - only without SUMO installed
    traci = None

    class TraCIException(Exception):
        """Stand-in so that ``except TraCIException`` works without SUMO."""


# Directory layout
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SUMO_DIR = os.path.join(SCRIPT_DIR, "sumo")
CONFIG_FILE = os.path.join(SUMO_DIR, "smartoptix.sumocfg")
DEFAULT_RESULTS_DIR = os.path.join(SCRIPT_DIR, "results", "latest")

# Depot and delivery edges (SUMO edge IDs of the Tunis network)
DEPOT = "11187684#7"

# ALL available delivery locations (20 total)
ALL_DELIVERIES = [
    "759689201#0", "210585024#1", "157849903#2", "210605519",
    "556381108#1", "11205349", "215486793#6", "215486793#3",
    "1353302428#1", "73538119#10", "-213546067#0", "423220347#1",
    "-11179939#0", "-11203462#3", "215795049#5", "44075507#1",
    "-11200298#1", "47528851#1", "1111960838#6", "215958382#9"
]

# Truck IDs (vehicles defined in sumo/routes.rou.xml)
TRUCK_IDS = ["truck1", "truck2", "truck4", "truck5", "truck6",
             "truck7", "truck8", "truck9", "truck10"]

# Each truck carries two drones, i.e. serves two deliveries
DELIVERIES_PER_TRUCK = 2

# The optimisers work on the first 18 delivery points (9 trucks x 2 drones)
OPTIMISED_DELIVERIES = ALL_DELIVERIES[:18]

# Original hand-written assignment ("No optimisation")
MANUAL_ASSIGNMENT = {
    "truck1": ["759689201#0", "210585024#1"],
    "truck2": ["157849903#2", "210605519"],
    "truck4": ["215486793#6", "215486793#3"],
    "truck5": ["1353302428#1", "73538119#10"],
    "truck6": ["-213546067#0", "423220347#1"],
    "truck7": ["-11179939#0", "-11203462#3"],
    "truck8": ["215795049#5", "44075507#1"],
    "truck9": ["-11200298#1", "47528851#1"],
    "truck10": ["1111960838#6", "215958382#9"],
}

# Dynamic mode re-plans unassigned deliveries every N simulation steps
DYNAMIC_REROUTE_INTERVAL = 100

# Menu choice -> algorithm name (names also appear in the result file names)
ALGORITHMS = {
    "1": "Greedy",
    "2": "Genetic",
    "3": "Dynamic",
    "4": "Hungarian",
    "5": "None",
}

# Fallback depot position, used by the 3D view if SUMO cannot locate the depot
FALLBACK_DEPOT_POS = (2099, 1791)


def edge_position(edge):
    """Return the middle vertex of the edge's first lane, or (0, 0) if unknown."""
    try:
        shape = traci.lane.getShape(edge + "_0")
    except TraCIException:
        return (0, 0)
    return shape[len(shape) // 2] if shape else (0, 0)


def is_valid_partition(assignments, deliveries, per_truck=DELIVERIES_PER_TRUCK):
    """True if every delivery is assigned exactly once and no truck is over capacity."""
    assigned = [d for edges in assignments.values() for d in edges]
    return (sorted(assigned) == sorted(deliveries)
            and all(len(edges) <= per_truck for edges in assignments.values()))


# ============================================================================
# OPTIMIZATION ALGORITHMS
# ============================================================================

class OptimizationAlgorithms:
    """Collection of assignment optimization algorithms.

    Every algorithm accepts an optional ``positions`` mapping (edge -> (x, y)).
    When it is omitted, positions are read from the running SUMO instance.
    Passing it lets the algorithms run, and be tested, without SUMO.
    """

    @staticmethod
    def calculate_distance(pos1, pos2):
        """Calculate Euclidean distance between two positions."""
        return sqrt((pos1[0] - pos2[0])**2 + (pos1[1] - pos2[1])**2)

    @staticmethod
    def get_edge_position(edge):
        """Get position of an edge."""
        return edge_position(edge)

    @staticmethod
    def _positions(deliveries, positions=None):
        """Positions of the given deliveries, from ``positions`` or from SUMO."""
        if positions is not None:
            return {d: positions[d] for d in deliveries}
        return {d: OptimizationAlgorithms.get_edge_position(d) for d in deliveries}

    # ------------------------------------------------------------------------
    # 1. GREEDY NEAREST-DELIVERY ASSIGNMENT
    # ------------------------------------------------------------------------
    @staticmethod
    def greedy_assignment(trucks, deliveries, depot_pos, positions=None,
                          per_truck=DELIVERIES_PER_TRUCK):
        """
        Greedy algorithm: assign nearest deliveries to each truck.
        Each truck gets ``per_truck`` deliveries, chained from the depot.
        """
        print("\n🔍 Running GREEDY NEAREST-DELIVERY ASSIGNMENT...")

        assignments = {truck: [] for truck in trucks}
        available_deliveries = deliveries.copy()
        delivery_positions = OptimizationAlgorithms._positions(deliveries, positions)

        for truck in trucks:
            truck_deliveries = []
            current_pos = depot_pos

            for _ in range(per_truck):
                if not available_deliveries:
                    break

                # Find nearest delivery
                nearest = min(available_deliveries,
                              key=lambda d: OptimizationAlgorithms.calculate_distance(
                                  current_pos, delivery_positions[d]))

                truck_deliveries.append(nearest)
                current_pos = delivery_positions[nearest]
                available_deliveries.remove(nearest)

            assignments[truck] = truck_deliveries

        count = sum(len(dl) for dl in assignments.values())
        print(f"✅ Greedy assignment complete: {count} deliveries assigned")
        return assignments

    # ------------------------------------------------------------------------
    # 2. GENETIC ALGORITHM OPTIMIZATION
    # ------------------------------------------------------------------------
    @staticmethod
    def genetic_algorithm(trucks, deliveries, depot_pos, generations=50, population_size=20,
                          positions=None, per_truck=DELIVERIES_PER_TRUCK, rng=None):
        """
        Genetic Algorithm: evolve truck-delivery pairings.
        Multi-objective: minimize total distance and balance workload.

        Every individual is a partition: each delivery belongs to exactly one
        truck and no truck carries more than ``per_truck`` deliveries.
        """
        print("\n🧬 Running GENETIC ALGORITHM OPTIMIZATION...")
        rng = rng or random

        delivery_positions = OptimizationAlgorithms._positions(deliveries, positions)

        def create_individual():
            """Create random assignment."""
            shuffled = deliveries.copy()
            rng.shuffle(shuffled)
            assignment = {}
            idx = 0
            for truck in trucks:
                assignment[truck] = shuffled[idx: idx + per_truck] if idx < len(shuffled) else []
                idx += per_truck
            return assignment

        def fitness(individual):
            """Calculate fitness: lower is better (total distance + imbalance penalty)."""
            total_distance = 0
            distances = []

            for truck_deliveries in individual.values():
                if not truck_deliveries:
                    continue

                # Route distance: depot -> delivery1 -> delivery2 -> depot
                route_dist = 0
                current_pos = depot_pos
                for delivery in truck_deliveries:
                    del_pos = delivery_positions[delivery]
                    route_dist += OptimizationAlgorithms.calculate_distance(current_pos, del_pos)
                    current_pos = del_pos
                route_dist += OptimizationAlgorithms.calculate_distance(current_pos, depot_pos)

                total_distance += route_dist
                distances.append(route_dist)

            # Penalize imbalance (some trucks have much longer routes)
            imbalance_penalty = np.std(distances) if distances else 0
            return total_distance + imbalance_penalty * 100

        def crossover(parent1, parent2):
            """Take each truck's deliveries from either parent, then repair.

            Genes already used by an earlier truck are skipped, and deliveries
            that no parent slot provided are handed to trucks with free capacity.
            The child is therefore always a valid partition (the original
            version could duplicate some deliveries and drop others).
            """
            child = {}
            used = set()
            for truck in trucks:
                source = parent1 if rng.random() < 0.5 else parent2
                genes = [d for d in source[truck] if d not in used]
                child[truck] = genes
                used.update(genes)

            missing = [d for d in deliveries if d not in used]
            rng.shuffle(missing)
            for truck in trucks:
                while len(child[truck]) < per_truck and missing:
                    child[truck].append(missing.pop())
            return child

        def mutate(individual, mutation_rate=0.2):
            """Swap two deliveries between two trucks (keeps the partition valid)."""
            if len(trucks) >= 2 and rng.random() < mutation_rate:
                truck1, truck2 = rng.sample(trucks, 2)
                if individual[truck1] and individual[truck2]:
                    idx1 = rng.randint(0, len(individual[truck1]) - 1)
                    idx2 = rng.randint(0, len(individual[truck2]) - 1)
                    individual[truck1][idx1], individual[truck2][idx2] = \
                        individual[truck2][idx2], individual[truck1][idx1]
            return individual

        population = [create_individual() for _ in range(population_size)]
        best_fitness = float('inf')
        best_individual = None

        for gen in range(generations):
            fitness_scores = [(individual, fitness(individual)) for individual in population]
            fitness_scores.sort(key=lambda x: x[1])

            if fitness_scores[0][1] < best_fitness:
                best_fitness = fitness_scores[0][1]
                best_individual = deepcopy(fitness_scores[0][0])

            if gen % 10 == 0:
                print(f"  Generation {gen}: Best fitness = {best_fitness:.2f}")

            # Selection: keep the best half, refill with children of the elite
            population = [ind for ind, _ in fitness_scores[:max(2, population_size // 2)]]
            parents = population[:]
            while len(population) < population_size:
                parent1, parent2 = rng.sample(parents, 2)
                population.append(mutate(crossover(parent1, parent2)))

        print(f"✅ Genetic algorithm complete: Best fitness = {best_fitness:.2f}")
        return best_individual

    # ------------------------------------------------------------------------
    # 3. DYNAMIC RE-ROUTING
    # ------------------------------------------------------------------------
    @staticmethod
    def dynamic_rerouting(trucks, deliveries, depot_pos, truck_positions, delivered,
                          positions=None, capacity=None):
        """
        Dynamic re-routing: assign undelivered packages to the nearest truck,
        based on the trucks' current positions.

        ``capacity`` maps a truck to the number of deliveries it can still
        accept (default: ``DELIVERIES_PER_TRUCK`` for every truck).
        """
        assignments = {truck: [] for truck in trucks}
        available_deliveries = [d for d in deliveries if d not in delivered]
        if not available_deliveries:
            return assignments

        if capacity is None:
            capacity = {truck: DELIVERIES_PER_TRUCK for truck in trucks}
        delivery_positions = OptimizationAlgorithms._positions(available_deliveries, positions)

        # For each delivery, assign to nearest truck that still has capacity
        for delivery in available_deliveries:
            del_pos = delivery_positions[delivery]
            best_truck = None
            best_distance = float('inf')

            for truck in trucks:
                if len(assignments[truck]) >= capacity.get(truck, 0):
                    continue  # Truck full
                truck_pos = truck_positions.get(truck, depot_pos)
                dist = OptimizationAlgorithms.calculate_distance(truck_pos, del_pos)
                if dist < best_distance:
                    best_distance = dist
                    best_truck = truck

            if best_truck:
                assignments[best_truck].append(delivery)

        return assignments

    # ------------------------------------------------------------------------
    # 4. HUNGARIAN ALGORITHM (round-wise optimal assignment)
    # ------------------------------------------------------------------------
    @staticmethod
    def hungarian_algorithm(trucks, deliveries, depot_pos, positions=None,
                            per_truck=DELIVERIES_PER_TRUCK):
        """
        Hungarian algorithm (scipy ``linear_sum_assignment``), run once per
        drone slot: each round gives every truck the delivery that minimises
        the total distance from the truck's last stop. Each round is optimal
        given the previous rounds; the two rounds together are not guaranteed
        to be globally optimal.
        """
        print("\n🎯 Running HUNGARIAN ALGORITHM (Optimal Assignment)...")

        delivery_positions = OptimizationAlgorithms._positions(deliveries, positions)
        assignments = {truck: [] for truck in trucks}
        remaining_deliveries = deliveries.copy()
        total_cost = 0.0

        for _ in range(per_truck):
            if not remaining_deliveries:
                break

            cost_matrix = np.zeros((len(trucks), len(remaining_deliveries)))
            for i, truck in enumerate(trucks):
                # Current position (depot or last delivery)
                if assignments[truck]:
                    current_pos = delivery_positions[assignments[truck][-1]]
                else:
                    current_pos = depot_pos
                for j, delivery in enumerate(remaining_deliveries):
                    cost_matrix[i, j] = OptimizationAlgorithms.calculate_distance(
                        current_pos, delivery_positions[delivery])

            row_ind, col_ind = linear_sum_assignment(cost_matrix)

            assigned_in_round = []
            for truck_idx, delivery_idx in zip(row_ind, col_ind):
                truck = trucks[truck_idx]
                if len(assignments[truck]) < per_truck:
                    delivery = remaining_deliveries[delivery_idx]
                    assignments[truck].append(delivery)
                    assigned_in_round.append(delivery)
                    total_cost += cost_matrix[truck_idx, delivery_idx]

            for delivery in assigned_in_round:
                remaining_deliveries.remove(delivery)

        # The original printed only the last round's cost; this is the sum of all rounds.
        print(f"✅ Hungarian algorithm complete: Total cost = {total_cost:.2f}")
        return assignments


# ============================================================================
# PERFORMANCE METRICS
# ============================================================================

class PerformanceMetrics:
    FIELDS = ['drone_id', 'truck_id', 'delivery_edge', 'delivery_time',
              'energy_used', 'distance', 'timestamp']

    def __init__(self):
        self.delivery_data = []
        self.algorithm_used = "None"

    def log_delivery(self, drone_id, truck_id, delivery_edge, delivery_time, energy_used, distance, timestamp):
        """Log a completed delivery."""
        self.delivery_data.append({
            'drone_id': drone_id,
            'truck_id': truck_id,
            'delivery_edge': delivery_edge,
            'delivery_time': delivery_time,
            'energy_used': energy_used,
            'distance': distance,
            'timestamp': timestamp
        })

    def summary(self):
        """Aggregate metrics as a dict (empty dict if nothing was delivered)."""
        if not self.delivery_data:
            return {}
        n = len(self.delivery_data)
        total_time = sum(d['delivery_time'] for d in self.delivery_data)
        total_energy = sum(d['energy_used'] for d in self.delivery_data)
        total_distance = sum(d['distance'] for d in self.delivery_data)
        return {
            'algorithm': self.algorithm_used,
            'deliveries': n,
            'unique_destinations': len({d['delivery_edge'] for d in self.delivery_data}),
            'avg_delivery_time_steps': round(total_time / n, 2),
            'avg_energy_units': round(total_energy / n, 2),
            'avg_distance_m': round(total_distance / n, 2),
            'total_drone_distance_m': round(total_distance, 1),
            'energy_efficiency_m_per_unit': round(total_distance / total_energy, 2) if total_energy else None,
            'last_delivery_step': max(d['timestamp'] for d in self.delivery_data),
        }

    def save_to_csv(self, filename='simulation_results.csv', output_dir=DEFAULT_RESULTS_DIR):
        """Save per-delivery metrics to a CSV file."""
        if not self.delivery_data:
            print("⚠️ No delivery data to save")
            return None
        os.makedirs(output_dir, exist_ok=True)
        filepath = os.path.join(output_dir, filename)
        with open(filepath, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=self.FIELDS)
            writer.writeheader()
            writer.writerows(self.delivery_data)
        print(f"✅ Metrics saved to {filepath}")
        return filepath

    def save_summary_json(self, filename, output_dir=DEFAULT_RESULTS_DIR, extra=None):
        """Save the aggregate metrics (plus run parameters) as JSON."""
        data = self.summary()
        if not data:
            return None
        data.update(extra or {})
        os.makedirs(output_dir, exist_ok=True)
        filepath = os.path.join(output_dir, filename)
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
        return filepath

    def plot_results(self, output_dir=DEFAULT_RESULTS_DIR, show=True):
        """Generate the four-panel result figure (and optionally display it)."""
        if not self.delivery_data:
            print("⚠️ No data to visualize")
            return None

        import matplotlib
        if not show:
            matplotlib.use("Agg")  # no window needed: render straight to file
        import matplotlib.pyplot as plt

        fig, axes = plt.subplots(2, 2, figsize=(15, 10))
        fig.suptitle(f'Truck-Drone Delivery Simulation Results\nAlgorithm: {self.algorithm_used}',
                     fontsize=16, fontweight='bold')

        # Plot 1: Delivery times by truck
        trucks = [d['truck_id'] for d in self.delivery_data]
        times = [d['delivery_time'] for d in self.delivery_data]
        axes[0, 0].scatter(trucks, times, alpha=0.7, s=100, c='blue', edgecolors='black')
        axes[0, 0].set_xlabel('Truck ID', fontweight='bold')
        axes[0, 0].set_ylabel('Delivery Time (steps)', fontweight='bold')
        axes[0, 0].set_title('Delivery Times by Truck')
        axes[0, 0].tick_params(axis='x', rotation=45)
        axes[0, 0].grid(True, alpha=0.3)

        # Plot 2: Energy consumption
        energies = [d['energy_used'] for d in self.delivery_data]
        axes[0, 1].hist(energies, bins=15, color='green', alpha=0.7, edgecolor='black')
        axes[0, 1].set_xlabel('Energy Used (units)', fontweight='bold')
        axes[0, 1].set_ylabel('Frequency', fontweight='bold')
        axes[0, 1].set_title('Energy Consumption Distribution')
        axes[0, 1].grid(True, alpha=0.3, axis='y')

        # Plot 3: Distance vs time
        distances = [d['distance'] for d in self.delivery_data]
        scatter = axes[1, 0].scatter(distances, times, alpha=0.7, s=100, c=energies,
                                     cmap='viridis', edgecolors='black')
        axes[1, 0].set_xlabel('Distance (m)', fontweight='bold')
        axes[1, 0].set_ylabel('Delivery Time (steps)', fontweight='bold')
        axes[1, 0].set_title('Distance vs Delivery Time')
        axes[1, 0].grid(True, alpha=0.3)
        cbar = plt.colorbar(scatter, ax=axes[1, 0])
        cbar.set_label('Energy Used', fontweight='bold')

        # Plot 4: Timeline
        timestamps = [d['timestamp'] for d in self.delivery_data]
        cumulative = list(range(1, len(timestamps) + 1))
        axes[1, 1].plot(timestamps, cumulative, marker='o', linestyle='-',
                        linewidth=2, markersize=6, color='red')
        axes[1, 1].set_xlabel('Simulation Time (steps)', fontweight='bold')
        axes[1, 1].set_ylabel('Cumulative Deliveries', fontweight='bold')
        axes[1, 1].set_title('Delivery Progress Over Time')
        axes[1, 1].grid(True, alpha=0.3)

        plt.tight_layout()
        os.makedirs(output_dir, exist_ok=True)
        filepath = os.path.join(output_dir, f'simulation_results_{self.algorithm_used}.png')
        plt.savefig(filepath, dpi=150, bbox_inches='tight')
        print(f"✅ Visualization saved to {filepath}")
        if show:
            plt.show()
        plt.close(fig)
        return filepath

    def print_summary(self):
        """Print performance summary."""
        data = self.summary()
        if not data:
            print("⚠️ No data to summarize")
            return

        print("\n" + "=" * 60)
        print(f"PERFORMANCE SUMMARY - {self.algorithm_used}")
        print("=" * 60)
        print(f"📦 Total Deliveries:           {data['deliveries']}")
        print(f"📍 Unique Destinations:        {data['unique_destinations']}")
        print(f"⏱️ Average Delivery Time:      {data['avg_delivery_time_steps']:.2f} steps")
        print(f"🔋 Average Energy Used:        {data['avg_energy_units']:.2f} units")
        print(f"📏 Average Distance:           {data['avg_distance_m']:.2f} meters")
        print(f"⚡ Energy Efficiency:          {data['energy_efficiency_m_per_unit']:.2f} m/unit")

        print("\n" + "-" * 60)
        print("PER-TRUCK STATISTICS")
        print("-" * 60)
        for truck in sorted({d['truck_id'] for d in self.delivery_data}):
            truck_data = [d for d in self.delivery_data if d['truck_id'] == truck]
            truck_avg_time = sum(d['delivery_time'] for d in truck_data) / len(truck_data)
            truck_avg_energy = sum(d['energy_used'] for d in truck_data) / len(truck_data)
            print(f"{truck:<10}:   {len(truck_data)} deliveries | "
                  f"avg time: {truck_avg_time:6.2f} steps | avg energy: {truck_avg_energy:5.2f}")
        print("=" * 60)


# ============================================================================
# DRONE CLASS
# ============================================================================

metrics = PerformanceMetrics()  # default sink for drones created without one


class Drone:
    """Delivery drone with a five-state life cycle.

    ON_TRUCK -> FLYING_TO_DELIVERY -> (delivery logged) -> RETURNING_TO_TRUCK
    -> ON_TRUCK (recharged to full energy).
    """

    MAX_ENERGY = 100
    LAUNCH_THRESHOLD = 50       # minimum energy to take off
    STEP_SIZE = 5               # metres flown per simulation step
    ENERGY_PER_STEP = 0.1       # energy units per STEP_SIZE metres
    ARRIVAL_RADIUS = 10         # metres

    def __init__(self, id, truck_id, delivery_edge, metrics_sink=None, position_lookup=None):
        self.id = id
        self.truck_id = truck_id
        self.delivery_edge = delivery_edge
        self.metrics = metrics_sink if metrics_sink is not None else metrics
        self.position_lookup = position_lookup or edge_position
        self.position = (0, 0)
        self.energy = self.MAX_ENERGY
        self.initial_energy = self.MAX_ENERGY
        self.state = "ON_TRUCK"
        self.delivery_target = None
        self.delivered = False
        self.launch_time = None
        self.delivery_time = None
        self.total_distance = 0
        self.path = []

    def get_edge_position(self, edge):
        """Get the (x, y) position of an edge's midpoint."""
        return self.position_lookup(edge)

    def distance_to(self, target_pos):
        """Calculate Euclidean distance to target."""
        return sqrt((self.position[0] - target_pos[0])**2 + (self.position[1] - target_pos[1])**2)

    def move_towards(self, target_pos, step_size=STEP_SIZE):
        """Move drone towards target position."""
        dist = self.distance_to(target_pos)
        if dist > step_size:
            direction = ((target_pos[0] - self.position[0]) / dist,
                         (target_pos[1] - self.position[1]) / dist)
            self.position = (self.position[0] + direction[0] * step_size,
                             self.position[1] + direction[1] * step_size)
            self.energy -= self.ENERGY_PER_STEP
            self.total_distance += step_size
        else:
            self.position = target_pos
            self.total_distance += dist
            self.energy -= self.ENERGY_PER_STEP * (dist / step_size)
        self.path.append(self.position)

    def update(self, truck_pos, current_step):
        """Update drone state and position."""
        if self.state == "ON_TRUCK":
            self.position = truck_pos
            if self.delivery_target is None and not self.delivered:
                self.delivery_target = self.get_edge_position(self.delivery_edge)
                if self.delivery_target != (0, 0) and self.energy >= self.LAUNCH_THRESHOLD:
                    self.state = "FLYING_TO_DELIVERY"
                    self.launch_time = current_step
                    print(f"[{self.id}] Launched to {self.delivery_edge}")

        elif self.state == "FLYING_TO_DELIVERY":
            self.move_towards(self.delivery_target)
            if self.distance_to(self.delivery_target) < self.ARRIVAL_RADIUS:
                self.delivery_time = current_step - self.launch_time
                print(f"[{self.id}] Delivered to {self.delivery_edge} in {self.delivery_time} steps")
                self.metrics.log_delivery(
                    self.id,
                    self.truck_id,
                    self.delivery_edge,
                    self.delivery_time,
                    self.initial_energy - self.energy,
                    self.total_distance,
                    current_step,
                )
                self.delivered = True
                self.state = "RETURNING_TO_TRUCK"

        elif self.state == "RETURNING_TO_TRUCK":
            self.move_towards(truck_pos)
            if self.distance_to(truck_pos) < self.ARRIVAL_RADIUS:
                print(f"[{self.id}] Returned to {self.truck_id}, recharging...")
                self.state = "ON_TRUCK"
                self.energy = self.MAX_ENERGY


# ============================================================================
# MAIN SIMULATION
# ============================================================================

def sumo_binary(gui):
    """Locate the ``sumo`` / ``sumo-gui`` executable."""
    name = "sumo-gui" if gui else "sumo"
    homes = [os.environ.get("SUMO_HOME")]
    try:  # the eclipse-sumo wheel ships the binaries inside the package
        import sumo
        homes.append(sumo.SUMO_HOME)
    except (ImportError, AttributeError):
        pass
    for home in filter(None, homes):
        for candidate in (os.path.join(home, "bin", name), os.path.join(home, "bin", name + ".exe")):
            if os.path.isfile(candidate):
                return candidate
    found = shutil.which(name)
    if found:
        return found
    raise FileNotFoundError(
        f"Cannot find '{name}'. Install SUMO (pip install -r requirements.txt) or set SUMO_HOME.")


def drones_airborne(drones):
    """True while any drone is flying to a delivery or back to its truck."""
    return any(drone.state != "ON_TRUCK" for truck_drones in drones.values() for drone in truck_drones)


def check_required_files():
    """Return the list of missing scenario files (empty if all are present)."""
    required_files = {
        "smartoptix.sumocfg": "SUMO configuration file",
        "routes.rou.xml": "Routes file",
        "smartoptix.net.xml": "Network file",
    }
    missing = []
    print("\nChecking for required files...")
    for file, description in required_files.items():
        if os.path.exists(os.path.join(SUMO_DIR, file)):
            print(f"✅ Found: sumo/{file}")
        else:
            missing.append(file)
            print(f"❌ Missing: sumo/{file} ({description})")
    return missing


def initial_assignments(algorithm, depot_pos, seed=None):
    """Compute the truck -> deliveries assignment for the chosen algorithm."""
    if algorithm == 'Greedy':
        return OptimizationAlgorithms.greedy_assignment(TRUCK_IDS, OPTIMISED_DELIVERIES, depot_pos)
    if algorithm == 'Genetic':
        rng = random.Random(seed) if seed is not None else None
        return OptimizationAlgorithms.genetic_algorithm(TRUCK_IDS, OPTIMISED_DELIVERIES, depot_pos, rng=rng)
    if algorithm == 'Hungarian':
        return OptimizationAlgorithms.hungarian_algorithm(TRUCK_IDS, OPTIMISED_DELIVERIES, depot_pos)
    if algorithm == 'Dynamic':
        print("\n🔄 Dynamic re-routing will be applied during simulation...")
        return {truck: [] for truck in TRUCK_IDS}
    return deepcopy(MANUAL_ASSIGNMENT)


def run_simulation(algorithm="None", gui=True, use_3d_viz=False, seed=None, max_steps=None,
                   output_dir=DEFAULT_RESULTS_DIR, show=True):
    """Run one simulation and write its CSV, JSON summary and plot.

    Returns the summary dict (empty if nothing was delivered).
    """
    if traci is None:
        raise ImportError("SUMO's 'traci' package is missing: pip install -r requirements.txt")
    if seed is not None:
        random.seed(seed)
        np.random.seed(seed)

    run_metrics = PerformanceMetrics()
    run_metrics.algorithm_used = algorithm

    if check_required_files():
        print("\n❌ ERROR: Missing required files!")
        raise FileNotFoundError("SUMO scenario files are missing in simulation/sumo/")

    print("\n" + "=" * 60)
    print("Starting SUMO simulation...")
    print("=" * 60)
    cmd = [sumo_binary(gui), "-c", CONFIG_FILE]
    if not gui:
        cmd += ["--no-step-log", "true", "--no-warnings", "true"]
    traci.start(cmd)
    print("✅ SUMO started successfully!")

    depot_pos = OptimizationAlgorithms.get_edge_position(DEPOT)
    assignments = initial_assignments(algorithm, depot_pos, seed)

    viz_manager = None
    if use_3d_viz:
        from visualization_3d_plotly import Visualizer3DManager  # needs plotly

        print("\n⏳ Initializing 3D visualization...")
        viz_depot = depot_pos if depot_pos != (0, 0) else FALLBACK_DEPOT_POS
        print(f"📍 Depot position: {viz_depot}")
        viz_manager = Visualizer3DManager(depot_pos=viz_depot, update_rate=0.3,
                                          output_dir=output_dir)
        viz_manager.start()
        print("📦 Adding delivery locations...")
        for deliveries in assignments.values():
            for delivery in deliveries:
                delivery_pos = edge_position(delivery)
                if delivery_pos != (0, 0):
                    viz_manager.add_delivery(delivery_pos)

    # Create drones based on assignments
    print("\n" + "=" * 60)
    print("Initializing drones...")
    print("=" * 60)
    drones = {}
    assigned_edges = set()
    for truck_id, deliveries in assignments.items():
        drones[truck_id] = [Drone(f"{truck_id}_drone{i + 1}", truck_id, delivery, metrics_sink=run_metrics)
                            for i, delivery in enumerate(deliveries)]
        assigned_edges.update(deliveries)
        print(f"✅ {truck_id}: {len(deliveries)} drones assigned -> {deliveries}")
    print(f"\n✅ Created {sum(len(v) for v in drones.values())} drones for {len(drones)} trucks")

    print("\n" + "=" * 60)
    print("Running simulation...")
    print("=" * 60)

    step = 0
    delivered_set = set()
    last_truck_pos = {}  # trucks that finished their route stay parked here
    try:
        # Keep stepping while SUMO has vehicles or a drone is still in the air.
        while traci.simulation.getMinExpectedNumber() > 0 or drones_airborne(drones):
            if max_steps is not None and step >= max_steps:
                print(f"\n⏹️ Stopped after --max-steps={max_steps}")
                break
            traci.simulationStep()
            step += 1
            active_vehicles = set(traci.vehicle.getIDList())

            # Dynamic mode: assign pending deliveries to the trucks that are on the
            # road, by current position, within each truck's two-drone capacity.
            # (The original version never created any drone in this mode.)
            if algorithm == 'Dynamic' and (step == 1 or step % DYNAMIC_REROUTE_INTERVAL == 0):
                pending = [d for d in OPTIMISED_DELIVERIES if d not in assigned_edges]
                truck_positions = {}
                for truck_id in TRUCK_IDS:
                    if truck_id in active_vehicles:
                        try:
                            truck_positions[truck_id] = traci.vehicle.getPosition(truck_id)
                        except TraCIException:
                            pass
                if pending and truck_positions:
                    capacity = {t: DELIVERIES_PER_TRUCK - len(drones[t]) for t in truck_positions}
                    new_assignments = OptimizationAlgorithms.dynamic_rerouting(
                        list(truck_positions), pending, depot_pos, truck_positions,
                        delivered_set, capacity=capacity)
                    for truck_id, new_deliveries in new_assignments.items():
                        for delivery in new_deliveries:
                            drone = Drone(f"{truck_id}_drone{len(drones[truck_id]) + 1}",
                                          truck_id, delivery, metrics_sink=run_metrics)
                            drones[truck_id].append(drone)
                            assigned_edges.add(delivery)
                            print(f"🔄 Step {step}: {truck_id} takes {delivery}")
                            if viz_manager:
                                viz_manager.add_delivery(edge_position(delivery))

            # Update drones (and the 3D view)
            # A truck that has left the network is parked at its last position.
            # (The original loop stopped updating its drones, so a drone still in
            # flight when its truck finished never completed its delivery.)
            for truck_id, truck_drones in drones.items():
                if truck_id in active_vehicles:
                    try:
                        last_truck_pos[truck_id] = traci.vehicle.getPosition(truck_id)
                    except TraCIException:
                        pass
                truck_pos = last_truck_pos.get(truck_id)
                if truck_pos is None:
                    continue  # truck has not entered the network yet
                if viz_manager:
                    viz_manager.update_truck(truck_id, truck_pos)
                for drone in truck_drones:
                    drone.update(truck_pos, step)
                    if drone.delivered:
                        delivered_set.add(drone.delivery_edge)
                    if viz_manager:
                        viz_manager.update_drone(drone.id, drone.position, drone.state, truck_id)

            if step % 100 == 0:
                print(f"⏱️ Step: {step} | Active vehicles: {len(active_vehicles)}")

    except KeyboardInterrupt:
        print("\n\n⚠️ Simulation interrupted by user")
    finally:
        traci.close()
        if viz_manager:
            viz_manager.stop()

    print("\n" + "=" * 60)
    print(f"✅ Simulation complete after {step} steps!")
    print("=" * 60)

    run_metrics.print_summary()
    run_metrics.save_to_csv(f'simulation_results_{algorithm}.csv', output_dir)
    run_metrics.save_summary_json(f'summary_{algorithm}.json', output_dir,
                                  extra={'seed': seed, 'steps': step, 'sumo_gui': gui})
    run_metrics.plot_results(output_dir, show=show)

    print("\n" + "=" * 60)
    print(f"🎉 ALL DONE! Results are in {output_dir}")
    print("=" * 60)
    return run_metrics.summary()


def ask_interactive():
    """The original interactive menu: returns (algorithm, use_3d_viz)."""
    print("\n🎯 SELECT OPTIMIZATION ALGORITHM:")
    print("1. Greedy Nearest-Delivery Assignment (Fast, simple)")
    print("2. Genetic Algorithm (Evolutionary, multi-objective)")
    print("3. Dynamic Re-routing (Adaptive, real-time)")
    print("4. Hungarian Algorithm (Round-wise optimal assignment)")
    print("5. No Optimization (Original manual assignment)")
    algorithm = ALGORITHMS.get(input("\nEnter choice (1-5): ").strip(), 'None')
    print(f"\n✅ Selected: {algorithm}")

    print("\n🎨 Enable Real-Time 3D Visualization?")
    print("1. Yes - Show 3D animation (opens in your browser)")
    print("2. No - Console only (faster)")
    use_3d_viz = input("\nChoice (1-2): ").strip() == '1'
    return algorithm, use_3d_viz


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="SmartOptix truck-drone delivery simulation (SUMO, Tunis). "
                    "Without --algorithm, the interactive menu is shown.")
    parser.add_argument("-a", "--algorithm", type=str.lower,
                        choices=[name.lower() for name in ALGORITHMS.values()],
                        help="assignment strategy (none = original manual assignment)")
    parser.add_argument("--nogui", action="store_true",
                        help="run headless with 'sumo' instead of 'sumo-gui'")
    parser.add_argument("--3d", dest="viz3d", action="store_true",
                        help="open the live 3D view in the browser")
    parser.add_argument("--seed", type=int, default=None,
                        help="random seed (makes the genetic algorithm reproducible)")
    parser.add_argument("--max-steps", type=int, default=None,
                        help="stop after this many simulation steps")
    parser.add_argument("--output-dir", default=DEFAULT_RESULTS_DIR,
                        help="folder for the CSV, JSON summary and plot (default: results/latest)")
    parser.add_argument("--no-show", action="store_true",
                        help="save the plot without opening a window")
    return parser.parse_args(argv)


def main(argv=None):
    # Emoji output must not crash consoles that are not UTF-8 (e.g. redirected output on Windows).
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    args = parse_args(argv)
    print("=" * 60)
    print("SmartOptix - SUMO Truck-Drone Simulation with Optimization Algorithms")
    print("=" * 60)

    if args.algorithm is None:
        algorithm, use_3d_viz = ask_interactive()
    else:
        algorithm = next(name for name in ALGORITHMS.values() if name.lower() == args.algorithm)
        use_3d_viz = args.viz3d
        print(f"\n✅ Selected: {algorithm}")

    try:
        run_simulation(algorithm, gui=not args.nogui, use_3d_viz=use_3d_viz, seed=args.seed,
                       max_steps=args.max_steps, output_dir=args.output_dir, show=not args.no_show)
    except (FileNotFoundError, ImportError) as exc:
        print(f"\n❌ ERROR: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
