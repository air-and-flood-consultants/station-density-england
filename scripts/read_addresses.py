"""Read the address list of England (over 30 million points) and join the counts of homes to it.

    python scripts/read_addresses.py --raw <folder> [--only NE]

Writes to <folder>:
  units.parquet   one row for each postcode in each output area: address points, separate positions, homes counted in 2021, date of the postcode
  areas.parquet   one row for each LSOA: homes on the council tax list in March 2026, households in 2021
  points.parquet  every address point within 1,300 m of a station
Each region is kept in <folder>/regions once it is read.
"""

from __future__ import annotations

import argparse
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.csv as pc

REACH = 1300
WORDS = ["PCDS", "OA21CD", "LAD26CD", "RGN26CD", "LSOA21CD", "MSOA21CD", "RUC21IND"]
COLS = {"GRIDGB1E": pa.float64(), "GRIDGB1N": pa.float64(), **{c: pa.string() for c in WORDS}}
BLOCK = 1 << 25


def near(st: pd.DataFrame) -> np.ndarray:
    """A yes or no for each square of 100 m: is any of it within reach of a station?"""
    g = np.zeros((7000, 7000), bool)
    r = REACH // 100 + 1
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    ok = np.hypot(x, y) * 100 <= REACH + 71
    for e, n in zip(st.e // 100, st.n // 100):
        g[(n + y[ok]).astype(int), (e + x[ok]).astype(int)] = True
    return g


def region(job) -> str:
    raw, name = job
    tag, start = name[-6:-4], time.time()
    done = raw / f"regions/{tag}_units.parquet"
    if done.exists():
        return f"  {tag}: kept"
    g = near(pd.read_parquet(raw / "stations.parquet"))
    books = {c: {} for c in ("PCDS", "OA21CD")}
    e, n, pcd, oa, facts = [], [], [], [], {}
    with zipfile.ZipFile(raw / "addresses.zip").open(name) as h:
        head, left = h.readline().decode("utf-8-sig").strip().split(","), b""
        while block := h.read(BLOCK):  # pyarrow's own streaming hangs on a file inside a zip
            cut = block.rfind(b"\n") + 1
            left, block = block[cut:], left + block[:cut]
            b = pc.read_csv(pa.py_buffer(block), read_options=pc.ReadOptions(use_threads=False, column_names=head), convert_options=pc.ConvertOptions(include_columns=list(COLS), column_types=COLS)).combine_chunks()
            codes = {}
            for c, book in books.items():
                d = pa.concat_arrays(b.column(c).chunks).fill_null("").dictionary_encode()
                words = d.dictionary.to_pylist()
                codes[c] = np.array([book.setdefault(w, len(book)) for w in words], np.int32)[d.indices.to_numpy()]
            first = np.unique(codes["OA21CD"], return_index=True)[1]
            rows = b.select(["OA21CD", "LAD26CD", "RGN26CD", "LSOA21CD", "MSOA21CD", "RUC21IND"]).take(pa.array(first)).to_pydict()
            for k in zip(*rows.values()):
                facts.setdefault(k[0], k[1:])
            e.append(np.round(b.column("GRIDGB1E").fill_null(0).to_numpy()).astype(np.int32))
            n.append(np.round(b.column("GRIDGB1N").fill_null(0).to_numpy()).astype(np.int32))
            pcd.append(codes["PCDS"])
            oa.append(codes["OA21CD"])
    e, n, pcd, oa = (np.concatenate(x) for x in (e, n, pcd, oa))
    names = {c: np.array(list(book), dtype=object) for c, book in books.items()}
    english = np.array([str(x).startswith("E") for x in names["OA21CD"]])[oa]
    e, n, pcd, oa = e[english], n[english], pcd[english], oa[english]
    unit, at, points = np.unique(pcd.astype(np.int64) << 32 | oa, return_inverse=True, return_counts=True)
    spot = np.unique(np.column_stack([at, e.astype(np.int64) * 10_000_000 + n]).view([("a", np.int64), ("b", np.int64)]).ravel())["a"]
    u = pd.DataFrame({"postcode": names["PCDS"][unit >> 32], "oa": names["OA21CD"][unit & 0xFFFFFFFF], "points": points, "spots": np.bincount(spot, minlength=len(unit)), "e": np.bincount(at, e), "n": np.bincount(at, n)})
    f = pd.DataFrame.from_dict(facts, orient="index", columns=["lad", "rgn", "lsoa", "msoa", "ruc"])
    u = u.join(f, on="oa")
    k = g[np.clip(n // 100, 0, 6999), np.clip(e // 100, 0, 6999)]
    (raw / "regions").mkdir(exist_ok=True)
    pd.DataFrame({"e": e[k], "n": n[k], "unit": at[k].astype(np.int32)}).to_parquet(raw / f"regions/{tag}_points.parquet", index=False)
    u.to_parquet(done, index=False)
    return f"  {tag}: {len(e):,} address points, {k.sum():,} near a station, {time.time() - start:.0f} s"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", required=True, type=Path)
    ap.add_argument("--only", default="")
    o = ap.parse_args()
    raw = o.raw
    names = [n for n in zipfile.ZipFile(raw / "addresses.zip").namelist() if n.startswith("Data/") and n.endswith(".csv") and n[-6:-4] not in ("SC", "WA") and (not o.only or n[-6:-4] in o.only.split(","))]
    with ProcessPoolExecutor(2) as ex:
        for t in ex.map(region, [(raw, n) for n in names]):
            print(t, flush=True)
    if o.only:
        return
    parts, points, off = [], [], 0
    for t in sorted(n[-6:-4] for n in names):
        parts.append(pd.read_parquet(raw / f"regions/{t}_units.parquet"))
        points.append(pd.read_parquet(raw / f"regions/{t}_points.parquet").assign(unit=lambda d: d.unit + off))
        off += len(parts[-1])
    u, p = pd.concat(parts, ignore_index=True), pd.concat(points, ignore_index=True)
    # a unit that is in two regional files becomes one
    order = u.groupby(["postcode", "oa"], sort=True).ngroup().to_numpy()
    p["unit"] = order[p.unit.to_numpy()].astype(np.int32)
    u = u.assign(k=order).groupby("k").agg({"postcode": "first", "oa": "first", "points": "sum", "spots": "sum", "e": "sum", "n": "sum", **{c: "first" for c in ("lad", "rgn", "lsoa", "msoa", "ruc")}}).reset_index(drop=True)
    u["e"], u["n"] = u.e / u.points, u.n / u.points

    h = pd.read_csv(raw / "postcode_households.csv").set_index("Postcode")["Count"]
    h.index = h.index.str.replace(" ", "")
    code = u.postcode.str.replace(" ", "")
    u["postcode_points"] = u.groupby("postcode").points.transform("sum")
    u["counted_2021"] = code.map(h)  # of the whole postcode, empty where the census lists nobody
    z = zipfile.ZipFile(raw / "postcodes.zip")
    dates = pd.concat([pd.read_csv(z.open(n), usecols=["pcds", "dointr"], dtype=str) for n in z.namelist() if "multi_csv" in n and n.endswith(".csv")]).drop_duplicates("pcds").set_index("pcds").dointr
    u["since"] = pd.to_numeric(u.postcode.map(dates)).fillna(0).astype(int)

    c = pd.read_csv(zipfile.ZipFile(raw / "council_tax.zip").open("CTSOP_1_1/CTSOP1_1_2026_03_31.csv"), dtype=str, encoding="utf-8-sig")
    c = c[(c.geography == "LSOA") & c.ecode.str.startswith("E")]
    z = zipfile.ZipFile(raw / "area_households.zip")
    area = pd.read_csv(z.open("census2021-ts041-lsoa.csv")).iloc[:, 2:].set_axis(["lsoa", "households_2021"], axis=1)
    a = c.set_index("ecode").all_properties.pipe(pd.to_numeric, errors="coerce").rename("homes_2026").rename_axis("lsoa").reset_index().merge(area, how="left")
    a = a.merge(u.groupby("lsoa").agg(points=("points", "sum"), msoa=("msoa", "first"), lad=("lad", "first"), rgn=("rgn", "first"), ruc=("ruc", "first")).reset_index(), how="left")
    u["oa_2021"] = u.oa.map(pd.read_csv(z.open("census2021-ts041-oa.csv")).iloc[:, 2:].set_axis(["oa", "households_2021"], axis=1).set_index("oa").households_2021)

    print(f"{len(u):,} units, {u.points.sum():,} points; {h.index.isin(set(code)).mean():.3f} of the postcodes counted in England and Wales are in the list")
    print(f"households in listed postcodes {u[u.counted_2021.notna()].drop_duplicates('postcode').counted_2021.sum():,.0f}, in the output areas {u.drop_duplicates('oa').oa_2021.sum():,.0f}; units without an output area count {u.oa_2021.isna().sum()}")
    new = u.since >= 202104
    print(f"points in postcodes since April 2021: {u.points[new].sum():,}; of these in postcodes the census lists: {u.points[new & u.counted_2021.notna()].sum():,}; older postcodes without a count: {u.points[~new & u.counted_2021.isna()].sum():,}; no postcode: {u.points[u.postcode == ''].sum():,}")
    print("empty cells:", a.isna().sum().to_dict(), f"homes {a.homes_2026.sum():,.0f}, households {a.households_2021.sum():,.0f}")
    print(u.groupby("ruc").points.sum().to_dict())
    p.sort_values(["n", "e", "unit"]).to_parquet(raw / "points.parquet", index=False)
    u.to_parquet(raw / "units.parquet", index=False)
    a.to_parquet(raw / "areas.parquet", index=False)
    print(f"{len(p):,} points near stations")


if __name__ == "__main__":
    main()
