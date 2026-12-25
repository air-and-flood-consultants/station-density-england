"""Test the counts of homes against counts that were held back.

    python scripts/evaluate.py --raw <folder> [--choose]

No open count of 2026 is finer than the LSOA (about 700 homes), and the tool uses that count. So the test is one level up: every method is told the homes of the MSOA only (about 3,500 homes) and must say the LSOAs.
With --choose only the choosing councils are scored and nothing is written. Without it the test councils are scored too, and results/metrics.json, data/how_good.json and <folder>/tested.parquet are written.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from methods import CENSUS, halves, homes_in_postcode, score, shared

ROOT = Path(__file__).resolve().parents[1]
NEW = 1.0
"""Homes for each address point in a postcode newer than the census. On the choosing councils 0.6 to 1.1 did about equally well, so it is one home for each point."""
SEED = 2026
OTHER_NEW = (0, 0.6, 0.7, 0.8, 0.9, 1.1)
KINDS = ("London", "other towns and cities", "rural")


def kind(ruc: pd.Series, rgn: pd.Series) -> np.ndarray:
    return np.where(rgn == "E12000007", KINDS[0], np.where(ruc.str.startswith("U"), KINDS[1], KINDS[2]))


def features(u: pd.DataFrame, a: pd.DataFrame) -> pd.DataFrame:
    """What the trees see of a postcode. The homes in the MSOA are known to every method. Those of the LSOA are what is asked, so they are not here."""
    m = a.groupby("msoa")[["homes_2026", "points", "area"]].sum()
    lsoa = u.groupby("lsoa")
    return pd.DataFrame({"points": np.log(u.points), "whole": np.log(u.postcode_points), "stack": u.points / u.spots, "msoa_ratio": u.msoa.map(m.homes_2026 / m.points), "lsoa_stack": lsoa.points.transform("sum") / lsoa.spots.transform("sum"), "share": u.points / u.groupby("oa").points.transform("sum"),
                         "oa_units": u.groupby("oa").points.transform("size"), "crowd": np.log(u.lsoa.map(a.set_index("lsoa").eval("points / area"))), "urban": u.ruc.str.startswith("U").astype(int), "london": (u.rgn == "E12000007").astype(int)}).astype("float32")


def trees(x, y, w, seed=0):
    import xgboost

    m = xgboost.XGBRegressor(n_estimators=300, max_depth=6, learning_rate=0.08, subsample=0.7, colsample_bytree=0.8, min_child_weight=50, tree_method="hist", n_jobs=2, random_state=seed)
    return m.fit(x, y, sample_weight=w)


def tree_weights(u, a, choosing: np.ndarray) -> np.ndarray:
    """Homes for each address point, from trees that never saw the council: the choosing councils in two halves, the test councils from all choosing ones."""
    x = features(u, a)
    y = np.where(u.counted_2021.notna(), u.counted_2021 / u.postcode_points, 0.0).clip(0, 1.5)
    known = ((u.since < CENSUS) | u.counted_2021.notna()).to_numpy()
    half = u.lad.isin(halves(u.lad[choosing], SEED + 1, 0.5)).to_numpy()
    out = np.zeros(len(u))
    rng = np.random.default_rng(SEED)
    for train, to in ((choosing & half, choosing & ~half), (choosing & ~half, choosing & half), (choosing, ~choosing)):
        i = np.flatnonzero(train & known)
        i = rng.choice(i, min(len(i), 300_000), replace=False)
        out[to] = trees(x.iloc[i], y[i], u.points.to_numpy()[i]).predict(x.loc[to]).clip(0, 1.5)
    return out * u.points.to_numpy()


def rings(st: pd.DataFrame, a: pd.DataFrame) -> list[np.ndarray]:
    """For each station, the rows of the LSOAs whose middle is within 800 m, or of the one whose middle is nearest where there is none."""
    tree, at = cKDTree(a[["e", "n"]].to_numpy()), st[["e", "n"]].to_numpy()
    nearest = tree.query(at)[1]
    return [np.array(sorted(k) or [nearest[i]]) for i, k in enumerate(tree.query_ball_point(at, 800))]


def fit_widths(said, count, new=None, target=0.8):
    """A part for chance, a part that grows with the homes and a part that grows with the homes in new postcodes, so that 80% of the counts fall inside, in small and large places and in quiet and growing ones alike."""
    e2, best = (said - count) ** 2, None
    third = lambda v: np.argsort(np.argsort(v, kind="stable")) * 3 // len(v)  # noqa: E731
    size, grown = third(said), third(new / said) if new is not None else None
    for c in np.arange(0, 1.5, 0.05) if new is not None else [0.0]:
        for b in np.arange(0, 0.06 if new is not None else 0.6, 0.0025):
            fixed = (b * said) ** 2 + (0 if new is None else (c * new) ** 2)
            a = max(0.0, float(np.quantile((e2 - fixed) / said, target)))
            ok = e2 <= a * said + fixed
            parts = [ok[size == q].mean() for q in range(3)] + ([ok[grown == q].mean() for q in range(3)] if new is not None else [])
            gap = max(parts) - min(parts) + 5 * max(0, ok.mean() - target - 0.005)
            if best is None or gap < best[0]:
                best = (gap, a, float(b), float(c))
    return [round(best[1], 3), round(best[2], 4), round(best[3], 3)]


def inside(said, count, w, new=0.0) -> np.ndarray:
    return (said - count) ** 2 <= w[0] * said + (w[1] * said) ** 2 + (w[2] * new) ** 2


def spread_of(d: pd.DataFrame, methods, by: str, rounds=2000) -> dict:
    """The 95% range of the middle error, and of its difference with the tool, when the councils are drawn again and again."""
    rng, names = np.random.default_rng(SEED), d[by].unique()
    e = {m: 100 * np.abs(d[m] / d["count"] - 1).to_numpy() for m in methods}
    rows = [np.flatnonzero((d[by] == n).to_numpy()) for n in names]
    got = {m: [] for m in methods}
    for _ in range(rounds):
        i = np.concatenate([rows[j] for j in rng.integers(0, len(names), len(names))])
        for m in methods:
            got[m].append(np.median(e[m][i]))
    got = {m: np.array(v) for m, v in got.items()}
    q = lambda v: [float(x) for x in np.quantile(v, [0.025, 0.975])]  # noqa: E731
    return {m: {"middle_95pct": q(got[m]), "more_than_the_tool_95pct": q(got[m] - got["tool"])} for m in methods}


def cut_circles(u, st, raw: Path, counted, young) -> dict:
    """What the census by postcode is for. In 2021, told the households of each LSOA: how far apart are the homes in a real circle of 800 m when they are placed inside the LSOA by address points, and by the census count of each postcode?
    The second is taken as right, so this shows how much the choice matters. It is not a test of the tool."""
    right = np.where(counted, u.counted_2021.fillna(0) * u.points / u.postcode_points, 0.0)
    rough = shared(pd.Series(right).groupby(u.lsoa).sum(), np.where(young, 0, u.points), u.lsoa)
    p = pd.read_parquet(raw / "points.parquet", columns=["e", "n", "unit"])
    p = p.iloc[np.argsort(p.n.to_numpy(), kind="stable")]
    e, n, k = p.e.to_numpy(), p.n.to_numpy(), p.unit.to_numpy()
    a, b = ((np.nan_to_num(w) / u.points.to_numpy())[k] for w in (right, rough))
    got = []
    for s in st.itertuples():
        i, j = np.searchsorted(n, [s.n - 800, s.n + 801])
        near = np.hypot(e[i:j] - s.e, n[i:j] - s.n) <= 800
        got.append((a[i:j][near].sum(), b[i:j][near].sum()))
    d = pd.DataFrame(got, columns=["right", "rough"]).assign(kind=st.kind.to_numpy())
    d = d[d.right >= 100].assign(x=lambda d: 100 * np.abs(d.rough / d.right - 1))
    say = lambda q: {"circles": len(q), "middle": float(np.median(q.x)), "worst_tenth": float(np.quantile(q.x, 0.9))}  # noqa: E731
    return {"all": say(d), **{q: say(d[d.kind == q]) for q in KINDS}}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", required=True, type=Path)
    ap.add_argument("--choose", action="store_true")
    o = ap.parse_args()
    u, a = pd.read_parquet(o.raw / "units.parquet"), pd.read_parquet(o.raw / "areas.parquet")
    size = pd.read_parquet(o.raw / "oa_area.parquet").set_index("oa").area
    a["area"] = a.lsoa.map(u.drop_duplicates("oa").assign(area=lambda d: d.oa.map(size)).groupby("lsoa").area.sum())
    g = u.assign(E=u.e * u.points, N=u.n * u.points).groupby("lsoa")[["E", "N", "points"]].sum()
    a["e"], a["n"] = a.lsoa.map(g.E / g.points), a.lsoa.map(g.N / g.points)
    a["kind"] = kind(a.ruc, a.rgn)
    choose = halves(a.lad, SEED)
    in_choosing = u.lad.isin(choose).to_numpy()
    st = pd.read_parquet(o.raw / "stations.parquet").reset_index(drop=True)
    msoa = a.groupby("msoa").homes_2026.sum()
    by_lsoa = lambda w: a.lsoa.map(pd.Series(w).groupby(u.lsoa.to_numpy()).sum()).to_numpy()  # noqa: E731
    t = tree_weights(u, a, in_choosing)
    counted, young = u.counted_2021.notna().to_numpy(), (u.counted_2021.isna() & (u.since >= CENSUS)).to_numpy()
    weights = {"area": a.area.to_numpy(), "points": a.points.to_numpy(float), "census": a.households_2021.to_numpy(float), "plain": a.households_2021.to_numpy(float) + by_lsoa(np.where(young, NEW * u.points, 0)), "tool":by_lsoa(homes_in_postcode(u, NEW)), "tool_trees": by_lsoa(np.where(young, t, homes_in_postcode(u, 0))), "trees": by_lsoa(t), **{f"new_{x}": by_lsoa(homes_in_postcode(u, x)) for x in OTHER_NEW}}
    said = {k: shared(msoa, w, a.msoa) for k, w in weights.items()}
    new_homes = said["tool"] * by_lsoa(np.where(young, homes_in_postcode(u, NEW), 0)) / weights["tool"]
    count, homes_2021 = a.homes_2026.to_numpy(float), a.households_2021.to_numpy(float)
    groups = rings(st, a)
    of_msoa, many = a.msoa.to_numpy(), a.msoa.value_counts()

    def whole_msoa(k) -> float:
        """The share of a group's homes in MSOAs that lie in it whole. There every method was told the answer."""
        names, n = np.unique(of_msoa[k], return_counts=True)
        return float(count[k][np.isin(of_msoa[k], names[n == many[names].to_numpy()])].sum() / count[k].sum())

    ring = pd.DataFrame({"code": st.code, "count": [count[k].sum() for k in groups], "lsoas": [len(k) for k in groups], "kind": [a.kind.iloc[k].mode()[0] for k in groups], "lad": [a.lad.iloc[k].mode()[0] for k in groups], "same": [tuple(k) for k in groups], "mixed": [a.lad.iloc[k].isin(choose).nunique() > 1 for k in groups],
                         "rise": [count[k].sum() / homes_2021[k].sum() for k in groups], "new": [new_homes[k].sum() for k in groups], "known": [whole_msoa(k) for k in groups], **{m: [v[k].sum() for k in groups] for m, v in said.items()}})
    ring["choosing"] = ring.lad.isin(choose)
    every = ring
    ring = ring.drop_duplicates("same")
    twice, mixed = len(every) - len(ring), int(ring.mixed.sum())
    ring = ring[~ring.mixed]
    fast = ring.rise.quantile(0.75)
    print(f"{len(ring)} rings, {ring.choosing.sum()} to choose on; the same areas as another station {twice}, on both sides of the split {mixed}; homes in the middle ring {ring['count'].median():,.0f}", flush=True)

    # the finer test: told the households of an output area in 2021, say its postcodes
    old = (~young) & u.postcode.ne("").to_numpy()
    truth = np.where(counted, u.counted_2021.fillna(0) * u.points / u.postcode_points, 0.0)
    total = pd.Series(truth).groupby(u.oa).sum()
    small = {k: shared(total, np.where(old, w, 0), u.oa) for k, w in {"equal": np.ones(len(u)), "points": u.points.to_numpy(float), "spots": u.spots.to_numpy(float), "trees": t}.items()}
    whole = (u.points == u.postcode_points).to_numpy() & old & (truth >= 5) & np.isfinite(small["points"])

    def postcodes(part, widths=None):
        r, i, p = {}, part & whole, part & old
        for k, v in small.items():
            r[k] = {**score(v[i], truth[i]), "misplaced_in_100": float(50 * np.nansum(np.abs(v[p] - truth[p])) / truth[p].sum())}
        if widths:
            ok, s = inside(small["points"][i], truth[i], widths), small["points"][i]
            r["range"] = {"inside": float(ok.mean()), **{f"{lo} to {hi}" if hi < 1e6 else f"{lo} or more": float(ok[(s >= lo) & (s < hi + 1)].mean()) for lo, hi in ((0, 4), (5, 14), (15, 39), (40, 1e6))}}
        return r

    def table(d):
        return {k: score(d[k], d["count"]) for k in said}

    c = ring[ring.choosing]
    w_first, w_ring, i = fit_widths(c.tool.to_numpy(), c["count"].to_numpy()), fit_widths(c.tool.to_numpy(), c["count"].to_numpy(), c.new.to_numpy()), in_choosing & whole
    w_block = fit_widths(small["points"][i], truth[i])
    out = {"new_postcode_weight": NEW, "choosing_half": {"rings": len(c), "methods": table(c), "postcodes": postcodes(in_choosing)}}
    if o.choose:
        for k, v in out["choosing_half"]["methods"].items():
            print(f"  {k:<12}" + "  ".join(f"{q} {x:.2f}" for q, x in v.items()))
        print(json.dumps(out["choosing_half"]["postcodes"], indent=0), w_ring, w_block)
        return

    d = ring[~ring.choosing]
    place = a.kind.to_numpy()[cKDTree(a[["e", "n"]].to_numpy()).query(st[["e", "n"]].to_numpy())[1]]
    methods = [k for k in said if not k.startswith("new_")]
    part = lambda q: {"rings": len(q), "tool": score(q.tool, q["count"]), "points": score(q.points, q["count"]), "census": score(q.census, q["count"]), "plain": score(q.plain, q["count"]), "area": score(q.area, q["count"]), "inside": float(inside(q.tool, q["count"], w_ring, q.new).mean()), "inside_first_range": float(inside(q.tool, q["count"], w_first).mean())}  # noqa: E731
    err = lambda m: d.assign(x=np.abs(d[m] / d["count"] - 1)).groupby("lad").x.median()  # noqa: E731
    of = spread_of(d, methods, "lad")
    out |= {
        "stations": len(st), "rings_same_as_another": twice, "rings_left_out_on_both_sides": mixed, "homes_in_the_middle_ring": float(d["count"].median()), "homes_in_the_smallest_ring": float(d["count"].min()), "homes_in_the_smallest_hundredth_of_rings": float(d["count"].quantile(0.01)), "msoa_homes_middle": float(msoa.median()), "lsoa_homes_middle": float(np.median(count)),
        "homes_2026": float(count.sum()), "households_2021": float(homes_2021.sum()), "address_points": int(u.points.sum()), "points_in_new_postcodes": int(u.points[young].sum()), "homes_in_new_postcodes_share": float(np.nansum(shared(a.set_index("lsoa").homes_2026, homes_in_postcode(u, NEW), u.lsoa)[young]) / count.sum()),
        "test_half": {"councils": int(d.lad.nunique()), "rings": len(d), "methods": {k: {**score(d[k], d["count"]), **of.get(k, {})} for k in said}, "inside": float(inside(d.tool, d["count"], w_ring, d.new).mean()), "inside_first_range": float(inside(d.tool, d["count"], w_first).mean()),
                      "councils_better_than": {m: [int((err("tool") < err(m)).sum()), int((err("tool") > err(m)).sum())] for m in ("points", "census", "plain")}},
        "told_the_answer": {"share_of_homes": float(d.known.mean()), "groups_with_none": part(d[d.known == 0])}, "cut_circles": cut_circles(u, st.assign(kind=place), o.raw, counted, young),
        "by_kind": {k: part(d[d.kind == k]) for k in KINDS}, "by_areas": {n: part(d[(d.lsoas >= lo) & (d.lsoas <= hi)]) for n, lo, hi in (("1", 1, 1), ("2 or 3", 2, 3), ("4 or more", 4, 999))},
        "fastest_growing_quarter": {"homes_for_each_household_of_2021_at_least": float(fast), **part(d[d.rise >= fast])}, "the_other_three_quarters": part(d[d.rise < fast]),
        "postcodes_test_half": postcodes(~in_choosing, w_block), "widths": {"ring": w_ring, "first_ring": w_first, "block": [*w_block[:2], w_ring[2]]},  # new homes in a block: the part found for circles, not tested for blocks
    }
    # the same score with the councils divided in other ways: the widths are found again on each choosing part
    one, lads, other = every.drop_duplicates("same"), [set(a.lad.iloc[list(k)]) for k in every.drop_duplicates("same").same], []
    for seed in range(1, 21):
        c2 = halves(a.lad, seed)
        side = np.array([1 if x <= c2 else 0 if x.isdisjoint(c2) else -1 for x in lads])
        c1, d1 = one[side == 1], one[side == 0]
        w = fit_widths(c1.tool.to_numpy(), c1["count"].to_numpy(), c1.new.to_numpy())
        other.append({**{m: score(d1[m], d1["count"])["middle"] for m in methods}, "inside": float(inside(d1.tool, d1["count"], w, d1.new).mean())})
    out["other_divisions"] = {"count": len(other), **{k: {"lowest": min(x[k] for x in other), "highest": max(x[k] for x in other)} for k in other[0]}, "tool_better_than_census": sum(x["tool"] < x["census"] for x in other), "tool_better_than_points": sum(x["tool"] < x["points"] for x in other), "tool_better_than_plain": sum(x["tool"] < x["plain"] for x in other)}
    print(json.dumps({k: out[k] for k in ("other_divisions", "told_the_answer", "cut_circles")}, indent=0))
    (ROOT / "results").mkdir(exist_ok=True)
    f = ROOT / "results/metrics.json"
    before = json.loads(f.read_text()) if f.exists() else {}
    f.write_text(json.dumps({**{k: v for k, v in before.items() if k == "stations_now"}, **out}, indent=1) + "\n")
    q = out["test_half"]["methods"]["tool"]
    good = {"smallest": int(out["homes_in_the_smallest_ring"]), "rings": len(d), "councils": out["test_half"]["councils"], "middle": q["middle"], "worst_tenth": q["worst_tenth"], "inside": out["test_half"]["inside"], "points": out["test_half"]["methods"]["points"]["middle"], "census": out["test_half"]["methods"]["census"]["middle"], "plain": out["test_half"]["methods"]["plain"]["middle"],
            "by_kind": {k: {"rings": v["rings"], "middle": v["tool"]["middle"], "worst_tenth": v["tool"]["worst_tenth"], "inside": v["inside"]} for k, v in out["by_kind"].items()}, "widths": out["widths"]}
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data/how_good.json").write_text(json.dumps(good, indent=1) + "\n")
    every[["code", "count", "tool", "lsoas", "choosing", "mixed"]].to_parquet(o.raw / "tested.parquet", index=False)
    print("widths", out["widths"])
    for k, v in {"all": out["test_half"], **out["by_kind"], **out["by_areas"], "fastest": out["fastest_growing_quarter"], "others": out["the_other_three_quarters"]}.items():
        print(f"  {k:<24}inside {v['inside']:.3f}, with the first range {v['inside_first_range']:.3f}")
    print(json.dumps(out["postcodes_test_half"], indent=0))


if __name__ == "__main__":
    main()
