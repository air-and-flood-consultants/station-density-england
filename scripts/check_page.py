"""Compare the page's own sums and words with the tool, in a real browser.

    python scripts/check_page.py                 adds a check to docs/index.html. Open the page: the heading says how many answers agree.
    python scripts/check_page.py --show "Bayford, East Hertfordshire"   opens the page at one station instead, to look at it
    python scripts/make_map.py                   writes the clean page again. Always do this afterwards.

The check opens every station, compares its figures, its notes, the shares in blocks and its spreadsheet row, asks for 300 names, taps every row of every council's table and compares 3,000 street blocks.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from station_density import tables, tool  # noqa: E402

JS = """
<script>(async()=>{while(!B)await new Promise(r=>setTimeout(r,50));const T=%s,same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);let ok=0,bad=[],open=0,plain=0;map.setView=()=>map;map.fitBounds=()=>map;
S.forEach((s,i)=>{const a=ALL[i],q=x=>x.value===undefined?[x.homes,x.homesRange,x.dev,x.devRange]:[x.homes,x.homesRange,x.dev,x.devRange,x.value,x.range],got=[q(a.all),q(a.inner),q(a.outer),a.whole.value,a.whole.range,notes(i),a.all.value===undefined?'':beside(a.all.value,a.all.range),s.blocks?share(s.below.slice(0,3)):''];if(same(got,T.asks[i]))ok++;else bad.push([s.label,got,T.asks[i]])});
let blocks=0,off=[];for(let i=0;i<N;i++){picked=i;answer();const t=$('result').textContent;if($('where').textContent.includes(S[i].label)&&t.length>400&&!/NaN|undefined|Infinity|null/.test(t))open++}
for(const[i,j,say]of T.blocks){const b={homes:B.homes[j]/10,young:B.new[j]/10,dev:B.dev[j]/100,tight:B.tight[j]/100,loose:B.loose[j]/100,cut:B.cut[j]};if(same(b.homes<FEWEST||b.dev<SMALLEST?null:[dense(b.homes,b.young,b.dev,b.tight,b.loose,W.block).value,dense(b.homes,b.young,b.dev,b.tight,b.loose,W.block).range],say))blocks++;else off.push([i,j,say])}
let names=0,odd=[];for(const[q,w]of T.names){const m=matches(q).map(i=>S[i].label).sort();if(same(m,w))names++;else odd.push([q,m.slice(0,3),w.slice(0,3)])}
let sheets=0,wrong=[];S.forEach((s,i)=>{const got=sheet(i).map(x=>x===undefined?'':x);if(same([COLUMNS,got],[T.columns,T.sheets[i]]))sheets++;else wrong.push([s.label,got.filter((x,k)=>x!==T.sheets[i][k]).slice(0,3)])});
picked=-1;let rows=0,all=0;B=null;dots.splice(0);$('map').scrollIntoView=()=>{};/* no map to draw, so that all rows can be tapped quickly */for(const o of[...$('go').options].slice(1)){council=o.value;options();side();const many=$('side').querySelectorAll('button').length;for(let k=0;k<many;k++){all++;const b=$('side').querySelectorAll('button')[k],name=b.textContent;b.click();if($('where').textContent.includes(name)&&$('station').value===S[picked].label&&S[picked].council===council)rows++}}
document.querySelector('.tiles').remove();document.querySelector('h1').textContent=`${ok} of ${N} stations agree, ${open} open, ${blocks} of ${T.blocks.length} blocks, ${names} of ${T.names.length} names, ${rows} of ${all} rows open their station, ${sheets} spreadsheet rows. `+JSON.stringify([wrong.slice(0,2),bad.slice(0,1),off.slice(0,2),odd.slice(0,3)])})()</script>
"""
SHOW = """
<script>(async()=>{while(!B)await new Promise(r=>setTimeout(r,50));document.querySelector('.tiles').style.display='none';$('go').value=%s;$('go').dispatchEvent(new Event('change'));$('station').value=%s;$('station').dispatchEvent(new Event('change'))})()</script>
"""


def main():
    f = ROOT / "docs/index.html"
    page, v = f.read_text(encoding="utf-8"), tool._stations()
    if "of T.asks" in page or "display='none';$('go')" in page:
        raise SystemExit("the page has a check in it already. Run make_map.py first")
    if "--show" in sys.argv:
        label = v.label[tool.find(sys.argv[sys.argv.index("--show") + 1])]
        council = v.council[v.label == label].iloc[0]
        f.write_text(page.replace("</body>", SHOW.replace("%s", json.dumps(council), 1).replace("%s", json.dumps(label), 1) + "</body>"), encoding="utf-8")
        print("open at", label)
        return
    asks, rng = [], np.random.default_rng(1)
    parts = lambda x: [x["homes"], x["homes_range"], x["developed_hectares"], x["developed_hectares_range"], *([x["homes_per_hectare"], x["range"]] if "homes_per_hectare" in x else [])]  # noqa: E731
    from station_density.cli import _share

    for i in v.index:
        a = tool._around(i)
        d, w = a["developed_land"], a["whole_circle"]
        asks.append([parts(d), *(parts(x) for x in a["rings"].values()), w["homes_per_hectare"], w["range"], a["read_this"][:-3], d.get("beside_35_and_45", ""), _share(a["street_blocks"]["homes_in_blocks_below_35"]) if "street_blocks" in a else ""])
    blocks = []
    for i in rng.choice(len(v), 300, replace=False):
        b = tables.blocks_of(int(i))
        for j in rng.choice(b.index, min(10, len(b)), replace=False):
            x = tool.block(int(j), b.loc[j])
            blocks.append([int(i), int(j), [x["homes_per_hectare"], x["range"]] if "homes_per_hectare" in x else None])
    ask = [*rng.choice(v["name"], 150), *rng.choice(v.label, 120), "victoria", "King's Cross St. Pancras", "Piccadilly", "Meadowhall Interchange", "newport", "St Ives", "saint ives", "Euston", "Waterloo", "Atlantis", "Queen's Park", "Newport, Wales", "central", "park", "stratford", "North Station", "Heathrow", "Bank", "Custom House for ExCeL", "Tooting", "oxford", "ealing b", "st james", "Kings Cross", "&", "the", "Hatfield & Stainforth", "Ryde", "Finchley", "elms"]
    names = []
    for q in map(str, ask):
        try:
            hit = [v.label[tool.find(q)]]
        except tool.Several as e:
            hit = sorted(e.labels)
        except tool.CannotAnswer:
            hit = []
        names.append([q, hit])
    d = tool.ranking().drop(columns="region")
    label = d.set_index(["station", "networks", "council"]).index
    d = d.astype(object).where(d.notna(), "").set_axis(label).loc[[tuple(x) for x in v[["name", "networks", "council"]].to_numpy()]]
    sheets = [[int(x) if isinstance(x, float) and x.is_integer() else x for x in r] for r in json.loads(d.to_json(orient="values"))]
    f.write_text(page.replace("</body>", JS.replace("%s", json.dumps({"columns": list(d.columns), "sheets": sheets, "asks": asks, "blocks": blocks, "names": names}), 1) + "</body>"), encoding="utf-8")
    print(f"the check is in docs/index.html: {len(asks)} stations, {len(blocks)} blocks, {len(names)} names. Write the clean page again afterwards")


if __name__ == "__main__":
    main()
