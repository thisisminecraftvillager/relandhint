# Claims to code (RelandHint)

Run from the package root unless stated. "Output" = printed by the script; the saved output is in `analysis/`.

| Claim | Value | Command | Source |
|---|---|---|---|
| Training rows | 35,361 | `python -c "import pandas as pd;print(len(pd.read_csv('relandhint/backend/training_data.csv')))"` | Output |
| Features in the tool | 15 | `relandhint/backend/features.py` (`FEATURE_COLUMNS`) | Code |
| Held-out chronological ROC-AUC of the tool's model | 0.7522 (train 27,660 / test 6,916) | `cd relandhint/backend && python train.py` | `model_card.json` |
| Same model with the two author-frequency features | 0.761 | study replication package (RQ4, Table VIII) | Study |
| Chronological test split by automated / other revert | all 0.752; non-bot 0.756; bot 0.641 (95% interval 0.598-0.678); test rows 6,916, bot 709 (10.3%) | `python analysis/retro_bot_split.py` | `analysis/retro_bot_split_output.txt` |
| Same, trained on non-bot reverts only | all 0.754; non-bot 0.757; bot 0.646 | same | same |
| Bot share of test rows from 2026 | 14.0%; AUC non-bot 0.761, bot 0.620 | same | same |
| Prospective evaluation, usable reverts | 527 (248 relanded, 47%) | `python analysis/live_breakdown.py` | `analysis/live_breakdown_output.txt` |
| Prospective ROC-AUC, all reverts | 0.688 (95% bootstrap 0.639-0.733) | same | same |
| Prospective ROC-AUC, reverts by persons (417) | 0.712 (0.662-0.759); 0.720 without relands created before the revert | same | same |
| Prospective ROC-AUC, service accounts (110) | 0.590 (0.478-0.693) | same | same |
| Mean score, relanded vs not | 54.2% vs 41.5% | same | same |
| Share relanded by score band (persons) | 14%, 35%, 32%, 59%, 66% for <=20%, 20-35%, 35-50%, 50-60%, >60% | same | same |
| Time from revert creation to reland creation | median 0.45 days; 75% within 0.93 days | same | same |
| Latency of the first request for a revert | about 2 to 5 s (mostly the two Gerrit calls); cached requests are immediate | `relandhint/backend/bench.py` and manual runs (`latency_ms` in `/predict`) | Output; varies with Gerrit's response time |
| Offline tests pass | feature computation, revert detection, endpoint | `cd relandhint/backend && python test_offline.py` | Output |
