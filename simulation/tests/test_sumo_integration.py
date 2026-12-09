"""End-to-end runs of the SUMO scenario (headless). Skipped if SUMO is not installed."""

import json

import pytest

import dynamic_simulation as sim

try:
    sim.sumo_binary(gui=False)
    HAVE_SUMO = sim.traci is not None
except FileNotFoundError:
    HAVE_SUMO = False

pytestmark = pytest.mark.skipif(not HAVE_SUMO, reason="SUMO (eclipse-sumo) is not installed")


@pytest.mark.parametrize("algorithm", ["None", "Greedy", "Genetic", "Dynamic", "Hungarian"])
def test_every_algorithm_delivers_all_18_packages(algorithm, tmp_path):
    summary = sim.run_simulation(algorithm, gui=False, seed=42, output_dir=str(tmp_path), show=False)
    assert summary["deliveries"] == 18
    assert summary["unique_destinations"] == 18
    for name in (f"simulation_results_{algorithm}.csv", f"simulation_results_{algorithm}.png",
                 f"summary_{algorithm}.json"):
        assert (tmp_path / name).exists()
    with open(tmp_path / f"summary_{algorithm}.json") as f:
        assert json.load(f)["seed"] == 42


def test_max_steps_stops_early(tmp_path):
    summary = sim.run_simulation("Greedy", gui=False, max_steps=50, output_dir=str(tmp_path), show=False)
    assert summary == {}  # no drone can reach a delivery point within 50 steps
