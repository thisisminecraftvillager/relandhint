"""Chronological (paper-style) evaluation of the tool's model, split into automated and other reverts.

    python analysis/retro_bot_split.py > analysis/retro_bot_split_output.txt

Same split as relandhint/backend/train.py (June-July 2026 excluded as right-censored, earliest 80% train,
latest 20% test). The bot label is the rule-based classifier of the paper (data/chromium_bot_classification.csv).
Also trains a model on non-bot reverts only for comparison.
"""
import sys
sys.path.insert(0, "relandhint/backend")
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier as H
from sklearn.metrics import roc_auc_score as AUC

import features as f
import train

t = pd.read_csv("relandhint/backend/training_data.csv")
c = pd.read_csv("data/chromium_bot_classification.csv").drop_duplicates("revert_commit_id")
t = t.merge(c, on="revert_commit_id", how="left")
t["ts"] = pd.to_datetime(t.revert_timestamp, errors="coerce")
t = t.dropna(subset=train.BASE + ["is_relanded", "ts"]).sort_values("ts").reset_index(drop=True)
t = t[~((t.ts.dt.year == 2026) & (t.ts.dt.month >= 6))].reset_index(drop=True)
X = f.add_derived(t[train.BASE])[f.FEATURE_COLUMNS]; y = t.is_relanded
cut = int(len(t) * .8); te = t.iloc[cut:]; bot = te.bot_classification.eq("bot").values
print(f"test rows {len(te)}, bot {bot.sum()} ({bot.mean():.1%}), {te.ts.min().date()} .. {te.ts.max().date()}")


def report(tag, m):
    p = m.predict_proba(X.iloc[cut:])[:, 1]
    print(tag, {"all": round(AUC(te.is_relanded, p), 3), "bot": round(AUC(te.is_relanded[bot], p[bot]), 3),
                "human": round(AUC(te.is_relanded[~bot], p[~bot]), 3)})
    return p


p = report("trained on all reverts      ", H(random_state=42).fit(X.iloc[:cut], y.iloc[:cut]))
keep = (t.bot_classification.iloc[:cut] != "bot").values
report("trained on non-bot reverts  ", H(random_state=42).fit(X.iloc[:cut][keep], y.iloc[:cut][keep]))
yb, pb, r, b = te.is_relanded.values[bot], p[bot], np.random.default_rng(0), []
for _ in range(1000):
    i = r.integers(0, len(yb), len(yb))
    if len(set(yb[i])) == 2:
        b.append(AUC(yb[i], pb[i]))
print("bot AUC 95% bootstrap interval", np.percentile(b, [2.5, 97.5]).round(3))
s = (te.ts >= "2026-01-01").values
print(f"test rows from 2026: {s.sum()}, bot share {bot[s].mean():.3f}, AUC non-bot {AUC(te.is_relanded[s & ~bot], p[s & ~bot]):.3f}, AUC bot {AUC(te.is_relanded[s & bot], p[s & bot]):.3f}")
