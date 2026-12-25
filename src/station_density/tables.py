"""Load the published tables."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd


@lru_cache(maxsize=1)
def folder() -> Path:
    here = Path(__file__).resolve()
    for d in (here.parent / "data", here.parents[2] / "data"):
        if (d / "blocks.npz").exists():
            return d
    raise FileNotFoundError("the data folder is missing; run scripts/build_data.py")


@lru_cache(maxsize=1)
def stations() -> pd.DataFrame:
    """Every railway, Underground, tram and light rail station in England with regular services in December 2026."""
    return pd.read_csv(folder() / "stations.csv.gz").fillna({"also": ""})


@lru_cache(maxsize=1)
def how_good() -> dict:
    """The errors found in the test and the widths of the ranges. Written by scripts/evaluate.py."""
    return json.loads((folder() / "how_good.json").read_text())


@lru_cache(maxsize=1)
def _blocks() -> dict:
    z = np.load(folder() / "blocks.npz")
    d = {k: z[k] for k in z.files}
    d["first"] = np.r_[0, np.cumsum(d["corners"].astype(np.int64))]
    d["list"] = np.r_[0, np.cumsum(d["many"].astype(np.int64))]
    return d


def outline(i: int) -> np.ndarray:
    """The corners of a block, in metres on the British National Grid. The last corner joins the first."""
    d = _blocks()
    a, b = d["first"][i], d["first"][i + 1]
    return d["start"][i].astype(float) + np.cumsum(np.column_stack([d["dx"][a:b], d["dy"][a:b]]).astype(np.int64), 0)


def blocks_of(station: int) -> pd.DataFrame:
    """The street blocks within 800 m of a station: homes, homes in new postcodes, and developed land in hectares on the three rules."""
    d = _blocks()
    i = d["of"][d["list"][station]:d["list"][station + 1]].astype(int)
    return pd.DataFrame({"homes": d["homes"][i] / 10, "new": d["new"][i] / 10, **{k: d[k][i] / 100 for k in ("dev", "tight", "loose")}, "cut": d["cut"][i]}, index=i)


def size(p: np.ndarray) -> float:
    """The area inside an outline, in square metres."""
    x, y = (p - p[0]).T
    return float(abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2)


def block_at(station: int, e: float, n: float) -> int | None:
    """The street block of a station's list that holds a point. Only outer outlines are kept, so a block inside another one is in both: the smallest wins."""
    d, best = _blocks(), None
    for i in d["of"][d["list"][station]:d["list"][station + 1]].astype(int):
        p = outline(i)
        if not (p[:, 0].min() <= e <= p[:, 0].max() and p[:, 1].min() <= n <= p[:, 1].max()):
            continue
        x, y = p.T
        x2, y2 = np.roll(x, -1), np.roll(y, -1)
        cross = (y > n) != (y2 > n)
        if (x[cross] + (n - y[cross]) * (x2[cross] - x[cross]) / (y2[cross] - y[cross]) > e).sum() % 2 and (best is None or size(p) < best[0]):
            best = (size(p), i)
    return None if best is None else int(best[1])


@lru_cache(maxsize=1)
def _postcodes() -> dict:
    z = np.load(folder() / "postcodes.npz")
    near = z["near"]
    return {"front": {k: i for i, k in enumerate(z["front"].tolist())}, "code": np.cumsum(z["step"].astype(np.int64)), "station": z["station"], "far": z["km"], "near": near, "at": np.cumsum(near) - 1, "dx": z["dx"], "dy": z["dy"]}


FULL = re.compile(r"([A-Z]{1,2}\d[A-Z\d]?)(\d)([A-Z])([A-Z])")


def postcode(text: str) -> dict | None:
    """The nearest station of a full postcode in England and, within 800 m of it, the middle of the postcode. None if there is no such postcode."""
    m, p = FULL.fullmatch(re.sub(r"\s", "", str(text)).upper()), _postcodes()
    if not m or m[1] not in p["front"]:
        return None
    want = p["front"][m[1]] * 6760 + int(m[2]) * 676 + (ord(m[3]) - 65) * 26 + ord(m[4]) - 65
    i = int(np.searchsorted(p["code"], want))
    if i >= len(p["code"]) or p["code"][i] != want:
        return None
    s = int(p["station"][i])
    if not p["near"][i]:
        return {"station": s, "metres": int(p["far"][i]) * 10}
    r, j = stations().loc[s], p["at"][i]
    return {"station": s, "e": float(r.e + p["dx"][j]), "n": float(r.n + p["dy"][j])}


@lru_cache(maxsize=1)
def _england() -> np.ndarray:
    return np.load(folder() / "england.npz")["england"]


def in_england(e: float, n: float) -> bool:
    """Whether a point is in England, to the nearest 250 m."""
    if not (np.isfinite(e) and np.isfinite(n)) or min(e, n) < 0:
        return False
    row, col = int(n // 250), int(e // 250)
    grid = _england()
    return row < grid.shape[0] and col < grid.shape[1] and bool(grid[row, col])
