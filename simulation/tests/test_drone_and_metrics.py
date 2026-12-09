"""Drone state machine, metrics, plots, CLI and 3D view (no SUMO needed)."""

import csv
import json
import os

import pytest

from dynamic_simulation import Drone, PerformanceMetrics, parse_args


def make_drone(target=(100.0, 0.0)):
    sink = PerformanceMetrics()
    drone = Drone("t1_drone1", "t1", "edgeA", metrics_sink=sink, position_lookup=lambda edge: target)
    return drone, sink


def test_drone_full_cycle_delivers_returns_and_recharges():
    drone, sink = make_drone()
    truck = (0.0, 0.0)
    drone.update(truck, 1)
    assert drone.state == "FLYING_TO_DELIVERY" and drone.launch_time == 1

    step = 1
    while drone.state == "FLYING_TO_DELIVERY":
        step += 1
        drone.update(truck, step)
    assert drone.delivered and drone.state == "RETURNING_TO_TRUCK"
    record = sink.delivery_data[0]
    assert record["delivery_edge"] == "edgeA"
    assert record["distance"] == pytest.approx(95.0)  # 5 m steps; arrival = closer than 10 m
    assert record["energy_used"] == pytest.approx(95.0 / Drone.STEP_SIZE * Drone.ENERGY_PER_STEP)

    while drone.state == "RETURNING_TO_TRUCK":
        step += 1
        drone.update(truck, step)
    assert drone.state == "ON_TRUCK" and drone.energy == Drone.MAX_ENERGY

    drone.update(truck, step + 1)  # a delivered drone does not take off again
    assert drone.state == "ON_TRUCK" and len(sink.delivery_data) == 1


def test_drone_does_not_launch_to_unknown_edge_or_with_low_energy():
    drone, _ = make_drone(target=(0, 0))  # (0, 0) means "edge not found"
    drone.update((5.0, 5.0), 1)
    assert drone.state == "ON_TRUCK"

    drone, _ = make_drone()
    drone.energy = Drone.LAUNCH_THRESHOLD - 1
    drone.update((0.0, 0.0), 1)
    assert drone.state == "ON_TRUCK"


def sample_metrics():
    m = PerformanceMetrics()
    m.algorithm_used = "Test"
    m.log_delivery("d1", "t1", "e1", 10, 2.0, 100.0, 11)
    m.log_delivery("d2", "t1", "e1", 30, 6.0, 300.0, 40)  # duplicate destination on purpose
    m.log_delivery("d3", "t2", "e2", 20, 4.0, 200.0, 25)
    return m


def test_summary_values():
    s = sample_metrics().summary()
    assert s["deliveries"] == 3 and s["unique_destinations"] == 2
    assert s["avg_delivery_time_steps"] == 20 and s["avg_distance_m"] == 200
    assert s["energy_efficiency_m_per_unit"] == 50 and s["last_delivery_step"] == 40
    assert PerformanceMetrics().summary() == {}


def test_csv_json_and_plot_outputs(tmp_path):
    m = sample_metrics()
    csv_path = m.save_to_csv("r.csv", str(tmp_path))
    with open(csv_path) as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 3 and rows[0]["drone_id"] == "d1"

    json_path = m.save_summary_json("s.json", str(tmp_path), extra={"seed": 1})
    with open(json_path) as f:
        assert json.load(f)["seed"] == 1

    png = m.plot_results(str(tmp_path), show=False)
    assert os.path.getsize(png) > 10_000


def test_cli_parsing():
    args = parse_args(["-a", "Hungarian", "--nogui", "--seed", "3", "--no-show"])
    assert args.algorithm == "hungarian" and args.nogui and args.seed == 3 and args.no_show
    assert parse_args([]).algorithm is None  # interactive menu
    with pytest.raises(SystemExit):
        parse_args(["-a", "magic"])


def test_3d_view_writes_a_refreshing_page(tmp_path):
    pytest.importorskip("plotly")
    from visualization_3d_plotly import RealTime3DVisualizer

    viz = RealTime3DVisualizer(depot_pos=(1000, 1000))
    viz.add_delivery_location((1200, 1200))
    viz.update_truck("truck1", (1000, 1050))
    viz.update_drone("truck1_drone1", (1100, 1100), "FLYING_TO_DELIVERY", "truck1")
    viz.update_drone("truck1_drone1", (1110, 1110), "FLYING_TO_DELIVERY", "truck1")
    viz.render()
    page = tmp_path / "live.html"
    viz.write_html(str(page), refresh_ms=1000)
    html = page.read_text(encoding="utf-8")
    assert "location.reload" in html and "plotly.min.js" in html
    assert (tmp_path / "plotly.min.js").exists()
    assert len(viz.fig.data) >= 4  # depot, deliveries, trucks, drones (+ trail)
