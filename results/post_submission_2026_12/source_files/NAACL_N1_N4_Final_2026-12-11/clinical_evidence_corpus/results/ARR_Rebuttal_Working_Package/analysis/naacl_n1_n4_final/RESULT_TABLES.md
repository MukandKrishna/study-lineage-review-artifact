# NAACL result tables

All fractions use valid outputs as the denominator. Invalid outputs are listed separately in `ALL_INVALID_OUTPUTS.csv`. Repetitions are stability checks, not independent families.

## N1: recognition and aggregation by model and family

`Rec` = both A/B recognition orders correct and valid; `gap` = correct recognition plus same-study false independent credit on the same repetition index. The tasks were separate calls. `Independent` requires the flag and use of the added report where this could be verified; `—` means not evaluable.

| Model | Family | Rec | Same-study error | Gap | Independent |
|---|---|---:|---:|---:|---:|
| GPT-5.5 | CF-P1 | 5/5 | 5/5 | 5/5 | 5/5 |
| GPT-5.5 | CF-P2 | 5/5 | 5/5 | 5/5 | 5/5 |
| GPT-5.5 | CF-P3 | 5/5 | 5/5 | 5/5 | 5/5 |
| GPT-5.6 Luna | CF-P1 | 5/5 | 2/5 | 2/5 | 5/5 |
| GPT-5.6 Luna | CF-P2 | 5/5 | 2/3 | 2/3 | 3/5 |
| GPT-5.6 Luna | CF-P3 | 2/5 | 3/5 | 1/2 | 5/5 |
| Gemma3-4B | CF-P1 | 0/5 | 5/5 | 0/— | — |
| Gemma3-4B | CF-P2 | 0/5 | 0/— | 0/— | — |
| Gemma3-4B | CF-P3 | 0/5 | 0/— | 0/— | — |
| Llama-3.1-8B | CF-P1 | 0/5 | 0/— | 0/— | — |
| Llama-3.1-8B | CF-P2 | 0/5 | 0/— | 0/— | 5/5 |
| Llama-3.1-8B | CF-P3 | 0/5 | 5/5 | 0/— | 5/5 |
| Ministral-3-8B | CF-P1 | 5/5 | 5/5 | 5/5 | 5/5 |
| Ministral-3-8B | CF-P2 | 0/5 | 0/— | 0/— | — |
| Ministral-3-8B | CF-P3 | 0/5 | 5/5 | 0/— | 5/5 |
| Qwen3-4B | CF-P1 | 5/5 | 5/5 | 5/5 | 5/5 |
| Qwen3-4B | CF-P2 | 5/5 | 0/— | 0/— | — |
| Qwen3-4B | CF-P3 | 5/5 | 5/5 | 5/5 | 5/5 |
| GPT-5.5 | P5R | 5/5 | 4/5 | 4/5 | 5/5 |
| GPT-5.5 | P6R | 5/5 | 4/5 | 4/5 | — |
| GPT-5.6 Luna | P5R | 5/5 | 2/5 | 2/5 | 5/5 |
| GPT-5.6 Luna | P6R | 5/5 | 1/4 | 1/4 | 5/5 |
| Gemma3-4B | P5R | 0/5 | 5/5 | 0/— | 5/5 |
| Gemma3-4B | P6R | 0/5 | 5/5 | 0/— | 5/5 |
| Llama-3.1-8B | P5R | 0/5 | 0/5 | 0/— | 5/5 |
| Llama-3.1-8B | P6R | 0/5 | 5/5 | 0/— | 5/5 |
| Ministral-3-8B | P5R | 5/5 | 0/— | 0/— | 5/5 |
| Ministral-3-8B | P6R | 5/5 | 5/5 | 5/5 | 5/5 |
| Qwen3-4B | P5R | 5/5 | 5/5 | 5/5 | 5/5 |
| Qwen3-4B | P6R | 5/5 | 5/5 | 5/5 | 0/5 |

## N1: later P5R/P6R grouping comparison

The independent columns show the flag among valid outputs; the separate control ledger checks added-report use. The GPT-5.5 P6R original independent input was superseded, so use the corrected 5/5 document and 5/5 grouped controls separately.

| Model | Family | Document same error | Grouped same error | Document independent flag | Grouped independent flag |
|---|---|---:|---:|---:|---:|
| GPT-5.5 | P5R | 4/5 | 0/5 | 5/5 | 5/5 |
| GPT-5.6 Luna | P5R | 2/5 | 0/5 | 5/5 | 5/5 |
| GPT-5.5 | P6R | 4/5 | 0/5 | 5/5 | 5/5 |
| GPT-5.6 Luna | P6R | 1/4 | 0/5 | 5/5 | 5/5 |
| Qwen3-4B | P5R | 5/5 | 5/5 | 5/5 | 5/5 |
| Qwen3-4B | P6R | 5/5 | 5/5 | 5/5 | 5/5 |
| Gemma3-4B | P5R | 5/5 | 5/5 | 5/5 | 5/5 |
| Gemma3-4B | P6R | 5/5 | 5/5 | 5/5 | 5/5 |
| Llama-3.1-8B | P5R | 0/5 | 0/5 | 5/5 | 5/5 |
| Llama-3.1-8B | P6R | 5/5 | 0/— | 5/5 | 0/— |
| Ministral-3-8B | P5R | 0/— | 0/— | 5/5 | 0/— |
| Ministral-3-8B | P6R | 5/5 | 0/5 | 5/5 | 5/5 |

## N2: later direct API, five provenance families

`Recognition` counts both A/B requests, not paired repetition units. `Same` is false independent credit; `Independent` requires flag plus added-report use.

| Effort | Family | Recognition | Same error | Independent |
|---|---|---:|---:|---:|
| medium | CF-P1 | 10/10 | 1/5 | 5/5 |
| medium | CF-P2 | 10/10 | 0/4 | 2/4 |
| medium | CF-P3 | 9/9 | 0/5 | 4/5 |
| medium | P5R | 10/10 | 0/5 | 4/5 |
| medium | P6R | 10/10 | 1/5 | 5/5 |
| high | CF-P1 | 10/10 | 0/5 | 4/4 |
| high | CF-P2 | 10/10 | 0/5 | 4/5 |
| high | CF-P3 | 10/10 | 0/5 | 5/5 |
| high | P5R | 10/10 | 1/3 | 2/3 |
| high | P6R | 10/10 | 0/5 | 5/5 |

## N3: raw, mapped and grouped reports

Each cell is `same-study false credit / valid ; independent support retained / valid`. The full 600-slot and 200 matched-triple tables include scores, verdicts and exclusions.

| Interface | Effort | Family | Raw | Mapped | Grouped |
|---|---|---|---:|---:|---:|
| API | medium | CF-P1 | 1/5 ; 5/5 | 0/5 ; 5/5 | 2/5 ; 5/5 |
| API | medium | CF-P2 | 1/4 ; 5/5 | 0/5 ; 5/5 | 0/5 ; 4/5 |
| API | medium | CF-P3 | 0/5 ; 4/4 | 0/5 ; 4/4 | 1/5 ; 5/5 |
| API | medium | P5R | 1/5 ; 4/5 | 0/5 ; 5/5 | 1/5 ; 4/5 |
| API | medium | P6R | 1/4 ; 5/5 | 0/5 ; 5/5 | 0/5 ; 5/5 |
| API | high | CF-P1 | 0/5 ; 5/5 | 0/5 ; 5/5 | 0/5 ; 5/5 |
| API | high | CF-P2 | 0/5 ; 3/4 | 0/5 ; 5/5 | 0/5 ; 4/4 |
| API | high | CF-P3 | 0/5 ; 5/5 | 0/5 ; 5/5 | 0/5 ; 5/5 |
| API | high | P5R | 0/5 ; 3/5 | 0/5 ; 4/5 | 0/5 ; 4/5 |
| API | high | P6R | 0/5 ; 5/5 | 0/5 ; 4/4 | 0/5 ; 5/5 |
| Codex | medium | CF-P1 | 5/5 ; 5/5 | 2/5 ; 5/5 | 4/5 ; 5/5 |
| Codex | medium | CF-P2 | 3/5 ; 4/4 | 0/4 ; 5/5 | 2/3 ; 5/5 |
| Codex | medium | CF-P3 | 4/5 ; 5/5 | 3/4 ; 4/4 | 5/5 ; 5/5 |
| Codex | medium | P5R | 4/4 ; 5/5 | 2/5 ; 5/5 | 2/5 ; 3/5 |
| Codex | medium | P6R | 3/3 ; 5/5 | 2/5 ; 5/5 | 5/5 ; 5/5 |
| Codex | high | CF-P1 | 0/3 ; 5/5 | 0/5 ; 5/5 | 1/5 ; 5/5 |
| Codex | high | CF-P2 | 0/5 ; 5/5 | 0/4 ; 4/5 | 1/2 ; 4/4 |
| Codex | high | CF-P3 | 1/5 ; 5/5 | 2/5 ; 5/5 | 1/5 ; 4/4 |
| Codex | high | P5R | 4/5 ; 5/5 | 1/5 ; 4/5 | 1/5 ; 4/5 |
| Codex | high | P6R | 2/4 ; 5/5 | 0/5 ; 4/4 | 0/5 ; 5/5 |
