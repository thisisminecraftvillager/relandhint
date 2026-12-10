"""Turn Gerrit REST data for a revert into the model's features.

Definitions follow the dataset of the paper:
  * size features (lines, files, churn) describe the REVERTED (original) change;
  * time_to_revert_hours = creation time of the revert - creation time of the original;
  * day_of_week (Monday = 0), hour_of_day, is_weekend: from the revert's creation time (UTC);
  * is_business_hours = 9 <= hour <= 16 (derived from the dataset);
  * revert_message_length = length of the revert's subject line;
  * same_author_revert = revert and original have the same owner.
Approximations (cannot be checked without live Gerrit access): lines/files come from
Gerrit's per-file numbers without /COMMIT_MSG; timestamps are taken as UTC.
"""
import re
from datetime import datetime, timezone
import numpy as np
import pandas as pd

FEATURE_COLUMNS = ["lines_added", "lines_deleted", "total_churn", "files_changed", "max_file_churn",
                   "avg_lines_per_file", "day_of_week", "hour_of_day", "is_weekend", "is_business_hours",
                   "time_to_revert_hours", "revert_message_length", "same_author_revert",
                   "log_total_churn", "log_time_to_revert"]

SKIP_FILES = {"/COMMIT_MSG", "/MERGE_LIST", "/PATCHSET_LEVEL"}


def parse_gerrit_time(s):
    """Gerrit timestamps look like '2017-05-29 18:43:31.000000000' (UTC)."""
    s = s.split(".")[0]
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)


def current_files(change):
    """Per-file numbers of the current revision (needs o=CURRENT_REVISION&o=CURRENT_FILES)."""
    revs = change.get("revisions") or {}
    cur = revs.get(change.get("current_revision")) or next(iter(revs.values()), {})
    return {p: v for p, v in (cur.get("files") or {}).items() if p not in SKIP_FILES}


def _message(change):
    revs = change.get("revisions") or {}
    cur = revs.get(change.get("current_revision")) or next(iter(revs.values()), {})
    return (cur.get("commit") or {}).get("message", "")


def is_revert(change):
    """Gerrit's revert_of, a title that starts with 'Revert' (after optional symbols), or a
    'This reverts commit <sha>' line in the message."""
    if re.match(r"^\W*reland\b", change.get("subject", ""), re.I):
        return False  # a reland is the outcome we predict for, not a revert to score
    if change.get("revert_of"):
        return True
    if re.match(r"^\W*revert\b", change.get("subject", ""), re.I):
        return True
    return bool(re.search(r"This reverts commit [0-9a-f]{40}", _message(change)))


def compute_features(revert, original):
    files = current_files(original)
    added = sum(v.get("lines_inserted", 0) for v in files.values())
    deleted = sum(v.get("lines_deleted", 0) for v in files.values())
    if not files:  # fall back to the change-level totals
        added, deleted = original.get("insertions", 0), original.get("deletions", 0)
    n_files = max(len(files), 1)
    per_file = [v.get("lines_inserted", 0) + v.get("lines_deleted", 0) for v in files.values()] or [added + deleted]
    t_rev, t_orig = parse_gerrit_time(revert["created"]), parse_gerrit_time(original["created"])
    ttr = (t_rev - t_orig).total_seconds() / 3600.0
    dow, hour = t_rev.weekday(), t_rev.hour
    row = {
        "lines_added": added, "lines_deleted": deleted, "total_churn": added + deleted,
        "files_changed": n_files, "max_file_churn": max(per_file),
        "avg_lines_per_file": (added + deleted) / n_files,
        "day_of_week": dow, "hour_of_day": hour, "is_weekend": int(dow >= 5),
        "is_business_hours": int(9 <= hour <= 16), "time_to_revert_hours": ttr,
        "revert_message_length": len(revert.get("subject", "")),
        "same_author_revert": int(revert.get("owner", {}).get("_account_id") == original.get("owner", {}).get("_account_id")),
    }
    return row


def add_derived(df):
    df = df.copy()
    df["log_total_churn"] = np.log1p(df["total_churn"])
    df["log_time_to_revert"] = np.log1p(df["time_to_revert_hours"].clip(lower=0))
    return df


def to_frame(row):
    return add_derived(pd.DataFrame([row]))[FEATURE_COLUMNS]
