"""Every number in the README, the METHOD and the page equals results/metrics.json or the tool's own answer."""

import json
import re
from pathlib import Path

import pytest

from station_density import cli, tables, tool

ROOT = Path(__file__).resolve().parents[1]
M = json.loads((ROOT / "results/metrics.json").read_text())
README, METHOD, PAGE = ((ROOT / f).read_text(encoding="utf-8") for f in ("README.md", "docs/METHOD.md", "docs/index.html"))
FLAT, FLAT_METHOD = (" ".join(t.split()) for t in (README, METHOD))
NOW, T, WAY, C, OTHER, W = M["stations_now"], M["test_half"], M["test_half"]["methods"], M["choosing_half"], M["other_divisions"], M["widths"]
EVERY, KIND = NOW["all"], NOW["by_kind"]
NAMES = {"area": "Shared by area of land", "points": "Shared by address points", "trees": "Machine learning, without the census by postcode", "census": "Shared by the households of 2021", "tool_trees": "This tool, with new postcodes by machine learning", "tool": "This tool", "plain": "Plain sum: households of 2021 plus address points in newer postcodes"}


def pct(x):
    return f"{x:.0%}"


def rows(text, start):
    """The cells of every table row that begins with these words."""
    return [[c.strip() for c in v.replace("*", "").strip("|").split("|")][1:] for v in text.splitlines() if v.replace("*", "").startswith(f"| {start} |")]


def two(v, d=2):
    return f"{v[0]:.{d}f} to {v[1]:.{d}f}"


def far(x):
    """No minus sign before a nought."""
    s = f"{x:.1f}"
    return "0.0" if s == "-0.0" else s


@pytest.mark.parametrize("k", NAMES)
def test_the_tables_of_methods(k):
    w = WAY[k]
    assert rows(README, NAMES[k]) == [[f"{w['middle']:.2f}%", f"{w['worst_tenth']:.1f}%"]]
    assert rows(METHOD, NAMES[k]) == [[f"{w['middle']:.2f}", two(w["middle_95pct"]), f"{w['worst_tenth']:.1f}", far(w["signed"])]]


@pytest.mark.parametrize("k", ["London", "other towns and cities", "rural", "all"])
def test_the_tables_of_stations(k):
    d, name = {**KIND, "all": EVERY}[k], {**tool.KINDS, "all": "all of England"}[k]
    q = d["developed_land"]
    land = [tool.plain(q[x]) for x in ("0.25", "0.5", "0.75")]
    if k != "all":
        assert rows(README, name) == [[f"{d['stations']:,}", tool.plain(d["whole_circle"]["0.5"]), land[1], f"{land[0]} to {land[2]}", pct(d["developed_below_35"])]]
        u = tool.usual(k)
        assert [u["stations"], tool.plain(u["middle"]), *map(tool.plain, u["half_between"])] == [d["stations"], land[1], land[0], land[2]]
    assert [f"{d['stations']:,}", *land, *(pct(d[f"developed_below_35{x}"]) for x in ("", "_tight", "_loose")), pct(d["developed_below_45"]), tool.plain(d["middle_home"]["0.5"])] in rows(METHOD, name)


@pytest.mark.parametrize("name", ["Bayford", "Knebworth", "Hitchin", "Reading", "Surbiton", "Pimlico"])
def test_the_table_of_examples(name):
    a = tool.around(name)
    d = a["developed_land"]
    assert rows(README, name) == [[f"{d['homes']:,}", tool.plain(a["whole_circle"]["homes_per_hectare"]), tool.plain(d["homes_per_hectare"]), " to ".join(map(tool.plain, d["range"])), cli._share(a["street_blocks"]["homes_in_blocks_below_35"])]]


def test_the_table_of_parts():
    parts = {**{tool.KINDS[k]: v for k, v in M["by_kind"].items()}, "one census area": M["by_areas"]["1"], "2 or 3 census areas": M["by_areas"]["2 or 3"], "4 or more census areas": M["by_areas"]["4 or more"], "the quarter that grew most since 2021": M["fastest_growing_quarter"], "the other three quarters": M["the_other_three_quarters"]}
    for name, d in parts.items():
        assert [f"{d['rings']:,}", *(f"{d[m]['middle']:.1f}" for m in ("tool", "plain", "census", "points")), pct(d["inside"])] in rows(METHOD, name), name


def test_the_table_of_cut_circles():
    for k, d in M["cut_circles"].items():
        name = {**tool.KINDS, "all": "all of England"}[k]
        assert [f"{d['circles']:,}", f"{d['middle']:.1f}", f"{d['worst_tenth']:.1f}"] in rows(METHOD, name), name


def test_the_readme_findings():
    span, fast, slow = NOW["range_against_35"], M["fastest_growing_quarter"], M["the_other_three_quarters"]
    hitchin, bayford = tool.around("Hitchin"), tool.around("Bayford")
    land, better, cut = bayford["developed_land"], T["councils_better_than"]["plain"], M["cut_circles"]
    wide, bare, twins, park = NOW["share_below_35_range"], NOW["homes_with_no_mapped_building"], NOW["within_150_m_of_another"], tool.around("Reading Green Park")["street_blocks"]["homes_in_blocks_below_35"]
    for words in (
        f"It is {pct(EVERY['developed_below_35'])} of the {EVERY['stations']:,} stations with 100 homes or more within 800 m ({pct(EVERY['developed_below_35_tight'])} with the 15 m rule, {pct(EVERY['developed_below_35_loose'])} with the 40 m rule). "
        f"At {span['all_of_it_below']:,} stations the whole range is below 35, at {span['all_of_it_at_or_above']} it is 35 or more, and at {span['crosses']} it crosses 35.",
        f"The middle one of these {EVERY['stations']:,} stations has {EVERY['developed_land']['0.5']:.0f} homes per hectare of developed land, and {EVERY['whole_circle']['0.5']:.0f} over the whole circle.",
        f"Its middle station has {KIND['London']['developed_land']['0.5']:.0f} on developed land, and {pct(KIND['London']['developed_below_35'])} of its stations are below 35. In other towns and cities the middle is {KIND['other towns and cities']['developed_land']['0.5']:.0f} and {pct(KIND['other towns and cities']['developed_below_35'])} are below. "
        f"All {KIND['rural']['stations']} stations in rural places are below 35, and their middle is {KIND['rural']['developed_land']['0.5']:.0f}.",
        f"Around Hitchin developed land has {tool.plain(hitchin['developed_land']['homes_per_hectare'])} homes per hectare. Of the homes there, {pct(hitchin['street_blocks']['homes_in_blocks_below_35']['share'])} stand in street blocks below 35",
        f"has about {land['homes']} homes within 800 m: {tool.plain(land['homes_per_hectare'])} per hectare of developed land (range {tool.plain(land['range'][0])} to {tool.plain(land['range'][1])}) and {tool.plain(bayford['whole_circle']['homes_per_hectare'])} over the whole circle",
        f"That is for {T['rings']:,} groups of census areas in {T['councils']} councils. The middle error of the tool was {WAY['tool']['middle']:.2f}% (95% range {WAY['tool']['middle_95pct'][0]:.2f}% to {WAY['tool']['middle_95pct'][1]:.2f}%). "
        f"The plain sum was better in {better[1]} of the councils and the tool in {better[0]}. With {OTHER['count']} other ways to divide the councils the tool had {OTHER['tool']['lowest']:.2f}% to {OTHER['tool']['highest']:.2f}% and the plain sum {OTHER['plain']['lowest']:.2f}% to {OTHER['plain']['highest']:.2f}%.",
        f"{cut['all']['middle']:.1f}% apart at the middle station, and {cut['rural']['middle']:.1f}% at the middle rural one",
        f"At {wide['wider_than_20_points']} of the {EVERY['stations']:,} stations they are more than 20 points apart, and at {wide['wider_than_40_points']} more than 40 points. At Reading Green Park the share is {pct(park['share'])}, but it could be {pct(park['range'][0])} to {pct(park['range'][1])}.",
        f"At the middle station it is {bare['middle_share']:.1%} of the homes. At {bare['stations_warned']} stations, Bayford among them, it is more than 10%",
        f"{twins['stations']} of the {EVERY['stations']:,} stations are within 150 m of another one. With one of each kept, the share below 35 is still {pct(twins['developed_below_35'])}.",
        f"the tool was {fast['tool']['middle']:.1f}% out and the census {fast['census']['middle']:.1f}%. In the other three quarters it was {slow['tool']['middle']:.1f}% against {slow['census']['middle']:.1f}%.",
        f"The range held {pct(T['inside'])} of the counts.** It was built to hold 80%. In rural places it held {pct(M['by_kind']['rural']['inside'])}. Where homes grew fastest it held {pct(fast['inside'])}. Our first range held only {pct(fast['inside_first_range'])} there",
        f"The smallest group in it had {M['homes_in_the_smallest_ring']:.0f} homes. At {NOW['fewer_homes_than_in_the_test']} of the {EVERY['stations']:,} stations the circle has fewer, and the tool says so. At another {NOW['under_100_homes']} stations it has under 100 homes",
        f"on which side of 35 a station falls at {NOW['land_rule_decides_the_side_of_35']} stations",
    ):
        assert words in FLAT, words
    # words that are claims
    gap = WAY["plain"]["more_than_the_tool_95pct"]
    assert gap[0] < 0 < gap[1] and WAY["plain"]["middle"] <= WAY["tool"]["middle"]  # "a plain sum does as well"
    assert pct(twins["developed_below_35"]) == pct(EVERY["developed_below_35"]) and "no building on the map" in " ".join(bayford["read_this"])
    assert KIND["rural"]["developed_below_35"] == 1 and OTHER["tool_better_than_census"] == OTHER["tool_better_than_points"] == OTHER["count"]
    assert 0.74 < EVERY["developed_below_35"] < 0.77 and NOW["stations"] == len(tables.stations()) == EVERY["stations"] + NOW["under_100_homes"]
    assert sum(span.values()) == EVERY["stations"]


def test_the_method_findings():
    c, p, fast = C["methods"], M["postcodes_test_half"], M["fastest_growing_quarter"]
    tried = [c[f"new_{x}"]["middle"] for x in ("0.6", "0.7", "0.8", "0.9", "1.1")] + [c["tool"]["middle"]]
    points, census, plain = (T["councils_better_than"][k] for k in ("points", "census", "plain"))
    rural, gap, known = KIND["rural"], WAY["plain"]["more_than_the_tool_95pct"], M["told_the_answer"]
    wide, bare, twins = NOW["share_below_35_range"], NOW["homes_with_no_mapped_building"], NOW["within_150_m_of_another"]
    for words in (
        f"The plain sum less the tool is {gap[0]:.2f} to +{gap[1]:.2f} points (95% range). The tool was better in {plain[0]} of the {T['councils']} councils and worse in {plain[1]}.",
        f"The plain sum had {c['plain']['middle']:.2f} there too.", f"and better than the plain sum in {OTHER['tool_better_than_plain']}.",
        f"That is {known['share_of_homes']:.1%} of the homes of a group on average. In the {known['groups_with_none']['rings']:,} groups with no whole MSOA the middle error of the tool was {known['groups_with_none']['tool']['middle']:.2f} and that of the plain sum {known['groups_with_none']['plain']['middle']:.2f}.",
        f"at the {M['cut_circles']['all']['circles']:,} stations with 100 households or more in the circle",
        f"more than 20 points apart at {wide['wider_than_20_points']} of the {EVERY['stations']:,} stations, and more than 40 points at {wide['wider_than_40_points']}.",
        f"At the middle station that is {bare['middle_share']:.1%} of the homes. At {bare['stations_warned']} stations it is more than 10%, and the highest is {pct(bare['highest_share'])}.",
        f"{twins['stations']} of the {EVERY['stations']:,} stations are within 150 m of another one with a different name", f"With one of each kept there are {twins['left_when_one_of_each_is_kept']:,}. The share below 35 is then {pct(twins['developed_below_35'])} and the middle {twins['developed_land_middle']:.0f}, as before.",
        f"There are {NOW['stations']:,}.", f"(LSOA, about {M['lsoa_homes_middle']:.0f} homes)", f"There are {M['homes_2026']:,.0f} in England", f"the {M['address_points'] / 1e6:.1f} million address points", f"About {M['homes_in_new_postcodes_share']:.1%} of all homes are placed that way",
        f"That touches {NOW['outside_england']} stations", f"depends on that choice at {NOW['land_rule_decides_the_side_of_35']} of {EVERY['stations']:,} stations", f"{NOW['under_100_homes']} stations have fewer than 100 homes in the circle",
        f"With the 15 m rule {round(rural['developed_below_35_tight'] * rural['stations'])} of the {rural['stations']} rural stations are below 35, not all.",
        f"(MSOA, about {M['msoa_homes_middle']:,.0f} homes)", f"The middle group in the test has {M['homes_in_the_middle_ring']:,.0f} homes, the smallest {M['homes_in_the_smallest_ring']:.0f}.",
        f"40% were used to choose ({C['rings']} groups), 60% for the test ({T['rings']:,} groups in {T['councils']} councils). {M['rings_same_as_another']} stations have the same group as another and count once. {M['rings_left_out_on_both_sides']} groups",
        f"leaves the census out altogether. The tool was better in {points[0]} of the {T['councils']} councils.", f"The tool was better in {census[0]} councils and worse in {census[1]}.",
        f"There the tool had {c['tool']['middle']:.2f}, new postcodes by machine learning {c['tool_trees']['middle']:.2f}, the households of 2021 {c['census']['middle']:.2f}, trees alone {c['trees']['middle']:.2f}, address points {c['points']['middle']:.2f} and area {c['area']['middle']:.2f}.",
        f"The errors were {min(tried):.2f} to {max(tried):.2f}, so we took 1", f"With no weight for new postcodes it was {c['new_0']['middle']:.2f}.",
        f"**With {OTHER['count']} other ways to divide the councils** the tool had {OTHER['tool']['lowest']:.2f} to {OTHER['tool']['highest']:.2f}, the plain sum {OTHER['plain']['lowest']:.2f} to {OTHER['plain']['highest']:.2f}, the households of 2021 {OTHER['census']['lowest']:.2f} to {OTHER['census']['highest']:.2f} and address points {OTHER['points']['lowest']:.2f} to {OTHER['points']['highest']:.2f}.",
        f"{W['ring'][0]} times the homes, the square of {W['ring'][1]:g} times the homes, and the square of {W['ring'][2]} times the homes in new postcodes",
        f"In the test half it held {pct(T['inside'])}. With the {OTHER['count']} other divisions it held {pct(OTHER['inside']['lowest'])} to {pct(OTHER['inside']['highest'])}.",
        f"In the test it held {pct(T['inside_first_range'])} overall, but only {pct(fast['inside_first_range'])} in the quarter that grew most.", f"and now holds {pct(fast['inside'])} there",
        f"It is {W['block'][0]} times the homes under the root", "the count of homes could not be tested, and the width of the range is borrowed", f"({p['points']['groups']:,} of them with 5 homes or more)", f"the middle error was {p['points']['middle']:.1f}%, and the range held {pct(p['range']['inside'])} of the counts",
        f"Where it said 5 to 14 homes it held {pct(p['range']['5 to 14'])}, at 40 or more {pct(p['range']['40 or more'])}. Where it said fewer than 5 it held only {pct(p['range']['0 to 4'])}",
        f"{p['trees']['middle']:.1f}% against {p['points']['middle']:.1f}%", f"{NOW['fewer_homes_than_in_the_test']} stations with 100 homes or more have fewer homes in the circle than the smallest group",
    ):
        assert words in FLAT_METHOD, words
    assert W["block"][1] == 0 and W["block"][2] == W["ring"][2]
    best = min(v["middle"] for v in c.values())
    assert c["tool"]["middle"] <= 1.1 * best  # the rule set before


def test_the_example_in_the_readme_runs_as_written(capsys):
    assert cli.main(["around", "Hitchin"]) == 0
    out = capsys.readouterr().out
    for line in filter(None, re.search(r"```text\n(.*?)```", README, re.S)[1].splitlines()):
        assert line in out, line
    for command in re.findall(r"^station-density (at|list|around) \"([^\"]+)\"", README, re.M):
        assert cli.main([*command]) == 0, command


def test_the_page_quotes_the_results():
    for words in (f"{EVERY['developed_land']['0.5']:.0f} per hectare</b>", f"{pct(EVERY['developed_below_35'])} of stations</b>", f"{WAY['tool']['middle']:.1f}% out</b>", f"in {T['councils']} councils held back from every choice. A plain sum of census and address counts does as well: {WAY['plain']['middle']:.1f}%. Address points alone: {WAY['points']['middle']:.1f}%. The census of 2021 alone: {WAY['census']['middle']:.1f}%",
                  f"{pct(KIND['London']['developed_below_35'])} in London, {pct(KIND['other towns and cities']['developed_below_35'])} in other towns and cities, {pct(KIND['rural']['developed_below_35'])} in rural places", tool.LAND_RULE, tool.NOT_A_BREACH, tool.small(), tool.PLAIN_SUM, tool.CUTS, tool.BLOCK_UNTESTED, "<b>A plain sum does as well as this tool</b>"):
        assert words in PAGE, words
    assert "stations agree" not in PAGE and "display='none';$('go')" not in PAGE  # the checks of scripts/check_page.py must not be published


def test_plain_words():
    for name in ("README.md", "docs/METHOD.md", "DATA-LICENCES.md", "scripts/page.js", "scripts/make_map.py", "src/station_density/tool.py", "src/station_density/cli.py"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "\u2014" not in text and "\u2013" not in text, name
