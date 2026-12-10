"""Per-prediction 'drivers': which feature groups move this estimate up or down.

Method (occlusion against the training population): for each group of related features,
replace that group's values with those of 300 random training reverts, re-predict, and
take the mean difference. effect = p(actual) - mean p(group replaced). Positive = the
group raises this estimate compared with a typical revert. This describes the model's
behaviour, not causes.
"""
import numpy as np
import pandas as pd
from features import FEATURE_COLUMNS, add_derived

BASE = ["lines_added", "lines_deleted", "total_churn", "files_changed", "max_file_churn",
        "avg_lines_per_file", "day_of_week", "hour_of_day", "is_weekend", "is_business_hours",
        "time_to_revert_hours", "revert_message_length", "same_author_revert"]

GROUPS = {
    "size": ["lines_added", "lines_deleted", "total_churn", "log_total_churn", "max_file_churn", "avg_lines_per_file"],
    "files": ["files_changed"],
    "delay": ["time_to_revert_hours", "log_time_to_revert"],
    "timing": ["day_of_week", "hour_of_day", "is_weekend", "is_business_hours"],
    "message": ["revert_message_length"],
    "author": ["same_author_revert"],
}

_bg = None


def background(n=300):
    global _bg
    if _bg is None:
        df = pd.read_csv("training_data.csv").dropna(subset=BASE)
        _bg = add_derived(df[BASE].sample(n, random_state=0).reset_index(drop=True))[FEATURE_COLUMNS]
    return _bg


def _dur(h):
    if h < 48:
        return f"{h:.0f} hours"
    d = h / 24
    return f"{d:.0f} days" if d < 60 else f"{d / 30:.0f} months"


def _text(group, r):
    if group == "size":
        return f"Original change: {int(r['total_churn'])} lines (+{int(r['lines_added'])}/-{int(r['lines_deleted'])})"
    if group == "files":
        return f"Original change touched {int(r['files_changed'])} file{'s' if r['files_changed'] != 1 else ''}"
    if group == "delay":
        return f"Reverted {_dur(r['time_to_revert_hours'])} after the original"
    if group == "timing":
        day = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][int(r["day_of_week"])]
        return f"Revert created {day} {int(r['hour_of_day']):02d}:00 UTC"
    if group == "message":
        return f"Revert title length: {int(r['revert_message_length'])} characters"
    return "Reverted by the original's author" if r["same_author_revert"] else "Reverted by someone else"


def explain(model, row, p, top=3, min_effect=0.02):
    x = add_derived(pd.DataFrame([row]))[FEATURE_COLUMNS]
    bg = background()
    out = []
    for g, cols in GROUPS.items():
        X = pd.concat([x] * len(bg), ignore_index=True)
        X[cols] = bg[cols].values
        eff = p - float(model.predict_proba(X)[:, 1].mean())
        out.append((abs(eff), g, eff))
    out.sort(reverse=True)
    return [{"group": g, "text": _text(g, row), "effect_pp": round(eff * 100, 1)}
            for _, g, eff in out[:top] if abs(eff) >= min_effect]
