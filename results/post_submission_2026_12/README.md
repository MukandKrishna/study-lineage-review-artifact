# Post-submission results

These later experiments are separate from the original submitted 14-family,
five-model results in `results/final_naacl/`; do not pool their denominators.

| Condition | Calls | Valid | Files |
|---|---:|---:|---|
| GPT-5.6 direct API, medium/high | 300 | 289 | `source_files/NAACL_N1_N4_Final_2026-12-11/` |
| N3 three-presentation direct API | 300 | 293 | `analysis/` tables and source files above |
| N3 three-presentation Codex | 300 | 281 | `analysis/` tables and source files above |
| MedGemma-27B, 21 families plus E1 | 840 | 765 | `medgemma27/` and `source_files/medgemma27_*/` |
| E1 GPT-5.6 medium/high | 160 | 156 | `source_files/e1_gpt56_luna_*/` |
| E2 GPT-5.6 medium/high | 240 | 236 | `source_files/e2_gpt56_luna_codex/` |
| E3 GPT-5.6 high | 150 | 147 | `source_files/e3_gpt56_luna_high_150/` |
| N6 origin-count gate, Qwen3-4B and MedGemma-27B | 120 | 120 | `analysis/dec13_n6_e2/` and `source_files/N6_*/` |
| E2 corrected Qwen greedy V2 | 120 | 90 | `analysis/dec13_n6_e2/` and `source_files/*e2_qwen*` |
| N6b origin-count decisions, five configurations | 300 | See `analysis/origin_count_decision/comparison.csv` | `analysis/origin_count_decision/` |

E3 retains one failed request followed by a valid response for the same slot;
there are 150 unique slots, not 151. Check E1/E2/E3 slot totals with
`python src/verify_codex_result_slots.py` (no model calls).

All experiment files are readable folders under `source_files/`.
`SOURCE_MANIFEST.csv` contains hashes for extracted files, and
`SOURCE_PACKAGE_HASHES.csv` records the hashes of the original packages.
The N6/E2 replay is `analysis/dec13_n6_e2/verify_n6_e2_results.py`.
The N6b analysis combines previously verified Qwen3-4B and MedGemma-27B
results (120 slots) with later Llama-3.1-8B and GPT-5.6 API results (180
slots). The latter raw results and frozen API protocol are extracted under
`source_files/origin_count_decision/`. Replay those 180 slots with
`python results/post_submission_2026_12/analysis/origin_count_decision/reproduce_audit.py
results/post_submission_2026_12/source_files/origin_count_decision
<an-empty-output-directory>`; this makes no model calls.

MedGemma replay uses the extracted runner and result folders:

```text
python results/post_submission_2026_12/medgemma27/verify_medgemma27.py --runner results/post_submission_2026_12/source_files/medgemma27_hydra_BF16/medgemma27_hydra --results results/post_submission_2026_12/source_files/medgemma27_results_hydra_bf16 --out results/post_submission_2026_12/medgemma27
```

The N1-N4 verifier expects the original project layout preserved under
`source_files/NAACL_N1_N4_Final_2026-12-11/`.
