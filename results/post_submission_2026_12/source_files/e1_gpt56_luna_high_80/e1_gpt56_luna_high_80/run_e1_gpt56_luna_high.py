"""Run the frozen E1 2x2 inputs with GPT-5.6 Luna at high reasoning effort.

This wrapper reuses the established E1 implementation but has its own bundle,
terminal records, model specification, and experiment identity.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "e1_gpt56_luna_2x2" / "run_e1_gpt56_luna.py"
spec = importlib.util.spec_from_file_location("e1_medium_source", SOURCE)
if spec is None or spec.loader is None: raise RuntimeError("Cannot load established E1 runner")
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
module.HERE = HERE; module.BUNDLE = HERE / "bundle"; module.INPUTS = module.BUNDLE / "inputs"; module.PROMPTS = module.BUNDLE / "prompts"; module.RESULTS = HERE / "results"
module.MANIFEST_PATH = module.BUNDLE / "manifest.json"; module.PREDICTIONS = module.RESULTS / "predictions.jsonl"; module.ERRORS = module.RESULTS / "errors.jsonl"; module.SUMMARY = module.RESULTS / "SUMMARY.csv"; module.REPORT = module.RESULTS / "REPORT.txt"
module.MODEL_SPEC = {**module.MODEL_SPEC, "reasoning_effort": "high"}
original_build = module.build
def build_high():
    manifest = original_build(); manifest["experiment_id"] = "arr_rebuttal_e1_study_id_x_grouping_instruction_gpt56_luna_high_v1"; manifest["model"] = {**module.MODEL_SPEC, "temperature": None, "seed": None}
    module.MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"); return manifest
module.build = build_high
module.main()
