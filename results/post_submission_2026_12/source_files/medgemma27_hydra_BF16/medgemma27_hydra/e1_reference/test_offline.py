"""Synthetic checks only; no clinical model outputs are generated or retained."""
import tempfile, json, csv, copy
from pathlib import Path
import ministral_e1_2x2_runner as r

source, manifest, schema = r.validate_bundle()
assert len(source['conditions']) == 16
for spec in source['conditions']:
    payload = r.load(r.relative_path(spec['input_path']))
    items = r.evidence_items(payload)
    output = {'item_id':payload['item_id'], 'per_evidence_assessments':[
        {'bundle_position': x['bundle_position'], 'evidence_id':x['evidence_id'], 'relation_to_claim':'supports', 'semantic_support_score':50, 'warrant_strength_score':50, 'confidence':50, 'evidence_quote':x['passage_text'][:12], 'reason':'synthetic test fixture'} for x in items],
        'combined_assessment':{'label':'supported','combined_support_score':50,'combined_conflict_score':0,'warrant_strength_score':50,'confidence':50,'conflict_present':False,'used_evidence_ids':[x['evidence_id'] for x in items],'ignored_evidence_ids':[], 'used_bundle_positions':[x['bundle_position'] for x in items], 'ignored_bundle_positions':[], 'combination_flags':['independent_corroboration'], 'reason':'synthetic test fixture'}}
    assert not r.validate_output(output,payload,schema), r.validate_output(output,payload,schema)
    broken=copy.deepcopy(output); broken['per_evidence_assessments'][0]['evidence_quote']='NOT A REAL QUOTE 123456789'
    assert r.validate_output(broken,payload,schema)
    broken=copy.deepcopy(output); broken['per_evidence_assessments'].reverse()
    assert r.validate_output(broken,payload,schema)
    broken=copy.deepcopy(output); broken['combined_assessment']['used_evidence_ids'].reverse()
    assert r.validate_output(broken,payload,schema)
    assert json.loads(r.strip_outer_fence('```json\n'+json.dumps(output)+'\n```</s>')[0]) == output
    assert '{model_input_json}' not in r.format_prompt(r.relative_path(spec['prompt_path']).read_text(),payload,schema)
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp); r.RESULTS=root/'results'; r.RESULTS.mkdir(); r.RESULT_ZIP=root/'result.zip'; r.PREDICTIONS=r.RESULTS/'predictions.jsonl'; r.ERRORS=r.RESULTS/'errors.jsonl'; r.SUMMARY=r.RESULTS/'SUMMARY.csv'; r.RUN_MANIFEST=r.RESULTS/'run_manifest.json'
    spec=source['conditions'][0]; r.append_jsonl(r.PREDICTIONS,{'logical_id':spec['logical_id'],'repetition':1,**output}); r.checkpoint(source,manifest)
    rows=list(csv.DictReader(r.SUMMARY.open())); assert len(rows)==16 and rows[0]['valid']=='1' and rows[0]['false_independent_flag']=='1'
    assert r.load(r.RUN_MANIFEST)['completed_calls']==1
    assert r.RESULT_ZIP.is_file()
    r.append_jsonl(r.ERRORS,{'logical_id':spec['logical_id'],'repetition':1})
    try: r.terminal_slots()
    except ValueError: pass
    else: raise AssertionError('Duplicate slot accepted')
print('OFFLINE_TESTS=PASS logical_inputs=16 synthetic_validation_only model_calls=0')
