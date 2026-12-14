# E2 — predicted versus audited study lineage (GPT-5.6 Luna)

## Goal
Reviewer r498 asks whether a verifier can use its own predicted source-lineage relation, compared with the audited relation supplied in the same field of an otherwise identical aggregation prompt. This is a follow-up behavioural experiment, not a test of hidden reasoning. No new model results are included.

## Frozen design
- Three original provenance families CF-P1 (STRIVE/ARISE), CF-P2 (QUEST/phase 2b), CF-P3 (EMPA-KIDNEY/DAPA-CKD); six exact archived same-trial/distinct-trial inputs. `bundle/cases.json` records original paths, input hashes and source configurations. All six have one initial underlying study, retain ordinary trial IDs and omit project source_group_id as in archived inputs.
- For each family, update, repetition and effort: (1) single-update recognition, (2) aggregation with `not supplied`, (3) aggregation with the model's own predicted relation, (4) aggregation with audited relation. No arm name or gold is included in model-visible text beyond the value in the audited arm. The same input is used throughout. All three aggregation arms include the same independence definition; no-relation arm is not the old neutral baseline. The recognition reason is not passed to aggregation. `unclear` is valid but incorrect. Invalid or absent recognition cannot become a predicted-arm call; record blocked when stage 1 is terminal invalid/error.
- Five repetitions at each effort, 30 recognition and 90 aggregation planned per effort (120); total 240. CF-P3 only: 40 per effort. Eight smoke slots per effort (CF-P3 both updates, repetition 1); counted within planned slots. If stage 1 is invalid some calls are blocked, so actual CLI attempts may be fewer than planned. Each stage uses a fresh ephemeral request. High predicts its own relation; it does not reuse medium's prediction. Identical correct predicted and audited values yield byte-identical prompts, not distinct interventions; response differences then reflect variation across calls. There is no crossed medium-to-high transfer test here.
- Same original `gpt-5.6-luna` slug and medium effort recorded in source configurations; high changes effort only. One CLI attempt per slot, 600-second timeout as archived. Temperature and seed not exposed. Model availability and both effort levels must pass local preflight. No model fallback. Live inference and entitlement not verified here. This is a Codex CLI comparison, not direct API replication. The local model catalog is not proof of backend checkpoint identity. No tool use is requested; known tool events and detected reroutes are rejected. CLI logs do not prove absence of every possible external influence.
- The E2 prompt text matches the earlier offline E2 plan on all 24 logical inputs (including a synthetic unclear prediction). Historical aggregation schema is used with the historical transport adaptation (uniqueItems removed for transport, enforced locally); new single-update recognition schema explicitly types its enum. Strict JSON parsing, original evidence-order/quote validator plus full JSON-schema validation. Do not directly pool E2 with historical neutral or comparative recognition results.

## Run on your local Windows Codex host (PowerShell)
Extract this ZIP. Open PowerShell in `e2_gpt56_luna_codex`. Use the same authorised existing CLI environment as E1. No API key or token needed in this package. Do not bypass access restrictions or provider quotas. All files are private research materials.

```powershell
python -m pip install -r requirements.txt
python e2_runner.py --validate-only
python test_offline.py
python e2_runner.py --preflight --effort both
```
Expected offline output: `E2_BUNDLE_VALID=PASS ... planned_calls=240 model_calls=0` and `E2_OFFLINE_TESTS=PASS`. Preflight reads local CLI login, version and model catalog; does not invoke inference. If CLI is not on PATH, pass `--codex "C:\path\to\codex.exe"` to preflight and run commands. No silent substitution for missing model or effort. Do not change frozen settings to make smoke pass.

Recommended sequence: medium first, high second, CF-P3 first in each effort. Approve actual model calls explicitly, then:

```powershell
$env:ARR_E2_CODEX_RUN = "YES"
python -u e2_runner.py --smoke --effort medium
python -u e2_runner.py --run --effort medium --family CF-P3
python -u e2_runner.py --smoke --effort high
python -u e2_runner.py --run --effort high --family CF-P3
```
At that point CF-P3 planned slots = 80 across both efforts (including both smoke batches), unless stopped. For full three-family experiment, continue:

```powershell
python -u e2_runner.py --run --effort medium
python -u e2_runner.py --run --effort high
python e2_runner.py --export
```
Alternative: after approval, `--smoke --effort both` then `--run --effort both` for the full plan. Do not run concurrent writers against the same results directory. Check each smoke log. Full run gate requires all eight smoke slots per effort terminal, no CLI error, and at least one valid recognition plus one valid baseline/audited response. Invalid smoke slots are retained and counted; not resampled. For a stricter project gate, manually inspect all records before continuing. Stop if a runtime error occurs or model routing changes. Use `--output PATH` consistently if changing results location.

## Resume and failure policy
- Terminal valid, invalid, CLI-error and blocked slots are saved individually and never silently replaced. Interrupted calls may have uncertain provider execution. `inflight.json` prevents resuming until human reconciliation. If the corresponding terminal slot was saved and verifies against the manifest, archive the stale inflight marker only after checking no runner is active; otherwise retain the uncertainty and do not silently reissue. Stale RUNNING.lock similarly requires confirming process is stopped before archival/removal. Contact the research team for unresolved slots; do not fabricate output or count unknown attempts as valid. A CLI failure stops remaining calls; after resolving the local problem, resume only missing slots. If a smoke gate fails, review the failures and keep this run intact; any changed protocol must be a new documented run. Changing the CLI version or bundle requires a new results directory. No retries based on semantic correctness.
- `--export` produces current summaries without calling any model. Default output `results_e2/`, ZIP `results_e2.zip`. Preserve partial results before session shutdown. `predictions.jsonl` and `errors.jsonl` contain raw response and CLI logs (may contain private research information; inspect before public sharing). Results ZIP includes the exact local run lock, per-slot hashes, and status/metric tables. Do not upload the corpus or logs publicly without review.

## Analysis
`condition_summary.csv`: per family/effort/role/arm correct or error counts among valid, plus planned and rejected/blocked/not-run. `stage1_stratified.csv`: correct, wrong, unclear or unavailable recognition, separated by arm. `paired_handoff.csv`: paired planned slots and whether prompts are identical. `slot_scores.csv`: all 240 planned slots, including support/warrant/confidence and verdict where valid. `REPORT.md`: compact observed result table. Same-trial over-credit = independent_corroboration flag; independent preservation requires flag AND added item use. Study identities are audited but flag does not imply a calibrated clinical benefit. Report conditional valid AND planned denominators, family-level observations, and paired eligible comparisons. No population estimates or independent-sample treatment of repetitions. Distinguish E2 high/medium from separate E3 high-effort historical task replication. E1 user-provided results are not rerun or modified.

## Local validation completed by package creator
Six input files byte-identical to selected original corpus records; all 24 E2 prompt renderings match prior E2 plan; 240 distinct slot IDs; correct predicted/audited prompt parity; incorrect/unclear handoffs; effort/repetition/input/hash checks; schema/quote/order checks; duplicate rejection; synthetic partial-run scoring and ZIP export. Zero actual model calls. No GPU needed. No live CLI login, inference, rate limit or provider availability check was performed here. Use local preflight and smoke to establish live compatibility. Source-derived clinical labels are reused, not independently clinically re-adjudicated.
