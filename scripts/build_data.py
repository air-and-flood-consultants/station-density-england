"""Make the small tables in data/ that the tool and the page use.

    python scripts/build_data.py --raw <folder>

Needs build_stations.py and evaluate.py first. Writes stations.csv.gz, blocks.npz, postcodes.npz and england.npz.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import geopandas
import numpy as np
import pandas as pd
import shapely
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from evaluate import kind  # noqa: E402
from station_density.model import FEWEST, MINIMUM, MINIMUM_FREQUENT, SMALLEST_BLOCK, circle_hectares, density, middle_home, share_below  # noqa: E402

SIMPLE = 3
"""Block outlines are simplified by up to this many metres."""


def places(raw: Path, r: pd.DataFrame) -> pd.DataFrame:
    """The council, region and kind of place of each station, from the nearest address, and how much of its circle is outside England."""
    u = pd.read_parquet(raw / "units.parquet", columns=["e", "n", "lad", "rgn", "ruc"])
    near = u.iloc[cKDTree(u[["e", "n"]].to_numpy()).query(r[["e", "n"]].to_numpy())[1]].reset_index(drop=True)
    lad = pd.read_csv(raw / "lad_names.csv").set_index("LAD26CD").LAD26NM
    rgn = pd.read_csv(raw / "rgn_names.csv").set_index("RGN26CD").RGN26NM
    r = r.reset_index(drop=True).assign(council=near.lad.map(lad), region=near.rgn.map(rgn), kind=kind(near.ruc, near.rgn))
    england = geopandas.read_file(raw / "england.geojson").set_crs(27700, allow_override=True).geometry.iloc[0]
    shapely.prepare(england)
    circle = shapely.buffer(shapely.points(r.e, r.n), 800, quad_segs=32)
    out = np.zeros(len(r))
    cut = ~shapely.contains_properly(england, circle)
    out[cut] = 1 - shapely.area(shapely.intersection(england, circle[cut])) / shapely.area(circle[cut])
    r["outside"] = np.where(out < 0.005, 0, out).round(3)
    r["lon"], r["lat"] = (np.round(v, 5) for v in Transformer.from_crs(27700, 4326, always_xy=True).transform(r.e, r.n))
    return r


def block_facts(b: pd.DataFrame) -> pd.DataFrame:
    """What the blocks say of each station. A home counts if it is in the circle. The density is that of its whole block."""
    rows = {}
    for s, g in b.groupby("station", sort=True):
        h, row = g.homes_in_circle.to_numpy(), {}
        for k, tail in (("dev", ""), ("tight", "_tight"), ("loose", "_loose")):
            d = np.where(g[k] >= SMALLEST_BLOCK, density(g.homes, g[k]), np.nan)
            row[f"middle{tail}"] = middle_home(d, h)
            for line in (MINIMUM, MINIMUM_FREQUENT):
                row[f"below_{line}{tail}"] = share_below(d, h, line)
            if not tail:
                row["lower_quarter"], row["upper_quarter"] = middle_home(d, h, 0.25), middle_home(d, h, 0.75)
        row["blocks"] = int(((g.homes_in_circle > 0) & (g.dev >= SMALLEST_BLOCK) & (g.homes >= FEWEST)).sum())
        rows[s] = row
    return pd.DataFrame.from_dict(rows, orient="index")


def save_blocks(b: pd.DataFrame, stations: int):
    """Each block once, with the list of blocks of each station. Blocks of neighbouring stations are the same shape unless a window cut them."""
    b = b[(b.homes_in_circle > 0) | (b.dev >= SMALLEST_BLOCK)].copy()
    b["key"] = shapely.to_wkb(shapely.normalize(shapely.from_wkb(b.wkb.to_numpy())))
    one = b.drop_duplicates("key").reset_index(drop=True)
    at = b.key.map(pd.Series(one.index, index=one.key)).to_numpy()
    s = shapely.simplify(shapely.from_wkb(one.wkb.to_numpy()), SIMPLE)
    ring = shapely.get_exterior_ring(s)
    xy, of = shapely.get_coordinates(ring, return_index=True)
    xy = np.round(xy).astype(np.int32)
    first = np.r_[True, of[1:] != of[:-1]]
    last = np.r_[first[1:], True]
    xy, of, first = xy[~last], of[~last], first[~last]  # the closing corner is the first one again
    step = np.diff(xy, axis=0, prepend=xy[:1])
    step[first] = 0
    if np.abs(step).max() > 32000:
        raise SystemExit("a step between two corners is too long to store")
    order = np.argsort(b.station.to_numpy(), kind="stable")
    np.savez_compressed(ROOT / "data/blocks.npz", start=xy[first], corners=np.bincount(of, minlength=len(one)).astype(np.uint16), dx=step[:, 0].astype(np.int16), dy=step[:, 1].astype(np.int16),
                        homes=np.round(one.homes * 10).astype(np.uint32), new=np.round(one.young * 10).astype(np.uint32), **{k: np.round(one[k] * 100).astype(np.uint32) for k in ("dev", "tight", "loose")}, cut=one.edge.to_numpy(),
                        of=at[order].astype(np.uint32), many=np.bincount(b.station, minlength=stations).astype(np.uint16))
    print(f"{len(one):,} blocks once, {len(b):,} with repeats, {len(xy):,} corners, {(ROOT / 'data/blocks.npz').stat().st_size / 1e6:.1f} MB")


def save_postcodes(raw: Path, r: pd.DataFrame):
    """Every postcode in use in England. Those within 800 m of a station also have their middle, in metres from the nearest station."""
    u = pd.read_parquet(raw / "units.parquet", columns=["postcode", "points", "e", "n"])
    u = u[u.postcode != ""]
    g = u.assign(e=u.e * u.points, n=u.n * u.points).groupby("postcode")[["e", "n", "points"]].sum()
    e, n = g.e / g.points, g.n / g.points
    p = g.index.str.extract(r"^([A-Z]{1,2}\d[A-Z\d]?) (\d)([A-Z])([A-Z])$")
    if p.isna().any().any():
        raise SystemExit("a postcode does not read as one")
    front = sorted(p[0].unique())
    code = p[0].map({f: i for i, f in enumerate(front)}).to_numpy() * 6760 + p[1].astype(int).to_numpy() * 676 + (p[2].map(ord).to_numpy() - 65) * 26 + p[3].map(ord).to_numpy() - 65
    i = np.argsort(code)
    code, e, n = code[i], e.to_numpy()[i], n.to_numpy()[i]
    d, s = cKDTree(r[["e", "n"]].to_numpy()).query(np.column_stack([e, n]))
    near = d <= 800
    np.savez_compressed(ROOT / "data/postcodes.npz", front=np.array(front), step=np.diff(code, prepend=0).astype(np.uint32), station=s.astype(np.uint16), km=np.round(np.minimum(d, 65000) / 10).astype(np.uint16),
                        near=near, dx=np.round(e - r.e.to_numpy()[s])[near].astype(np.int16), dy=np.round(n - r.n.to_numpy()[s])[near].astype(np.int16))
    print(f"{len(code):,} postcodes, {near.mean():.0%} within 800 m of a station, {(ROOT / 'data/postcodes.npz').stat().st_size / 1e6:.1f} MB")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", required=True, type=Path)
    raw = ap.parse_args().raw
    (ROOT / "data").mkdir(exist_ok=True)
    r, b = pd.read_parquet(raw / "around.parquet"), pd.read_parquet(raw / "blocks.parquet")
    r = places(raw, r).join(block_facts(b), on="station")
    t = pd.read_parquet(raw / "tested.parquet").set_index("code")
    r["test_said"], r["test_count"], r["test_areas"] = r.code.map(t.tool).round().astype(int), r.code.map(t["count"]).astype(int), r.code.map(t.lsoas)
    r["test_half"] = np.where(r.code.map(t.mixed), "both", np.where(r.code.map(t.choosing), "choosing", "test"))
    twin = (r["name"] + "|" + r.council).duplicated(keep=False)
    r["label"] = r["name"] + np.where(twin, " (" + r.networks + ")", "") + ", " + r.council
    if r.label.duplicated().any():
        raise SystemExit(f"two stations have the same label: {r.label[r.label.duplicated(keep=False)].tolist()}")
    ring = [f"{k}_{q}" for q in ("400", "800") for k in ("homes", "young", "dev", "tight", "loose", "water")]
    share = [c for c in r if c.startswith("below_")]
    ring.append("bare")  # homes in the circle at an address with no mapped building near it
    r[ring] = r[ring].astype(float).round(1)
    r[share] = r[share].round(3)
    mid = ["middle", "middle_tight", "middle_loose", "lower_quarter", "upper_quarter"]
    r[mid] = r[mid].round(1)
    r = r.sort_values("station").assign(also=lambda d: d.code.map(pd.read_parquet(raw / "stations.parquet").set_index("code").also))
    r[["code", "name", "also", "label", "networks", "council", "region", "kind", "e", "n", "lat", "lon", "outside", *ring, *mid, *share, "blocks", "test_said", "test_count", "test_areas", "test_half"]].to_csv(ROOT / "data/stations.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    save_blocks(b, len(r))
    save_postcodes(raw, r)
    england = geopandas.read_file(raw / "england.geojson").set_crs(27700, allow_override=True).geometry.iloc[0]
    grid = rasterize([(england, 1)], out_shape=(2640, 2640), transform=from_origin(0, 660_000, 250, 250), dtype="uint8", all_touched=True)[::-1].astype(bool)
    np.savez_compressed(ROOT / "data/england.npz", england=grid)

    # the numbers the README gives
    homes, dev = r.homes_400 + r.homes_800, r.dev_400 + r.dev_800
    r["whole"], r["land"] = homes / circle_hectares(800), density(homes, dev)
    r["land_tight"], r["land_loose"] = density(homes, r.tight_400 + r.tight_800), density(homes, r.loose_400 + r.loose_800)
    some = r[homes >= 100]
    q = lambda v: {str(p): float(np.quantile(v, p)) for p in (0.1, 0.25, 0.5, 0.75, 0.9)}  # noqa: E731
    pack = lambda d: {"stations": len(d), "whole_circle": q(d.whole), "developed_land": q(d.land), "developed_below_35": float((d.land < 35).mean()), "developed_below_35_tight": float((d.land_tight < 35).mean()), "developed_below_35_loose": float((d.land_loose < 35).mean()), "developed_below_45": float((d.land < 45).mean()),  # noqa: E731
                      "middle_home": q(d.middle), "middle_home_below_35": float((d.middle < 35).mean()), "homes_in_blocks_below_35": float(np.average(d.below_35, weights=d.homes_400 + d.homes_800))}
    m = json.loads((ROOT / "results/metrics.json").read_text())
    m["stations_now"] = {"stations": len(r), "under_100_homes": int((homes < 100).sum()), "all": pack(some), "by_kind": {k: pack(some[some.kind == k]) for k in ("London", "other towns and cities", "rural")}, "outside_england": int((r.outside > 0).sum()),
                         "inner_ring": {"denser_than_outer": int((density(some.homes_400, some.dev_400) > density(some.homes_800, some.dev_800)).sum())}}
    from station_density import tool  # reads the tables written above

    spans = [tool._part(r.loc[i], ("400", "800"))["range"] for i in some.index]
    m["stations_now"]["range_against_35"] = {"all_of_it_below": sum(hi < MINIMUM for _, hi in spans), "crosses": sum(lo < MINIMUM <= hi for lo, hi in spans), "all_of_it_at_or_above": sum(lo >= MINIMUM for lo, _ in spans)}
    below = lambda k: density(some.homes_400 + some.homes_800, some[f"{k}_400"] + some[f"{k}_800"]) < MINIMUM  # noqa: E731
    m["stations_now"]["land_rule_decides_the_side_of_35"] = int((below("tight") != below("loose")).sum())
    wide = some[["below_35", "below_35_tight", "below_35_loose"]]
    wide = (wide.max(axis=1) - wide.min(axis=1)).round(3)
    m["stations_now"]["share_below_35_range"] = {"wider_than_20_points": int((wide > 0.2).sum()), "wider_than_40_points": int((wide > 0.4).sum())}
    bare = some.bare / (some.homes_400 + some.homes_800)
    m["stations_now"]["homes_with_no_mapped_building"] = {"middle_share": float(bare.median()), "highest_share": float(bare.max()), "stations_warned": int((bare > tool.MANY_BARE).sum())}
    # two entries close together, such as a railway station and the tram stop outside it under another name
    pairs = cKDTree(some[["e", "n"]].to_numpy()).query_pairs(150, output_type="ndarray")
    one = np.delete(np.arange(len(some)), np.unique(pairs.max(axis=1)))
    m["stations_now"]["within_150_m_of_another"] = {"stations": int(len(np.unique(pairs))), "left_when_one_of_each_is_kept": len(one), "developed_below_35": float((some.land.iloc[one] < MINIMUM).mean()), "developed_land_middle": float(some.land.iloc[one].median())}
    m["stations_now"]["fewer_homes_than_in_the_test"] = int((some.homes_400 + some.homes_800 < m["homes_in_the_smallest_ring"]).sum())
    (ROOT / "results/metrics.json").write_text(json.dumps(m, indent=1) + "\n")
    print(json.dumps(m["stations_now"], indent=0))


if __name__ == "__main__":
    main()
