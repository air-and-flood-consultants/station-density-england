# station-density-england

**How many homes per hectare stand around this station now?**

Since August 2026 [national policy L3](https://www.gov.uk/guidance/national-planning-policy-framework-chapter-12-making-effective-use-of-land-l1-3) asks new housing near a well-connected station for at least 35 homes per hectare, or 45 where trains are frequent. It also asks schemes in settlements to help raise the density of the area. So planning officers have to know the density that is there.
When the rule was a draft, with 40 and 50 in it, officers in [North Hertfordshire](https://democracy.north-herts.gov.uk/documents/s30634/Appendix%20A%20NPPF%202026%20-%20North%20Hertfordshire%20Council%20Response.pdf) warned that it could force densities that do not suit country stations.
Officers in [East Herts](https://democracy.eastherts.gov.uk/documents/s71984/Proposed%20Reforms%20to%20the%20National%20Planning%20Policy%20Framework.pdf?J=1) worried about something else: that the draft would open Green Belt land round stations where development would not be sustainable, Bayford above all.

Pick a railway, Underground, tram or light rail station in England. The tool gives the homes per hectare within 800 m, on all land and on developed land, in two rings and street block by street block, each with a range.

- A **planning officer** writes down the density around a station before judging what a scheme does to it.
- An **architect or urban designer** sees which blocks near a site are dense and which are not, for a design and access statement.
- A **developer or a planning consultant** checks a claim about "local density" against the same figures as everyone else.

**A low figure here is not a breach of the policy.** The policy measures a new scheme on its own net developable area. This tool measures what stands around the station now, with streets, gardens, shops and schools. It does not say which stations count as well-connected, how many homes could be built, or how far it is on foot.

[Open the demo map](https://air-and-flood-consultants.github.io/station-density-england/) · [Method](docs/METHOD.md) · [Data and licences](DATA-LICENCES.md)

## What we found

**What counts as developed land:** all land within 25 m of a building, less open water, parks, playing fields, golf courses, allotments and cemeteries. We chose the 25 m. So every figure is also worked out at 15 m and 40 m.

- **Three in four stations have fewer than 35 homes per hectare of developed land around them now.** It is 76% of the 2,461 stations with 100 homes or more within 800 m (71% with the 15 m rule, 78% with the 40 m rule). At 1,709 stations the whole range is below 35, at 519 it is 35 or more, and at 233 it crosses 35.
- **The middle one of these 2,461 stations has 24 homes per hectare of developed land, and 16 over the whole circle.** The two figures answer different questions, so the tool always gives both.
- **London is another world.** Its middle station has 47 on developed land, and 33% of its stations are below 35. In other towns and cities the middle is 23 and 86% are below. All 453 stations in rural places are below 35, and their middle is 12.
- **One circle holds very different streets.** Around Hitchin developed land has 28 homes per hectare. Of the homes there, 70% stand in street blocks below 35 and the rest in denser ones.
- **Bayford** has about 142 homes within 800 m: 5.2 per hectare of developed land (range 3.2 to 8.6) and 0.7 over the whole circle.

| Stations in | Stations | Whole circle, middle | Developed land, middle | Half are between | Below 35 |
|---|---|---|---|---|---|
| London | 595 | 37 | 47 | 31 to 71 | 33% |
| other towns and cities | 1,413 | 16 | 23 | 18 to 30 | 86% |
| rural places | 453 | 3.4 | 12 | 7.8 to 16 | 100% |

Six stations as examples:

| Station | Homes within 800 m | Whole circle | Developed land | Range | Homes in blocks below 35 |
|---|---|---|---|---|---|
| Bayford | 142 | 0.7 | 5.2 | 3.2 to 8.6 | 100% |
| Knebworth | 1,871 | 9.3 | 16 | 14 to 20 | 100% (98% to 100%) |
| Hitchin | 4,234 | 21 | 28 | 26 to 32 | 70% |
| Reading | 7,012 | 35 | 47 | 38 to 59 | 7% |
| Surbiton | 9,073 | 45 | 49 | 46 to 54 | 15% (11% to 15%) |
| Pimlico | 20,619 | 103 | 143 | 134 to 156 | 1% |

In brackets: the lowest and highest share with the 15 m, 25 m and 40 m rules, where they differ. At 115 of the 2,461 stations they are more than 20 points apart, and at 15 more than 40 points. At Reading Green Park the share is 9%, but it could be 2% to 90%. The tables and spreadsheets show it for every station.

## How good is it?

No open list says how many homes stand in each street in 2026. The finest one is the council tax list by small census area, and the tool uses it. So we tested one step up: told only the homes of areas about five times as large, how well does the method say those of the small ones around each station? Councils were held back from every choice.

**A plain sum does as well as this tool in that test.** The sum takes the households of 2021 in each small area and adds one home for each address point in a newer postcode. Our own idea, the census count of each postcode, adds nothing there.

| Method | Middle error | One in ten is out by more than |
|---|---|---|
| Shared by area of land | 17.64% | 81.6% |
| Shared by address points | 4.53% | 17.7% |
| Machine learning, without the census by postcode | 1.97% | 7.9% |
| Shared by the households of 2021 | 1.86% | 9.0% |
| This tool, with new postcodes by machine learning | 1.34% | 6.0% |
| **This tool** | **1.25%** | **5.4%** |
| **Plain sum: households of 2021 plus address points in newer postcodes** | **1.24%** | **5.2%** |

- That is for 1,501 groups of census areas in 175 councils. The middle error of the tool was 1.25% (95% range 1.13% to 1.44%). The plain sum was better in 105 of the councils and the tool in 70. With 20 other ways to divide the councils the tool had 1.25% to 1.48% and the plain sum 1.26% to 1.44%.
- **Why the tool still uses the census by postcode:** a plain sum gives the homes of a whole area. A circle or a street cuts through areas, and then something has to say where in the area the homes are. We compared two ways to do that, in 2021. Placing them by address points gave another count than the census by postcode: 2.5% apart at the middle station, and 7.1% at the middle rural one. That shows that the choice matters. It does not show how right the tool is, and our test cannot show that either.
- **The gain over the census of 2021 alone comes from counting new postcodes.** In the quarter of groups that grew fastest the tool was 2.9% out and the census 5.7%. In the other three quarters it was 1.1% against 1.3%.
- **The range held 86% of the counts.** It was built to hold 80%. In rural places it held 81%. Where homes grew fastest it held 78%. Our first range held only 58% there, so we added a part for new homes. We did that after we had seen the test.
- **Developed land and street blocks could not be tested**, because nobody publishes a count of either. The width of the range of a block is borrowed from a rougher method.

## Use it

Not a programmer? The [demo map](https://air-and-flood-consultants.github.io/station-density-england/) needs nothing installed. Type the name of a station, or pick a council to see its stations side by side and save them as a spreadsheet.

The rest is for whoever looks after your data. You need [Python](https://www.python.org/downloads/) 3.10 or later. Open a terminal (Terminal on a Mac, PowerShell on Windows) and type these lines one at a time. They make a folder called `density` and put the tool in it.

On a Mac:

```bash
python3 -m venv density
density/bin/python -m pip install https://github.com/air-and-flood-consultants/station-density-england/archive/refs/heads/main.zip
density/bin/station-density around "Hitchin"
```

On Windows:

```powershell
py -m venv density
density\Scripts\python -m pip install https://github.com/air-and-flood-consultants/station-density-england/archive/refs/heads/main.zip
density\Scripts\station-density around "Hitchin"
```

The answer has these lines in it:

```text
  Within 800 m                     homes             range  hectares  homes/ha         range
  the whole circle                 4,234    4,114 to 4,353       201        21      20 to 22
  developed land                   4,234    4,114 to 4,353       151        28      26 to 32
Developed land around this station holds 28 homes per hectare: below 35.
```

The examples below leave out the `density/bin/` or `density\Scripts\` in front.

**One place.** Give a full postcode, or latitude and longitude. The answer is the street block it is in, and the stations within 800 m.

```bash
station-density at "KT6 4PE"
```

**A council's stations side by side**, on the screen or as a spreadsheet with the caution in every row. A region, or all of England, works too.

```bash
station-density list "East Hertfordshire"
station-density list "East Hertfordshire" --csv stations.csv
```

**The street blocks as a map file** (GeoJSON) for QGIS or another map program. A block that lies inside another one comes later in the file and is drawn on top of it:

```bash
station-density around "Hitchin" --geojson hitchin.geojson
```

Add `--json` to get every number.

### With an AI assistant

The same three questions are available to Claude, ChatGPT and other assistants that can use tools through the Model Context Protocol (MCP), the common way to plug a program into an assistant. Install with the extra part, then add a local server that runs `station-density-mcp` from the same folder:

```bash
density/bin/python -m pip install "station-density-england[mcp] @ https://github.com/air-and-flood-consultants/station-density-england/archive/refs/heads/main.zip"
```

## What is new here

Density around stations has been measured before, and well. We found no open table that gives it for every station in England, on developed land and by street block, with a test of the counts.

- Centre for Cities, [Mind the density gap](https://www.centreforcities.org/publication/mind-the-density-gap-how-britains-big-cities-can-build-more-homes-near-train-stations/) (September 2026), measures the floor space of homes within 800 m of stations in 12 big British cities and compares it with France and Japan. It gives results by city. We did not find its figures for single stations.
- [Curtography](https://curtography.uk/2026/06/27/a-propensity-for-density-part-1/) by Russell Curtis maps homes per hectare in London's suburbs on a grid of 250 m, and looks at the land near stations.
- [Housing around Rural Stations](https://ruralstations.russellcurtis.co.uk/), also by Russell Curtis, looks at how many homes could be built near rural stations. This tool measures only what stands there.
- [Livedin](https://livedin.co.uk/nppf-2026/stations) and [LandInsight](https://land.tech/blog/how-to-find-nppf-station-connectivity-sites-in-landinsight) (paid) show which stations may count under the policy. This tool leaves that question to them and to the council.
- The [census maps of the ONS](https://www.ons.gov.uk/census/maps/) show people per square kilometre by census area, in 2021.

If you know of another open tool, please open an issue and we will link to it.

## Limits

- **Homes are those on the council tax list of 31 March 2026.** Empty and second homes are on it. A student hall or a care home may count as one home, or not at all. Homes finished since then are missing.
- **Inside a small census area, homes are placed by the census of 2021 and by address points.** A new block of flats can have its address points before anyone can move in. Where many homes are new, the tool says so and the range is wider.
- **Small places are outside the test.** The smallest group in it had 470 homes. At 197 of the 2,461 stations the circle has fewer, and the tool says so. At another 136 stations it has under 100 homes, and there the density says little.
- **Developed land is a rule, not a fact.** The rule decides on which side of 35 a station falls at 164 stations. A school, a car park next to a shop or a works yard counts as developed. A wood with no building near does not.
- **Some homes have no building on the map near them.** The map leaves out the smallest buildings and can lack new ones. Such homes are counted but add no developed land, so the density can read too high. At the middle station it is 0.6% of the homes. At 39 stations, Bayford among them, it is more than 10%, and there the tool gives the density without them too.
- **Some places are two stations.** Newcastle's railway station and the Metro stop next to it have two names and are two entries. 28 of the 2,461 stations are within 150 m of another one. With one of each kept, the share below 35 is still 76%.
- **A street block goes to the middle of the streets around it**, so its figure is lower than that of a building plot. Dead-end streets do not divide a block. So a whole estate of them can be one block. Blocks with fewer than 5 homes get no density.
- **800 m is a straight line** from the station's point on the map. A river or a railway can make the walk much longer.
- **England only.** Near Wales and the coast part of a circle is outside England. Homes there are not counted, and the tool says how much it is.
- **Stations are those with regular trains or trams in December 2026**, from the government's list, less heritage lines and stops that are not open yet, which we took out by hand. If one is wrong, please tell us.

## Rebuild it

`data/` holds the small tables the tool needs. To build them again, download this repo, open a terminal in its folder and give `<folder>` as a full path outside it. About 1 GB is downloaded and kept. The maps come on top of that, square by square, and each is read and deleted again. Allow an hour or two.

```bash
python -m pip install -e ".[build,mcp,test]"
python scripts/fetch_counts.py --raw <folder>
python scripts/fetch_areas.py --raw <folder>
python scripts/read_stations.py --raw <folder>
python scripts/read_addresses.py --raw <folder>
python scripts/read_map.py --raw <folder>
python scripts/build_stations.py --raw <folder>
python scripts/evaluate.py --raw <folder>
python scripts/build_data.py --raw <folder>
python scripts/make_map.py
python -m pytest
```

## Licence

Code: Apache 2.0. Data: Open Government Licence v3.0, see [DATA-LICENCES.md](DATA-LICENCES.md). Made by [Air & Flood Consultants](https://www.airandfloodconsultants.co.uk).
