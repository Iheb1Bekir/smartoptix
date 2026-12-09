"""
Regenerate the result figures used in the README and on the website.

    python simulation/tools/make_figures.py

Inputs (all in the repository):
  simulation/results/original-code-sumo-1.29/   CSVs from re-running the original code
  simulation/results/fixed-seed42/              CSVs + JSON summaries after the fixes
  simulation/sumo/                              network and truck routes (for the map)
Outputs: docs/images/results/*.png
"""

import csv
import glob
import json
import os
import sys
import xml.etree.ElementTree as ET

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.path.dirname(HERE)
ROOT = os.path.dirname(SIM)
OUT = os.path.join(ROOT, "docs", "images", "results")
sys.path.insert(0, SIM)

ALGORITHMS = ["None", "Greedy", "Hungarian", "Genetic", "Dynamic"]
LABELS = {"None": "Manual", "Greedy": "Greedy", "Hungarian": "Hungarian",
          "Genetic": "Genetic", "Dynamic": "Dynamic"}

# Reference palette (light mode): categorical slots 1-2, text inks, hairlines
SERIES_1, SERIES_2 = "#257de0", "#f47230"
TEXT, TEXT_2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": TEXT,
    "axes.edgecolor": AXIS, "axes.labelcolor": TEXT_2, "xtick.color": TEXT_2, "ytick.color": TEXT_2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.axisbelow": True, "figure.facecolor": "white", "axes.facecolor": "white",
})


def unique_destinations(csv_path):
    if not os.path.exists(csv_path):
        return 0  # the run produced no CSV because nothing was delivered
    with open(csv_path) as f:
        return len({row["delivery_edge"] for row in csv.DictReader(f)})


def label_bars(ax, bars, fmt="{:.0f}"):
    for bar in bars:
        ax.annotate(fmt.format(bar.get_height()), (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                    xytext=(0, 3), textcoords="offset points", ha="center", va="bottom",
                    fontsize=9, color=TEXT)


def coverage_figure():
    before = [unique_destinations(os.path.join(SIM, "results", "original-code-sumo-1.29",
                                               f"simulation_results_{a}.csv")) for a in ALGORITHMS]
    after = [unique_destinations(os.path.join(SIM, "results", "fixed-seed42",
                                              f"simulation_results_{a}.csv")) for a in ALGORITHMS]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    x = range(len(ALGORITHMS))
    w = 0.38
    b1 = ax.bar([i - w / 2 - 0.01 for i in x], before, w, color=SERIES_1, label="Original code")
    b2 = ax.bar([i + w / 2 + 0.01 for i in x], after, w, color=SERIES_2, label="After fixes")
    label_bars(ax, b1)
    label_bars(ax, b2)
    ax.set_xticks(list(x), [LABELS[a] for a in ALGORITHMS])
    ax.set_ylim(0, 21)
    ax.set_yticks([0, 6, 12, 18])
    ax.set_ylabel("Unique destinations served (of 18)")
    ax.set_title("Deliveries completed per assignment strategy (SUMO 1.29, same scenario)",
                 loc="left", fontsize=11, color=TEXT)
    ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(0, -0.12), ncol=2)
    fig.tight_layout()
    path = os.path.join(OUT, "delivery-coverage.png")
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def comparison_figure():
    summaries = {}
    for a in ALGORITHMS:
        with open(os.path.join(SIM, "results", "fixed-seed42", f"summary_{a}.json")) as f:
            summaries[a] = json.load(f)
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    panels = [
        ("total_drone_distance_m", 1 / 1000, "Total drone flight distance (km)", "{:.1f}"),
        ("last_delivery_step", 1, "Time of last delivery (simulated s)", "{:.0f}"),
    ]
    for ax, (key, scale, title, fmt) in zip(axes, panels):
        values = [summaries[a][key] * scale for a in ALGORITHMS]
        bars = ax.bar([LABELS[a] for a in ALGORITHMS], values, 0.6, color=SERIES_1)
        label_bars(ax, bars, fmt)
        ax.set_title(title, loc="left", fontsize=11, color=TEXT)
        ax.set_ylim(0, max(values) * 1.18)
        ax.tick_params(axis="x", labelsize=9)
    fig.text(0.01, 0.01, "After the fixes, seed 42, 18/18 deliveries in every run. Lower is better.",
             fontsize=8.5, color=TEXT_2)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    path = os.path.join(OUT, "algorithm-comparison.png")
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def network_map_figure():
    import sumolib  # noqa: E402  (only needed for the map)
    from dynamic_simulation import ALL_DELIVERIES, DEPOT  # noqa: E402

    net = sumolib.net.readNet(os.path.join(SIM, "sumo", "smartoptix.net.xml"))
    roads = [edge.getShape() for edge in net.getEdges() if not edge.isSpecial()]

    routes = []
    for vehicle in ET.parse(os.path.join(SIM, "sumo", "routes.rou.xml")).getroot().iter("vehicle"):
        route = vehicle.find("route")
        if route is not None and vehicle.get("type") == "truck":
            shape = []
            for edge_id in route.get("edges").split():
                if net.hasEdge(edge_id):
                    shape.extend(net.getEdge(edge_id).getShape())
            routes.append(shape)

    def midpoint(edge_id):
        lane = net.getEdge(edge_id).getLanes()[0].getShape()
        return lane[len(lane) // 2]

    deliveries = [midpoint(e) for e in ALL_DELIVERIES if net.hasEdge(e)]
    depot = midpoint(DEPOT)

    xs = [p[0] for r in routes for p in r] + [p[0] for p in deliveries]
    ys = [p[1] for r in routes for p in r] + [p[1] for p in deliveries]
    pad = 250
    fig, ax = plt.subplots(figsize=(8, 8))
    ax.add_collection(LineCollection(roads, colors=AXIS, linewidths=0.5, label="Road network (OSM, Tunis)"))
    ax.add_collection(LineCollection(routes, colors=SERIES_1, linewidths=1.6, alpha=0.55,
                                     label="Truck routes (9 trucks)"))
    ax.scatter([p[0] for p in deliveries], [p[1] for p in deliveries], s=46, color=SERIES_2,
               edgecolors="white", linewidths=1.2, zorder=3, label="Delivery points (20)")
    ax.scatter([depot[0]], [depot[1]], s=180, marker="s", color=TEXT, edgecolors="white",
               linewidths=1.5, zorder=4, label="Depot")
    ax.set_xlim(min(xs) - pad, max(xs) + pad)
    ax.set_ylim(min(ys) - pad, max(ys) + pad)
    ax.set_aspect("equal")
    ax.grid(False)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_title("SmartOptix scenario on the SUMO network of Tunis", loc="left", fontsize=12, color=TEXT)
    ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(0, 0), ncol=2, fontsize=9)
    fig.tight_layout()
    path = os.path.join(OUT, "tunis-network-map.png")
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for make in (coverage_figure, comparison_figure, network_map_figure):
        print("wrote", os.path.relpath(make(), ROOT))
