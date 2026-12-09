import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # simulation/
from visualization_3d_plotly import Visualizer3DManager
import time

print("Starting test visualization...")

# Create visualizer
viz = Visualizer3DManager(depot_pos=(1000, 1000), update_rate=1.0)
viz.start()

# Add test data
print("Adding deliveries...")
viz.add_delivery((1200, 1200))
viz.add_delivery((800, 800))
viz.add_delivery((1500, 900))

print("Adding trucks...")
viz.update_truck("truck1", (1000, 1050))
viz.update_truck("truck2", (1100, 950))

print("Adding drones...")
viz.update_drone("drone1", (1100, 1100), "FLYING_TO_DELIVERY", "truck1")
viz.update_drone("drone2", (900, 900), "RETURNING_TO_TRUCK", "truck2")

print("Visualization running for 10 seconds...")
print("Check your browser!")
time.sleep(10)

viz.stop()
print("Done!")