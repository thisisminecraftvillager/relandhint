"""Breakdown of the prospective evaluation (evaluation/validate_live_results.csv).

    python analysis/live_breakdown.py > analysis/live_breakdown_output.txt

'service_account' = revert owner is a Google service account (automated reverts, e.g. bisection or
cherry-pick bots); 'person' = everyone else. This is an account-type rule, not the bot classifier of the paper.
"""
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score as AUC

d = pd.read_csv("evaluation/validate_live_results.csv")
d["rc"] = pd.to_datetime(d.revert_created.str[:19])
d["rl"] = pd.to_datetime(d.reland_created.str[:19], errors="coerce")
d["delay_days"] = (d.rl - d.rc).dt.total_seconds() / 86400
d["pre"] = d.delay_days < 0          # reland created before this revert (earlier cycle of the same change)
sa = d.revert_owner_type.eq("service_account")


def auc(x):
    return AUC(x.relanded, x.score) if x.relanded.nunique() == 2 and len(x) > 20 else float("nan")


def ci(x, n=1000):
    r, b = np.random.default_rng(0), []
    for _ in range(n):
        i = r.integers(0, len(x), len(x)); y = x.relanded.values[i]
        if len(set(y)) == 2:
            b.append(AUC(y, x.score.values[i]))
    return np.percentile(b, [2.5, 97.5])


print(f"window of revert creation: {d.rc.min().date()} .. {d.rc.max().date()}")
for name, x in [("all", d), ("service accounts", d[sa]), ("persons", d[~sa]),
                ("persons, relands created before the revert dropped", d[~sa & ~d.pre]),
                ("all, relands created before the revert dropped", d[~d.pre])]:
    lo, hi = ci(x)
    print(f"{name:55s} n={len(x):4d} reland rate={x.relanded.mean():.2f} AUC={auc(x):.3f} [{lo:.3f}, {hi:.3f}]")
print(f"\nmean score  relanded {d.score[d.relanded == 1].mean():.3f}  not relanded {d.score[d.relanded == 0].mean():.3f}")
print(f"relands created before their revert: {int(d.pre.sum())} of {int(d.relanded.sum())}")
print("days from revert creation to reland creation (relanded only):", d.delay_days.describe().round(2).to_dict())

print("\nscore band -> share relanded (all / persons)")
bands = pd.cut(d.score, [0, .2, .35, .5, .6, 1], include_lowest=True)
print(pd.concat([d.groupby(bands, observed=True).relanded.agg(["mean", "count"]).round(2),
                 d[~sa].groupby(bands[~sa], observed=True).relanded.agg(["mean", "count"]).round(2)], axis=1, keys=["all", "persons"]).to_string())

print("\nby month of revert (persons)")
p = d[~sa].assign(month=d.rc.dt.strftime("%Y-%m"))
print(p.groupby("month").apply(lambda x: pd.Series({"n": len(x), "rate": round(x.relanded.mean(), 2), "auc": round(auc(x), 3)})).to_string())

print("\nby same author (all)")
print(d.groupby("f_same_author_revert").apply(lambda x: pd.Series({"n": len(x), "rate": round(x.relanded.mean(), 2), "auc": round(auc(x), 3)})).to_string())
print("\nby size of original change, lines (all)")
sz = pd.cut(d.f_total_churn, [-1, 10, 50, 200, 1e9], labels=["<=10", "11-50", "51-200", ">200"])
print(d.groupby(sz, observed=True).apply(lambda x: pd.Series({"n": len(x), "rate": round(x.relanded.mean(), 2), "auc": round(auc(x), 3)})).to_string())
print("\nby time from original to revert (all)")
dl = pd.cut(d.f_time_to_revert_hours / 24, [-1, 1, 7, 30, 1e9], labels=["<1d", "1-7d", "7-30d", ">30d"])
print(d.groupby(dl, observed=True).apply(lambda x: pd.Series({"n": len(x), "rate": round(x.relanded.mean(), 2), "auc": round(auc(x), 3)})).to_string())
