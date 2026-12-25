"""Download the counts of homes, the address list, the postcode directory and the stations. Nothing here needs an account or a key.

    python scripts/fetch_counts.py --raw <folder>

A file that is already there is kept. About 1.2 GB.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ARCGIS = "https://www.arcgis.com/sharing/rest/content/items/{}/data"
FILES = {
    "postcode_households.csv": "https://www.nomisweb.co.uk/output/census/2021/pcd_p002.csv",  # Census 2021, households by postcode
    "area_households.zip": "https://www.nomisweb.co.uk/output/census/2021/census2021-ts041.zip",  # Census 2021, households by output area
    "council_tax.zip": "https://assets.publishing.service.gov.uk/media/6ab25147a9c3d267bcccecc1/CTSOP_1_1.zip",  # homes on the council tax list, 31 March 2026
    "stations.csv": "https://naptan.api.dft.gov.uk/v1/access-nodes?dataFormat=csv",  # NaPTAN, every stop in Great Britain
    "addresses.zip": ARCGIS.format("65cfd0eeac6f443cae58b7e86d954a97"),  # National Statistics UPRN Lookup, December 2026
    "postcodes.zip": ARCGIS.format("c30935856807445cb57da840abf54b29"),  # ONS Postcode Directory, November 2026
}


def get(url: str, f: Path):
    if not f.exists():
        part = f.with_suffix(f.suffix + ".part")
        with requests.get(url, stream=True, timeout=300) as r:
            r.raise_for_status()
            with open(part, "wb") as h:
                for block in r.iter_content(1 << 20):
                    h.write(block)
        part.replace(f)
    print(f"{f.name}: {f.stat().st_size / 1e6:.1f} MB", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", required=True, type=Path)
    raw = ap.parse_args().raw
    raw.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(3) as ex:
        for j in [ex.submit(get, u, raw / n) for n, u in FILES.items()]:
            j.result()


if __name__ == "__main__":
    main()
