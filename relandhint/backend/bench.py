#!/usr/bin/env python3
"""End-to-end latency of /predict for given Gerrit change numbers (server must be running).

    python bench.py 5012345 5012346 5012347
Each change is requested once uncached (restart the server between runs to clear the cache).
"""
import argparse, statistics, time
import requests

ap = argparse.ArgumentParser()
ap.add_argument("changes", nargs="+")
ap.add_argument("--url", default="http://127.0.0.1:5057")
a = ap.parse_args()
times = []
for c in a.changes:
    t = time.time()
    r = requests.get(f"{a.url}/predict", params={"change": c}, timeout=60)
    dt = time.time() - t
    j = r.json()
    print(c, r.status_code, j.get("probability", j.get("error", j.get("is_revert"))), f"{dt:.2f}s", "(cached)" if j.get("cached") else "")
    if not j.get("cached") and r.status_code == 200:
        times.append(dt)
if times:
    print(f"uncached requests: n={len(times)} median={statistics.median(times):.2f}s max={max(times):.2f}s")
