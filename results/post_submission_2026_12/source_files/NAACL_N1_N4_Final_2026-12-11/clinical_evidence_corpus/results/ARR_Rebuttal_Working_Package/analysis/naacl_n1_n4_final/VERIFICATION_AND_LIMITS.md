# Verification record and remaining limits

## Reproduce this offline analysis

From a Python environment with `jsonschema` installed:

```powershell
python "D:\Kent Files\MS_Thesis\my_project\clinical_evidence_corpus\results\ARR_Rebuttal_Working_Package\analysis\naacl_n1_n4_final\verify_analysis.py"
```

The script reads the original project in place and rewrites only its own derived CSV/Markdown tables. It imports the frozen runners for their offline renderers and validators; it does **not** call their `--run` entry points, use an API key, send network requests, or alter any historical output. `SOURCE_SHA256.csv` records the local source bytes used in this analysis. Do not compare the source hashes with an archive made after modifying these sources.

## Checks passed

- The baseline direct-API manifest has five families, 30 logical inputs and 300 expected effort/repetition slots. All 300 unique ledger IDs have raw request and response files. Request body hashes, model/effort fields, prompt hashes, raw response IDs, extracted JSON and validation errors agree with the ledger. Replayed schema, coverage, score-range, flag, evidence-order and exact-quotation checks reproduce **289 valid and 11 invalid** outputs.
- The N3 API manifest has 30 logical inputs, 300 unique slots, 300 raw requests and 300 raw responses. The same independent response replay produces **293 valid and 7 invalid**. All 30 frozen presentations pass the runner's report-text/order parity and prompt-hash checks. No correct final verdict or explicit independent-source count appears in the shared instruction; mapped/grouped source labels are visible by design.
- The frozen N3 Codex preparation matches the N3 API's 30 rendered prompts and strict output schemas. All **300** planned slots have model responses: **281 valid and 19 invalid**. The original 429 transport attempt and its valid retry are separate records, not two experimental slots. Retained event streams show zero tool events for these runs. Each valid/invalid output was rechecked against the frozen schema, evidence coverage, score ranges, flags and exact passage quotes.
- The historical GPT matched ledger yields **50 family/repetition/model rows** for five provenance families and two models. Four archived open-model bundles yield **100 more** comparable model/family/repetition rows. Exact slot identity and valid/rejected membership are checked before the conditional recognition–aggregation calculation. The five-family result is stratified into original CF-P1–3 and prospective P5R/P6R source cohorts.
- The historical CF-P2 independent-control issue is located in the original open-model primary run: 15 recorded rejected outputs (five each for Qwen, Gemma and Ministral), zero absent slots. Their rejection files and reasons are in the CSV. Corrected GPT-5.5 P6R independent-control outputs remain separate; no historical result was replaced.
- Support, warrant, confidence, verdict and attribution flags are retained per valid N3 slot. `N3_MATCHED_TRIPLES.csv` marks all-valid triplets and omits score deltas for invalid triplets. `N3_SCORE_VERDICT_CHANGES.csv` counts increases, decreases, unchanged scores and verdict changes separately. No invalid response is included in a metric denominator.

## Configuration and interpretation

Direct API used the Responses endpoint, `gpt-5.6-luna`, medium/high reasoning, strict JSON schema, `store=false`, no supplied tools, and no sent `temperature` or `seed`. Request and raw response envelopes are retained. The Codex N3 runner requested the same model string and efforts in ephemeral calls from a temporary workspace, with `--sandbox read-only`, ignored user config/rules, no approval escalation and an instruction to use only supplied text. Those settings do not establish identical hidden system instructions, token accounting or backend revision. Older GPT-5.5 Codex inner event streams were not retained; see `OFFLINE_RECOVERY_AUDIT_2026_12_07.md` for that historical boundary.

The N3 intervention changes metadata visibility and formatting. Raw reports still contain titles and passages that may reveal source lineage. Mapped reports display abstract Study 1/Study 2 links; grouped reports nest reports under those links. Clinical passages, claim and report order are the same, but the arms differ in length and visible grouping cues. `N3_INPUT_LENGTHS.csv` gives actual prompt-byte and API token ranges. The grouped layout makes the number of displayed study groups visible even though the prompt does not give the correct claim verdict or an explicit count instruction. This design tests presentation, not a clean intervention on one hidden reasoning variable.

## What remains unverified

- No current live Overleaf source was available locally. `MANUSCRIPT_CORRECTIONS.md` is checked against the 13 October local NAACL snapshot and saved response drafts, not the latest coauthor-edited paper.
- Open-model historical validity and parsed outputs are taken from archived prediction/rejection files and their frozen scorer. This package checks slot matching and statuses but does not repeat a human clinical applicability or explanation-quality review of every open-model answer. Exact quotation syntax is programmatically validated for the later API and Codex experiments; semantic faithfulness still needs source review.
- Neither direct-API response metadata nor retained Codex records reveal an exact backend checkpoint common to both interfaces. No causal claim follows from their difference. The five selected provenance families are not a representative clinical sample; repetitions measure response stability.
- The old P6R OS-only independent input is superseded by a corrected input. The corrected GPT-5.5 P6R controls were located and verified in the recovery audit, but are not pooled with the old-input 54-slot ledger. The original complete family-screening denominator was not retained.
- The professor's multi-document scaling request and a larger-model comparison are separate future experiments. They were not run or presented as completed here.
