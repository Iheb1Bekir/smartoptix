"""
Live 3D view of the SmartOptix truck-drone simulation (Plotly).

The original version called ``fig.show()`` once. Plotly then opened a static
snapshot in the browser, and later updates never reached the page. This version
renders the figure to a local HTML file a few times per second. The page reloads
itself, so the browser follows the simulation. It needs no server and no
framework, and the final state stays on disk as ``live_3d_view.html``.
"""

import os
import threading
import time
import webbrowser
from collections import deque

import numpy as np
import plotly.graph_objects as go

# Altitudes used to draw drones by state (metres, for display only)
ALTITUDE = {"ON_TRUCK": 0, "FLYING_TO_DELIVERY": 50, "RETURNING_TO_TRUCK": 30}


class RealTime3DVisualizer:
    """Real-time 3D visualization using Plotly."""

    def __init__(self, depot_pos=(0, 0)):
        """Initialize 3D visualizer."""
        self.depot_pos = depot_pos

        # Data storage
        self.truck_positions = {}
        self.drone_positions = {}
        self.drone_states = {}
        self.delivery_locations = []
        self.drone_trails = {}
        self.max_trail_length = 50

        # Lock for thread-safe updates
        self.lock = threading.Lock()

        self.fig = go.Figure()
        self.fig.update_layout(
            title='SmartOptix - Real-Time Truck-Drone Delivery Simulation',
            scene=dict(
                xaxis_title='X Position (m)',
                yaxis_title='Y Position (m)',
                zaxis_title='Altitude (m)',
                camera=dict(eye=dict(x=1.5, y=1.5, z=1.2)),
                aspectmode='cube',
            ),
            showlegend=True,
            margin=dict(l=0, r=0, t=50, b=0),
        )

    def update_truck(self, truck_id, position):
        """Update truck position."""
        with self.lock:
            self.truck_positions[truck_id] = position

    def update_drone(self, drone_id, position, state, truck_id):
        """Update drone position and state."""
        with self.lock:
            self.drone_positions[drone_id] = position
            self.drone_states[drone_id] = state
            if drone_id not in self.drone_trails:
                self.drone_trails[drone_id] = deque(maxlen=self.max_trail_length)
            # Only add to trail when flying
            if state in ('FLYING_TO_DELIVERY', 'RETURNING_TO_TRUCK'):
                self.drone_trails[drone_id].append((position[0], position[1], ALTITUDE[state]))

    def add_delivery_location(self, position):
        """Add delivery location marker."""
        with self.lock:
            if position not in self.delivery_locations:
                self.delivery_locations.append(position)

    def _add_drone_group(self, drones, color, name):
        if not drones:
            return
        data = np.array([(x, y, z) for x, y, z, _ in drones])
        self.fig.add_trace(go.Scatter3d(
            x=data[:, 0], y=data[:, 1], z=data[:, 2],
            mode='markers+text',
            marker=dict(size=10, color=color, symbol='diamond'),
            text=[drone_id.split('_')[-1] for *_, drone_id in drones],
            textposition='top center',
            name=name,
        ))

    def render(self):
        """Rebuild the figure from the current state."""
        with self.lock:
            self.fig.data = []

            if self.depot_pos and self.depot_pos != (0, 0):
                self.fig.add_trace(go.Scatter3d(
                    x=[self.depot_pos[0]], y=[self.depot_pos[1]], z=[0],
                    mode='markers+text',
                    marker=dict(size=20, color='purple', symbol='square',
                                line=dict(color='black', width=2)),
                    text=['DEPOT'], textposition='top center', name='Depot',
                ))

            if self.delivery_locations:
                delivery_array = np.array(self.delivery_locations)
                self.fig.add_trace(go.Scatter3d(
                    x=delivery_array[:, 0], y=delivery_array[:, 1],
                    z=np.zeros(len(self.delivery_locations)),
                    mode='markers',
                    marker=dict(size=12, color='yellow', symbol='diamond',
                                line=dict(color='black', width=1)),
                    name='Delivery Points',
                ))

            if self.truck_positions:
                truck_array = np.array(list(self.truck_positions.values()))
                self.fig.add_trace(go.Scatter3d(
                    x=truck_array[:, 0], y=truck_array[:, 1], z=np.zeros(len(truck_array)),
                    mode='markers+text',
                    marker=dict(size=15, color='red', symbol='circle',
                                line=dict(color='black', width=2)),
                    text=[t.replace('truck', 'T') for t in self.truck_positions],
                    textposition='top center', name='Trucks',
                ))

            groups = {state: [] for state in ALTITUDE}
            for drone_id, position in self.drone_positions.items():
                state = self.drone_states.get(drone_id, 'ON_TRUCK')
                groups.setdefault(state, []).append(
                    (position[0], position[1], ALTITUDE.get(state, 0), drone_id))
            self._add_drone_group(groups['ON_TRUCK'], 'blue', 'Drones (On Truck)')
            self._add_drone_group(groups['FLYING_TO_DELIVERY'], 'green', 'Drones (Delivering)')
            self._add_drone_group(groups['RETURNING_TO_TRUCK'], 'orange', 'Drones (Returning)')

            for drone_id, trail_data in self.drone_trails.items():
                if len(trail_data) > 1:
                    trail = np.array(list(trail_data))
                    state = self.drone_states.get(drone_id, 'ON_TRUCK')
                    self.fig.add_trace(go.Scatter3d(
                        x=trail[:, 0], y=trail[:, 1], z=trail[:, 2],
                        mode='lines',
                        line=dict(color='green' if state == 'FLYING_TO_DELIVERY' else 'orange',
                                  width=3, dash='dash'),
                        name=f'Trail {drone_id}', showlegend=False, opacity=0.6,
                    ))

    def write_html(self, path, refresh_ms=None):
        """Write the current figure to ``path`` (atomically).

        With ``refresh_ms`` the page reloads itself, which turns the browser
        into a live view. ``plotly.min.js`` is written once next to the file.
        """
        post_script = f"setTimeout(function () {{ location.reload(); }}, {int(refresh_ms)});" \
            if refresh_ms else None
        tmp_path = path + ".tmp"
        with self.lock:
            self.fig.write_html(tmp_path, include_plotlyjs="directory", full_html=True,
                                post_script=post_script)
        os.replace(tmp_path, path)

    def show(self, path):
        """Open the live page in the default browser."""
        webbrowser.open("file://" + os.path.abspath(path))

    def close(self):
        """Nothing to release: the last frame stays on disk."""


class Visualizer3DManager:
    """Runs the visualizer in a background thread."""

    def __init__(self, depot_pos=(0, 0), update_rate=0.5, output_dir=None, open_browser=True):
        """Initialize manager."""
        self.visualizer = RealTime3DVisualizer(depot_pos)
        self.update_rate = update_rate
        self.output_dir = output_dir or os.path.dirname(os.path.abspath(__file__))
        self.html_path = os.path.join(self.output_dir, "live_3d_view.html")
        self.open_browser = open_browser
        self.running = False
        self.thread = None
        self.window_shown = False

    def start(self):
        """Start visualization thread."""
        os.makedirs(self.output_dir, exist_ok=True)
        self.running = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        print("✅ 3D Visualization started!")
        print(f"   🌐 Live view: {self.html_path}")
        print("   💡 Tip: drag to rotate, scroll to zoom, double-click to reset view!")

    def _run(self):
        """Render and refresh the HTML page until stopped."""
        refresh_ms = max(1000, int(self.update_rate * 1000))
        while self.running:
            try:
                self.visualizer.render()
                self.visualizer.write_html(self.html_path, refresh_ms=refresh_ms)
                if self.open_browser and not self.window_shown:
                    self.visualizer.show(self.html_path)
                    self.window_shown = True
                time.sleep(self.update_rate)
            except Exception as exc:  # keep the simulation alive if rendering fails
                print(f"⚠️ Visualization error: {exc}")
                break

    def stop(self):
        """Stop visualization and leave a static final frame on disk."""
        self.running = False
        if self.thread:
            self.thread.join(timeout=2.0)
        try:
            self.visualizer.render()
            self.visualizer.write_html(self.html_path)  # final frame, no auto-reload
        except Exception as exc:
            print(f"⚠️ Could not write the final 3D frame: {exc}")
        self.visualizer.close()
        print(f"✅ 3D Visualization stopped (final frame: {self.html_path})")

    def update_truck(self, truck_id, position):
        """Update truck position."""
        self.visualizer.update_truck(truck_id, position)

    def update_drone(self, drone_id, position, state, truck_id):
        """Update drone position."""
        self.visualizer.update_drone(drone_id, position, state, truck_id)

    def add_delivery(self, position):
        """Add delivery location."""
        self.visualizer.add_delivery_location(position)
