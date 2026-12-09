import traci
from math import sqrt
import sys
import os
import time
import csv
import matplotlib.pyplot as plt
import numpy as np
import random
from scipy.optimize import linear_sum_assignment
from copy import deepcopy
from visualization_3d_plotly import Visualizer3DManager

# Get the directory where this script is located
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Depot and delivery edges
DEPOT = "11187684#7"

# ALL available delivery locations (20 total)
ALL_DELIVERIES = [
    "759689201#0", "210585024#1", "157849903#2", "210605519",
    "556381108#1", "11205349", "215486793#6", "215486793#3",
    "1353302428#1", "73538119#10", "-213546067#0", "423220347#1",
    "-11179939#0", "-11203462#3", "215795049#5", "44075507#1",
    "-11200298#1", "47528851#1", "1111960838#6", "215958382#9"
]

# Truck IDs
TRUCK_IDS = ["truck1", "truck2", "truck4", "truck5", "truck6", 
             "truck7", "truck8", "truck9", "truck10"]


# ============================================================================
# OPTIMIZATION ALGORITHMS
# ============================================================================

class OptimizationAlgorithms:  
    """Collection of assignment optimization algorithms."""
    
    @staticmethod
    def calculate_distance(pos1, pos2):
        """Calculate Euclidean distance between two positions."""
        return sqrt((pos1[0] - pos2[0])**2 + (pos1[1] - pos2[1])**2)
    
    @staticmethod
    def get_edge_position(edge):
        """Get position of an edge."""
        try:
            lane_id = edge + "_0"
            shape = traci.lane. getShape(lane_id)
            if len(shape) > 0:
                return shape[len(shape) // 2]
            return (0, 0)
        except:  
            return (0, 0)
    
    # ------------------------------------------------------------------------
    # 1. GREEDY NEAREST-DELIVERY ASSIGNMENT
    # ------------------------------------------------------------------------
    @staticmethod
    def greedy_assignment(trucks, deliveries, depot_pos):
        """
        Greedy algorithm:  Assign nearest deliveries to each truck.
        Each truck gets 2 deliveries.  
        """
        print("\n🔍 Running GREEDY NEAREST-DELIVERY ASSIGNMENT...")
        
        assignments = {truck: [] for truck in trucks}
        available_deliveries = deliveries. copy()
        
        # Get delivery positions
        delivery_positions = {d: OptimizationAlgorithms. get_edge_position(d) 
                            for d in deliveries}
        
        for truck in trucks:
            truck_deliveries = []
            current_pos = depot_pos
            
            # Assign 2 deliveries per truck
            for _ in range(2):
                if not available_deliveries:
                    break
                
                # Find nearest delivery
                nearest = min(available_deliveries, 
                            key=lambda d: OptimizationAlgorithms. calculate_distance(
                                current_pos, delivery_positions[d]))
                
                truck_deliveries.append(nearest)
                current_pos = delivery_positions[nearest]
                available_deliveries. remove(nearest)
            
            assignments[truck] = truck_deliveries
            
        print(f"✅ Greedy assignment complete:  {len([d for dl in assignments. values() for d in dl])} deliveries assigned")
        return assignments
    
    # ------------------------------------------------------------------------
    # 2. GENETIC ALGORITHM OPTIMIZATION
    # ------------------------------------------------------------------------
    @staticmethod
    def genetic_algorithm(trucks, deliveries, depot_pos, generations=50, population_size=20):
        """
        Genetic Algorithm: Evolve optimal truck-delivery pairings.
        Multi-objective:  minimize total distance and balance workload.
        """
        print("\n🧬 Running GENETIC ALGORITHM OPTIMIZATION...")
        
        delivery_positions = {d: OptimizationAlgorithms.get_edge_position(d) 
                            for d in deliveries}
        
        def create_individual():
            """Create random assignment."""
            shuffled = deliveries.copy()
            random. shuffle(shuffled)
            assignment = {}
            idx = 0
            for truck in trucks:
                assignment[truck] = shuffled[idx: idx+2] if idx < len(shuffled) else []
                idx += 2
            return assignment
        
        def fitness(individual):
            """Calculate fitness:  lower is better (total distance + imbalance penalty)."""
            total_distance = 0
            distances = []
            
            for truck, truck_deliveries in individual.items():
                if not truck_deliveries:
                    continue
                    
                # Calculate route distance:  depot -> delivery1 -> delivery2 -> depot
                route_dist = 0
                current_pos = depot_pos
                
                for delivery in truck_deliveries:
                    del_pos = delivery_positions[delivery]
                    route_dist += OptimizationAlgorithms. calculate_distance(current_pos, del_pos)
                    current_pos = del_pos
                
                # Return to depot
                route_dist += OptimizationAlgorithms.calculate_distance(current_pos, depot_pos)
                
                total_distance += route_dist
                distances.append(route_dist)
            
            # Penalize imbalance (some trucks have much longer routes)
            imbalance_penalty = np.std(distances) if distances else 0
            
            return total_distance + imbalance_penalty * 100
        
        def crossover(parent1, parent2):
            """Crossover two parents."""
            child = {}
            all_deliveries = []
            
            # Take some assignments from each parent
            for i, truck in enumerate(trucks):
                if random.random() < 0.5: 
                    child[truck] = parent1[truck]. copy()
                else:
                    child[truck] = parent2[truck].copy()
                all_deliveries.extend(child[truck])
            
            # Fix duplicates and missing deliveries
            assigned = set(all_deliveries)
            missing = set(deliveries) - assigned
            
            for truck in trucks:
                if len(child[truck]) < 2 and missing:
                    child[truck]. append(missing.pop())
            
            return child
        
        def mutate(individual, mutation_rate=0.2):
            """Mutate an individual."""
            if random.random() < mutation_rate:
                # Swap two random deliveries between trucks
                truck1, truck2 = random. sample(trucks, 2)
                if individual[truck1] and individual[truck2]:
                    idx1 = random.randint(0, len(individual[truck1])-1)
                    idx2 = random.randint(0, len(individual[truck2])-1)
                    individual[truck1][idx1], individual[truck2][idx2] = \
                        individual[truck2][idx2], individual[truck1][idx1]
            return individual
        
        # Initialize population
        population = [create_individual() for _ in range(population_size)]
        
        best_fitness = float('inf')
        best_individual = None
        
        # Evolution
        for gen in range(generations):
            # Evaluate fitness
            fitness_scores = [(individual, fitness(individual)) for individual in population]
            fitness_scores.sort(key=lambda x: x[1])
            
            # Track best
            if fitness_scores[0][1] < best_fitness: 
                best_fitness = fitness_scores[0][1]
                best_individual = deepcopy(fitness_scores[0][0])
            
            if gen % 10 == 0:
                print(f"  Generation {gen}: Best fitness = {best_fitness:.2f}")
            
            # Selection:  keep top 50%
            population = [ind for ind, _ in fitness_scores[:population_size//2]]
            
            # Crossover and mutation
            while len(population) < population_size:
                parent1, parent2 = random.sample(population[: 10], 2)
                child = crossover(parent1, parent2)
                child = mutate(child)
                population.append(child)
        
        print(f"✅ Genetic algorithm complete: Best fitness = {best_fitness:.2f}")
        return best_individual
    
    # ------------------------------------------------------------------------
    # 3. DYNAMIC RE-ROUTING
    # ------------------------------------------------------------------------
    @staticmethod
    def dynamic_rerouting(trucks, deliveries, depot_pos, truck_positions, delivered):
        """
        Dynamic re-routing:  Reassign undelivered packages based on current truck positions.
        Adapts to real-time conditions.
        """
        assignments = {truck: [] for truck in trucks}
        available_deliveries = [d for d in deliveries if d not in delivered]
        
        if not available_deliveries:
            return assignments
        
        delivery_positions = {d: OptimizationAlgorithms.get_edge_position(d) 
                            for d in available_deliveries}
        
        # For each delivery, assign to nearest truck
        for delivery in available_deliveries:
            del_pos = delivery_positions[delivery]
            
            # Find truck with shortest distance and capacity
            best_truck = None
            best_distance = float('inf')
            
            for truck in trucks:
                if len(assignments[truck]) >= 2:
                    continue  # Truck full
                
                truck_pos = truck_positions. get(truck, depot_pos)
                dist = OptimizationAlgorithms.calculate_distance(truck_pos, del_pos)
                
                if dist < best_distance:
                    best_distance = dist
                    best_truck = truck
            
            if best_truck:
                assignments[best_truck].append(delivery)
        
        return assignments
    
    # ------------------------------------------------------------------------
    # 4. HUNGARIAN ALGORITHM (Optimal Assignment)
    # ------------------------------------------------------------------------
    @staticmethod
    def hungarian_algorithm(trucks, deliveries, depot_pos):
        """
        Hungarian Algorithm: Optimal assignment problem solver.
        Guarantees minimum total cost.
        """
        print("\n🎯 Running HUNGARIAN ALGORITHM (Optimal Assignment)...")
        
        delivery_positions = {d: OptimizationAlgorithms.get_edge_position(d) 
                            for d in deliveries}
        
        # Solve assignment problem (each truck gets 2 deliveries)
        assignments = {truck: [] for truck in trucks}
        remaining_deliveries = deliveries.copy()
        
        # Run Hungarian algorithm twice (2 deliveries per truck)
        for iteration in range(2):
            if not remaining_deliveries:
                break
            
            # Create cost matrix for remaining deliveries
            n_deliveries = len(remaining_deliveries)
            n_trucks = len(trucks)
            
            cost_matrix = np.zeros((n_trucks, n_deliveries))
            
            for i, truck in enumerate(trucks):
                # Current position (depot or last delivery)
                if assignments[truck]:
                    current_pos = delivery_positions[assignments[truck][-1]]
                else:  
                    current_pos = depot_pos
                
                for j, delivery in enumerate(remaining_deliveries):
                    del_pos = delivery_positions[delivery]
                    cost_matrix[i, j] = OptimizationAlgorithms.calculate_distance(current_pos, del_pos)
            
            # Solve
            row_ind, col_ind = linear_sum_assignment(cost_matrix)
            
            # Assign
            assigned_in_iteration = []
            for truck_idx, delivery_idx in zip(row_ind, col_ind):
                if delivery_idx < len(remaining_deliveries):
                    truck = trucks[truck_idx]
                    delivery = remaining_deliveries[delivery_idx]
                    if len(assignments[truck]) < 2:
                        assignments[truck]. append(delivery)
                        assigned_in_iteration.append(delivery)
            
            # Remove assigned deliveries
            for delivery in assigned_in_iteration:  
                remaining_deliveries. remove(delivery)
        
        total_cost = sum(cost_matrix[row_ind[i], col_ind[i]] for i in range(len(row_ind)) if col_ind[i] < cost_matrix. shape[1])
        print(f"✅ Hungarian algorithm complete: Total cost = {total_cost:.2f}")
        
        return assignments


# ============================================================================
# PERFORMANCE METRICS
# ============================================================================
class PerformanceMetrics:   
    def __init__(self):
        self.delivery_times = []
        self.drone_paths = {}
        self.energy_consumption = []
        self.truck_distances = {}
        self.delivery_data = []
        self.start_time = 0
        self.algorithm_used = "None"
        
    def log_delivery(self, drone_id, truck_id, delivery_edge, delivery_time, energy_used, distance, timestamp):
        """Log a completed delivery."""
        self.delivery_data.append({
            'drone_id': drone_id,
            'truck_id': truck_id,
            'delivery_edge':  delivery_edge,
            'delivery_time': delivery_time,
            'energy_used': energy_used,
            'distance': distance,
            'timestamp': timestamp
        })
        
    def save_to_csv(self, filename='simulation_results.csv'):
        """Save metrics to CSV file."""
        if not self.delivery_data:
            print("⚠️ No delivery data to save")
            return
            
        filepath = os.path.join(SCRIPT_DIR, filename)
        with open(filepath, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=['drone_id', 'truck_id', 'delivery_edge', 
                                                     'delivery_time', 'energy_used', 'distance', 'timestamp'])
            writer.writeheader()
            writer.writerows(self.delivery_data)
        print(f"✅ Metrics saved to {filepath}")
        
    def plot_results(self):
        """Generate visualization plots."""
        if not self.delivery_data:
            print("⚠️ No data to visualize")
            return
            
        # Create figure with subplots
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
        axes[0, 1]. set_title('Energy Consumption Distribution')
        axes[0, 1].grid(True, alpha=0.3, axis='y')
        
        # Plot 3: Distance vs time
        distances = [d['distance'] for d in self.delivery_data]
        scatter = axes[1, 0]. scatter(distances, times, alpha=0.7, s=100, c=energies, 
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
        axes[1, 1]. set_title('Delivery Progress Over Time')
        axes[1, 1].grid(True, alpha=0.3)
        
        plt.tight_layout()
        filepath = os.path.join(SCRIPT_DIR, f'simulation_results_{self.algorithm_used}.png')
        plt.savefig(filepath, dpi=300, bbox_inches='tight')
        print(f"✅ Visualization saved to {filepath}")
        plt.show()
    
    def print_summary(self):
        """Print performance summary."""
        if not self.delivery_data:
            print("⚠️ No data to summarize")
            return
            
        print("\n" + "=" * 60)
        print(f"PERFORMANCE SUMMARY - {self.algorithm_used}")
        print("=" * 60)
        
        total_deliveries = len(self.delivery_data)
        avg_time = sum(d['delivery_time'] for d in self.delivery_data) / total_deliveries
        avg_energy = sum(d['energy_used'] for d in self.delivery_data) / total_deliveries
        avg_distance = sum(d['distance'] for d in self.delivery_data) / total_deliveries
        
        print(f"📦 Total Deliveries:           {total_deliveries}")
        print(f"⏱️ Average Delivery Time:      {avg_time:.2f} steps")
        print(f"🔋 Average Energy Used:        {avg_energy:.2f} units")
        print(f"📏 Average Distance:          {avg_distance:.2f} meters")
        print(f"⚡ Energy Efficiency:       {avg_distance/avg_energy:.2f} m/unit")
        
        # Per-truck statistics
        print("\n" + "-" * 60)
        print("PER-TRUCK STATISTICS")
        print("-" * 60)
        
        trucks = sorted(set(d['truck_id'] for d in self.delivery_data))
        for truck in trucks: 
            truck_data = [d for d in self.delivery_data if d['truck_id'] == truck]
            truck_avg_time = sum(d['delivery_time'] for d in truck_data) / len(truck_data)
            truck_avg_energy = sum(d['energy_used'] for d in truck_data) / len(truck_data)
            print(f"{truck: <10}:   {len(truck_data)} deliveries | "
                  f"avg time: {truck_avg_time: 6.2f}s | avg energy: {truck_avg_energy:5.2f}")
        
        print("=" * 60)

# ============================================================================
# DRONE CLASS
# ============================================================================

metrics = PerformanceMetrics()

class Drone:
    def __init__(self, id, truck_id, delivery_edge):
        self.id = id
        self.truck_id = truck_id
        self.delivery_edge = delivery_edge
        self.position = (0, 0)
        self.energy = 100
        self.initial_energy = 100
        self.state = "ON_TRUCK"
        self.delivery_target = None
        self.delivered = False
        self.launch_time = None
        self.delivery_time = None
        self.total_distance = 0
        self.path = []

    def get_edge_position(self, edge):
        """Get the (x, y) position of an edge's midpoint."""
        try:
            lane_id = edge + "_0"
            shape = traci.lane.getShape(lane_id)
            if len(shape) > 0:
                return shape[len(shape) // 2]
            return (0, 0)
        except traci.exceptions.TraCIException:
            return (0, 0)

    def distance_to(self, target_pos):
        """Calculate Euclidean distance to target."""
        return sqrt((self.position[0] - target_pos[0])**2 + (self.position[1] - target_pos[1])**2)

    def move_towards(self, target_pos, step_size=5):
        """Move drone towards target position."""
        dist = self.distance_to(target_pos)
        if dist > step_size:
            direction = ((target_pos[0] - self.position[0]) / dist, 
                         (target_pos[1] - self.position[1]) / dist)
            self.position = (self.position[0] + direction[0] * step_size,
                            self.position[1] + direction[1] * step_size)
            self.energy -= 0.1
            self.total_distance += step_size
        else:
            self.position = target_pos
            self.total_distance += dist
            self.energy -= 0.1 * (dist / step_size)
        
        self.path.append(self.position)

    def update(self, truck_pos, current_step):
        """Update drone state and position."""
        if self.state == "ON_TRUCK":  
            self.position = truck_pos
            if self.delivery_target is None and not self.delivered:
                self. delivery_target = self.get_edge_position(self.delivery_edge)
                if self.delivery_target != (0, 0) and self.energy >= 50:
                    self.state = "FLYING_TO_DELIVERY"
                    self.launch_time = current_step
                    print(f"[{self.id}] Launched to {self.delivery_edge}")
        
        elif self.state == "FLYING_TO_DELIVERY":  
            self.move_towards(self.delivery_target)
            if self.distance_to(self.delivery_target) < 10:
                self.delivery_time = current_step - self.launch_time
                print(f"[{self.id}] Delivered to {self.delivery_edge} in {self.delivery_time} steps")
                
                energy_used = self.initial_energy - self.energy
                metrics.log_delivery(
                    self.id, 
                    self.truck_id, 
                    self.delivery_edge,
                    self. delivery_time,
                    energy_used,
                    self. total_distance,
                    current_step
                )
                
                self.delivered = True
                self. state = "RETURNING_TO_TRUCK"
        
        elif self.state == "RETURNING_TO_TRUCK":  
            self.move_towards(truck_pos)
            if self. distance_to(truck_pos) < 10:
                print(f"[{self.id}] Returned to {self.truck_id}, recharging...")
                self.state = "ON_TRUCK"
                self. energy = 100


# ============================================================================
# MAIN SIMULATION
# ============================================================================

def main():
    print("=" * 60)
    print("SUMO Truck-Drone Simulation with Optimization Algorithms")
    print("=" * 60)
    
    # Choose algorithm
    print("\n🎯 SELECT OPTIMIZATION ALGORITHM:")
    print("1.  Greedy Nearest-Delivery Assignment (Fast, simple)")
    print("2. Genetic Algorithm (Evolutionary, multi-objective)")
    print("3. Dynamic Re-routing (Adaptive, real-time)")
    print("4. Hungarian Algorithm (Optimal, guaranteed minimum cost)")
    print("5. No Optimization (Original manual assignment)")
    
    choice = input("\nEnter choice (1-5): ").strip()
    
    algorithm_map = {
        '1': 'Greedy',
        '2': 'Genetic',
        '3': 'Dynamic',
        '4':  'Hungarian',
        '5': 'None'
    }
    
    algorithm = algorithm_map. get(choice, 'None')
    metrics. algorithm_used = algorithm
    
    print(f"\n✅ Selected:  {algorithm}")
    
    # ASK FOR 3D VISUALIZATION
    print("\n🎨 Enable Real-Time 3D Visualization? ")
    print("1. Yes - Show 3D animation")
    print("2. No - Console only (faster)")
    viz_choice = input("\nChoice (1-2): ").strip()
    
    use_3d_viz = (viz_choice == '1')
    viz_manager = None
    
    # Check for required files
    print("\nChecking for required files...")
    
    required_files = {
        "smartoptix.sumocfg": "SUMO configuration file",
        "routes.rou.xml": "Routes file",
        "smartoptix.net.xml": "Network file"
    }
    
    missing_files = []
    for file, description in required_files.items():
        file_path = os.path.join(SCRIPT_DIR, "sumo", file)
        if not os.path. exists(file_path):
            missing_files.append(file)
            print(f"❌ Missing: {file} ({description})")
        else:
            print(f"✅ Found: {file}")
    
    if missing_files:
        print(f"\n❌ ERROR: Missing required files!")
        sys.exit(1)
    
    # Initialize SUMO
    print("\n" + "=" * 60)
    print("Starting SUMO simulation...")
    print("=" * 60)
    
    config_path = os.path.join(SCRIPT_DIR, "sumo", "smartoptix.sumocfg")
    
    try:
        traci. start(["sumo-gui", "-c", config_path])
        print("✅ SUMO started successfully!")
    except Exception as e:
        print(f"\n❌ ERROR starting SUMO: {e}")
        sys.exit(1)
    
    # Get depot position
    depot_pos = OptimizationAlgorithms.get_edge_position(DEPOT)
    
    # Run optimization algorithm
    if algorithm == 'Greedy': 
        assignments = OptimizationAlgorithms.greedy_assignment(
            TRUCK_IDS, ALL_DELIVERIES[: 18], depot_pos)
    elif algorithm == 'Genetic':
        assignments = OptimizationAlgorithms.genetic_algorithm(
            TRUCK_IDS, ALL_DELIVERIES[:18], depot_pos)
    elif algorithm == 'Hungarian':
        assignments = OptimizationAlgorithms.hungarian_algorithm(
            TRUCK_IDS, ALL_DELIVERIES[: 18], depot_pos)
    elif algorithm == 'Dynamic':  
        # Dynamic will be applied during simulation
        assignments = {truck:  [] for truck in TRUCK_IDS}
        print("\n🔄 Dynamic re-routing will be applied during simulation...")
    else:
        # Original manual assignment
        assignments = {
            "truck1": ["759689201#0", "210585024#1"],
            "truck2": ["157849903#2", "210605519"],
            "truck4": ["215486793#6", "215486793#3"],
            "truck5": ["1353302428#1", "73538119#10"],
            "truck6": ["-213546067#0", "423220347#1"],
            "truck7": ["-11179939#0", "-11203462#3"],
            "truck8": ["215795049#5", "44075507#1"],
            "truck9": ["-11200298#1", "47528851#1"],
            "truck10": ["1111960838#6", "215958382#9"]
        }
    
    # START 3D VISUALIZATION
    if use_3d_viz:
        print("\n⏳ Initializing 3D visualization...")
        
        # Wait for SUMO to fully start
        time.sleep(1.0)
        
        # Get actual depot position from SUMO
        try:
            depot_pos = OptimizationAlgorithms.get_edge_position(DEPOT)
            if depot_pos == (0, 0):
                print("⚠️  Warning: Depot position is (0,0), using default")
                depot_pos = (2099, 1791)  # Use a default position from your network
        except:
            depot_pos = (2099, 1791)
        
        print(f"📍 Depot position: {depot_pos}")
        
        viz_manager = Visualizer3DManager(depot_pos=depot_pos, update_rate=0.3)
        viz_manager.start()
        
        # Add delivery locations to visualization
        print("📦 Adding delivery locations...")
        for deliveries in assignments.values():
            for delivery in deliveries:
                delivery_pos = OptimizationAlgorithms.get_edge_position(delivery)
                if delivery_pos != (0, 0):
                    viz_manager.add_delivery(delivery_pos)
                    print(f"  Added delivery at {delivery_pos}")
        
        # Give time for initial render
        time.sleep(1.0)
    
    # Create drones based on assignments
    print("\n" + "=" * 60)
    print("Initializing drones...")
    print("=" * 60)
    
    drones = {}
    for truck_id, deliveries in assignments.items():
        truck_drones = []
        for i, delivery in enumerate(deliveries):
            drone = Drone(f"{truck_id}_drone{i+1}", truck_id, delivery)
            truck_drones.append(drone)
        drones[truck_id] = truck_drones
        print(f"✅ {truck_id}:  {len(truck_drones)} drones assigned -> {deliveries}")
    
    total_drones = sum(len(v) for v in drones.values())
    print(f"\n✅ Created {total_drones} drones for {len(drones)} trucks")
    
    # Simulation loop
    print("\n" + "=" * 60)
    print("Running simulation...")
    print("=" * 60)
    
    step = 0
    delivered_set = set()
    
    try:
        while traci.simulation.getMinExpectedNumber() > 0:
            traci.simulationStep()
            step += 1
            
            active_vehicles = traci.vehicle.getIDList()
            
            # UPDATE 3D VISUALIZATION
            if use_3d_viz and viz_manager:
                # Update truck positions
                for truck_id in TRUCK_IDS:
                    if truck_id in active_vehicles:
                        try:
                            truck_pos = traci.vehicle.getPosition(truck_id)
                            viz_manager.update_truck(truck_id, truck_pos)
                            if step % 100 == 0:  # Print every 100 steps
                                print(f"🚚 {truck_id} at {truck_pos}")
                        except:
                            pass
                
                # Update drone positions
                for truck_id, truck_drones in drones.items():
                    for drone in truck_drones:
                        viz_manager.update_drone(
                            drone.id,
                            drone.position,
                            drone.state,
                            truck_id
                        )
            
            # Dynamic re-routing every 100 steps
            if algorithm == 'Dynamic' and step % 100 == 0:
                truck_positions = {}
                for truck_id in TRUCK_IDS:
                    if truck_id in active_vehicles: 
                        try:
                            truck_positions[truck_id] = traci.vehicle.getPosition(truck_id)
                        except: 
                            truck_positions[truck_id] = depot_pos
                
                new_assignments = OptimizationAlgorithms.dynamic_rerouting(
                    TRUCK_IDS, ALL_DELIVERIES[:18], depot_pos, truck_positions, delivered_set)
                
                # Update drone assignments
                for truck_id, new_deliveries in new_assignments.items():
                    current_drones = drones[truck_id]
                    for i, delivery in enumerate(new_deliveries):
                        if i < len(current_drones) and not current_drones[i].delivered:
                            current_drones[i].delivery_edge = delivery
            
            # Update drones
            for truck_id, truck_drones in drones.items():
                if truck_id in active_vehicles:  
                    try:
                        truck_pos = traci.vehicle.getPosition(truck_id)
                        for drone in truck_drones:  
                            drone.update(truck_pos, step)
                            if drone.delivered:
                                delivered_set.add(drone.delivery_edge)
                    except traci.exceptions.TraCIException:
                        pass
            
            if step % 100 == 0:
                print(f"⏱️ Step:  {step} | Active vehicles: {len(active_vehicles)}")
    
    except KeyboardInterrupt:  
        print("\n\n⚠️ Simulation interrupted by user")
    except Exception as e:
        print(f"\n❌ Error during simulation: {e}")
        import traceback
        traceback.print_exc()
    finally:
        traci.close()
        
        # STOP 3D VISUALIZATION
        if use_3d_viz and viz_manager:
            viz_manager.stop()
        
        print("\n" + "=" * 60)
        print("✅ Simulation complete!")
        print("=" * 60)
        
        # Generate metrics
        print("\n" + "=" * 60)
        print("GENERATING PERFORMANCE METRICS...")
        print("=" * 60)
        
        metrics.print_summary()
        metrics.save_to_csv(f'simulation_results_{algorithm}.csv')
        
        print("\n" + "=" * 60)
        print("GENERATING VISUALIZATIONS...")
        print("=" * 60)
        
        metrics.plot_results()
        
        print("\n" + "=" * 60)
        print("🎉 ALL DONE!  Check the generated files:")
        print(f"   📄 simulation_results_{algorithm}.csv")
        print(f"   📊 simulation_results_{algorithm}.png")
        print("=" * 60)


if __name__ == "__main__":  
    main()