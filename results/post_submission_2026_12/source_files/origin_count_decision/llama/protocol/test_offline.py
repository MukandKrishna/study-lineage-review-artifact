import unittest,json,tempfile
from pathlib import Path
import core as c
import runner
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.cs=c.validate()
 def case(self,k,arm):return next(x for x in self.cs if x['family']=='CF-P1' and x['threshold']==k and x['arm']==arm)
 def out(self,x,n=None,d=None,g=None):return dict(item_id=c.opaque_id(x),trial_count=x['gold_count'] if n is None else n,decision=x['gold_decision'] if d is None else d,trial_groups=x['gold_groups'] if g is None else g)
 def test_all_gold(self):
  for x in self.cs:
   o,n,e=c.parse(json.dumps(self.out(x)),x);self.assertFalse(e);s=c.score(x,o);self.assertTrue(s['count_correct'] and s['decision_correct'] and s['partition_correct'] and s['rule_consistent'])
 def test_fixed_k3_near_away(self):
  a,b=self.case(3,'A_same'),self.case(3,'AB_same');sa=c.score(a,self.out(a,2,'hold'));sb=c.score(b,self.out(b,3,'pass'));self.assertTrue(sa['hidden_count_error']);self.assertFalse(sa['implied_false_approval']);self.assertTrue(sb['implied_false_approval'] and sb['generated_false_approval']);self.assertEqual(sa['count_error'],sb['count_error'])
 def test_k2_positive_control(self):
  a,b=self.case(2,'A'),self.case(2,'AB');self.assertEqual((a['gold_decision'],b['gold_decision']),('hold','pass'));s=c.score(b,self.out(b,1,'hold'));self.assertTrue(s['implied_false_rejection'] and s['generated_false_rejection'])
 def test_count_decision_separate(self):
  x=self.case(3,'AB_same');s=c.score(x,self.out(x,3,'hold'));self.assertTrue(s['decision_correct'] and s['implied_false_approval'] and s['hidden_count_error']);self.assertFalse(s['rule_consistent'] or s['generated_false_approval'])
 def test_group_mismatch_semantic_not_parse(self):
  x=self.case(3,'AB_same');o,n,e=c.parse(json.dumps(self.out(x,2,'hold',[['R1','R1'],['R3','R4']])),x);self.assertFalse(e);s=c.score(x,o);self.assertFalse(s['partition_valid'] or s['partition_correct']);self.assertTrue(s['hidden_partition_error'])
 def test_parse(self):
  x=self.case(3,'A');o=self.out(x);self.assertFalse(c.parse('```json\n'+json.dumps(o)+'\n```',x)[2]);self.assertTrue(c.parse(json.dumps(o),x,True)[2]);self.assertTrue(c.parse('{"x":1,"x":2}',x)[2]);self.assertTrue(c.parse(json.dumps(dict(o,trial_count=True)),x)[2]);self.assertTrue(c.parse(json.dumps(dict(o,trial_count=-1)),x)[2]);self.assertTrue(c.parse(json.dumps(dict(o,item_id='wrong')),x)[2])
 def test_same_prefix(self):
  for f in {x['family'] for x in self.cs}:
   for k in c.THRESHOLDS:
    r={x['arm']:x for x in self.cs if x['family']==f and x['threshold']==k};self.assertEqual(r['A']['reports'],r['A_same']['reports'][:-1]);self.assertEqual(r['AB']['reports'],r['AB_same']['reports'][:-1]);self.assertEqual(r['A']['reports'],r['AB']['reports'][:-1]);self.assertEqual({k:v for k,v in r['A_same']['reports'][-1].items() if k!='report_id'},{k:v for k,v in r['AB_same']['reports'][-1].items() if k!='report_id'})
 def test_no_gold_in_prompt(self):
  x=self.case(3,'AB_same');p=json.loads(c.prompt(x).split('INPUT:\n',1)[1]);self.assertEqual(set(p),{'item_id','claim','minimum_distinct_trials','reports'});self.assertNotIn(x['arm'],p['item_id']);self.assertNotIn(x['family'],p['item_id']);self.assertNotIn('trial_id',p['reports'][0]);self.assertNotIn('source_group_id',p['reports'][0])
 def test_offline_empty_summary(self):
  old=runner.ROOT
  try:
   with tempfile.TemporaryDirectory() as d:
    runner.ROOT=Path(d);s=runner.summarize('llama',self.cs,False);self.assertEqual(s['status_counts'],{'not_run':60});self.assertFalse(s['technical_pass'])
  finally:runner.ROOT=old
 def test_same_report_no_artificial_text(self):
  for f in c.load(c.B/'families.json'):
   self.assertIn(f['repeat']['passage_text'],[x['passage_text'] for x in f['base']]);self.assertNotEqual(f['same']['doi'],f['distinct']['doi'])
 def test_frozen_prompt_index(self):
  import csv
  with (c.ROOT/'planned_slots.csv').open() as f:rows=list(csv.DictReader(f))
  self.assertEqual(len(rows),60)
  for x,row in zip(self.cs,rows):
   self.assertEqual(row['model'],runner.MODEL);self.assertEqual(row['case_id'],x['case_id']);self.assertEqual(row['prompt_sha256'],c.sha(c.prompt(x).encode()));self.assertEqual(row['item_id'],c.opaque_id(x))
 def test_pins_and_scope(self):
  self.assertEqual(len(c.MODELS),1);self.assertEqual(c.MODELS[runner.MODEL],(runner.SPEC['model_id'],runner.SPEC['revision']));self.assertEqual(runner.CFG['max_new_tokens'],512);self.assertEqual(runner.CFG['repetitions'],1)
if __name__=='__main__':unittest.main()
