#!/usr/bin/env python3
"""Prospective check of RelandHint on reverts the model never saw.

    python validate_live.py --since 2026-08-01 --until 2026-09-15 --limit 300

1. lists merged Chromium reverts in the window from Gerrit,
2. predicts each one with the same code the extension uses,
3. labels it relanded (1) if a merged change whose subject starts with 'Reland' quotes the
   Change-Id of the revert or of the original (same rule as the paper's dataset), else 0,
4. prints ROC-AUC (with a bootstrap interval), the mean score of each group and the reland rate per score band,
   and writes validate_live_results.csv.
Read-only requests to the public Gerrit; slow on purpose (about 3 requests per revert).
Use a window that ended at least 6 weeks ago: relands that have not happened yet count as 0.
"""
import argparse
import re
import time

import numpy as np
import pandas as pd
import requests
from sklearn.metrics import roc_auc_score

import gerrit
from features import is_revert, _message
from server import predict_from_changes


def get(path, params, tries=6):
    for i in range(tries):
        try:
            return gerrit._get(path, params=params)
        except requests.HTTPError as e:
            if e.response is not None and e.response.status_code == 429:
                time.sleep(20 * (i + 1))
                continue
            raise
    raise RuntimeError("Gerrit kept answering 429; try again later")


def list_reverts(since, until, limit):
    out, start = [], 0
    q = f"status:merged project:chromium/src subject:Revert after:{since} before:{until}"
    while len(out) < limit:
        page = get("/changes/", [("q", q), ("n", "100"), ("S", str(start))])
        out += page
        if not page or not page[-1].get("_more_changes"):
            break
        start += len(page)
        time.sleep(0.5)
    return out[:limit]


def change_id(change):
    return change.get("change_id")


def has_reland(revert, original):
    for cid in filter(None, [change_id(revert), change_id(original)]):
        q = f'status:merged subject:Reland message:"{cid}"'
        found = get("/changes/", [("q", q), ("n", "5")])
        found = [c for c in found if re.match(r"^\W*(\[reland\]|reland)\b", c.get("subject", ""), re.I)]
        if found:
            return 1, found[0]
        time.sleep(0.3)
    return 0, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-08-01")
    ap.add_argument("--until", default="2026-09-15")
    ap.add_argument("--limit", type=int, default=300)
    a = ap.parse_args()
    rows = []
    cands = list_reverts(a.since, a.until, a.limit)
    print(f"{len(cands)} candidate reverts")
    for i, c in enumerate(cands, 1):
        try:
            rev = gerrit.get_change(c["_number"])
            if not is_revert(rev) or rev.get("status") != "MERGED":
                continue
            orig = gerrit.find_original(rev)
            if orig is None:
                continue
            p, feat = predict_from_changes(rev, orig)
            y, rl = has_reland(rev, orig)
            who = lambda c: (c.get("owner") or {}).get("name") or (c.get("owner") or {}).get("username") or ""
            row = {"revert": rev["_number"], "original": orig["_number"], "score": p, "relanded": y,
                   "reland_change": (rl or {}).get("_number"), "reland_subject": (rl or {}).get("subject", "")[:80],
                   "reland_created": (rl or {}).get("created", ""), "subject": rev.get("subject", "")[:80],
                   "revert_created": rev.get("created", ""), "original_created": orig.get("created", ""),
                   "revert_owner": who(rev), "original_owner": who(orig),
                   "revert_owner_id": (rev.get("owner") or {}).get("_account_id"),
                   "original_owner_id": (orig.get("owner") or {}).get("_account_id")}
            row.update({f"f_{k}": v for k, v in feat.items()})
            rows.append(row)
        except Exception as e:
            print("skip", c.get("_number"), type(e).__name__, e)
        if i % 20 == 0:
            print(f"  {i}/{len(cands)} done, {len(rows)} usable")
        time.sleep(0.3)
    df = pd.DataFrame(rows)
    df.to_csv("validate_live_results.csv", index=False)
    report(df)


def report(df):
    y, s = df["relanded"].values, df["score"].values
    print(f"\nusable reverts: {len(df)}   relanded: {int(y.sum())} ({y.mean():.0%})")
    if len(set(y)) < 2:
        print("only one class present; AUC undefined")
        return
    auc = roc_auc_score(y, s)
    rng = np.random.default_rng(0)
    boots = []
    for _ in range(1000):
        idx = rng.integers(0, len(df), len(df))
        if len(set(y[idx])) == 2:
            boots.append(roc_auc_score(y[idx], s[idx]))
    lo, hi = np.percentile(boots, [2.5, 97.5])
    print(f"ROC-AUC {auc:.3f}  (95% bootstrap interval {lo:.3f} to {hi:.3f})   paper held-out value: about 0.75")
    print(f"mean score  relanded: {s[y == 1].mean():.1%}   not relanded: {s[y == 0].mean():.1%}")
    bands = pd.cut(df["score"], [0, .2, .35, .5, .6, 1.0], include_lowest=True)
    print("\nscore band  ->  share relanded")
    print(df.groupby(bands, observed=True)["relanded"].agg(["mean", "count"]).round(2).to_string())


if __name__ == "__main__":
    main()
