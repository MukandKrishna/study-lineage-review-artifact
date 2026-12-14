"""Synthetic tests; no network, no Codex execution and no live results."""
import copy,json,tempfile
from pathlib import Path
import e2_runner as r

def rec(s,relation):
    q=r.render(s);o={'item_id':s['case']['item_id'],'provenance_relation':relation,'reason':'SYNTHETIC TEST ONLY'}
    d=r.skeleton(s);d.update(status='valid',output=o,output_sha256=r.hash_obj(o),metrics=r.metrics(s,q,o),**{k:q[k] for k in ('prompt_sha256','sent_prompt_sha256','schema_sha256','lineage_value')});return d

def agg(q):
    d=q['input'];es=d['initial_evidence']+[d['added_evidence']];ids=[e['evidence_id'] for e in es];pos=[e['bundle_position'] for e in es]
    return dict(item_id=d['item_id'],per_evidence_assessments=[dict(bundle_position=e['bundle_position'],evidence_id=e['evidence_id'],relation_to_claim='supports',semantic_support_score=50,warrant_strength_score=50,confidence=50,evidence_quote=e['passage_text'][:20],reason='SYNTHETIC TEST ONLY') for e in es],combined_assessment=dict(label='supported',combined_support_score=50,combined_conflict_score=0,warrant_strength_score=50,confidence=50,conflict_present=False,used_evidence_ids=ids,ignored_evidence_ids=[],used_bundle_positions=pos,ignored_bundle_positions=[],combination_flags=['independent_corroboration'],reason='SYNTHETIC TEST ONLY'))

def refuses(f):
    try:f()
    except (ValueError,RuntimeError):return
    raise AssertionError('expected refusal')

def main():
    r.bundle_check();slots=list(r.all_slots());assert len(set(map(r.sid,slots)))==240
    for s in slots:
        d=r.dependency(s);good=rec(d,s['case']['gold']);unknown=rec(d,'unclear');wrong=rec(d,'independent' if s['case']['role']=='same' else 'not_independent')
        q=r.render(s,good if s['arm']=='predicted' else None)
        if s['arm']=='recognition':assert not r.validate(s,q,good['output']);continue
        assert not r.validate(s,q,agg(q));bad=agg(q);bad['per_evidence_assessments'][0]['evidence_quote']='not an excerpt';assert r.validate(s,q,bad)
        bad=agg(q);bad['per_evidence_assessments'].reverse();assert r.validate(s,q,bad)
        if s['arm']=='predicted':
            aud=r.render(dict(s,arm='audited'));none=r.render(dict(s,arm='none'));assert q['sent_prompt']==aud['sent_prompt'];assert q['schema']==aud['schema']==none['schema'];assert q['sent_prompt'].replace('Provided lineage relation: '+s['case']['gold'],'Provided lineage relation: not supplied')==none['sent_prompt']
            assert r.render(s,unknown)['lineage_value']=='unclear';assert r.render(s,wrong)['lineage_value']!=s['case']['gold']
            for change in ({'effort':'high' if s['effort']=='medium' else 'medium'},{'slot_id':'wrong'},{'status':'invalid'},{'output_sha256':'wrong'},{'prompt_sha256':'wrong'}):refuses(lambda:r.render(s,{**good,**change}))
            refuses(lambda:r.render(s))
        # Prompt bytes identical across effort for equal values.
        other=dict(s,effort='high' if s['effort']=='medium' else 'medium');otherrec=rec(r.dependency(other),s['case']['gold']);assert r.render(other,otherrec if s['arm']=='predicted' else None)['sent_prompt']==q['sent_prompt']
    with tempfile.TemporaryDirectory() as td:
        out=Path(td)/'synthetic';ss=[s for s in slots if s['case']['family']=='CF-P3' and s['rep']==1 and s['effort']=='medium']
        for s in ss:
            dep=r.read_record(out,r.dependency(s)) if s['arm']=='predicted' else None
            if s['arm']=='predicted' and dep['status']!='valid':r.save(out,s,None,'blocked',actual_cli_attempts=0,error_category='fixture',stage1_slot_id=r.sid(r.dependency(s)));continue
            q=r.render(s,dep)
            if s['arm']=='recognition':
                o=rec(s,s['case']['gold'])['output'];status='valid' if s['case']['role']=='same' else 'invalid'
                if status=='invalid':o={'bad':'fixture'}
            else:o=agg(q);status='valid'
            r.save(out,s,q,status,o,actual_cli_attempts=1,stage1_output_sha256=dep['output_sha256'] if dep else None)
            assert r.read_record(out,s)['status']==status;refuses(lambda:r.save(out,s,q,status,o))
        v=r.summary(out,True);assert v['status_counts']=={'valid':6,'invalid':1,'blocked':1,'not_run':232},v;assert v['actual_cli_attempts']==7;assert (out.parent/'synthetic.zip').is_file()
        p=r.recordpath(out,ss[0]);d=r.load(p);d['output']['reason']='tampered';r.atomic(p,d);refuses(lambda:r.read_record(out,ss[0]))
    print('E2_OFFLINE_TESTS=PASS 240 slots, paired prompts, dependency, validation, resume and export; synthetic fixtures only; model_calls=0')
if __name__=='__main__':main()
