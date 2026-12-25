"""Download the open map of buildings, roads, water and woods, square by square, and keep what is near a station.

    python scripts/read_map.py --raw <folder> [--only TQ,SU]

Each square of 100 km is downloaded, read, and deleted again. A square that is done is kept as <folder>/map/<square>.parquet.
"""

from __future__ import annotations

import argparse
import shutil
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import pyogrio
import requests
import shapely

from read_addresses import near

LIST = "https://api.os.uk/downloads/v1/products/{}/downloads"
LAYERS = {"Building": "building", "Road": "road", "RailwayTrack": "rail", "SurfaceWater_Area": "water", "TidalWater": "water", "Woodland": "wood", "GreenspaceSite": "green"}
BATCH = 250_000


def keep(shp: Path, kind: str, g: np.ndarray) -> list[pd.DataFrame]:
    out, at = [], 0
    total = pyogrio.read_info(shp)["features"]
    while at < total:
        meta, _, geom, fields = pyogrio.raw.read(shp, skip_features=at, max_features=BATCH, columns=["function"] if kind == "green" else [])
        s = shapely.from_wkb(geom)
        b = np.nan_to_num(shapely.bounds(s))
        x0, y0, x1, y1 = (np.clip(b // 100, 0, 6999).astype(int)).T
        small = (x1 - x0 < 3) & (y1 - y0 < 3)
        ok = np.zeros(len(s), bool)
        ok[small] = g[y0[small], x0[small]] | g[y1[small], x1[small]] | g[y0[small], x1[small]] | g[y1[small], x0[small]]
        for i in np.flatnonzero(~small):
            ok[i] = g[y0[i]:y1[i] + 1, x0[i]:x1[i] + 1].any()
        s = shapely.set_precision(shapely.force_2d(s[ok]), 0.25, mode="pointwise")
        out.append(pd.DataFrame({"kind": kind, "sort": fields[0][ok] if kind == "green" else "", "wkb": shapely.to_wkb(s)}))
        at += BATCH
    return out


def square(job):
    raw, name, urls = job
    done, tmp = raw / f"map/{name}.parquet", raw / f"map/tmp_{name}"
    if done.exists():
        return f"{name}: kept"
    tmp.mkdir(parents=True, exist_ok=True)
    g, parts = near(pd.read_parquet(raw / "stations.parquet")), []
    for j, url in enumerate(urls):
        with requests.get(url, stream=True, timeout=300) as r:
            r.raise_for_status()
            with open(tmp / f"{j}.zip", "wb") as h:
                for block in r.iter_content(1 << 20):
                    h.write(block)
        z = zipfile.ZipFile(tmp / f"{j}.zip")
        for kind in LAYERS:
            mine = [n for n in z.namelist() if Path(n).stem == f"{name}_{kind}" and Path(n).suffix in (".shp", ".shx", ".dbf")]
            for n in mine:
                (tmp / Path(n).name).write_bytes(z.read(n))
            if mine:
                parts += keep(tmp / f"{name}_{kind}.shp", LAYERS[kind], g)
                for n in mine:
                    (tmp / Path(n).name).unlink()
    d = pd.concat(parts, ignore_index=True)
    d.to_parquet(done.with_suffix(".part"), compression="zstd", index=False)
    done.with_suffix(".part").replace(done)
    shutil.rmtree(tmp)
    return f"{name}: {d.kind.value_counts().to_dict()}, {done.stat().st_size / 1e6:.0f} MB"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", required=True, type=Path)
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    (a.raw / "map").mkdir(exist_ok=True)
    st = pd.read_parquet(a.raw / "stations.parquet")

    def of(e, n):
        """The letters of the national grid square of a position."""
        x, y = int(e // 100_000), int(n // 100_000)
        return {(0, 0): "S", (1, 0): "T", (0, 1): "N", (1, 1): "O"}[(x // 5, y // 5)] + "ABCDEFGHJKLMNOPQRSTUVWXYZ"[(4 - y % 5) * 5 + x % 5]

    names = {of(e + dx, n + dy) for e, n in zip(st.e, st.n) for dx in (-1300, 1300) for dy in (-1300, 1300)}
    offered = {p: {x["area"]: x for x in requests.get(LIST.format(p), timeout=60).json() if "Shape" in x["format"]} for p in ("OpenMapLocal", "OpenGreenspace")}
    jobs = [(a.raw, k, [offered[p][k]["url"] for p in offered if k in offered[p]]) for k in names if k in offered["OpenMapLocal"] and (not a.only or k in a.only.split(","))]
    jobs.sort(key=lambda j: -offered["OpenMapLocal"][j[1]]["size"])
    print(len(jobs), "squares, not offered:", sorted(names - set(offered["OpenMapLocal"])), flush=True)
    with ProcessPoolExecutor(2) as ex:
        for t in ex.map(square, jobs):
            print(t, flush=True)


if __name__ == "__main__":
    main()
