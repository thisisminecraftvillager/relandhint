#!/usr/bin/env python3
"""Train the reland predictor from training_data.csv (35,361 cleaned Chromium revert-original pairs).

Uses only features that can be computed live from Gerrit (the two author-frequency
features of the paper are left out). Evaluation = the paper's chronological split:
June-July 2026 (right-censored labels) are excluded, then the earliest 80% of reverts
train and the most recent 20% test. The model served by the backend is then refit on all
non-censored rows.

    python train.py            -> model.joblib, model_card.json
"""
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

from features import FEATURE_COLUMNS, add_derived

BASE = ["lines_added", "lines_deleted", "total_churn", "files_changed", "max_file_churn",
        "avg_lines_per_file", "day_of_week", "hour_of_day", "is_weekend", "is_business_hours",
        "time_to_revert_hours", "revert_message_length", "same_author_revert"]


def main():
    df = pd.read_csv("training_data.csv")
    df["revert_timestamp"] = pd.to_datetime(df["revert_timestamp"], errors="coerce")
    df = df.dropna(subset=BASE + ["is_relanded", "revert_timestamp"]).sort_values("revert_timestamp").reset_index(drop=True)
    censored = (df.revert_timestamp.dt.year == 2026) & (df.revert_timestamp.dt.month >= 6)
    df = df[~censored].reset_index(drop=True)
    X = add_derived(df[BASE])[FEATURE_COLUMNS]
    y = df["is_relanded"]
    cut = int(len(df) * 0.8)
    m = HistGradientBoostingClassifier(random_state=42).fit(X.iloc[:cut], y.iloc[:cut])
    auc = roc_auc_score(y.iloc[cut:], m.predict_proba(X.iloc[cut:])[:, 1])
    final = HistGradientBoostingClassifier(random_state=42).fit(X, y)
    joblib.dump({"model": final, "columns": FEATURE_COLUMNS}, "model.joblib")
    card = {"heldout_chronological_roc_auc": round(float(auc), 4), "train_rows_eval": cut,
            "test_rows_eval": len(df) - cut, "base_rate_all": round(float(y.mean()), 4),
            "features": FEATURE_COLUMNS}
    json.dump(card, open("model_card.json", "w"), indent=1)
    print(json.dumps(card, indent=1))


if __name__ == "__main__":
    main()
