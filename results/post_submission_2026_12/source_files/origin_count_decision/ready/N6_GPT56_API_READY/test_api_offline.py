import contextlib,io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import core as c
import api_records as rec
import run_api as r
import summary

class FakeResponse:
    _request_id='offline-test'
    def __init__(self,x): self.x=x
    def model_dump(self,mode='json'):
        x=self.x; obj=dict(item_id=c.opaque_id(x),trial_count=x['gold_count'],decision=x['gold_decision'],trial_groups=x['gold_groups'])
        return dict(model=rec.CFG['model'],status='completed',output=[dict(type='message',content=[dict(type='output_text',text=json.dumps(obj))])],usage={'input_tokens':100,'output_tokens':30})
class FakeClient:
    def __init__(self,cs): self.responses=self;self.cs={c.prompt(x):x for x in cs}; self.calls=[]
    def create(self,**kw): self.calls.append(kw);return FakeResponse(self.cs[kw['input']])
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.cs=r.validate()
    def test_original_scoring(self):
        for x in self.cs:
            p=FakeResponse(x).model_dump();a=rec.interpret(p,x);self.assertEqual(a['status'],'valid');self.assertTrue(a['metrics']['count_correct'] and a['metrics']['partition_correct'] and a['metrics']['decision_correct'])
    def test_incomplete(self):
        x=self.cs[0];p=FakeResponse(x).model_dump();p.update(status='incomplete',incomplete_details={'reason':'max_output_tokens'});a=rec.interpret(p,x);self.assertEqual(a['status'],'invalid');self.assertIn('token_cap',a['validation_errors'])
    def test_bad_json(self):
        x=self.cs[0];p=FakeResponse(x).model_dump();p['output'][0]['content'][0]['text']='not JSON';self.assertEqual(rec.interpret(p,x)['status'],'invalid')
    def test_refusal(self):
        x=self.cs[0];p=FakeResponse(x).model_dump();p['output'][0]['content'].append({'type':'refusal','refusal':'no'});self.assertIn('api_refusal',rec.interpret(p,x)['validation_errors'])
    def test_request_parity(self):
        for x in self.cs:
            a=rec.request(x,'medium');b=rec.request(x,'high');self.assertEqual(a['input'],c.prompt(x));self.assertEqual(a['reasoning'],{'effort':'medium'});self.assertEqual(b['reasoning'],{'effort':'high'});self.assertEqual({k:v for k,v in a.items() if k!='reasoning'},{k:v for k,v in b.items() if k!='reasoning'});self.assertEqual(a['tools'],[]);self.assertFalse(a['store']);self.assertNotIn('temperature',a)
    def test_all_and_resume(self):
        with tempfile.TemporaryDirectory() as d,patch.object(rec,'ROOT',Path(d)),patch.object(r.importlib.metadata,'version',return_value='mock'),contextlib.redirect_stdout(io.StringIO()):
            client=FakeClient(self.cs);r.run(client,self.cs,['medium','high'],'pilot');self.assertEqual(len(client.calls),24);r.run(client,self.cs,['medium','high'],'full');self.assertEqual(len(client.calls),120);r.run(client,self.cs,['medium','high'],'full');self.assertEqual(len(client.calls),120)
            for effort in ('medium','high'): self.assertEqual(summary.summarize('gpt56_'+effort,self.cs,False)['status_counts'],{'valid':60})
    def test_ambiguous_request_blocks_resume(self):
        with tempfile.TemporaryDirectory() as d,patch.object(rec,'ROOT',Path(d)),patch.object(r.importlib.metadata,'version',return_value='mock'),contextlib.redirect_stdout(io.StringIO()):
            client=FakeClient(self.cs)
            def fail(**kw): raise TimeoutError('mock timeout')
            client.create=fail
            with self.assertRaises(TimeoutError): r.run(client,self.cs,['medium'],'pilot')
            self.assertTrue((rec.outdir('gpt56_medium')/'inflight.json').exists())
            with self.assertRaisesRegex(RuntimeError,'Unresolved request'):r.run(client,self.cs,['medium'],'pilot')
if __name__=='__main__':unittest.main()
