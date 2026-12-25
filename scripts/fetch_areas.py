"""Download the size of each output area, the names of councils and regions, and the outline of England. Nothing here needs an account or a key.

    python scripts/fetch_areas.py --raw <folder>
"""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

ONS = "https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services/{}/FeatureServer/0/query"


def ask(name: str, **q) -> dict:
    for wait in (2, 5, 15, 40, 0):
        try:
            d = requests.get(ONS.format(name), params={"where": "1=1", "outFields": "*", "f": "json", **q}, timeout=120).json()
            if "error" not in d:
                return d
        except (requests.RequestException, ValueError):
            pass
        time.sleep(wait)
    raise SystemExit(f"{name} did not answer")


def rows(name: str, fields: str, order: str) -> pd.DataFrame:
    total = ask(name, returnCountOnly="true")["count"]
    page = lambda off: [f["attributes"] for f in ask(name, outFields=fields, orderByFields=order, returnGeometry="false", resultOffset=off, resultRecordCount=2000)["features"]]  # noqa: E731
    step = len(page(0))
    with ThreadPoolExecutor(4) as ex:
        d = pd.DataFrame([r for p in ex.map(page, range(0, total, step)) for r in p])
    if len(d) != total:
        raise SystemExit(f"{name}: {len(d):,} rows came of {total:,}")
    return d


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", required=True, type=Path)
    raw = ap.parse_args().raw
    d = rows("OA_2021_EW_BGC_V2_RUC", "OA21CD,Shape__Area", "OA21CD").set_axis(["oa", "area"], axis=1)
    d.to_parquet(raw / "oa_area.parquet")
    print(f"{len(d):,} output areas, {d.area.sum() / 1e10:,.0f} thousand km2")
    for name in ("LAD26_CTRY26_UK_LU", "RGN_DEC_2026_EN_NC"):
        first = ask(name, resultRecordCount=1)["features"][0]["attributes"]
        code = next(c for c in first if c.endswith("CD"))
        d = rows(name, "*", code)
        d.to_csv(raw / f"{name[:3].lower()}_names.csv", index=False)
        print(name, len(d), first)
    g = ask("Countries_December_2025_Boundaries_UK_BGC", where="CTRY25CD='E92000001'", outSR=27700, f="geojson")
    (raw / "england.geojson").write_text(json.dumps(g))
    print("outline of England:", len(json.dumps(g)) / 1e6, "MB")


if __name__ == "__main__":
    main()
