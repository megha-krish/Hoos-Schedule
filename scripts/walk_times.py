"""Build walk_times.csv from OpenStreetMap. Run on your own computer.

pip install osmnx scikit-learn
python scripts/walk_times.py data/real/buildings.csv data/real/walk_times.csv

buildings.csv columns: building,lat,lon  (names must match sections.csv exactly;
get coordinates by right-clicking the building's entrance in a map app).
"""
import csv
import sys
from itertools import combinations

import networkx as nx
import osmnx as ox

METERS_PER_MIN = 80   # about 3 mph; state this assumption in the paper


def main(src, dst):
    with open(src, newline="") as f:
        rows = list(csv.DictReader(f))
    lats = [float(r["lat"]) for r in rows]
    lons = [float(r["lon"]) for r in rows]
    center = (sum(lats) / len(lats), sum(lons) / len(lons))
    graph = ox.graph_from_point(center, dist=2500, network_type="walk")
    nodes = ox.distance.nearest_nodes(graph, X=lons, Y=lats)
    undirected = graph.to_undirected()
    with open(dst, "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["from", "to", "minutes"])
        for (a, na), (b, nb) in combinations(zip(rows, nodes), 2):
            meters = nx.shortest_path_length(undirected, na, nb, weight="length")
            out.writerow([a["building"], b["building"], round(meters / METERS_PER_MIN, 1)])
    print(f"wrote {dst}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
