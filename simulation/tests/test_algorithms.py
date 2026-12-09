"""Assignment algorithms, tested with injected positions (no SUMO needed)."""

import itertools
import random

import pytest

from dynamic_simulation import (
    DELIVERIES_PER_TRUCK,
    OptimizationAlgorithms as Opt,
    is_valid_partition,
)

DEPOT = (0.0, 0.0)
TRUCKS = [f"truck{i}" for i in range(1, 10)]                       # 9 trucks
DELIVERIES = [f"edge{i}" for i in range(18)]                       # 18 deliveries
POSITIONS = {d: ((i % 6) * 300.0 - 750.0, (i // 6) * 400.0 - 400.0) for i, d in enumerate(DELIVERIES)}


def route_cost(assignment):
    """Depot -> deliveries -> depot distance summed over all trucks."""
    total = 0.0
    for edges in assignment.values():
        current = DEPOT
        for edge in edges:
            total += Opt.calculate_distance(current, POSITIONS[edge])
            current = POSITIONS[edge]
        if edges:
            total += Opt.calculate_distance(current, DEPOT)
    return total


def test_is_valid_partition_detects_duplicates_and_missing():
    good = {"t1": ["a", "b"], "t2": ["c"]}
    assert is_valid_partition(good, ["a", "b", "c"])
    assert not is_valid_partition({"t1": ["a", "a"], "t2": ["c"]}, ["a", "b", "c"])
    assert not is_valid_partition({"t1": ["a", "b", "c"]}, ["a", "b", "c"])  # over capacity


def test_greedy_assigns_every_delivery_once():
    result = Opt.greedy_assignment(TRUCKS, DELIVERIES, DEPOT, positions=POSITIONS)
    assert is_valid_partition(result, DELIVERIES)
    first = min(DELIVERIES, key=lambda d: Opt.calculate_distance(DEPOT, POSITIONS[d]))
    assert result[TRUCKS[0]][0] == first  # first truck starts with the delivery nearest the depot


def test_hungarian_is_valid_and_first_round_is_optimal():
    result = Opt.hungarian_algorithm(TRUCKS, DELIVERIES, DEPOT, positions=POSITIONS)
    assert is_valid_partition(result, DELIVERIES)
    assert all(len(edges) == DELIVERIES_PER_TRUCK for edges in result.values())

    # On a small instance, the first round must match a brute-force optimum.
    trucks, deliveries = TRUCKS[:3], DELIVERIES[:6]
    small = Opt.hungarian_algorithm(trucks, deliveries, DEPOT, positions=POSITIONS)
    first_round = sum(Opt.calculate_distance(DEPOT, POSITIONS[small[t][0]]) for t in trucks)
    brute = min(sum(Opt.calculate_distance(DEPOT, POSITIONS[d]) for d in combo)
                for combo in itertools.permutations(deliveries, len(trucks)))
    assert first_round == pytest.approx(brute)


@pytest.mark.parametrize("seed", range(25))
def test_genetic_always_returns_a_valid_partition(seed):
    # Regression test: the original crossover duplicated and dropped deliveries
    # (the team's Genetic run delivered only 10 unique destinations out of 18).
    result = Opt.genetic_algorithm(TRUCKS, DELIVERIES, DEPOT, generations=15,
                                   positions=POSITIONS, rng=random.Random(seed))
    assert is_valid_partition(result, DELIVERIES)


def test_genetic_is_reproducible_with_a_seed():
    run = lambda: Opt.genetic_algorithm(TRUCKS, DELIVERIES, DEPOT, generations=20,
                                        positions=POSITIONS, rng=random.Random(7))
    assert run() == run()


def test_genetic_beats_the_average_random_assignment():
    rng = random.Random(3)
    result = Opt.genetic_algorithm(TRUCKS, DELIVERIES, DEPOT, generations=60,
                                   positions=POSITIONS, rng=random.Random(3))
    randoms = []
    for _ in range(50):
        shuffled = DELIVERIES[:]
        rng.shuffle(shuffled)
        randoms.append(route_cost({t: shuffled[2 * i:2 * i + 2] for i, t in enumerate(TRUCKS)}))
    assert route_cost(result) < sum(randoms) / len(randoms)


def test_dynamic_rerouting_respects_capacity_and_proximity():
    truck_positions = {"north": (0.0, 1000.0), "south": (0.0, -1000.0)}
    positions = {"n1": (10.0, 990.0), "n2": (-10.0, 980.0), "s1": (0.0, -995.0), "done": (0.0, 0.0)}
    result = Opt.dynamic_rerouting(["north", "south"], list(positions), (0.0, 0.0), truck_positions,
                                   delivered={"done"}, positions=positions,
                                   capacity={"north": 1, "south": 2})
    assert result["north"] == ["n1"]                  # capacity 1: nearest northern delivery only
    assert sorted(result["south"]) == ["n2", "s1"]    # overflow goes to the other truck
    assert "done" not in result["north"] + result["south"]
