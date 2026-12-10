"""Minimal read-only client for the public Chromium Gerrit REST API (no API key needed)."""
import json
import re
import requests

BASE = "https://chromium-review.googlesource.com"
OPTS = ["CURRENT_REVISION", "CURRENT_FILES", "CURRENT_COMMIT", "DETAILED_ACCOUNTS"]
SESSION = requests.Session()


def _get(path, params=None, timeout=15):
    r = SESSION.get(BASE + path, params=params, timeout=timeout)
    r.raise_for_status()
    text = r.text
    if text.startswith(")]}'"):  # Gerrit's XSSI guard
        text = text.split("\n", 1)[1]
    return json.loads(text)


def get_change(ident):
    return _get(f"/changes/{ident}", params=[("o", o) for o in OPTS])


def find_original(revert):
    """The reverted change: Gerrit's revert_of field, else the 'This reverts commit <sha>' line."""
    if revert.get("revert_of"):
        return get_change(revert["revert_of"])
    revs = revert.get("revisions") or {}
    cur = revs.get(revert.get("current_revision")) or next(iter(revs.values()), {})
    msg = (cur.get("commit") or {}).get("message", "")
    m = re.search(r"This reverts commit ([0-9a-f]{40})", msg)
    if not m:
        return None
    found = _get("/changes/", params=[("q", f"commit:{m.group(1)}"), ("n", "1")] + [("o", o) for o in OPTS])
    return found[0] if found else None
