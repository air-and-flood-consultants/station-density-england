"""Write docs/index.html, the demo page.

    python scripts/make_map.py

The page holds the same tables as the tool and does the last sums (ranges, homes per hectare) in the reader's browser. scripts/page.js holds them.
"""

from __future__ import annotations

import base64
import gzip
import html
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from page import SEQUENTIAL, bars, render, table  # noqa: E402
from station_density import tables, tool  # noqa: E402
from station_density.model import FEWEST, SMALLEST_BLOCK, circle_hectares  # noqa: E402

STYLE = """<style>.pick select,.pick input{font:inherit;padding:6px 8px;border:1px solid var(--line);border-radius:6px;background:#fff;max-width:100%}.pick{display:flex;flex-wrap:wrap;gap:10px 18px;align-items:center;max-width:none}.pick label{max-width:100%}
#save{font:inherit;padding:6px 12px;border:1px solid var(--line);border-radius:6px;background:#fff;cursor:pointer;margin-top:12px}h3{font-size:16px;margin:18px 0 6px}.small{font-size:14px;color:var(--ink2)}
.hit{display:block;width:100%;text-align:left;font:inherit;padding:8px 12px;border:0;border-bottom:1px solid var(--line);background:none;color:#1757ac;cursor:pointer}.link{font:inherit;border:0;background:none;padding:0;color:#1757ac;cursor:pointer;text-align:left}
.note{border-left:4px solid var(--s2);padding:2px 0 2px 12px;margin:0 0 12px}details{margin:8px 0}summary{cursor:pointer;color:#1757ac;font-size:14px}
.gap{display:grid;grid-template-columns:minmax(150px,250px) 1fr 130px;gap:10px;align-items:center;margin:7px 0;font-size:14px}.track{position:relative;height:18px;background:#f0f2f4;border-radius:4px}.track i{position:absolute;top:0;height:18px}
.band{background:#bcd9f8;border-radius:3px}.line{width:0;border-left:2px dashed #8a4a1c}.will{width:12px;border-radius:50%;margin-left:-6px;top:3px!important;height:12px!important}.will,.legend i.full{background:#1b64be}.legend i.full{border-radius:50%}.legend i.mark{width:0;border-left:2px dashed #8a4a1c;border-radius:0;margin-left:6px}
@media(max-width:600px){.gap{grid-template-columns:1fr 112px;gap:2px 10px;margin:12px 0}.gap span:first-child{grid-column:1/-1}th,td{padding:7px 5px!important;font-size:12px;white-space:normal!important}}</style>"""


def pack() -> tuple[str, list[int]]:
    """The street blocks as one squeezed block. The time stamp is left out so that the same tables give the same page."""
    z = np.load(tables.folder() / "blocks.npz")
    parts = [z["start"].astype("<i4").ravel(), z["corners"].astype("<u2"), z["dx"].astype("<i2"), z["dy"].astype("<i2"), *(z[k].astype("<u4") for k in ("homes", "new", "dev", "tight", "loose")), z["cut"].astype("u1"), z["of"].astype("<u4"), z["many"].astype("<u2")]
    return base64.b64encode(gzip.compress(b"".join(x.tobytes() for x in parts), 9, mtime=0)).decode(), [len(z["corners"]), len(z["dx"]), len(z["of"])]


def turns(v) -> list[list[int]]:
    """How far latitude and longitude move for a metre east and a metre north at each station, in billionths of a degree."""
    from pyproj import Transformer

    t = Transformer.from_crs(27700, 4326, always_xy=True)
    e, n, d = v.e.to_numpy(), v.n.to_numpy(), 500
    (a, b), (c, f), (g, h), (k, m) = (t.transform(e + d, n), t.transform(e - d, n), t.transform(e, n + d), t.transform(e, n - d))
    return np.round(np.column_stack([b - f, h - m, a - c, g - k]) / (2 * d) * 1e9).astype(int).tolist()


def main():
    m = json.loads((ROOT / "results/metrics.json").read_text())
    v = tables.stations()
    clean = lambda x: None if not np.isfinite(x) else int(x) if float(x).is_integer() else float(x)  # noqa: E731
    turn, usual = turns(v), {k: tool.usual(k) for k in tool.KINDS}
    usual = {k: {"stations": u["stations"], "middle": tool.plain(u["middle"]), "half_between": [tool.plain(x) for x in u["half_between"]]} for k, u in usual.items()}
    stations = [
        {"name": r["name"], "also": r.also, "label": r.label, "networks": r.networks, "council": r.council, "kind": r.kind, "e": int(r.e), "n": int(r.n), "lat": r.lat, "lon": r.lon, "outside": clean(r.outside), "turn": turn[i],
         "rings": [[clean(r[f"{k}_{q}"]) for k in ("homes", "young", "dev", "tight", "loose", "water")] for q in ("400", "800")], "bare": clean(r.bare), "blocks": int(r.blocks), "mid": [clean(r[k]) for k in ("middle", "middle_tight", "middle_loose")],
         "below": [clean(r[f"below_{x}{t}"]) for x in (35, 45) for t in ("", "_tight", "_loose")], "test": [int(r.test_said), int(r.test_count), int(r.test_areas)]}
        for i, r in v.iterrows()
    ]
    block, sizes = pack()
    js = (ROOT / "scripts/page.js").read_text(encoding="utf-8")
    words = {"breach": tool.NOT_A_BREACH, "settlement": tool.SETTLEMENT, "not_said": tool.NOT_SAID, "land": tool.LAND_RULE, "range": tool.RANGE, "circle": tool.CIRCLE, "date": tool.DATE, "caution": tool.CAUTION, "small": tool.small(), "blocks": tool.BLOCK_UNTESTED, "plain_sum": tool.PLAIN_SUM, "cuts": tool.CUTS, "kinds": tool.KINDS}
    for key, value in {"ramp": SEQUENTIAL, "area": circle_hectares(800), "words": words, "fewest": FEWEST, "smallest": SMALLEST_BLOCK, "few": tool.FEW_HOMES, "many_new": tool.MANY_NEW, "many_bare": tool.MANY_BARE}.items():
        js = js.replace(f"%%{key}%%", json.dumps(value, ensure_ascii=False))

    t, now = m["test_half"], m["stations_now"]
    way, every = t["methods"], now["all"]
    names = {"area": "Shared by area of land", "points": "Shared by address points", "trees": "Machine learning", "census": "Households of 2021 alone", "tool_trees": "Tool and machine learning", "tool": "This tool", "plain": "Plain sum"}
    order = sorted(names, key=lambda k: -way[k]["middle"])
    councils = "".join(f'<option value="{html.escape(c)}">{html.escape(c)}</option>' for c in sorted(v.council.unique()))
    kinds = now["by_kind"]
    page = render(
        title="How dense is it around this station now?",
        lede="Since August 2026 national policy asks new schemes near a well-connected station for at least 35 or 45 homes per hectare. Choose a station in England to see how many homes per hectare stand around it now, on all land and on developed land, ring by ring and street block by street block. "
        "The policy is measured on a new scheme's own land, so a low figure here is not a breach."
        f'</p>{STYLE}<div class="lede pick"><label>Find a station: <input id="find" type="search" placeholder="Name" style="width:200px"></label><label>Council: <select id="go"><option value="">all of England</option>{councils}</select></label>'
        '<label>Station: <select id="station" style="width:260px"></select></label></div><div id="found" role="status" style="margin:0 0 12px"></div>'
        '<div class="lede pick"><label>Colour of the dots: <select id="layer"><option value="land">homes per hectare of developed land</option><option value="whole">homes per hectare of all land in the circle</option><option value="middle">homes per hectare in the block of the middle home</option></select></label></div><p hidden>',
        tiles=[
            (f"{every['developed_land']['0.5']:.0f} per hectare", f"homes on developed land within 800 m, at the middle one of the {every['stations']:,} stations in England with 100 homes or more near them. On all land in the circle it is {every['whole_circle']['0.5']:.0f}"),
            (f"{every['developed_below_35']:.0%} of stations", f"with 100 homes or more near them have fewer than 35 per hectare of developed land now: {kinds['London']['developed_below_35']:.0%} in London, {kinds['other towns and cities']['developed_below_35']:.0%} in other towns and cities, {kinds['rural']['developed_below_35']:.0%} in rural places"),
            (f"{way['tool']['middle']:.1f}% out", f"is the middle error of the count of homes, in {t['councils']} councils held back from every choice. A plain sum of census and address counts does as well: {way['plain']['middle']:.1f}%. Address points alone: {way['points']['middle']:.1f}%. The census of 2021 alone: {way['census']['middle']:.1f}%"),
        ],
        data={"stations": stations, "usual": usual, "good": tables.how_good(), "sizes": sizes, "pack": block},
        map_js=js,
        legend_html='<div class="legend" id="key"></div><p class="lede" id="note" style="margin-top:8px"></p>',
        body='<h2>Your station</h2><div class="bars" id="answer"><p id="where" style="margin:0 0 10px"></p><div id="result" role="status"></div></div>'
        '<h2>Stations side by side</h2><div id="side"></div><button type="button" id="save" hidden>Save this table as a spreadsheet</button><p class="lede" style="margin-top:10px">Homes per hectare within 800 m, least dense developed land first. In brackets behind the last share: the lowest and highest when developed land is drawn at 15 m and 40 m from a building instead of 25 m. No brackets means that it stays the same to the nearest per cent. Tap a station to open it.</p>'
        f"<h2>How do stations differ?</h2><p class=\"lede\">Homes per hectare of developed land within 800 m now. Half of the stations are between the two middle columns. The {now['under_100_homes']} stations with fewer than 100 homes around them are left out. If developed land is drawn at 15 m or 40 m from a building instead of 25 m, the share of all stations below 35 is {every['developed_below_35_tight']:.0%} or {every['developed_below_35_loose']:.0%}.</p>"
        + table(["Stations in", "Number", "Lower quarter", "Middle", "Upper quarter", "Below 35", "Below 45"], [[tool.KINDS.get(k, k)[0].upper() + tool.KINDS.get(k, k)[1:], f"{d['stations']:,}", *(tool.plain(d["developed_land"][q]) for q in ("0.25", "0.5", "0.75")), f"{d['developed_below_35']:.0%}", f"{d['developed_below_45']:.0%}"] for k, d in (*kinds.items(), ("all of England", every))])
        + f"<h2>How far out is each method?</h2><p class=\"lede\">Middle error of the count of homes, in per cent, for {t['rings']:,} groups of census areas around stations in {t['councils']} councils. Every method was told only the homes of areas about five times as large as those it had to say. <b>A plain sum does as well as this tool</b>: the households of 2021, plus one home for each address point in a newer postcode.</p>"
        + bars([(names[k], way[k]["middle"], k != "tool") for k in order], top=max(way[k]["middle"] for k in order), fmt="{:.2f}")
        + "<h2>Where is it less certain?</h2><p class=\"lede\">The tool also uses the census count of each postcode, to place homes inside an area that a circle or a street cuts. The test cannot show how well it does that.</p><p class=\"lede\">Middle error in per cent, and how often the count fell inside the range, built to hold 80%. The part of the range for new homes was added after the first test, because the first range held too few counts where many homes were new.</p>"
        + table(["Groups around stations", "Number", "This tool", "Plain sum", "Census of 2021", "Address points", "Inside the range"],
                [[k, f"{d['rings']:,}", f"{d['tool']['middle']:.1f}", f"{d['plain']['middle']:.1f}", f"{d['census']['middle']:.1f}", f"{d['points']['middle']:.1f}", f"{d['inside']:.0%}"] for k, d in ((*((k[0].upper() + k[1:], d) for k, d in m["by_kind"].items()), *((f"{k} census area{'' if k == '1' else 's'}", d) for k, d in m["by_areas"].items()), ("The quarter where homes grew most since 2021", m["fastest_growing_quarter"]), ("The other three quarters", m["the_other_three_quarters"])))]),
        footer=f"Homes standing on 31 March 2026, within a straight line of 800 m. {tool.LAND_RULE}. {tool.NOT_SAID} Contains OS data &copy; Crown copyright and database right 2026. Contains Royal Mail data &copy; Royal Mail copyright and database right 2026. "
        "Source: Office for National Statistics, Valuation Office Agency and Department for Transport, licensed under the Open Government Licence v3.0. Built by Air &amp; Flood Consultants. Code: Apache 2.0.",
        centre=(52.9, -1.6),
        zoom=6,
    )
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs/index.html").write_text(page, encoding="utf-8")
    print(f"docs/index.html {len(page) / 1e6:.1f} MB, street blocks {len(block) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
