"""The questions this tool answers, as plain functions that return plain dictionaries.

``around``  how many homes per hectare stand within 800 m of this station now, ring by ring and street block by street block?
``at``      which stations are within 800 m of this place, and how dense is the street block it is in?
``ranking`` the stations of a council, a region or England side by side
"""

from __future__ import annotations

import re
from functools import lru_cache

import numpy as np
import pandas as pd

from . import tables
from .model import FEWEST, LOOSE, MINIMUM, MINIMUM_FREQUENT, REACH, RINGS, SMALLEST_BLOCK, TIGHT, circle_hectares, density, spread

FEW_HOMES = 100
"""With fewer homes in the circle than this, the tool says that the density of the circle says little."""
MANY_NEW = 0.1
"""With a larger share of homes than this in postcodes newer than the census, the tool gives a warning."""
MANY_BARE = 0.1
"""With a larger share of homes than this at addresses with no mapped building near, the tool gives a warning."""
NOT_A_BREACH = (
    f"National policy L3 asks a new scheme near a well-connected station for at least {MINIMUM} homes per hectare, or {MINIMUM_FREQUENT} where the service is frequent. It is measured on the net developable area of that scheme. This tool measures what stands around the station now, which is another thing. "
    "So a low figure here is not a breach of the policy."
)
NOT_SAID = "It does not say whether the station counts as well-connected, how many homes could be built, or what would suit the place."
SETTLEMENT = "Paragraph 2a of the same policy asks schemes in settlements to help raise the density of the area, unless there is a clear reason not to. The figures here are a starting point for that."
LAND_RULE = f"Developed land is all land within {REACH} m of a building, less open water, parks, playing fields, golf courses, allotments and cemeteries. It still has streets, gardens, shops, schools and works in it"
RANGE = f"The range takes in the error of the count of homes, and developed land drawn at {TIGHT} m or {LOOSE} m from a building instead of {REACH} m"
BLOCK_UNTESTED = "The count of homes in a street block could not be tested. The width of its range is borrowed from a rougher method, which shares homes by address points"
PLAIN_SUM = "A plain sum does as well in this test: the households of 2021 in each census area, plus one home for each address point in a newer postcode"
CUTS = "But a circle cuts through census areas, and the test never asked for a part of one. The tool places homes inside an area by the census count of each postcode, and no test here shows how well that works"
CIRCLE = "The circle is a straight line of 800 m from the station's point on the map, not a walk along streets"
DATE = "Homes on the council tax list of 31 March 2026, placed with the census of March 2021 and the address list of December 2026"
KINDS = {"London": "London", "other towns and cities": "other towns and cities", "rural": "rural places"}
CAUTION = (
    "Homes standing now, on all developed land within 800 m in a straight line. Policy L3 (35 or 45 homes per hectare) is measured on a new scheme's own net developable area, so a low figure is not a breach. "
    "Does not say whether a station is well-connected or what could be built."
)


class CannotAnswer(ValueError):
    """The question has no answer here. The message says why, in words for the reader."""


class Several(CannotAnswer):
    """More than one station fits the name."""

    def __init__(self, message: str, labels: list[str]):
        super().__init__(message)
        self.labels = labels


def _key(s: str) -> str:
    s = str(s).lower().replace("&", " and ").replace("saint ", "st ")
    s = re.sub(r"\b(railway|rail|train|underground|tube|tram|metro|dlr)?\s*(station|stop)\b", " ", s)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", re.sub(r"['’.]", "", s)).split())


def _stations() -> pd.DataFrame:
    v = tables.stations()
    if "name_key" not in v:
        v["name_key"] = v["name"].map(_key)
        v["bare_key"] = v["name"].str.replace(r"\s*\([^()]*\)", "", regex=True).map(_key)
        v["full_key"] = v.label.map(_key)
        v["also_key"] = v.also.map(lambda t: "|".join(_key(x) for x in t.split("; ") if x))
    return v


def _listed(v: pd.DataFrame, most: int = 12) -> str:
    names = sorted(v.label)
    return "; ".join(names[:most]) + (f"; and {len(names) - most} more" if len(names) > most else "") + "."


def find(name: str) -> int:
    """The row of a station from its name, with its council if the name is used twice."""
    want, v = _key(name), _stations()
    if not want:
        raise CannotAnswer('Give the name of a station in England, such as "Bayford" or "Surbiton".')
    for hit in (v.full_key == want, v.name_key == want, v.bare_key == want, v.also_key.map(lambda t: want in t.split("|"))):
        if hit.sum() == 1:
            return int(v.index[hit][0])
        if hit.sum() > 1:
            raise Several(f"{hit.sum()} stations are called that. Give one with its council: " + _listed(v[hit]), list(v.label[hit]))
    words = want.split()
    has = lambda t, w: re.search(rf"\b{re.escape(w)}", t) is not None  # noqa: E731
    for c in ("name_key", "full_key", "also_key"):
        hit = np.array([any(all(has(x, w) for w in words) for x in t.split("|")) for t in v[c]])
        if hit.sum() == 1:
            return int(v.index[hit][0])
        if hit.sum() > 1:
            raise Several(f"{hit.sum()} stations match {' '.join(str(name).split())}. Give one of them: " + _listed(v[hit]), list(v.label[hit]))
    raise CannotAnswer(f"No station in England is called {' '.join(str(name).split())}. The list has railway, Underground, tram and light rail stations with regular services in December 2026. Heritage lines, and stations in Wales and Scotland, are not in it.")


def point(where: str) -> tuple[float, float, dict]:
    """Easting and northing of a full postcode or a coordinate, and what was found out on the way."""
    q = " ".join(str(where).split())
    joined = q.replace(" ", "").upper()
    if re.fullmatch(r"[A-Z]{1,2}\d[A-Z\d]?\d[A-Z]{2}", joined):
        p, shown = tables.postcode(joined), f"{joined[:-3]} {joined[-3:]}"
        if p is None:
            raise CannotAnswer(f"{shown} is not a postcode in use in England in December 2026. The tool covers England only.")
        if "e" not in p:
            r = tables.stations().loc[p["station"]]
            raise CannotAnswer(f"{shown} is not within 800 m of a station. The nearest is {r.label}, about {p['metres'] / 1000:.1f} km away in a straight line.")
        return p["e"], p["n"], {"found_by": f"postcode {shown}", "note": "A postcode stands for the middle of its addresses. The site itself can be in another street block. Use a coordinate if it matters."}
    if re.fullmatch(r"[A-Z]{1,2}\d[A-Z\d]?\d?", joined):
        raise CannotAnswer(f"{q} is only the first part of a postcode, which covers many streets. Give all of it.")
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?)[ ,]+(-?\d+(?:\.\d+)?)", q)
    if not m:
        raise CannotAnswer('Give a full postcode, or "latitude, longitude". For the name of a station, ask for the station.')
    from pyproj import Transformer

    e, n = float(m[1]), float(m[2])
    if 49 <= e <= 56 and -7 <= n <= 2.5:
        e, n = Transformer.from_crs(4326, 27700, always_xy=True).transform(n, e)
    if not tables.in_england(e, n):
        raise CannotAnswer(f"{q} is not in England. Give latitude then longitude, or easting then northing in metres. The tool covers England only.")
    return float(e), float(n), {"found_by": "coordinate"}


def _dense(homes: float, new: float, dev: float, tight: float, loose: float, widths) -> dict:
    """Homes, land and homes per hectare with one range for both."""
    half = float(spread(homes, new, widths))
    low, high = max(0.0, homes - half), homes + half
    out = {"homes": round(homes), "homes_range": [round(low), round(high)], "developed_hectares": round(dev, 1), "developed_hectares_range": [round(tight, 1), round(loose, 1)]}
    if dev >= SMALLEST_BLOCK:
        out["homes_per_hectare"] = fine(homes / dev)
        out["range"] = [fine(low / max(loose, dev)), fine(high / max(min(tight, dev), 0.01))]
    return out


def fine(x: float) -> float:
    """One decimal, or two under 0.1, so that a few homes on a lot of land do not become a nought."""
    return round(x, 2 if 0 < x < 0.1 else 1)


def span(r, name: str) -> list[float]:
    """The lowest and highest of a figure of the street blocks when developed land is drawn at 15 m, 25 m and 40 m."""
    v = [float(r[f"{name}{t}"]) for t in ("", "_tight", "_loose")]
    return [min(v), max(v)]


def _part(r, rings) -> dict:
    s = lambda k: float(sum(r[f"{k}_{q}"] for q in rings))  # noqa: E731
    return _dense(s("homes"), s("young"), s("dev"), s("tight"), s("loose"), tables.how_good()["widths"]["ring"])


def beside(value: float, low: float, high: float) -> str:
    """A density beside 35 and 45, in words, with what the range allows."""
    where = f"below {MINIMUM}" if value < MINIMUM else f"between {MINIMUM} and {MINIMUM_FREQUENT}" if value < MINIMUM_FREQUENT else f"{MINIMUM_FREQUENT} or more"
    crossed = [str(x) for x in (MINIMUM, MINIMUM_FREQUENT) if low < x <= high]
    return where + (f", but the range crosses {' and '.join(crossed)}" if crossed else "")


def plain(x: float) -> str:
    """A density for people: one decimal under 10, whole numbers above."""
    if 0 < x < 0.1:
        return "under 0.1"
    return f"{x:.1f}" if 0 < round(x, 1) < 10 else f"{x:,.0f}"


@lru_cache(maxsize=4)
def usual(kind: str) -> dict:
    """Developed-land density at the other stations in the same kind of place, those with fewer than 100 homes left out."""
    v = tables.stations()
    homes, dev = v.homes_400 + v.homes_800, v.dev_400 + v.dev_800
    d = density(homes, dev)[((v.kind == kind) & (homes >= FEW_HOMES)).to_numpy()]
    return {"stations": len(d), "middle": round(float(np.median(d)), 2), "half_between": [round(float(np.quantile(d, q)), 2) for q in (0.25, 0.75)], "note": "Homes per hectare of developed land within 800 m, stations with under 100 homes left out"}


def _place(i: int) -> dict:
    r = tables.stations().loc[i]
    return {"station": r["name"], "networks": r.networks, "council": r.council, "region": r.region, "kind_of_place": r.kind, "latitude": float(r.lat), "longitude": float(r.lon)}


def _tested(i: int) -> dict:
    r, g = tables.stations().loc[i], tables.how_good()
    k = g["by_kind"][r.kind]
    out = {
        "tested_on": f"{g['rings']:,} groups of census areas around stations, in {g['councils']} councils held back from every choice. The method was told less than it is told here: only the homes of areas about five times as large",
        "middle_error_percent": round(g["middle"], 1), "worst_tenth_over_percent": round(g["worst_tenth"], 1), "in_this_kind_of_place_percent": round(k["middle"], 1),
        "plain_sum_percent": round(g["plain"], 1), "plain_sum": PLAIN_SUM, "what_the_test_leaves_out": CUTS, "address_points_alone_percent": round(g["points"], 1), "census_of_2021_alone_percent": round(g["census"], 1), "counts_inside_the_range": round(g["inside"], 2), "land_and_blocks": "The test is of the count of homes. Nobody publishes a count of developed land or of homes by street block to compare with",
    }
    areas = int(r.test_areas)
    out["here"] = {"said": int(r.test_said), "count": int(r.test_count), "note": f"For the {'census area' if areas == 1 else f'{areas} census areas'} nearest this station, when the method was told only the homes of the larger areas around them. This is not the count of the circle." + {"choosing": " This council was used to choose the method.", "both": " These areas are in councils on both sides of the test, so they are not in the score.", "test": ""}[r.test_half]}
    return out


def small() -> str:
    return f"This circle has fewer homes than any group in the test, which had {tables.how_good()['smallest']:,} or more. The range here is carried over from larger ones, so take it with care."


def _read_this(i: int, whole: float) -> list[str]:
    r, out = tables.stations().loc[i], []
    homes, new = r.homes_400 + r.homes_800, r.young_400 + r.young_800
    if homes < FEW_HOMES:
        out.append(f"Only about {homes:.0f} homes stand in this circle, so one farm or terrace changes the density. Look at the map rather than at the figure.")
    elif homes < tables.how_good()["smallest"]:
        out.append(small())
    if r.outside > 0:
        out.append(f"{r.outside:.0%} of the circle is outside the outline of England: sea, tidal river or, at the border, Wales or Scotland. Homes there are not counted, and the figure for the whole circle is lower for it.")
    if homes >= FEW_HOMES and new / homes > MANY_NEW:
        out.append(f"About {new / homes:.0%} of the homes are in postcodes newer than the census of 2021. Their number is less certain, because address points can be there before the homes are. The range is wider for it.")
    dev = r.dev_400 + r.dev_800
    if homes >= FEW_HOMES and r.bare / homes > MANY_BARE and dev >= SMALLEST_BLOCK:
        out.append(f"About {r.bare / homes:.0%} of the homes are at addresses with no building on the map within {REACH} m. The map leaves out the smallest buildings and can lack new ones. These homes are counted but add no developed land, so the density can read too high. Without them it would be {plain(fine((homes - r.bare) / dev))} homes per hectare of developed land.")
    water = (r.water_400 + r.water_800) / circle_hectares(RINGS[1])
    if water > r.outside + 0.05:
        out.append(f"{water:.0%} of the circle is open water. It is in the whole circle, not in developed land.")
    return out


def around(station: str) -> dict:
    """Homes per hectare that stand within 800 m of a station now: the whole circle, developed land, two rings and the street blocks."""
    return _around(find(station))


def _around(i: int) -> dict:
    r = tables.stations().loc[i]
    every, area = _part(r, ("400", "800")), circle_hectares(RINGS[1])
    out = {"place": _place(i), "date": DATE}
    out["whole_circle"] = {"homes": every["homes"], "homes_range": every["homes_range"], "hectares": round(area, 1), "homes_per_hectare": fine(every["homes"] / area), "range": [fine(x / area) for x in every["homes_range"]], "note": "All land, with fields, water, railways and parks. " + CIRCLE}
    out["developed_land"] = {**every, "note": LAND_RULE + ". " + RANGE}
    if "homes_per_hectare" in every:
        out["developed_land"]["beside_35_and_45"] = beside(every["homes_per_hectare"], *every["range"])
    out["stations_in_the_same_kind_of_place"] = {"kind": KINDS[r.kind], **usual(r.kind)}
    out["rings"] = {"up to 400 m": _part(r, ("400",)), "400 m to 800 m": _part(r, ("800",))}
    if r.blocks and np.isfinite(r.middle):
        out["street_blocks"] = {
            "blocks_with_homes": int(r.blocks), "middle_home_stands_at": float(r.middle), "middle_home_range": span(r, "middle"), "half_of_homes_between": [float(r.lower_quarter), float(r.upper_quarter)],
            **{f"homes_in_blocks_below_{x}": {"share": float(r[f"below_{x}"]), "range": span(r, f"below_{x}")} for x in (MINIMUM, MINIMUM_FREQUENT)},
            "note": f"A street block is the land enclosed by streets, railways or water, up to the middle of the street. Dead-end streets do not divide it. Its density is its homes on its developed land. Half of the homes in the circle stand in blocks less dense than the middle one. The ranges here come from developed land at {TIGHT} m and {LOOSE} m only",
        }
    out["read_this"] = [*_read_this(i, area), NOT_A_BREACH, SETTLEMENT, NOT_SAID]
    out["how_good"] = _tested(i)
    return out


def block(i: int, b: pd.Series) -> dict:
    """What is said of one street block."""
    if b.dev < SMALLEST_BLOCK or b.homes < FEWEST:
        return {"homes": f"fewer than {FEWEST}" if b.homes < FEWEST else round(b.homes), "developed_hectares": round(b.dev, 1), "note": "Too few homes or too little developed land for a density"}
    out = _dense(b.homes, b.new, b.dev, b.tight, b.loose, tables.how_good()["widths"]["block"])
    out["beside_35_and_45"] = beside(out["homes_per_hectare"], *out["range"])
    if b.cut:
        out["note"] = "This block runs on for more than 1.2 km from the station. Only the part inside that was measured"
    return out


def at(where: str) -> dict:
    """The stations within 800 m of a postcode or coordinate, and the density of the street block it is in."""
    e, n, how = point(where)
    v = tables.stations()
    d = np.hypot(v.e - e, v.n - n)
    near = d[d <= RINGS[1]].sort_values(kind="stable")
    if not len(near):
        i = int(d.idxmin())
        raise CannotAnswer(f"This place is not within 800 m of a station. The nearest is {v.label[i]}, about {d[i] / 1000:.1f} km away in a straight line.")
    out = {"place": {**how, "easting": round(e), "northing": round(n)}, "date": DATE}
    i = int(near.index[0])
    j = tables.block_at(i, e, n)
    out["street_block"] = block(j, tables.blocks_of(i).loc[j]) if j is not None else {"note": "This place is in no street block with homes or buildings that the tool knows"}
    out["stations_within_800_m"] = []
    for s in near.index:
        a = _part(v.loc[s], ("400", "800"))
        out["stations_within_800_m"].append({"station": v.label[s], "metres": int(round(d[s], -1)), "homes_per_hectare_whole_circle": fine(a["homes"] / circle_hectares(RINGS[1])), "homes_per_hectare_developed_land": a.get("homes_per_hectare"), "range": a.get("range")})
    out["read_this"] = [NOT_A_BREACH, SETTLEMENT, NOT_SAID]
    out["block_note"] = f"A street block goes up to the middle of the streets around it. Dead-end streets do not divide it. {LAND_RULE}. {RANGE}. {BLOCK_UNTESTED}"
    return out


def ranking(area: str = "England") -> pd.DataFrame:
    """The stations of a council, a region or England, least dense developed land first. The caution and the date go in every row, because rows get copied without the page around them."""
    v, want = _stations(), _key(area)
    hit = np.ones(len(v), bool) if want == "england" else ((v.council.map(_key) == want) | (v.region.map(_key) == want)).to_numpy()
    if not hit.any():
        some = sorted({c for c in v.council if want and want in _key(c)})
        raise CannotAnswer(f"No station is in a council or region called {area}." + (f" Did you mean {' or '.join(some[:5])}?" if some else " Give the council's full name, such as East Hertfordshire, or a region, such as South East."))
    rows = []
    for i in v.index[hit]:
        r, a = v.loc[i], _part(v.loc[i], ("400", "800"))
        lo, hi = a.get("range", [None, None])
        homes, some = r.homes_400 + r.homes_800, bool(r.blocks)
        blocks = {}
        for name, column in (("middle", "middle_home_block_per_hectare"), (f"below_{MINIMUM}", f"share_of_homes_in_blocks_below_{MINIMUM}"), (f"below_{MINIMUM_FREQUENT}", f"share_of_homes_in_blocks_below_{MINIMUM_FREQUENT}")):
            low, high = span(r, name) if some else (None, None)
            blocks |= {column: float(r[name]) if some else None, f"{column}_low": low, f"{column}_high": high}
        rows.append({"station": r["name"], "networks": r.networks, "council": r.council, "region": r.region, "homes_within_800_m": a["homes"], "homes_low": a["homes_range"][0], "homes_high": a["homes_range"][1], "whole_circle_per_hectare": fine(a["homes"] / circle_hectares(RINGS[1])),
                     "developed_hectares": a["developed_hectares"], "developed_land_per_hectare": a.get("homes_per_hectare"), "developed_low": lo, "developed_high": hi, **blocks, "share_of_homes_with_no_mapped_building": round(float(r.bare / homes), 3) if homes > 0 else None,
                     "few_homes": "under 100 homes, the density says little" if a["homes"] < FEW_HOMES else ""})
    d = pd.DataFrame(rows).sort_values(["developed_land_per_hectare", "station", "council", "networks"], na_position="last", kind="stable").reset_index(drop=True)
    return d.assign(date=DATE, developed_land_rule=LAND_RULE, caution=CAUTION)


def shapes(station: str) -> dict:
    """The street blocks around a station as GeoJSON, for a map program."""
    from pyproj import Transformer

    i, out = find(station), []
    turn = Transformer.from_crs(27700, 4326, always_xy=True)
    lines = {j: tables.outline(j) for j in tables.blocks_of(i).index}
    for j, b in sorted(tables.blocks_of(i).iterrows(), key=lambda x: (-tables.size(lines[x[0]]), x[0])):  # a block inside another one comes later, so it is drawn on top
        p = lines[j]
        lon, lat = turn.transform(*np.vstack([p, p[:1]]).T)
        a = block(j, b)
        lo, hi = a.get("range", [None, None])
        out.append({"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[round(x, 6), round(y, 6)] for x, y in zip(lon, lat)]]},
                    "properties": {"homes": a["homes"], "developed_hectares": a["developed_hectares"], "homes_per_hectare": a.get("homes_per_hectare"), "low": lo, "high": hi, "note": a.get("note", ""), "date": DATE, "caution": f"{BLOCK_UNTESTED}. {CAUTION}"}})
    return {"type": "FeatureCollection", "name": f"street blocks around {tables.stations().label[i]}", "features": out}


__all__ = ["around", "at", "ranking", "shapes", "find", "point", "CannotAnswer", "density"]
