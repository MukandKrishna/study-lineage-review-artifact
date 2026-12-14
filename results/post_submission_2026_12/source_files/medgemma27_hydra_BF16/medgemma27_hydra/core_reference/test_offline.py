"""Synthetic fixture tests only: no model, HF access or GPU required."""
import csv, json, tempfile, zipfile, copy
from pathlib import Path
import medgemma_arr21_runner as r

def fixture(t):
    p,s,text=r.render(t)
    if t['mode']=='recognition':
        a=p['update_a'];v={'item_id':p['item_id'],'target_relation':p['target_relation'],'comparative_answer':'A','confidence':80,'metadata_basis':[],'evidence_basis':[{'update_label':'A','evidence_id':a['evidence_id'],'evidence_quote':a['passage_text'][:35]}],'reason':'Synthetic validator fixture, not model inference.'}
    else:
        es=p['initial_evidence']+([p['added_evidence']] if p.get('added_evidence') else []); ids=list(dict.fromkeys(e['evidence_id'] for e in es));positions=[e['bundle_position'] for e in es]
        v={'item_id':p['item_id'],'per_evidence_assessments':[dict(bundle_position=e['bundle_position'],evidence_id=e['evidence_id'],relation_to_claim='supports',semantic_support_score=70,warrant_strength_score=70,confidence=70,evidence_quote=e['passage_text'][:35],reason='Synthetic validator fixture.') for e in es],'combined_assessment':dict(label='supported',combined_support_score=70,combined_conflict_score=0,warrant_strength_score=70,confidence=70,conflict_present=False,used_evidence_ids=ids,ignored_evidence_ids=[],used_bundle_positions=positions,ignored_bundle_positions=[],combination_flags=['none'],reason='Synthetic validator fixture.')}
    return p,s,v

def main():
    ts=r.get_tasks();assert len(ts)==152
    import torch
    good={'generation_completed':True,'raw_output':'{}','response_status':'ok'}
    bad={**good,'response_status':'error'}
    empty={**bad,'raw_output':''}
    assert r.smoke_ok([good,good]) and r.smoke_ok([good,bad])
    assert not r.smoke_ok([bad,bad]) and not r.smoke_ok([good,empty]) and not r.smoke_ok([good,None])
    q1={**bad,'error_category':'schema_or_semantic_invalid','parsed':{},'validation_errors':['recognition quote or ID mismatch']}
    q2={**q1,'validation_errors':['verifier quote mismatch']}
    assert r.smoke_ok([q1,q2])
    assert not r.smoke_ok([q1,{**q2,'validation_errors':['schema: wrong field']}])
    assert not r.smoke_ok([q1,{**q2,'parsed':None}])
    assert not r.smoke_ok([good,{**q2,'error_category':'inference_runtime_error'}])
    assert not r.smoke_ok([q1,{**q2,'raw_output':''}])

    guard=r.GenerationGuard(2,[0,1]);ids=torch.tensor([[3,4]]);scores=torch.tensor([[0.,1.,float('-inf')]])
    assert guard(ids,scores) is scores
    for bad_scores in (torch.tensor([[float('nan'),1.]]),torch.tensor([[float('inf'),1.]]),torch.tensor([[float('-inf'),float('-inf')]])):
        try:guard(ids,bad_scores)
        except RuntimeError:assert guard.diagnostics['guard']=='nonfinite_generation_scores'
        else:raise AssertionError('nonfinite guard failed')
    guard=r.GenerationGuard(2,[0,1]);ids=torch.tensor([[3,4]+[0]*32]);
    try:guard(ids,scores)
    except RuntimeError:assert guard.diagnostics['guard']=='repeated_special_token_loop'
    else:raise AssertionError('loop guard failed')
    for t in ts:
        p,s,v=fixture(t);assert not r.validate(v,t,p,s),(t['task_id'],r.validate(v,t,p,s));assert not r.strict_diagnostics(v,t,p)
        bad=copy.deepcopy(v);bad['item_id']='WRONG';assert r.validate(bad,t,p,s)
        bad=copy.deepcopy(v);(bad['evidence_basis'] if t['mode']=='recognition' else bad['per_evidence_assessments'])[0]['evidence_quote']='NOT_IN_ANY_PASSAGE_FIXTURE_XYZ';assert r.validate(bad,t,p,s)
        if t['mode']=='verifier':
            bad=copy.deepcopy(v);bad['per_evidence_assessments'][0]['bundle_position']=999;assert r.validate(bad,t,p,s)
            bad=copy.deepcopy(v);bad['combined_assessment']['used_evidence_ids']=['UNKNOWN'];assert r.strict_diagnostics(bad,t,p)
        assert r.parse('```json\n'+json.dumps(v)+'\n```<end_of_turn>')[0]==v
    with tempfile.TemporaryDirectory() as tmp:
        r.OUT=Path(tmp)/'results';r.ZIP=r.OUT.with_suffix('.zip');lock={'model_id':'SYNTHETIC_TEST','revision':'0'*40,'fingerprint':'test_only'};r.dump(r.OUT/'run_lock.json',lock)
        for b in r.BLOCKS:
            t=next(x for x in ts if x['block']==b and x['mode']=='recognition');p,s,v=fixture(t)
            row={**r.expected_identity(t,1,lock),'block':b,'response_status':'ok','parsed':v,'generation_completed':True,'strict_diagnostics':[],'raw_output':json.dumps(v)};r.dump(r.slot_path(t,1),row)
            assert r.read_slot(t,1,lock)==row
            bad={**row,'input_sha256':'wrong'};r.dump(r.slot_path(t,2),bad)
            try:r.read_slot(t,2,lock)
            except RuntimeError:pass
            else:raise AssertionError('resume gate did not reject')
            r.slot_path(t,2).unlink();r.dump(r.slot_path(t,2),{**r.expected_identity(t,2,lock),'response_status':'error','generation_completed':True,'raw_output':'invalid fixture'})
        r.export_results();sc=r.load(r.OUT/'SCORE.json');assert (sc['valid'],sc['rejected'],sc['unattempted'])==(2,2,756)
        assert len(list(csv.DictReader((r.OUT/'slot_scores.csv').open())))==760
        assert len(list(csv.DictReader((r.OUT/'condition_summary.csv').open())))==152
        with zipfile.ZipFile(r.ZIP) as z:assert z.testzip() is None and 'SCORE.json' in z.namelist()
        # repeated export must not duplicate terminal rows
        r.export_results();assert len((r.OUT/'predictions.jsonl').read_text().splitlines())==2
    print('MEDGEMMA_OFFLINE_TESTS=PASS all_152_fixtures resume_gate score_export synthetic_only model_calls=0')
if __name__=='__main__':main()
