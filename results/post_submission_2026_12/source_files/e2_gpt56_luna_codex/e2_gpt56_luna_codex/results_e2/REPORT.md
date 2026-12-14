# E2 results (local observed records only)

Planned 240; status counts: {'valid': 236, 'invalid': 4}. CLI attempts recorded: 240.

|Effort|Role|Arm|Event|Count/valid|Planned|
|---|---|---|---|---:|---:|
|medium|same|recognition|recognition_correct|15/15|15|
|medium|same|none|overcredit|0/14|15|
|medium|same|predicted|overcredit|0/14|15|
|medium|same|audited|overcredit|0/15|15|
|medium|distinct|recognition|recognition_correct|15/15|15|
|medium|distinct|none|independent_preserved|13/14|15|
|medium|distinct|predicted|independent_preserved|15/15|15|
|medium|distinct|audited|independent_preserved|15/15|15|
|high|same|recognition|recognition_correct|15/15|15|
|high|same|none|overcredit|0/15|15|
|high|same|predicted|overcredit|0/15|15|
|high|same|audited|overcredit|0/15|15|
|high|distinct|recognition|recognition_correct|15/15|15|
|high|distinct|none|independent_preserved|14/14|15|
|high|distinct|predicted|independent_preserved|15/15|15|
|high|distinct|audited|independent_preserved|14/15|15|

0/0 is not an estimated zero rate. Predicted and audited prompts are identical whenever the first-stage prediction is correct. See paired_handoff.csv and stage1_stratified.csv. No causal claim about internal reasoning or clinical prevalence.
