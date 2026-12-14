"""Synthetic fixtures only, no model calls or GPU imports."""
import copy, tempfile, unittest, json
from pathlib import Path
import runner as r
c=r.c

def agg(q):
    d=q['input'];es=d['initial_evidence']+[d['added_evidence']];ids=[e['evidence_id'] for e in es];pos=[e['bundle_position'] for e in es]
    return dict(item_id=d['item_id'],per_evidence_assessments=[dict(bundle_position=e['bundle_position'],evidence_id=e['evidence_id'],relation_to_claim='supports',semantic_support_score=50,warrant_strength_score=50,confidence=50,evidence_quote=e['passage_text'][:20],reason='SYNTHETIC TEST ONLY') for e in es],combined_assessment=dict(label='supported',combined_support_score=50,combined_conflict_score=0,warrant_strength_score=50,confidence=50,conflict_present=False,used_evidence_ids=ids,ignored_evidence_ids=[],used_bundle_positions=pos,ignored_bundle_positions=[],combination_flags=['independent_corroboration'],reason='SYNTHETIC TEST ONLY'))

def fixture(out,s,invalid=False,relation=None):
    dep=c.read_record(out,c.dependency(s)) if s['arm']=='predicted' else None
    if dep and dep['status']!='valid':return c.save(out,s,None,'blocked',actual_generations=0,stage1_slot_id=c.sid(c.dependency(s)))
    q=c.render(s,dep);o=({'item_id':s['case']['item_id'],'provenance_relation':relation or s['case']['gold'],'reason':'SYNTHETIC TEST ONLY'} if s['arm']=='recognition' else agg(q));raw=json.dumps(o) if not invalid else 'not json';o,n,e=r.parse_result(s,q,raw,False);text='mock';ids=[1,2];new=[3];return c.save(out,s,q,'invalid' if e else 'valid',o,actual_generations=1,stage1_output_sha256=dep['output_sha256'] if dep else None,raw_response=raw,raw_response_sha256=c.h(raw),rendered_prompt=text,generation_input_sha256=c.h(text),adapter_sha256=c.h(r.adapted(q)),input_ids=ids,input_ids_sha256=c.hash_obj(ids),output_ids=new,output_ids_sha256=c.hash_obj(new),input_tokens=2,output_tokens=1,capped=False,normalization=n,validation_errors=e)

class Tests(unittest.TestCase):
    def test_greedy_config_guard(self):
        from types import SimpleNamespace
        class MockModel:
            def __init__(self,sample):self.sample=sample
            def _prepare_generation_config(self,gc,**kwargs):
                assert kwargs==dict(use_model_defaults=False,do_sample=False,num_beams=1)
                return SimpleNamespace(do_sample=self.sample,num_beams=1,get_generation_mode=lambda:SimpleNamespace(value='greedy_search')),{}
        self.assertFalse(r.verify_greedy(MockModel(False),None).do_sample)
        with self.assertRaises(RuntimeError):r.verify_greedy(MockModel(True),None)
    def test_counts(self):
        self.assertEqual(len(set(map(c.sid,c.all_slots()))),120);self.assertEqual(len(r.select('pilot')),12);self.assertEqual(len(list(r.variants())),36)
        self.assertEqual(len([s for s in c.all_slots() if s['arm']=='recognition']),30)
    def test_parity(self):
        for s in c.all_slots():
            if s['arm']!='predicted':continue
            dep=c.dependency(s);q=c.render(s,r.synthetic_rec(dep,s['case']['gold']));a=c.render(dict(s,arm='audited'));n=c.render(dict(s,arm='none'))
            self.assertEqual(r.adapted(q),r.adapted(a));self.assertEqual(q['input'],n['input']);self.assertEqual(q['sent_prompt'].replace('Provided lineage relation: '+s['case']['gold'],'Provided lineage relation: not supplied'),n['sent_prompt'])
            wrong='independent' if s['case']['role']=='same' else 'not_independent';self.assertEqual(c.render(s,r.synthetic_rec(dep,wrong))['lineage_value'],wrong);self.assertEqual(c.render(s,r.synthetic_rec(dep,'unclear'))['lineage_value'],'unclear')
            for k,v in [('status','invalid'),('slot_id','other'),('effort','high'),('output_sha256','wrong')]:
                with self.assertRaises(ValueError):c.render(s,{**r.synthetic_rec(dep,wrong),k:v})
            with self.assertRaises(ValueError):c.render(s)
    def test_schema_and_quotes(self):
        for s in c.all_slots():
            if s['arm']!='none':continue
            q=c.render(s);o=agg(q);self.assertFalse(c.validate(s,q,o));o['per_evidence_assessments'][0]['evidence_quote']='INVALID EXCERPT';self.assertTrue(c.validate(s,q,o));o=agg(q);o['per_evidence_assessments'].reverse();self.assertTrue(c.validate(s,q,o))
    def test_parser(self):
        self.assertIsNotNone(r.strict_parse('{"a":1,"a":2}')[2]);self.assertIsNotNone(r.strict_parse('{"a":NaN}')[2]);self.assertIsNotNone(r.strict_parse('prose {}')[2]);self.assertEqual(r.strict_parse('```json\n{}\n```')[1],'outer_json_fence')
        s=next(iter(c.all_slots()));q=c.render(s);self.assertIn('hit_max_new_tokens',r.parse_result(s,q,'{}',True)[2])
    def test_pilot_and_resume(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/'synthetic';
            for s in r.select('pilot'):fixture(out,s)
            sc=r.summarize(out);self.assertEqual(sc['actual_generations'],12);self.assertEqual(sc['pilot']['baseline_same_overcredit'],3);self.assertTrue(sc['pilot']['technical_pass'])
            self.assertEqual(sum(c.read_record(out,s) is None for s in r.select('full')),108)
            with self.assertRaises(RuntimeError):fixture(out,r.select('pilot')[0])
    def test_full_and_blocked(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/'synthetic';
            for s in r.select('full'):fixture(out,s,invalid=(s['arm']=='recognition' and s['rep']==1 and s['case']['case_id']=='cf-p3_same'))
            sc=r.summarize(out,True);self.assertEqual(sc['status_counts'],{'valid':118,'invalid':1,'blocked':1});self.assertEqual(sc['actual_generations'],119);self.assertEqual(sum(c.read_record(out,s) is None for s in r.select('full')),0)
            s=r.select('full')[1];p=c.recordpath(out,s);v=c.load(p);v['raw_response']+='tampered';c.atomic(p,v)
            with self.assertRaises(ValueError):c.read_record(out,s)
    def test_source_hashes(self):
        for case in c.cases():self.assertEqual(c.sha(c.ROOT/case['input_file']),case['input_sha256'])
if __name__=='__main__':unittest.main()
