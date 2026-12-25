"""The sums on cases worked out by hand, the tables, and the tool on ordinary and awkward questions. No internet needed."""

import csv
import io
import json

import numpy as np
import pytest

from station_density import cli, model, tables, tool
from station_density.tool import CannotAnswer, around, at, find, ranking, shapes

# the sums ------------------------------------------------------------------------------------------------------------------------------------------------


def test_the_circle():
    assert model.circle_hectares(800) == pytest.approx(201.06, abs=0.01)


def test_developed_land_reaches_so_far_and_leaves_out_parks():
    building, park = np.zeros((41, 41), bool), np.zeros((41, 41), bool)
    building[20, 20] = True
    got = model.developed(building, park, 25, 5)
    assert got[20, 25] and not got[20, 26] and got[23, 24] and not got[24, 24]
    park[:, 21:] = True
    assert not model.developed(building, park, 25, 5)[:, 21:].any()
    assert not model.developed(np.zeros((5, 5), bool), np.zeros((5, 5), bool)).any()


def test_street_blocks_are_what_the_roads_enclose():
    shapely = pytest.importorskip("shapely")
    window = shapely.box(0, 0, 100, 100)
    cross = [shapely.LineString([(50, 0), (50, 100)]), shapely.LineString([(0, 40), (100, 40)]), shapely.LineString()]
    assert sorted(round(b.area) for b in model.street_blocks(cross, window)) == [2000, 2000, 3000, 3000]
    dead_end = [shapely.LineString([(50, 0), (50, 60)])]
    assert len(model.street_blocks(dead_end, window)) == 1


def test_density_and_the_middle_home():
    assert model.density([30, 5], [2, 0])[0] == 15 and np.isnan(model.density([30, 5], [2, 0])[1])
    d, h = np.array([10.0, 50, 100, np.nan]), np.array([60.0, 30, 10, 999])
    assert model.middle_home(d, h) == 10 and model.middle_home(d, h, 0.75) == 50
    assert model.share_below(d, h, 35) == pytest.approx(0.6) and model.share_below(d, h, 50) == pytest.approx(0.6)
    assert np.isnan(model.share_below(d, np.zeros(4), 35))


def test_the_range_grows_with_new_homes():
    w = tables.how_good()["widths"]["ring"]
    assert model.spread(1000, 500, w) > model.spread(1000, 0, w) > 0
    assert model.spread(1000, 0, w) / 1000 < model.spread(100, 0, w) / 100


def test_the_words_beside_35_and_45():
    assert tool.beside(30, 20, 34.9) == "below 35" and tool.beside(30, 20, 35) == "below 35, but the range crosses 35"
    assert tool.beside(35, 35, 44) == "between 35 and 45" and tool.beside(50, 30, 60) == "45 or more, but the range crosses 35 and 45"
    assert [tool.plain(x) for x in (0, 0.05, 0.4, 9.9, 10.0, 34.6, 1234)] == ["0", "under 0.1", "0.4", "9.9", "10", "35", "1,234"]
    assert [tool.fine(x) for x in (0.0, 0.0497, 0.14, 34.56)] == [0, 0.05, 0.1, 34.6]


def test_a_few_homes_on_a_lot_of_land_are_not_a_nought(capsys):
    assert 0 < around("Dent")["whole_circle"]["homes_per_hectare"] < 0.1
    assert cli.main(["around", "Dent"]) == 0 and "under 0.1" in capsys.readouterr().out


# the tables ----------------------------------------------------------------------------------------------------------------------------------------------


def test_the_stations():
    v = tables.stations()
    assert v.code.is_unique and v.label.is_unique and len(v) > 2500
    assert v.lat.between(49.9, 55.9).all() and v.lon.between(-5.8, 1.8).all()
    assert v.notna()[["council", "region", "kind", "homes_800", "dev_800", "test_said"]].all().all()
    assert (v.region == "London").eq(v.kind == "London").all()
    for q in ("400", "800"):
        assert (v[f"tight_{q}"] <= v[f"dev_{q}"]).all() and (v[f"dev_{q}"] <= v[f"loose_{q}"]).all() and (v[f"young_{q}"] <= v[f"homes_{q}"] + 0.1).all()
    assert (v.dev_400 + v.dev_800 <= model.circle_hectares(800) + 1).all()


def test_stations_without_trams_yet_are_left_out_and_new_ones_are_in():
    names = set(tables.stations()["name"])
    assert not names & {"Dudley Castle", "Curzon Street", "Digbeth High Street", "Flood Street", "Corfe Castle", "Wedgwood"}
    assert {"Cambridge South", "Bristol Brabazon", "Okehampton Interchange", "Millennium Point", "Magna", "Nine Elms", "Moseley Village"} <= names
    v = tables.stations().set_index("name")
    assert v.networks["Battersea Power Station"] == "Underground" and "Underground" in v.networks["London Euston"]


def test_no_station_is_there_twice():
    from itertools import combinations

    v = tables.stations()
    big = lambda s: s.lower().replace("london ", "").replace("manchester ", "")  # noqa: E731
    for _, g in v.groupby(v["name"].map(big)):
        for a, b in combinations(g.index, 2):
            assert np.hypot(v.e[a] - v.e[b], v.n[a] - v.n[b]) >= 400, (v.label[a], v.label[b])


def test_blocks_add_up_to_the_station():
    v = tables.stations()
    for i in np.random.default_rng(4).choice(len(v), 40, replace=False):
        b, r = tables.blocks_of(int(i)), v.loc[i]
        assert b.homes.sum() >= 0.97 * (r.homes_400 + r.homes_800) - 10  # whole blocks, so more homes than the circle
        assert (b.tight <= b.dev + 0.01).all() and (b.dev <= b.loose + 0.01).all()


def test_a_point_in_a_block_is_found_again():
    v = tables.stations()
    i = find("Surbiton")
    b = tables.blocks_of(i)
    j = int(b.homes.idxmax())
    shapely = pytest.importorskip("shapely")
    p = shapely.Polygon(tables.outline(j)).representative_point()
    assert tables.block_at(i, p.x, p.y) == j and tables.block_at(i, v.e[i] + 50_000, v.n[i]) is None


def test_a_block_inside_another_one_wins():
    shapely = pytest.importorskip("shapely")
    i, seen = find("Bayford"), 0
    lines = {j: shapely.Polygon(tables.outline(j)) for j in tables.blocks_of(i).index}
    for j, a in lines.items():
        p = a.representative_point()
        inside = [k for k, b in lines.items() if b.contains(p)]
        assert tables.block_at(i, p.x, p.y) == min(inside, key=lambda k: lines[k].area)
        seen += len(inside) > 1
    assert seen >= 1 and tables.size(np.array([[0.0, 0], [2, 0], [2, 3], [0, 3]])) == 6


# the tool ------------------------------------------------------------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def bayford():
    return around("Bayford")


def test_an_ordinary_answer(bayford):
    a = around("Surbiton")
    land, whole = a["developed_land"], a["whole_circle"]
    assert a["place"]["council"] == "Kingston upon Thames" and whole["homes"] == land["homes"]
    for x in (land, whole, *a["rings"].values()):
        assert x["range"][0] <= x["homes_per_hectare"] <= x["range"][1] and x["homes_range"][0] <= x["homes"] <= x["homes_range"][1]
    assert whole["homes_per_hectare"] < land["homes_per_hectare"] and sum(x["homes"] for x in a["rings"].values()) == pytest.approx(land["homes"], abs=1)
    s = a["street_blocks"]
    assert s["middle_home_range"][0] <= s["middle_home_stands_at"] <= s["middle_home_range"][1]
    assert s["homes_in_blocks_below_35"]["share"] <= s["homes_in_blocks_below_45"]["share"]


def test_no_answer_claims_a_test_that_was_not_made(capsys):
    a = at("KT6 4PE")
    assert "count of homes in a street block could not be tested" in a["block_note"] and "of the counts" not in a["block_note"]
    assert all("could not be tested" in x["properties"]["caution"] for x in shapes("Bayford")["features"])
    g = around("Surbiton")["how_good"]
    assert "plain sum does as well" in g["plain_sum"] and "never asked for a part of one" in g["what_the_test_leaves_out"]
    assert cli.main(["around", "Surbiton"]) == 0
    out = capsys.readouterr().out
    assert g["plain_sum"] in out and g["what_the_test_leaves_out"] in out


def test_every_answer_says_what_the_policy_measures(bayford):
    for a in (bayford, around("Surbiton"), at("KT6 4PE")):
        text = " ".join(a["read_this"])
        assert "a low figure here is not a breach of the policy" in text and "net developable area of that scheme" in text
        assert "does not say whether the station counts as well-connected, how many homes could be built" in text
    assert "within 25 m of a building" in bayford["developed_land"]["note"] and "fields" in bayford["whole_circle"]["note"]
    assert bayford["stations_in_the_same_kind_of_place"]["kind"] == "rural places"


def test_ways_to_name_a_station():
    i = find("Bayford")
    assert i == find("bayford station") == find("BAYFORD, East Hertfordshire") == find("  Bayford railway station ")
    assert find("King's Cross St. Pancras") == find("Kings Cross") == find("London King's Cross")
    assert find("Meadowhall Interchange") == find("Meadowhall") and find("London Euston") != find("Euston Square")


@pytest.mark.parametrize("name, words", [("", "Give the name"), ("station", "Give the name"), ("Atlantis", "No station in England is called"), ("Cardiff Central", "No station in England is called"), ("Glasgow Central", "No station in England is called"), ("Victoria", "2 stations are called that"), ("Bethnal Green", "2 stations"), ("park", "stations match")])
def test_a_name_that_does_not_settle_it(name, words):
    with pytest.raises(CannotAnswer, match=words):
        around(name)


@pytest.mark.parametrize("where, words", [
    ("", "Give a full postcode"), ("Bayford", "ask for the station"), ("KT6", "only the first part of a postcode"), ("PE13", "only the first part of a postcode"), ("PE13 1", "only the first part of a postcode"), ("CF10 1EP", "covers England only"), ("ZZ1 1ZZ", "not a postcode in use"),
    ("EH1 1BB", "covers England only"), ("51.48, -3.18", "not in England"), ("55.95, -3.19", "not in England"), ("48.85, 2.35", "not in England"), ("0, 0", "not in England"), ("51.75, -1.95", "not within 800 m of a station"), ("999999999, 999999999", "not in England"),
])
def test_refusals_say_why(where, words):
    with pytest.raises(CannotAnswer, match=words):
        at(where)


def test_a_postcode_and_a_coordinate():
    a = at("kt64pe")
    assert a["place"]["found_by"] == "postcode KT6 4PE" and "middle of its addresses" in a["place"]["note"]
    assert "Surbiton, Kingston upon Thames" in [s["station"] for s in a["stations_within_800_m"]]
    m = [s["metres"] for s in a["stations_within_800_m"]]
    assert m == sorted(m) and max(m) <= 800
    b = at(f"{a['place']['easting']}, {a['place']['northing']}")
    assert b["street_block"] == a["street_block"] and "note" not in b["place"]


def test_warnings_where_they_belong():
    v = tables.stations()
    homes, young = v.homes_400 + v.homes_800, v.young_400 + v.young_800
    say = lambda i: " ".join(tool._around(int(i))["read_this"][:-3])  # noqa: E731
    assert "one farm or terrace changes the density" in say(homes.idxmin())
    assert "fewer homes than any group in the test" in say(find("Bayford")) and "fewer homes than" not in say(find("Surbiton"))
    assert "newer than the census" in say((young / homes.clip(lower=1)).where(homes > 1000).idxmax())
    assert "outside the outline of England" in say(v.outside.idxmax())
    assert "no building on the map" in say(find("Dagenham Dock")) and "no building on the map" not in say(find("Surbiton"))
    quiet = v.index[(homes > 1000) & (young / homes < 0.05) & (v.outside == 0) & (v.water_400 + v.water_800 < 5)][0]
    assert say(quiet) == ""


def test_every_station_has_an_answer():
    v = tables.stations()
    for i in v.index:
        a = tool._around(int(i))
        d = a["developed_land"]
        assert d["homes"] >= 0 and ("homes_per_hectare" in d) == (v.dev_400[i] + v.dev_800[i] >= model.SMALLEST_BLOCK)
        if "street_blocks" in a:
            s = a["street_blocks"]
            for value, (low, high) in ((s["middle_home_stands_at"], s["middle_home_range"]), *((s[f"homes_in_blocks_below_{x}"]["share"], s[f"homes_in_blocks_below_{x}"]["range"]) for x in (35, 45))):
                assert low <= value <= high, v.label[i]
        json.dumps(a, allow_nan=False)  # fails on a number that is not one
        assert not {"nan", "None"} & set(" ".join(a["read_this"]).split()), v.label[i]


def test_the_side_by_side_table_has_the_range_of_every_share():
    d = ranking()
    some = d[d.middle_home_block_per_hectare.notna()]
    for k in ("middle_home_block_per_hectare", "share_of_homes_in_blocks_below_35", "share_of_homes_in_blocks_below_45"):
        assert (some[f"{k}_low"] <= some[k]).all() and (some[k] <= some[f"{k}_high"]).all()
    r = ranking("Wokingham").set_index("station").loc["Reading Green Park"]
    s = around("Reading Green Park")["street_blocks"]["homes_in_blocks_below_35"]
    assert [r.share_of_homes_in_blocks_below_35_low, r.share_of_homes_in_blocks_below_35_high] == s["range"] and s["range"][1] - s["range"][0] > 0.4
    assert d.share_of_homes_with_no_mapped_building.dropna().between(0, 1).all()


def test_the_side_by_side_table():
    d = ranking("east hertfordshire")
    assert set(d.council) == {"East Hertfordshire"} and "Bayford" in set(d.station)
    assert d.developed_land_per_hectare.dropna().is_monotonic_increasing
    assert len(ranking()) == len(tables.stations()) and set(ranking("South East").region) == {"South East"}
    with pytest.raises(CannotAnswer, match="Did you mean"):
        ranking("Hertfordshire")
    with pytest.raises(CannotAnswer, match="No station is in a council or region called Cardiff"):
        ranking("Cardiff")


# what leaves the tool ------------------------------------------------------------------------------------------------------------------------------------


def test_the_spreadsheet_has_its_caution_in_every_row(tmp_path, capsys):
    f = tmp_path / "a.csv"
    assert cli.main(["list", "East Hertfordshire", "--csv", str(f)]) == 0
    rows = list(csv.DictReader(io.StringIO(f.read_text(encoding="utf-8-sig"))))
    assert len(rows) == len(ranking("East Hertfordshire"))
    assert all("not a breach" in r["caution"] and "31 March 2026" in r["date"] and "within 25 m" in r["developed_land_rule"] and r["developed_low"] for r in rows)


def test_the_map_file(tmp_path, capsys):
    g = shapes("Bayford")
    assert len(g["features"]) == len(tables.blocks_of(find("Bayford")))
    for x in g["features"]:
        ring = x["geometry"]["coordinates"][0]
        assert ring[0] == ring[-1] and all(-0.2 < lon < 0 and 51.7 < lat < 51.8 for lon, lat in ring) and "not a breach" in x["properties"]["caution"]
    f = tmp_path / "b.geojson"
    assert cli.main(["around", "Bayford", "--geojson", str(f)]) == 0 and json.loads(f.read_text(encoding="utf-8")) == json.loads(json.dumps(g))


def test_the_command_line(tmp_path, capsys):
    assert cli.main(["around", "Bayford"]) == 0
    out = capsys.readouterr().out
    assert "the whole circle" in out and "developed land" in out and "not a breach" in out and "nan" not in out
    assert cli.main(["at", "KT6 4PE", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["street_block"]["homes"] >= 0
    assert cli.main(["list", "Surrey Heath"]) == 0
    assert cli.main(["around", "Atlantis"]) == 2
    assert "No station in England is called" in capsys.readouterr().err
    assert cli.main(["list", "--csv", str(tmp_path / "no" / "n.csv")]) == 1
    assert "Could not write" in capsys.readouterr().err


def test_the_assistant_gets_the_reason():
    pytest.importorskip("mcp")
    from mcp.server.mcpserver.exceptions import ToolError

    from station_density import mcp_server

    assert mcp_server.density_around_station("Bayford")["place"]["station"] == "Bayford"
    assert mcp_server.stations_side_by_side("East Hertfordshire")[0]["caution"] == tool.CAUTION
    with pytest.raises(ToolError, match="No station in England is called"):
        mcp_server.density_around_station("Atlantis")
    with pytest.raises(ToolError, match="only the first part"):
        mcp_server.density_at_place("PE13")
