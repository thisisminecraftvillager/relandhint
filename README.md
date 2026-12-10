# RelandHint

A Chrome extension for the Chromium Gerrit that shows, on a revert page, an early estimate of whether the reverted change will later be relanded, together with the main reasons.

## Quick demo (about 5 minutes)

You need Python 3.10+, Google Chrome and an internet connection (the tool reads the public Chromium Gerrit; no account or key is needed).

1. Get the code and start the backend:
   ```
   git clone https://github.com/thisisminecraftvillager/relandhint.git
   cd relandhint/relandhint/backend
   pip install -r requirements.txt
   python train.py        # about 20 seconds, creates the model for your scikit-learn version
   python server.py       # leave this window open
   ```
   Open http://127.0.0.1:5057/health in a browser. It should show `{"ok": true}`.
2. Load the extension: open `chrome://extensions`, turn on **Developer mode**, click **Load unpacked** and choose the folder `relandhint/relandhint/extension`.
3. Open one of these reverts in Chrome. The badge appears in the lower right corner after a second or two:

   | Change | Title | Estimate we saw (approx.) |
   |---|---|---|
   | https://chromium-review.googlesource.com/c/chromium/src/+/8581904 | Revert "Target Android SDK 37 by default" | 23%, less likely relanded |
   | https://chromium-review.googlesource.com/c/chromium/src/+/8661578 | Revert "[WebXR] Don't draw the immersive overlay ..." | 57%, uncertain |
   | https://chromium-review.googlesource.com/c/chromium/src/+/8655438 | Revert "cros: Fast-shutdown renderers ..." | 72%, likely relanded |

   Any other revert on https://chromium-review.googlesource.com works too. On a change that is not a revert, nothing is shown. The numbers can differ by a few points if you train with another scikit-learn version.
4. Without Chrome, you can also ask the backend directly: `http://127.0.0.1:5057/predict?change=8581904`.
5. Optional check that needs no internet: `python test_offline.py` (in `backend/`).

The rest of this file is the replication package of the tool paper.

---


Artifacts for the tool paper on **RelandHint**, a Chrome extension for the Chromium Gerrit that shows, on a revert page,
an early estimate of whether the reverted change will later be relanded, together with the main reasons.
Author names and e-mail addresses are not included; Gerrit account names in the evaluation data are replaced by short hashes.

| Folder | Content |
|---|---|
| `relandhint/` | The tool: `extension/` (Manifest V3 Chrome extension), `backend/` (Flask server, Gerrit client, feature code, trained model, training data, tests, `validate_live.py`). `relandhint/README.md` explains installation and use. |
| `evaluation/validate_live_results.csv` | Per-revert results of the prospective evaluation (527 reverts): change numbers, score, label, times, features, owner type and hashed owner ids. |
| `analysis/` | `live_breakdown.py` and `retro_bot_split.py` with their saved outputs (`*_output.txt`). |
| `data/chromium_bot_classification.csv` | Output of the study's rule-based bot classifier per revert commit (used by `retro_bot_split.py`). |
| `CLAIMS_TO_CODE.md` | Every number reported for the tool, with the command that produces it. |

## Reproduce

```
pip install -r relandhint/backend/requirements.txt
cd relandhint/backend && python train.py && python test_offline.py && cd ../..   # model, held-out AUC, offline tests
python analysis/retro_bot_split.py       # chronological evaluation split into automated and other reverts
python analysis/live_breakdown.py        # breakdown of the prospective evaluation
```
`model.joblib` was written with scikit-learn 1.9.1; with another version run `train.py` first (it warns otherwise).
Collecting new prospective data: `cd relandhint/backend && python validate_live.py --since 2026-08-01 --until 2026-09-15 --limit 1000`
(needs internet; about one hour; read-only requests to the public Gerrit).

## Data provenance and limits

* `relandhint/backend/training_data.csv`: the 35,361 cleaned revert-original pairs of the reland study (features, `is_relanded`, revert timestamp).
  Labels: a pair is relanded if a change titled "Reland" quotes the Change-Id of the revert or the original (study rule). June-July 2026 are right-censored and excluded from training and evaluation.
* Prospective data were collected on 30 October 2026 for reverts created between 13 July and 14 September 2026 (Gerrit's `after:` filter uses the last update time; 8 of the 527 reverts are from July).
  Reverts from June-July 2026 were not in the training data. Label rule: merged change titled "Reland" (or "[reland]") that quotes the Change-Id of the revert or of the original.
* 12 of 248 relands in the prospective data were created before the revert (an earlier reland cycle of the same change); the breakdown reports results with and without them.
* The reland rate in the prospective sample (47%) is higher than the recent rates in the study's data. The labels of the study went through a manual stage, the live labels did not, so the two rates are not strictly comparable.
* "Service account" in the evaluation is an account-type rule (Google service-account owners: 110 of 527), not the bot classifier of the study.
* The evaluation cannot show that the tool helps users. It measures only how well the score separates reland-ed from other reverts.
