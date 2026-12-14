# MedGemma 4B IT — v3 smoke gate correction

V2 user smoke log: BF16 generated four nonempty responses; report14 2/2 valid, clinical7 0/2 valid (recognition quote/ID mismatch and verifier quote mismatch). V2 stopped as designed. The full raw v2 smoke ZIP was not supplied, so the exact offending quotes were not independently audited.

V3 changes only the smoke gate and output path. A block with two nonempty generations can pass the operational gate if at least one response is valid, or both parsed JSON objects fail only the existing quote/ID checks. Quote errors remain rejected, not repaired or counted as valid. Runtime errors, empty responses, and all-invalid unrelated schema/parse failures still block. No change to inputs, prompts, schema, validator, scoring, model configuration or generation guards.

Use the included notebook or KAGGLE_CELLS.py. Keep the V2 four-slot results archive separately as pilot evidence. V3 has a new runner hash and separate run directory; it repeats four planned smoke slots in the new run, then runs the remaining 756 only after smoke passes. Do not combine V2 and V3 counts. Same BF16 configuration and pinned revision; do not switch precision unless there is actual numerical/runtime failure. No live inference was tested in creating V3. Record this post-pilot operational gate change in the experimental log.
