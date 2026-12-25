"""Command line: station-density around | at | list"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .tool import CannotAnswer, around, at, plain, ranking, shapes


def _span(v) -> str:
    return f"{v[0]:,.0f} to {v[1]:,.0f}"


def _dens(v) -> str:
    return f"{plain(v[0])} to {plain(v[1])}"


def _share(s) -> str:
    lo, hi = (f"{x:.0%}" for x in s["range"])
    return f"{s['share']:.0%}" + (f" ({lo} to {hi})" if lo != hi else "")


def _row(name, a) -> str:
    d = f"{plain(a['homes_per_hectare']):>10}{_dens(a['range']):>14}" if "homes_per_hectare" in a else f"{'no land':>10}{'':>14}"
    return f"  {name:<30}{a['homes']:>8,}{_span(a['homes_range']):>18}{a.get('developed_hectares', a.get('hectares')):>10.0f}{d}"


def _around(a):
    p = a["place"]
    print(f"{p['station']} ({p['networks']}), {p['council']}, {p['region']}")
    print(a["date"] + ".\n")
    print(f"  {'Within 800 m':<30}{'homes':>8}{'range':>18}{'hectares':>10}{'homes/ha':>10}{'range':>14}")
    print(_row("the whole circle", a["whole_circle"]))
    print(_row("developed land", a["developed_land"]))
    for k, v in a["rings"].items():
        print(_row(f"  {k}", v))
    if "beside_35_and_45" in a["developed_land"]:
        print(f"\nDeveloped land around this station holds {plain(a['developed_land']['homes_per_hectare'])} homes per hectare: {a['developed_land']['beside_35_and_45']}.")
    u = a["stations_in_the_same_kind_of_place"]
    print(f"Among the {u['stations']:,} stations in {u['kind']} with 100 homes or more, the middle one holds {plain(u['middle'])}, and half hold {_dens(u['half_between'])}.")
    s = a.get("street_blocks")
    if s:
        b, c = s["homes_in_blocks_below_35"], s["homes_in_blocks_below_45"]
        print(f"Street blocks with homes: {s['blocks_with_homes']}. The middle home stands in a block of {plain(s['middle_home_stands_at'])} homes per hectare ({_dens(s['middle_home_range'])}). Half of the homes are in blocks of {_dens(s['half_of_homes_between'])}.")
        print(f"In blocks below 35 homes per hectare: {_share(b)} of the homes. Below 45: {_share(c)}.")
    print("\nRead this:")
    for x in a["read_this"]:
        print(f"  {x}")
    print(f"  {a['developed_land']['note']}.\n  {a['whole_circle']['note']}.")
    g = a["how_good"]
    print(f"\nHow good is this? Tested on {g['tested_on']}. {g['what_the_test_leaves_out']}.")
    print(f"  Half of its counts of homes were within {g['middle_error_percent']}%, one in ten was more than {g['worst_tenth_over_percent']}% out. In this kind of place the middle error was {g['in_this_kind_of_place_percent']}%.\n  {g['plain_sum']}. Over all places it was {g['plain_sum_percent']}% out, this tool {g['middle_error_percent']}%. Address points alone: {g['address_points_alone_percent']}%. The census of 2021 alone: {g['census_of_2021_alone_percent']}%.")
    print(f"  The range held {g['counts_inside_the_range']:.0%} of the counts. {g['land_and_blocks']}.")
    print(f"  Here it said {g['here']['said']:,} homes and the count was {g['here']['count']:,}. {g['here']['note']}")


def _at(a):
    p, b = a["place"], a["street_block"]
    print(f"{p['found_by'][0].upper() + p['found_by'][1:]}, easting {p['easting']:,}, northing {p['northing']:,}")
    if "note" in p:
        print(p["note"])
    if "homes_per_hectare" in b:
        print(f"\nThe street block it is in: about {b['homes']:,} homes ({_span(b['homes_range'])}) on {b['developed_hectares']} hectares of developed land.\n{plain(b['homes_per_hectare'])} homes per hectare ({_dens(b['range'])}): {b['beside_35_and_45']}.")
    if "note" in b:
        print(("" if "homes_per_hectare" in b else "\n") + b["note"] + ".")
    print(f"\n  {'Stations within 800 m':<56}{'metres':>7}{'whole circle':>14}{'developed land':>16}{'range':>12}")
    for s in a["stations_within_800_m"]:
        d = f"{plain(s['homes_per_hectare_developed_land']):>16}{_dens(s['range']):>12}" if s["range"] else f"{'no land':>16}"
        print(f"  {s['station']:<56}{s['metres']:>7}{plain(s['homes_per_hectare_whole_circle']):>14}{d}")
    print("  In homes per hectare.\n\nRead this:")
    for x in (*a["read_this"], a["block_note"] + "."):
        print(f"  {x}")


def _list(d):
    print(f"{len(d)} stations, least dense developed land first. Homes per hectare within 800 m.\n")
    print(f"  {'Station':<44}{'council':<30}{'homes':>8}{'whole circle':>14}{'developed land':>16}{'range':>12}")
    for r in d.itertuples():
        some = r.developed_land_per_hectare == r.developed_land_per_hectare and r.developed_land_per_hectare is not None
        x = f"{plain(r.developed_land_per_hectare):>16}{_dens([r.developed_low, r.developed_high]):>12}" if some else f"{'no land':>16}{'':>12}"
        print(f"  {r.station[:42]:<44}{r.council[:28]:<30}{r.homes_within_800_m:>8,}{plain(r.whole_circle_per_hectare):>14}{x}" + ("  few homes" if r.few_homes else ""))
    print(f"\n{d.caution[0]}\n{d.developed_land_rule[0]}.")


def _write(path, text) -> bool:
    try:
        Path(path).write_text(text, encoding="utf-8")
    except OSError as e:
        print(f"Could not write {path}: {e.strerror or e}", file=sys.stderr)
        return False
    print(f"Written to {path}")
    return True


def main(argv=None) -> int:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(prog="station-density", description="How many homes per hectare stand around a station in England now, with a tested range.")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("around", help="homes per hectare within 800 m of a station")
    a.add_argument("station", help='the name of a station ("Surbiton"), with its council if the name is used twice')
    a.add_argument("--geojson", metavar="FILE", help="write the street blocks as a map file")
    p = sub.add_parser("at", help="the street block at a place, and the stations within 800 m of it")
    p.add_argument("where", help='a full postcode, or "latitude, longitude"')
    r = sub.add_parser("list", help="the stations of a council, a region or England side by side")
    r.add_argument("area", nargs="?", default="England", help='a council ("East Hertfordshire") or a region ("South East"). All of England if left out')
    r.add_argument("--csv", metavar="FILE", help="write a spreadsheet file")
    for q in (a, p, r):
        q.add_argument("--json", action="store_true", help="print the full answer as JSON")
    o = ap.parse_args(argv)
    try:
        if o.cmd == "around":
            if o.geojson:
                return 0 if _write(o.geojson, json.dumps(shapes(o.station), ensure_ascii=False)) else 1
            got, show = around(o.station), _around
        elif o.cmd == "at":
            got, show = at(o.where), _at
        else:
            got, show = ranking(o.area), _list
            if o.csv:
                return 0 if _write(o.csv, "\ufeff" + got.to_csv(index=False, lineterminator="\n")) else 1
            if o.json:
                got = json.loads(got.to_json(orient="records"))
    except CannotAnswer as e:
        print(e, file=sys.stderr)
        return 2
    print(json.dumps(got, indent=2, ensure_ascii=False)) if o.json else show(got)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
