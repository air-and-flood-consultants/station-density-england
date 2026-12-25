"""Scratch: try the tool."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import numpy as np
from scipy.spatial import cKDTree
from station_density import cli, tables
v = tables.stations()
for a in (["around", "Bayford"], ["at", "SG13 8PU"], ["at", "KT6 4PE"], ["at", "51.3926, -0.3037"], ["list", "East Hertfordshire"], ["around", "Victoria"], ["at", "CF10 1EP"], ["at", "LL13"], ["at", "TQ1 1AA"], ["around", "newport"]):
    print("\n>>>", a, flush=True)
    print("exit", cli.main(a), flush=True)
p = cKDTree(v[["e", "n"]].to_numpy()).query_pairs(200)
print(len(p), sorted(f"{v.label[i]} | {v.label[j]} | {np.hypot(v.e[i]-v.e[j], v.n[i]-v.n[j]):.0f}" for i, j in p))
print(v[v.council.isna() | v.region.isna()].label.tolist(), v.kind.value_counts().to_dict())
