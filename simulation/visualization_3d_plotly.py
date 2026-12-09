import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np
from collections import deque
import threading
import time

class RealTime3DVisualizer:
    """Real-time 3D visualization using Plotly."""
    
    def __init__(self, depot_pos=(0, 0)):
        """Initialize 3D visualizer."""
        self.depot_pos = depot_pos
        
        # Data storage
        self.truck_positions = {}
        self. drone_positions = {}
        self.drone_states = {}
        self.delivery_locations = []
        self.drone_trails = {}
        self.max_trail_length = 50
        
        # Lock for thread-safe updates
        self.lock = threading. Lock()
        
        # Create figure
        self.fig = go.Figure()
        
        # Configure layout
        self.fig.update_layout(
            title='Real-Time Truck-Drone Delivery Simulation',
            scene=dict(
                xaxis_title='X Position (m)',
                yaxis_title='Y Position (m)',
                zaxis_title='Altitude (m)',
                camera=dict(
                    eye=dict(x=1.5, y=1.5, z=1.2)
                ),
                aspectmode='cube'
            ),
            showlegend=True,
            width=1400,
            height=900,
            updatemenus=[{
                'type': 'buttons',
                'showactive': False,
                'buttons': [
                    {
                        'label': 'Play',
                        'method': 'animate',
                        'args': [None]
                    }
                ]
            }]
        )
        
    def update_truck(self, truck_id, position):
        """Update truck position."""
        with self.lock:
            self.truck_positions[truck_id] = position
    
    def update_drone(self, drone_id, position, state, truck_id):
        """Update drone position and state."""
        with self.lock:
            self.drone_positions[drone_id] = position
            self. drone_states[drone_id] = state
            
            # Update trail
            if drone_id not in self.drone_trails:
                self.drone_trails[drone_id] = deque(maxlen=self.max_trail_length)
            
            # Only add to trail when flying
            if state in ['FLYING_TO_DELIVERY', 'RETURNING_TO_TRUCK']:
                if state == 'FLYING_TO_DELIVERY': 
                    altitude = 50
                else:
                    altitude = 30
                self.drone_trails[drone_id].append((position[0], position[1], altitude))
    
    def add_delivery_location(self, position):
        """Add delivery location marker."""
        with self.lock:
            if position not in self. delivery_locations:
                self. delivery_locations.append(position)
    
    def render(self):
        """Render current frame."""
        with self.lock:
            # Clear existing data
            self.fig.data = []
            
            # Plot depot
            if self.depot_pos and self.depot_pos != (0, 0):
                self.fig.add_trace(go.Scatter3d(
                    x=[self.depot_pos[0]],
                    y=[self.depot_pos[1]],
                    z=[0],
                    mode='markers+text',
                    marker=dict(size=20, color='purple', symbol='square', 
                               line=dict(color='black', width=2)),
                    text=['DEPOT'],
                    textposition='top center',
                    name='Depot',
                    showlegend=True
                ))
            
            # Plot delivery locations
            if self. delivery_locations:
                delivery_array = np.array(self. delivery_locations)
                self. fig.add_trace(go. Scatter3d(
                    x=delivery_array[:, 0],
                    y=delivery_array[:, 1],
                    z=np.zeros(len(self.delivery_locations)),
                    mode='markers',
                    marker=dict(size=12, color='yellow', symbol='diamond',
                               line=dict(color='black', width=1)),
                    name='Delivery Points',
                    showlegend=True
                ))
            
            # Plot trucks
            if self.truck_positions:
                truck_array = np.array(list(self.truck_positions.values()))
                truck_labels = list(self.truck_positions.keys())
                
                self.fig.add_trace(go.Scatter3d(
                    x=truck_array[:, 0],
                    y=truck_array[:, 1],
                    z=np.zeros(len(truck_array)),
                    mode='markers+text',
                    marker=dict(size=15, color='red', symbol='circle',
                               line=dict(color='black', width=2)),
                    text=[t. replace('truck', 'T') for t in truck_labels],
                    textposition='top center',
                    name='Trucks',
                    showlegend=True
                ))
            
            # Plot drones by state
            drones_on_truck = []
            drones_delivering = []
            drones_returning = []
            
            for drone_id, position in self.drone_positions.items():
                state = self.drone_states.get(drone_id, 'ON_TRUCK')
                
                if state == 'ON_TRUCK':
                    altitude = 0
                    drones_on_truck.append((position[0], position[1], altitude, drone_id))
                elif state == 'FLYING_TO_DELIVERY':
                    altitude = 50
                    drones_delivering.append((position[0], position[1], altitude, drone_id))
                else:  # RETURNING_TO_TRUCK
                    altitude = 30
                    drones_returning.append((position[0], position[1], altitude, drone_id))
            
            # Plot drones on truck (blue)
            if drones_on_truck:
                data = np.array([(d[0], d[1], d[2]) for d in drones_on_truck])
                labels = [d[3]. split('_')[-1] for d in drones_on_truck]
                self.fig.add_trace(go.Scatter3d(
                    x=data[:, 0], y=data[:, 1], z=data[:, 2],
                    mode='markers+text',
                    marker=dict(size=10, color='blue', symbol='diamond'),
                    text=labels,
                    textposition='top center',
                    name='Drones (On Truck)',
                    showlegend=True
                ))
            
            # Plot drones delivering (green)
            if drones_delivering:
                data = np.array([(d[0], d[1], d[2]) for d in drones_delivering])
                labels = [d[3].split('_')[-1] for d in drones_delivering]
                self.fig.add_trace(go.Scatter3d(
                    x=data[:, 0], y=data[:, 1], z=data[:, 2],
                    mode='markers+text',
                    marker=dict(size=10, color='green', symbol='diamond'),
                    text=labels,
                    textposition='top center',
                    name='Drones (Delivering)',
                    showlegend=True
                ))
            
            # Plot drones returning (orange)
            if drones_returning:
                data = np.array([(d[0], d[1], d[2]) for d in drones_returning])
                labels = [d[3].split('_')[-1] for d in drones_returning]
                self.fig.add_trace(go.Scatter3d(
                    x=data[:, 0], y=data[:, 1], z=data[:, 2],
                    mode='markers+text',
                    marker=dict(size=10, color='orange', symbol='diamond'),
                    text=labels,
                    textposition='top center',
                    name='Drones (Returning)',
                    showlegend=True
                ))
            
            # Plot drone trails
            for drone_id, trail_data in self.drone_trails. items():
                if len(trail_data) > 1:
                    trail = np.array(list(trail_data))
                    state = self.drone_states.get(drone_id, 'ON_TRUCK')
                    color = 'green' if state == 'FLYING_TO_DELIVERY' else 'orange'
                    
                    self.fig.add_trace(go.Scatter3d(
                        x=trail[: , 0],
                        y=trail[:, 1],
                        z=trail[:, 2],
                        mode='lines',
                        line=dict(color=color, width=3, dash='dash'),
                        name=f'Trail {drone_id}',
                        showlegend=False,
                        opacity=0.6
                    ))
    
    def show(self):
        """Display the visualization window."""
        self.fig.show()
    
    def close(self):
        """Close visualization."""
        pass  # Plotly handles this automatically


class Visualizer3DManager: 
    """Manager for running visualization."""
    
    def __init__(self, depot_pos=(0, 0), update_rate=0.5):
        """Initialize manager."""
        self.visualizer = RealTime3DVisualizer(depot_pos)
        self.update_rate = update_rate
        self.running = False
        self.thread = None
        self.window_shown = False
        
    def start(self):
        """Start visualization thread."""
        self. running = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        print("✅ 3D Visualization started!")
        print("   💡 Tip:  Drag to rotate, scroll to zoom, double-click to reset view!")
    
    def _run(self):
        """Run visualization loop."""
        while self. running:
            try:
                self.visualizer. render()
                
                # Show window only once after first render
                if not self.window_shown:
                    self. visualizer.show()
                    self.window_shown = True
                
                time.sleep(self.update_rate)
            except Exception as e:
                print(f"⚠️ Visualization error: {e}")
                break
    
    def stop(self):
        """Stop visualization."""
        self.running = False
        if self.thread:
            self.thread.join(timeout=2.0)
        self.visualizer.close()
        print("✅ 3D Visualization stopped!")
    
    def update_truck(self, truck_id, position):
        """Update truck position."""
        self. visualizer.update_truck(truck_id, position)
    
    def update_drone(self, drone_id, position, state, truck_id):
        """Update drone position."""
        self.visualizer. update_drone(drone_id, position, state, truck_id)
    
    def add_delivery(self, position):
        """Add delivery location."""
        self. visualizer.add_delivery_location(position)