"""The ways of saying how many homes stand where. evaluate.py scores them, build_data.py uses the one that was chosen.

A unit is one postcode in one output area. Every method gives each unit a weight. The homes of a larger area, which are known, are then shared by weight.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

CENSUS = 202104
"""Postcodes that came into use from this month on are newer than the census of 21 March 2021."""


def homes_in_postcode(u: pd.DataFrame, new: float | np.ndarray) -> np.ndarray:
    """The tool's weight: households counted in the postcode in 2021, shared by address points. ``new`` is the weight of a point in a postcode newer than the census."""
    w = np.where(u.counted_2021.notna(), u.counted_2021.fillna(0) * u.points / u.postcode_points, 0.0)
    young = u.counted_2021.isna() & (u.since >= CENSUS)
    return np.where(young, new * u.points, w)


def shared(total: pd.Series, weight: np.ndarray, group: pd.Series) -> np.ndarray:
    """``total`` of each group, shared by weight. A group whose weights are all nought is left empty."""
    s = pd.Series(weight).groupby(group.to_numpy()).transform("sum").to_numpy()
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(s > 0, weight / s * group.map(total).to_numpy(), np.nan)


def halves(lads, seed: int = 2026, choosing: float = 0.4) -> set:
    """The councils used to choose on."""
    names = np.array(sorted(set(lads)))
    return set(np.random.default_rng(seed).permutation(names)[: round(choosing * len(names))])


def score(said: np.ndarray, count: np.ndarray) -> dict:
    e = 100 * (said / count - 1)
    e = e[np.isfinite(e)]
    return {"groups": int(len(e)), "middle": float(np.median(np.abs(e))), "worst_tenth": float(np.quantile(np.abs(e), 0.9)), "signed": float(np.mean(e)), "within_10": float(np.mean(np.abs(e) <= 10))}
