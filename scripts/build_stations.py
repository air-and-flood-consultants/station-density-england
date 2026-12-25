"""Measure the homes, the developed land and the street blocks around every station.

    python scripts/build_stations.py --raw <folder> [--only "Bayford;Reading"]

Needs read_stations.py, read_addresses.py and read_map.py first. Writes <folder>/around.parquet (a row for each station) and <folder>/blocks.parquet (a row for each street block that touches a circle of 800 m).
"""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import shapely
from rasterio.features import rasterize
from rasterio.transform import from_origin

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from evaluate import NEW  # noqa: E402
from methods import CENSUS, homes_in_postcode, shared  # noqa: E402
from station_density.model import CELL, LOOSE, REACH, SMALLEST_BLOCK, TIGHT, developed, distance_to, street_blocks  # noqa: E402

HALF = 1200
"""Half the side of the window around a station, in metres. Blocks are cut at a circle of this radius, because the map and the address points were read up to 1,300 m from each station."""
RULES = {"dev": REACH, "tight": TIGHT, "loose": LOOSE}


def homes_by_point(raw: Path) -> pd.DataFrame:
    """Every address point near a station with the homes it stands for in March 2026."""
    u, a, p = (pd.read_parquet(raw / f"{f}.parquet") for f in ("units", "areas", "points"))
    w = homes_in_postcode(u, NEW)
    homes = shared(a.set_index("lsoa").homes_2026, w, u.lsoa)
    lost = a[~a.lsoa.isin(u.lsoa[np.isfinite(homes)])]
    print(f"homes placed {np.nansum(homes):,.0f} of {a.homes_2026.sum():,.0f}; LSOAs where nothing could be placed: {len(lost)}", flush=True)
    per = np.nan_to_num(homes / u.points)
    young = (u.counted_2021.isna() & (u.since >= CENSUS)).to_numpy()
    k = p.unit.to_numpy()
    lsoa = pd.factorize(u.lsoa)[0]
    return pd.DataFrame({"e": p.e, "n": p.n, "homes": per[k].astype("float32"), "young": young[k], "lsoa": lsoa[k].astype("int32"), "unit": k})


def station(job) -> tuple[dict, pd.DataFrame]:
    i, e, n, land, pts = job
    box = shapely.box(e - HALF, n - HALF, e + HALF, n + HALF)
    side = 2 * HALF // CELL
    t = from_origin(e - HALF, n + HALF, CELL, CELL)
    paint = lambda g, **k: rasterize([(x, 1) for x in g], out_shape=(side, side), transform=t, dtype="uint8", **k).astype(bool) if len(g) else np.zeros((side, side), bool)  # noqa: E731
    building = paint(land["building"], all_touched=True)
    shut = paint(np.concatenate([land["water"], land["green"]]))
    dev = {k: developed(building, shut, r) for k, r in RULES.items()}
    y, x = np.mgrid[0:side, 0:side]
    far = np.hypot((x + 0.5) * CELL - HALF, (y + 0.5) * CELL - HALF)
    h = pts["homes"]
    dist = np.hypot(pts["e"] - e, pts["n"] - n)
    row = {"station": i}
    for name, lo, hi in (("400", 0, 400), ("800", 400, 800)):
        ring, inside = (far > lo) & (far <= hi), (dist > lo) & (dist <= hi) if lo else dist <= hi
        row[f"homes_{name}"], row[f"young_{name}"] = h[inside].sum(), h[inside & pts["young"]].sum()
        for k in RULES:
            row[f"{k}_{name}"] = dev[k][ring].sum() * CELL * CELL / 1e4
        row[f"water_{name}"] = paint(land["water"])[ring].sum() * CELL * CELL / 1e4
    # homes at an address with no mapped building near it: they are counted, but they add no developed land
    c = dist <= 800
    at = (((n + HALF) - pts["n"][c]) // CELL).astype(int), ((pts["e"][c] - (e - HALF)) // CELL).astype(int)
    row["bare"] = h[c][distance_to(building)[at] > REACH].sum()
    for reach in (780, 820):  # how much the answer moves if the station's point is a little off
        row[f"homes_within_{reach}"] = h[dist <= reach].sum()
    # how much of the homes comes from LSOAs that the circle cuts through
    cut = pd.Series(h[dist <= 800]).groupby(pts["lsoa"][dist <= 800]).sum()
    row["lsoas"] = len(cut)

    lines = np.concatenate([land["road"], land["rail"], shapely.boundary(land["water"]) if len(land["water"]) else []])
    edge = shapely.buffer(shapely.Point(e, n), HALF, quad_segs=32)
    b = street_blocks(shapely.intersection(lines, edge), edge) if len(lines) else np.array([edge])
    size = shapely.area(b) / 1e4
    b = b[size > 0.02]
    ids = rasterize([(g, j + 1) for j, g in enumerate(b)], out_shape=(side, side), transform=t, dtype="int32")
    in_window = (np.abs(pts["e"] - e) < HALF) & (np.abs(pts["n"] - n) < HALF)
    col, r = ((pts["e"][in_window] - (e - HALF)) // CELL).astype(int), (((n + HALF) - pts["n"][in_window]) // CELL).astype(int)
    tree = shapely.STRtree(b)
    xy = shapely.points(pts["e"][in_window], pts["n"][in_window])
    q, at = tree.query(xy, predicate="intersects")
    first = np.unique(q, return_index=True)[1]
    of = np.full(in_window.sum(), -1)
    of[q[first]] = at[first]
    del col, r
    m = len(b)
    hw, ok = h[in_window], of >= 0
    homes = np.bincount(of[ok], hw[ok], m)
    near = ok & (dist[in_window] <= 800)
    out = pd.DataFrame({"station": i, "homes": homes, "homes_in_circle": np.bincount(of[near], hw[near], m), "young": np.bincount(of[ok], hw[ok] * pts["young"][in_window][ok], m), "wkb": shapely.to_wkb(shapely.set_precision(b, 1, mode="pointwise"))})
    for k in RULES:
        out[k] = np.bincount(ids[dev[k]], minlength=m + 1)[1:] * CELL * CELL / 1e4
    out["gross"] = shapely.area(b) / 1e4
    out["edge"] = shapely.intersects(b, shapely.boundary(edge))
    out["touches"] = shapely.distance(b, shapely.Point(e, n)) <= 800
    row["not_in_a_block"] = h[in_window][~ok & (dist[in_window] <= 800)].sum()
    return row, out[out.touches].drop(columns="touches")


def jobs(raw: Path, st: pd.DataFrame, pts: pd.DataFrame):
    """The map and the points of each station, one group of stations at a time so that little is in memory."""
    st = st.assign(gx=st.e // 20_000, gy=st.n // 20_000)
    order = np.argsort(pts.n.to_numpy(), kind="stable")
    pts = pts.iloc[order]
    pn = pts.n.to_numpy()
    held: dict[str, pd.DataFrame] = {}
    for (gx, gy), s in st.sort_values(["gy", "gx", "station"]).groupby(["gy", "gx"], sort=True):
        x0, x1, y0, y1 = s.e.min() - HALF, s.e.max() + HALF, s.n.min() - HALF, s.n.max() + HALF
        names = {letters(x, y) for x in (x0, x1) for y in (y0, y1)}
        held = {k: held[k] if k in held else load(raw, k) for k in sorted(names) if k in held or (raw / f"map/{k}.parquet").exists()}
        parts = [d[(d.x1 >= x0) & (d.x0 <= x1) & (d.y1 >= y0) & (d.y0 <= y1)] for d in held.values()]
        d = pd.concat(parts)
        geom = shapely.from_wkb(d.wkb.to_numpy())
        kinds = {k: geom[(d.kind == k).to_numpy()] for k in ("building", "road", "rail", "water", "green")}
        trees = {k: shapely.STRtree(v) for k, v in kinds.items()}
        a, b = np.searchsorted(pn, [y0 - 100, y1 + 100])
        near = pts.iloc[a:b]
        near = near[(near.e > x0 - 100) & (near.e < x1 + 100)]
        for r in s.itertuples():
            box = shapely.box(r.e - HALF, r.n - HALF, r.e + HALF, r.n + HALF)
            q = near[(np.abs(near.e - r.e) <= HALF) & (np.abs(near.n - r.n) <= HALF)]
            yield r.station, r.e, r.n, {k: kinds[k][np.sort(trees[k].query(box))] for k in kinds}, {c: q[c].to_numpy() for c in ("e", "n", "homes", "young", "lsoa")}


def letters(e, n):
    x, y = int(e // 100_000), int(n // 100_000)
    return {(0, 0): "S", (1, 0): "T", (0, 1): "N", (1, 1): "O"}[(x // 5, y // 5)] + "ABCDEFGHJKLMNOPQRSTUVWXYZ"[(4 - y % 5) * 5 + x % 5]


def load(raw: Path, name: str) -> pd.DataFrame:
    d = pd.read_parquet(raw / f"map/{name}.parquet")
    d = d[d.kind != "wood"].reset_index(drop=True)
    b = np.concatenate([shapely.bounds(shapely.from_wkb(d.wkb.to_numpy()[i:i + 200_000])) for i in range(0, len(d), 200_000)])
    return d.assign(x0=b[:, 0], y0=b[:, 1], x1=b[:, 2], y1=b[:, 3])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", required=True, type=Path)
    ap.add_argument("--only", default="")
    o = ap.parse_args()
    st = pd.read_parquet(o.raw / "stations.parquet").reset_index(drop=True)
    st["station"] = st.index
    if o.only:
        st = st[st.name.isin(o.only.split(";"))]
    pts = homes_by_point(o.raw)
    rows, blocks = [], []
    with ProcessPoolExecutor(2) as ex:
        todo, feed = [], jobs(o.raw, st, pts)
        for j in feed:
            todo.append(ex.submit(station, j))
            if len(todo) >= 12:
                r, b = todo.pop(0).result()
                rows.append(r)
                blocks.append(b)
                if len(rows) % 200 == 0:
                    print(f"  {len(rows)} of {len(st)} stations", flush=True)
        for f in todo:
            r, b = f.result()
            rows.append(r)
            blocks.append(b)
    r = st.merge(pd.DataFrame(rows), on="station").sort_values("station")
    b = pd.concat(blocks).sort_values(["station"], kind="stable")
    if o.only:
        r["whole"], r["land"] = (r.homes_400 + r.homes_800) / 201.06, (r.homes_400 + r.homes_800) / (r.dev_400 + r.dev_800)
        print(r.drop(columns=["code", "place"]).round(1).T.to_string())
        b["d"] = b.homes / b.dev
        print(b[(b.homes >= 5) & (b.dev > SMALLEST_BLOCK)].groupby("station").d.describe().round(1).to_string())
        return
    r.to_parquet(o.raw / "around.parquet", index=False)
    b.to_parquet(o.raw / "blocks.parquet", index=False, compression="zstd")
    print(f"{len(r)} stations, {len(b):,} blocks")


if __name__ == "__main__":
    main()
