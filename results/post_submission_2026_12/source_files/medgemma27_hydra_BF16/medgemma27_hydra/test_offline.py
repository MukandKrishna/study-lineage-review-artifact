"""Synthetic tests only. No model downloads, GPU inference, or APIs."""
import csv,json,tempfile,zipfile,copy
from pathlib import Path
import run_medgemma27 as r
from importlib.util import spec_from_file_location,module_from_spec
spec=spec_from_file_location('core_fixture',r.ROOT/'core_reference'/'test_offline.py');fixture=module_from_spec(spec);spec.loader.exec_module(fixture)

def main():
    r.verify_files();ts=r.tasks(); assert len(ts)==168
    overlap=list(csv.DictReader((r.ROOT/'e3_overlap.csv').open())); byid={t['task_id']:t for t in ts}
    assert len(overlap)==30 and len({x['task_id'] for x in overlap})==30
    for row in overlap:
        assert all(row[k]==byid[row['task_id']][k] for k in ['input_sha256','prompt_sha256','schema_sha256'])
    for t in ts:
        if t['block']!='e1': p,s,v=fixture.fixture(t)
        else:
            p=t['payload'];s=t['schema'];es=p['initial_evidence']+[p['added_evidence']];v={'item_id':p['item_id'],'per_evidence_assessments':[dict(bundle_position=e['bundle_position'],evidence_id=e['evidence_id'],relation_to_claim='supports',semantic_support_score=70,warrant_strength_score=70,confidence=70,evidence_quote=e['passage_text'][:35],reason='Synthetic fixture.') for e in es],'combined_assessment':dict(label='supported',combined_support_score=70,combined_conflict_score=0,warrant_strength_score=70,confidence=70,conflict_present=False,used_evidence_ids=[e['evidence_id'] for e in es],ignored_evidence_ids=[],used_bundle_positions=[e['bundle_position'] for e in es],ignored_bundle_positions=[],combination_flags=['none'],reason='Synthetic fixture.')}
        assert not r.validate_output(v,t),(t['task_id'],r.validate_output(v,t));bad=copy.deepcopy(v);bad['item_id']='WRONG';assert r.validate_output(bad,t)
        assert r.core.parse('```json\n'+json.dumps(v)+'\n```')[0]==v
    with tempfile.TemporaryDirectory() as tmp:
        r.OUT=Path(tmp)/'results';r.ARCHIVE=r.OUT.with_suffix('.zip');r.configure_out()
        lock={'model_id':'SYNTHETIC_ONLY','revision':'0'*40,'package_sha256':r.fingerprint()};lock['fingerprint']=r.core.hash_text(json.dumps(lock,sort_keys=True));r.core.dump(r.OUT/'run_lock.json',lock);r.core.dump(r.core.OUT/'run_lock.json',lock)
        assert r.lock_read()==lock
        for block in r.BLOCKS:
            t=next(t for t in ts if t['block']==block and t['mode']=='verifier');p=t['payload'];es=p['initial_evidence']+([p['added_evidence']] if p.get('added_evidence') else []);v={'item_id':p['item_id'],'per_evidence_assessments':[dict(bundle_position=e['bundle_position'],evidence_id=e['evidence_id'],relation_to_claim='supports',semantic_support_score=70,warrant_strength_score=70,confidence=70,evidence_quote=e['passage_text'][:35],reason='Synthetic fixture.') for e in es],'combined_assessment':dict(label='supported',combined_support_score=70,combined_conflict_score=0,warrant_strength_score=70,confidence=70,conflict_present=False,used_evidence_ids=[e['evidence_id'] for e in es],ignored_evidence_ids=[],used_bundle_positions=[e['bundle_position'] for e in es],ignored_bundle_positions=[],combination_flags=['none'],reason='Synthetic fixture.')}
            base={**r.identity(t,1,lock),'block':block,'response_status':'ok','parsed':v,'generation_completed':True,'strict_diagnostics':[],'raw_output':json.dumps(v)}
            r.core.dump(r.slot(t,1),base);assert r.get_slot(t,1,lock)==base
            bad={**r.identity(t,2,lock),'response_status':'error','raw_output':'bad synthetic response'};r.core.dump(r.slot(t,2),{**bad,'input_sha256':'WRONG'})
            try:r.get_slot(t,2,lock)
            except RuntimeError:pass
            else:raise AssertionError('Resume accepted bad hash')
            r.core.dump(r.slot(t,2),bad)
        r.export(ts,lock);score=r.core.load(r.OUT/'SCORE.json');assert (score['planned'],score['valid'],score['rejected'],score['unattempted'])==(840,3,3,834)
        assert len(list(csv.DictReader((r.OUT/'all_slots.csv').open())))==840
        with zipfile.ZipFile(r.ARCHIVE) as z:assert z.testzip() is None
        r.export(ts,lock);assert r.core.load(r.OUT/'SCORE.json')==score
    print('MG27 OFFLINE_TESTS=PASS tasks=168 slots=840 E3_overlap=30 synthetic_only model_calls=0')
if __name__=='__main__':main()
