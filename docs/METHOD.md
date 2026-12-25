# Method

The question: how many homes per hectare stand within 800 m of a station in England now, on all land, on developed land and street block by street block? The test: say the homes of small census areas in councils that were held back, and compare with the council tax list.

## The policy, and what this is not

[Policy L3](https://www.gov.uk/guidance/national-planning-policy-framework-chapter-12-making-effective-use-of-land-l1-3) of the National Planning Policy Framework of August 2026 does two things that need a density.

- Paragraph 2(a): housing and mixed schemes within settlements should help raise the density of the area, unless there is a clear reason not to. For that, one has to know the density that is there. This tool gives a figure for it.
- Paragraph 2(c): near a well-connected station a scheme should have at least 35 homes per hectare, or 45 where the service is at least twice the least that counts. There are exceptions, for small sites among others.

The minimum is "within the net developable area of the site". The [glossary](https://www.gov.uk/guidance/national-planning-policy-framework-annex-b-glossary) leaves main roads, parks and open spaces out of that. The land measured here still has streets, schools, shops and works in it. So a figure here cannot be held against 35 or 45 as if it were a site. The lines at 35 and 45 are drawn as landmarks only.

The tool does not say which stations are well-connected, how many homes could be built, or how far a home is on foot.

## Stations

Positions come from the national list of stops (NaPTAN) of December 2026: rail stations, Underground, DLR, tram and metro stops. There are 2,597.

- Left out by hand: heritage lines, stations without regular trains, second entries for the same station, and 12 stops of the West Midlands Metro that are in the list but had no trams yet in December 2026 (the line to Dudley, and the line past Millennium Point).
- Stations opened in 2026 are in, such as Cambridge South, Okehampton Interchange and Bristol Brabazon.
- A rail station and a stop with the same name within 400 m are one, at the position of the rail station. "London Euston" and "Euston" are the same name for this.
- The council, the region and the kind of place are those of the nearest address. "Rural" and "urban" are the ONS classes of 2021. London is apart.

## Homes

1. The number of homes in each small census area (LSOA, about 720 homes) is that of the council tax list of 31 March 2026. It is rounded to 10. There are 25,953,200 in England.
2. They are shared among the 35.7 million address points of the ONS address list of December 2026. Many points are not homes: shops, offices, garages, plots.
3. So each point has a weight: the households the census of 2021 counted in its postcode, divided by the address points in the postcode. A postcode full of offices gets little or nothing.
4. A postcode that came into use after the census gets one home for each address point. About 4.2% of all homes are placed that way.
5. Homes in a circle or a block are the sum of its points.

Every home is placed. No small area was left without a place for its homes.

## Land

Everything is measured in squares of 5 m, from OS OpenMap Local and OS Open Greenspace (October 2026).

- **Whole circle:** 201 hectares, whatever is in it. Where the circle crosses the coast or a border, homes outside England are not counted, and the tool says how much of the circle that is. That touches 388 stations.
- **Developed land:** land within 25 m of a building, less open water, parks, playing fields, golf courses, allotments and cemeteries. The 25 m is our choice, made before any density was compared with 35. Every figure is worked out again at 15 m and at 40 m. The side of 35 on which a station falls depends on that choice at 164 of 2,461 stations.
- **Street blocks:** the pieces of land enclosed by roads, railways and water, up to the middle of the road. Dead-end streets and footpaths do not divide a block, so a whole estate of cul-de-sacs can be one. The density of a block is its homes on its developed land. A block with fewer than 5 homes, or with less than 0.1 hectares of developed land, gets no density. A block that runs on for more than 1.2 km from the station is cut there, and the tool says so.
- **The block of the middle home:** line up all homes in the circle by the density of their block. The middle home has as many homes in denser blocks as in less dense ones. This says more about where people live than the average over the land does.

## Results for all stations

136 stations have fewer than 100 homes in the circle and are left out here.

| Stations in | Stations | Developed land, lower quarter | middle | upper quarter | Below 35 | Below 35 at 15 m | Below 35 at 40 m | Below 45 | Middle home's block, middle |
|---|---|---|---|---|---|---|---|---|---|
| London | 595 | 31 | 47 | 71 | 33% | 28% | 37% | 48% | 54 |
| other towns and cities | 1,413 | 18 | 23 | 30 | 86% | 81% | 88% | 94% | 28 |
| rural places | 453 | 7.8 | 12 | 16 | 100% | 100% | 100% | 100% | 13 |
| all of England | 2,461 | 17 | 24 | 34 | 76% | 71% | 78% | 84% | 28 |

With the 15 m rule 451 of the 453 rural stations are below 35, not all.

## The test

No open count of 2026 is finer than the LSOA, and the tool uses it. So the test is one step up. Every method is told only the homes of the next larger area (MSOA, about 3,610 homes) and must say those of its LSOAs.

- **What is scored:** for each station the LSOAs whose middle is within 800 m, added up. Where there is none, the one with the nearest middle. The middle group in the test has 3,260 homes, the smallest 470.
- **Held out:** whole councils, divided once at random. 40% were used to choose (882 groups), 60% for the test (1,501 groups in 175 councils). 59 stations have the same group as another and count once. 155 groups with areas in councils on both sides are in neither.
- **Score:** the error in per cent of the count. "Middle" is the error that half of the groups are under.

| Method | Middle error | 95% range | One in ten over | On average too high by |
|---|---|---|---|---|
| Shared by area of land | 17.64 | 15.11 to 22.91 | 81.6 | -2.8 |
| Shared by address points | 4.53 | 4.03 to 5.23 | 17.7 | 1.9 |
| Machine learning, without the census by postcode | 1.97 | 1.78 to 2.25 | 7.9 | 0.0 |
| Shared by the households of 2021 | 1.86 | 1.61 to 2.19 | 9.0 | -0.4 |
| This tool, with new postcodes by machine learning | 1.34 | 1.22 to 1.55 | 6.0 | -0.5 |
| This tool | 1.25 | 1.13 to 1.44 | 5.4 | -0.4 |
| Plain sum: households of 2021 plus address points in newer postcodes | 1.24 | 1.10 to 1.42 | 5.2 | -0.4 |

The 95% ranges come from drawing whole councils again 2,000 times.

- **The plain sum** is the same data without the idea of the census by postcode: the households of 2021 in each LSOA, plus one home for each address point in a newer postcode. **It does as well as the tool.** The plain sum less the tool is -0.10 to +0.05 points (95% range). The tool was better in 70 of the 175 councils and worse in 105. We had not scored this rival at first. A reviewer did, and we added it.
- **Shared by address points** leaves the census out altogether. The tool was better in 169 of the 175 councils.
- **Shared by the households of 2021** is the census alone, scaled to today. The tool was better in 120 councils and worse in 55. The plain sum shows that this gain comes from counting the new postcodes.
- **Machine learning** is boosted trees. They learn from other councils how many homes an address point stands for. They see how many addresses share a position, how crowded the area is, the type of place and the homes of the larger area. They do not see the census count of the postcode.

**The choice.** The rule was set before: take the simplest method within a tenth of the best on the choosing half. There the tool had 1.58, new postcodes by machine learning 1.66, the households of 2021 2.06, trees alone 2.37, address points 4.60 and area 21.02. For the weight of a point in a new postcode we tried 0.6 to 1.1 there. The errors were 1.51 to 1.60, so we took 1, one home for each point. With no weight for new postcodes it was 2.12.

The plain sum had 1.58 there too. It is simpler than the tool, so for whole census areas our rule would have chosen it. We kept the census by postcode because the tool has to do one thing more, which the test does not ask: say where in an area the homes are.

**With 20 other ways to divide the councils** the tool had 1.25 to 1.48, the plain sum 1.26 to 1.44, the households of 2021 1.82 to 2.16 and address points 4.23 to 4.91. The tool was better than address points and the households of 2021 in all 20, and better than the plain sum in 7.

| Groups | Number | This tool | Plain sum | Households of 2021 | Address points | Inside the range |
|---|---|---|---|---|---|---|
| London | 351 | 0.9 | 0.8 | 1.3 | 2.4 | 93% |
| other towns and cities | 868 | 1.2 | 1.2 | 1.6 | 4.7 | 86% |
| rural places | 282 | 2.7 | 2.6 | 3.6 | 9.1 | 81% |
| one census area | 316 | 2.7 | 2.6 | 3.9 | 9.8 | 80% |
| 2 or 3 census areas | 309 | 1.8 | 1.8 | 2.4 | 6.5 | 84% |
| 4 or more census areas | 876 | 0.9 | 0.9 | 1.3 | 2.9 | 89% |
| the quarter that grew most since 2021 | 361 | 2.9 | 2.9 | 5.7 | 5.9 | 78% |
| the other three quarters | 1,140 | 1.1 | 1.0 | 1.3 | 4.2 | 89% |

So where little was built the census of 2021 alone is nearly as good. The gain is where homes were added, and the plain sum has it as well.

**Where every method was told the answer.** Some groups hold a whole MSOA, and its homes were given. That is 7.2% of the homes of a group on average. In the 1,315 groups with no whole MSOA the middle error of the tool was 1.39 and that of the plain sum 1.37.

**What the census by postcode is for.** A circle and a street block cut through census areas. Then the plain sum is not enough: the homes have to be put somewhere inside the area. We compared two ways to do it for 2021, at the 2,454 stations with 100 households or more in the circle. Both were told the households of each LSOA. One placed them by address points, the other by the census count of each postcode, as the tool does. The number of homes in the circle of 800 m differed by this much, in per cent:

| Circles in | Number | Middle difference | One in ten over |
|---|---|---|---|
| London | 596 | 1.2 | 4.8 |
| other towns and cities | 1,428 | 2.6 | 11.3 |
| rural places | 430 | 7.1 | 24.2 |
| all of England | 2,454 | 2.5 | 12.9 |

So the choice matters, most of all in the country. This is not a test: it takes the census by postcode as right, and the tool uses that same census. Nothing here measures the error of the tool in a part of an area.

**What changed after we had seen results.** On the choosing half, before the test half was scored: stations with one census area or none in the circle were added to the test, because without them it had hardly any country stations. And the trees had been shown the count they were asked for, which we took out. After the first test: the range got a part for new homes, see below. Later we corrected the list of stations (stops that are not open, stations entered twice, one missing), and that moved the scores by 0.1 points or less.

## The range

Half the width of the range is the root of three parts added up: 2.166 times the homes, the square of 0 times the homes, and the square of 0.45 times the homes in new postcodes. It was fitted on the choosing half to hold 80% of the counts in small and large groups, and in quiet and growing ones alike.

- In the test half it held 86%. With the 20 other divisions it held 77% to 84%.
- The first version had no part for new homes. In the test it held 84% overall, but only 58% in the quarter that grew most. We added the part after seeing that. It is fitted on the choosing half only, and now holds 78% there.
- For a density, this range is put together with developed land drawn at 15 m and at 40 m: the fewest homes on the most land, and the most homes on the least land. Nobody can test that part.
- The ranges for the middle home and for the shares of homes in blocks below 35 or 45 come from the 15 m and 40 m rules only. For the share below 35 they are more than 20 points apart at 115 of the 2,461 stations, and more than 40 points at 15. The tables and spreadsheets show them beside every share.

**For blocks** the count of homes could not be tested, and the width of the range is borrowed. It is 1.399 times the homes under the root, and the part for new homes found for circles. The first part was fitted on a rougher method, which the tool does not use: sharing homes by address points. So the figures that follow belong to that method and not to the blocks of this tool. They are for whole postcodes in the test councils (446,669 of them with 5 homes or more). Told the households of an output area in 2021 (about 125), and sharing them by address points, the middle error was 11.1%, and the range held 81% of the counts. Where it said 5 to 14 homes it held 82%, at 40 or more 86%. Where it said fewer than 5 it held only 56%, and there the tool gives no density.

In this finer test machine learning did better than address points: 9.6% against 11.1%. The tool does not use it, because it has the census count of each postcode already. What is left is how homes lie within a postcode, and no open data can test that.

## Limits of the test

- **The tool knows more than the method in the test did.** It is told the homes of each LSOA, not only of the MSOA. So where whole LSOAs lie in the circle it should do better.
- **But a circle cuts through areas.** In the country one LSOA can be many kilometres wide, and only a part of it is in the circle. The test never asks for a part of an LSOA. 197 stations with 100 homes or more have fewer homes in the circle than the smallest group in the test. The tool says so in the answer.
- **The council tax list and the address list are nine months apart.** Homes finished after March 2026 are missing, but their address points can draw homes from their neighbours.
- **The census of 2021** was taken in a pandemic. Some flats in city centres stood empty then and count as homes with nobody in. Their postcodes get too little weight.
- **OS OpenMap Local** simplifies buildings, leaves out the smallest and can lack new ones. A home at an address with no mapped building within 25 m is counted, but adds no developed land. At the middle station that is 0.6% of the homes. At 39 stations it is more than 10%, and the highest is 51%. There the tool also gives the density without those homes.
- **Two entries for one place.** 28 of the 2,461 stations are within 150 m of another one with a different name, such as Newcastle and Central Station on the Metro. With one of each kept there are 2,447. The share below 35 is then 76% and the middle 24, as before.
