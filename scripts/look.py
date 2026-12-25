"""Scratch: wait until the blocks are newer than the list of stations."""
import sys
import time
from pathlib import Path

raw = Path(__file__).resolve().parents[3] / "data/station-density-england"
b, s = raw / "blocks.parquet", raw / "stations.parquet"
start = time.time()
while b.stat().st_mtime < s.stat().st_mtime and time.time() - start < int(sys.argv[1]):
    time.sleep(5)
time.sleep(5)
print("newer:", b.stat().st_mtime > s.stat().st_mtime, "waited", round(time.time() - start), time.strftime("%H:%M"))
