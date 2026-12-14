# E2 results (local observed records only)

Planned 120; status counts: {'valid': 90, 'invalid': 30}. Generations recorded: 120.

|Effort|Role|Arm|Event|Count/valid|Planned|
|---|---|---|---|---:|---:|
|greedy|same|recognition|recognition_correct|15/15|15|
|greedy|same|none|overcredit|10/10|15|
|greedy|same|predicted|overcredit|10/10|15|
|greedy|same|audited|overcredit|10/10|15|
|greedy|distinct|recognition|recognition_correct|5/15|15|
|greedy|distinct|none|independent_preserved|10/10|15|
|greedy|distinct|predicted|independent_preserved|10/10|15|
|greedy|distinct|audited|independent_preserved|10/10|15|

0/0 is not an estimated zero rate. Predicted and audited prompts are identical whenever the first-stage prediction is correct. See paired_handoff.csv and stage1_stratified.csv. No causal claim about internal reasoning or clinical prevalence.
