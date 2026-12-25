"""The stations: every railway, Underground, tram and light rail station in England with regular trains or trams.

    python scripts/read_stations.py --raw <folder>

Positions come from NaPTAN. Its rail stations include heritage lines, second entries and places where trains no longer call. Those are left out by hand (NOT_REGULAR).
Underground, tram and light rail stops are kept by network. A rail station and a stop with the same name within 400 m are one station, at the position of the rail station.
Writes <folder>/stations.parquet. The council and region are added later, from the address list.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import geopandas
import numpy as np
import pandas as pd

NETWORKS = {"LU": "Underground", "DL": "DLR", "MA": "Metrolink", "NO": "Nottingham tram", "CR": "London tram", "TW": "Tyne and Wear Metro", "WM": "West Midlands Metro", "BP": "Blackpool tram", "SY": "Supertram"}
NOT_REGULAR = {
    # heritage lines
    "9100BSAUWEA", "9100BSPSLYD", "9100FROSTLY", "9100SHPE", "9100SWNACFC", "9100WOLSHAM", "9100ZZTYALS", "9100ZZTYKKH", "9100ZZTYLIN", "9100ZZTYSGY",
    # no regular trains: replaced by buses, match days only, or service stopped
    "9100BARLSTN", "9100WEDGWD", "9100NTNB", "9100MNCRUFG", "9100REDCBSC", "9100SAMPCRT", "9100STNLWAT", "9100TSDARPR",
    # not a railway station
    "9100SESABUS", "9100SSEACLE",
    # a second entry for platforms of a station that is here already
    "9100AIRP", "9100GALTINT", "9100LCHTTVH", "9100LVRPLCL", "9100LVRPLSL", "9100RICHNLL", "9100RTFDLL", "9100STPXBOX", "9100TMWTHHL", "9100WLSDNJL",
}
NOT_OPEN = {
    # West Midlands Metro stops that are in the source but had no trams in December 2026: the line to Dudley, and the line past Millennium Point
    *(f"9400ZZWM{x}" for x in ("GB", "HR", "SR", "DP", "BN", "TI", "DC", "DI", "FS", "CS", "MS", "DH")),
}
UNDERGROUND = {"9400ZZBPSUST", "9400ZZNEUGST"}  # Battersea Power Station and Nine Elms, whose codes do not say so
OFFSHORE = {"9100RYDP"}  # on a pier, so outside the outline of England
SAME = 400  # metres


def bare(s: str) -> str:
    """The name without what one network adds to it: "London Euston" and "Euston", "Meadowhall" and "Meadowhall Interchange"."""
    s = re.sub(r"\s*\([^()]*\)", "", s).lower().replace("&", " and ").replace("saint ", "st ")
    s = re.sub(r"\b(rail station|railway station|underground station|dlr station|tram stop|station|international|interchange)\b", " ", s)
    s = " ".join(re.sub(r"[^a-z0-9]+", " ", re.sub(r"['’.]", "", s)).split())
    s = re.sub(r"^(london|manchester|blackpool) (?=\w)", "", s)
    return {"kings cross st pancras": "kings cross"}.get(s, s)


def clean(s: str) -> str:
    s = re.sub(r"\s*\((Tyne (and|&) Wear Metro Station|Manchester Metrolink|West Midlands Metro|Blackpool Tramway|South Yorkshire Supertram|Rail Station)\)", "", s)
    return re.sub(r"\s*(Rail Station|Underground Station|DLR Station|Tram Stop|-Underground)\s*$", "", s).strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", required=True, type=Path)
    raw = ap.parse_args().raw
    s = pd.read_csv(raw / "stations.csv", dtype=str, low_memory=False, usecols=["ATCOCode", "CommonName", "LocalityName", "Easting", "Northing", "StopType", "Status"])
    for name, codes in (("NOT_REGULAR", NOT_REGULAR), ("NOT_OPEN", NOT_OPEN), ("UNDERGROUND", UNDERGROUND)):
        gone = codes - set(s.ATCOCode)
        if gone:
            raise SystemExit(f"{name} has codes that the source does not: {sorted(gone)}")
    print("not in service, by the source:", sorted(s[(s.Status != "active") & s.StopType.eq("RLY")].CommonName))
    s = s[(s.Status == "active") & s.StopType.isin(["RLY", "MET"]) & ~s.ATCOCode.isin(NOT_REGULAR | NOT_OPEN)].copy()
    s["e"], s["n"] = pd.to_numeric(s.Easting), pd.to_numeric(s.Northing)
    s["net"] = np.where(s.StopType == "RLY", "rail", s.ATCOCode.str.extract(r"^\d{4}ZZ([A-Z]{2})")[0].map(NETWORKS))
    s.loc[s.ATCOCode.isin(UNDERGROUND), "net"] = "Underground"
    s = s[s.net.notna()]
    england = geopandas.read_file(raw / "england.geojson").set_crs(27700, allow_override=True).geometry.iloc[0].buffer(300)
    inside = geopandas.GeoSeries(geopandas.points_from_xy(s.e, s.n), crs=27700).within(england).to_numpy()
    print("near the coast, outside the outline:", s[~inside & (s.e > 380000) & (s.n < 600000)].CommonName.tolist())
    s = s[inside | s.ATCOCode.isin(OFFSHORE)].sort_values(["StopType", "ATCOCode"], ascending=[False, True])
    out = []
    for r in s.itertuples():
        near = [o for o in out if o["bare"] == bare(clean(r.CommonName)) and np.hypot(o["e"] - r.e, o["n"] - r.n) < SAME]
        if near:
            if near[0]["name"] != clean(r.CommonName):
                near[0]["also"].add(clean(r.CommonName))
                print(f"  {clean(r.CommonName)} ({r.net}) goes with {near[0]['name']}")
            near[0]["nets"].add(r.net)
            continue
        out.append({"also": set(), "bare": bare(clean(r.CommonName)), "name": clean(r.CommonName), "code": r.ATCOCode, "e": float(r.e), "n": float(r.n), "nets": {r.net}, "place": r.LocalityName})
    d = pd.DataFrame(out)
    d["networks"] = d.nets.map(lambda x: ", ".join(sorted(x, key=lambda v: (v != "rail", v))))
    d["also"] = d.also.map(lambda x: "; ".join(sorted(x)))
    d = d.drop(columns=["nets", "bare"])
    print(len(d), "stations;", d.networks.str.split(", ").explode().value_counts().to_dict())
    d.to_parquet(raw / "stations.parquet")


if __name__ == "__main__":
    main()
