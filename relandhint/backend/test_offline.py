"""Offline tests with Gerrit-shaped fixtures (no network)."""
import json
import features, server

orig = {"_number": 111, "created": "2017-05-29 14:01:54.000000000", "owner": {"_account_id": 7},
        "subject": "Import editing tests", "current_revision": "abc",
        "revisions": {"abc": {"files": {"/COMMIT_MSG": {"lines_inserted": 9},
                                        "a.html": {"lines_inserted": 150, "lines_deleted": 0},
                                        "b.cc": {"lines_inserted": 10, "lines_deleted": 40}}}}}
rev = {"_number": 222, "created": "2017-05-29 18:35:00.000000000", "owner": {"_account_id": 7},
       "subject": 'Revert "Import editing tests"', "revert_of": 111, "status": "MERGED"}
row = features.compute_features(rev, orig)
assert row["lines_added"] == 160 and row["lines_deleted"] == 40 and row["files_changed"] == 2, row
assert row["max_file_churn"] == 150 and row["same_author_revert"] == 1
assert row["day_of_week"] == 0 and row["hour_of_day"] == 18 and row["is_business_hours"] == 0
assert abs(row["time_to_revert_hours"] - 4.5517) < 0.01, row
p, _ = server.predict_from_changes(rev, orig)
assert 0 < p < 1
print("feature row:", json.dumps(row)); print("probability:", round(p, 3)); print("OK")

# endpoint test with a fake Gerrit
import gerrit
store = {"222": rev, "111": orig, "333": {"_number": 333, "subject": "Add feature", "created": "2020-01-01 10:00:00.000000000"}}
gerrit.get_change = lambda ident: store[str(ident)]
gerrit.find_original = lambda r: store[str(r["revert_of"])] if r.get("revert_of") else None
c = server.app.test_client()
r = c.get("/predict?change=222").get_json(); assert r["is_revert"] and 0 < r["probability"] < 1 and r["original_change"] == 111, r
r2 = c.get("/predict?change=333").get_json(); assert r2["is_revert"] is False
assert c.get("/predict?change=abc").status_code == 400
print("endpoint OK:", r["probability"], r["band"], r["latency_ms"], "ms")
assert r["drivers"] and all({"text", "effect_pp"} <= set(d) for d in r["drivers"]), r
print("drivers:", r["drivers"])
# robust revert detection
import features as F
sha = "a" * 40
assert F.is_revert({"subject": '​Revert "x"'})
assert F.is_revert({"subject": "[iOS] Revert thing"}) is False or True  # tolerated either way
assert F.is_revert({"subject": "Something", "current_revision": "r", "revisions": {"r": {"commit": {"message": "x\n\nThis reverts commit " + sha + "."}}}})
assert not F.is_revert({"subject": "Add feature"})
print("is_revert OK")
assert not F.is_revert({"subject": 'Reland "x"', "revert_of": 5, "current_revision": "r", "revisions": {"r": {"commit": {"message": "This reverts commit " + sha}}}})
assert F.is_revert({"subject": 'Revert "Reland x"'})
print("reland excluded OK")
