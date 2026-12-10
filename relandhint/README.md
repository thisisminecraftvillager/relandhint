# RelandHint

A Chrome extension for the Chromium Gerrit (`chromium-review.googlesource.com`). When you open a
**revert**, a small badge in the lower right corner shows an early estimate of whether it will later be
**relanded**. The estimate comes from the structural prediction model of the reland study (RQ4):
it uses only numbers that are known when the revert is created, never the commit message or review text.

```
Chrome (Gerrit page) -> content.js -> background.js -> http://127.0.0.1:5057/predict (local Flask backend)
                                                         -> public Gerrit REST API (read-only, no key)
                                                         -> HistGradientBoosting model
```
Nothing is sent anywhere except read-only requests to the public Chromium Gerrit. No API key, account or
paid service is needed.

## Install and run (Windows, macOS or Linux)

1. Backend (Python 3.10+):
   ```
   cd backend
   pip install -r requirements.txt
   python train.py          # recreates model.joblib for your scikit-learn version (about 20 seconds)
   python server.py         # leave it running; listens on http://127.0.0.1:5057
   ```
   Check: open http://127.0.0.1:5057/health in a browser; it should show `{"ok": true}`.
2. Extension: open `chrome://extensions`, switch on **Developer mode**, click **Load unpacked**, choose the
   `extension` folder.
3. Open any revert on https://chromium-review.googlesource.com (a change whose title starts with `Revert "`).
   The badge appears after a second or two. On changes that are not reverts nothing is shown.

## What the badge means

* The percentage is the model's estimated probability that the revert is relanded. Typical reverts are
  relanded in about 43% of the cases (training data), so 43% means "no signal".
* Bands: 60% or more "likely relanded", 35% or less "less likely relanded", otherwise "uncertain".
* On later, unseen reverts the model has a ROC-AUC of about 0.75 (chronological split, see below). That is
  moderate discrimination: use it as a coarse triage hint, not as a decision.

## Model

* Training data: 35,361 cleaned Chromium revert-original pairs (`backend/training_data.csv`, from the
  replication package of the study; right-censored June-July 2026 are excluded for training).
* Features (15): lines added/deleted, total churn, files changed, maximum single-file churn and mean lines per file
  of the reverted change; day of week, hour, weekend and business-hours flags and the time between the original and the revert;
  length of the revert's subject line; whether revert and original have the same author; and two log transforms.
* The study's model also uses two pre-computed author-frequency counts. Their counting window is undocumented and they
  cannot be computed live, so they are **left out** here. Held-out ROC-AUC on the chronological split (earliest 80% train, latest 20% test):
  **0.752** without them, against 0.761 with them (`backend/model_card.json`).
* Prediction takes about 3 ms (features and model); the rest of a request is the call to Gerrit.
  `backend/bench.py` measures the end-to-end time for real change numbers.

## Tests and verification

* `python backend/test_offline.py` tests feature computation, revert detection and the endpoint with Gerrit-shaped fixtures (no network).
* The extension and backend were run against the live Chromium Gerrit by the authors on about twenty revert pages. For several of them the
  features returned by `/predict` (lines added/deleted, files, time from original to revert, owner flag) were compared with the Gerrit page and agreed.
* A prospective evaluation on 527 reverts that were not in the training data is in `evaluation/` of the replication package (`backend/validate_live.py`
  produces its input). Result: ROC-AUC 0.688 on all reverts, 0.712 on reverts by persons, 0.59 on reverts by service accounts.
* Remaining assumptions: per-file line counts exclude `/COMMIT_MSG`; Gerrit timestamps are UTC (as in the study's dataset).
* The Gerrit page is a single-page application; the badge is a fixed-position element so it does not depend on Gerrit's internal DOM.

## Limits

* Only reverts on `chromium-review.googlesource.com` for `chromium/src`; abandoned reverts get a message instead of a score.
  A change is treated as a revert if it has `revert_of`, a title that starts with "Revert", or a "This reverts commit" line, and is **not** titled "Reland".
  Manual reverts without any of these (for example a title like `[iOS] Revert X` without `revert_of`) are not recognised.
* Automated reverts (service accounts such as bisection or cherry-pick bots) are scored with clearly lower accuracy (ROC-AUC about 0.59-0.64).
* The estimate is not shown as "already relanded": the tool does not look for an existing reland.
* Structural features only: it cannot see why a revert happened (for example an infrastructure failure), which is often what decides a reland.
* No suggestion of a reland patch is included. In the accompanying study an LLM that saw only the diffs did not
  clearly beat a baseline that reapplies the original change unchanged (exploratory result), so we do not present generated patches as help.

## Files

```
backend/   server.py (Flask API)   gerrit.py (Gerrit client)   features.py (feature definitions)
           train.py   model.joblib   model_card.json   training_data.csv   bench.py   test_offline.py
extension/ manifest.json (Manifest V3)   background.js   content.js
```

## Drivers ("Why")
Each prediction lists up to three feature groups that move the estimate most (size, files, delay, timing, title length, same author). Method: occlusion against 300 random training reverts; the number is the change in percentage points versus a typical revert. It describes the model's behaviour, not causes.

## Prospective check on reverts the model never saw
`python validate_live.py --since 2026-08-01 --until 2026-09-15 --limit 1000` (in `backend/`, needs internet) lists merged reverts from Gerrit, predicts each, labels it relanded if a merged 'Reland…' change quotes the Change-Id of the revert or original (the dataset's rule), and prints ROC-AUC with a bootstrap interval, mean score per group, and reland rate per score band. Results go to `validate_live_results.csv` (revert and reland times, features, scores, and the owner names, which the replication package replaces by hashes). Gerrit's `after:`/`before:` filter on the last update time, so a few reverts created slightly before the window are included. The window should have ended at least six weeks ago because later relands are not yet visible.
