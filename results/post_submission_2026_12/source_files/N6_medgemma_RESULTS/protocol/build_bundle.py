"""Rebuild from user-supplied corpus; no network or inference."""
import json, zipfile, hashlib, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent; B=ROOT/'bundle'
F={ 'CF-P1':('verifier_inputs_provenance_updates','cf_p1_erenumab','cf_p1_erenumab'), 'CF-P2':('verifier_inputs_provenance_updates','cf_p2_dupilumab','cf_p2_dupilumab'), 'CF-P3':('verifier_inputs_provenance_updates','cf_p3_empakidney','cf_p3_dapackd'), 'P5R':('document_level','p5r','p5r'), 'P6R':('document_level','p6r','p6r')}
def dump(p,o):p.write_text(json.dumps(o,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def build(path):
 z=zipfile.ZipFile(path); prefix='clinical_evidence_corpus/'; manifest={l.split(None,1)[1].strip():l.split(None,1)[0] for l in z.read(prefix+'SHA256SUMS.txt').decode().splitlines() if l.strip()}; reg=[]; fams=[]
 for f,(folder,stem,ist) in F.items():
  roles={'same':stem+'_same_trial_update.json','distinct':ist+'_independent_update.json','repeat':stem+('_exact_repeat.json' if folder=='document_level' else '_exact_repeat_control.json')}; data={}
  for role,name in roles.items():
   src='families/frozen_inputs/'+folder+'/'+name; raw=z.read(prefix+src); h=hashlib.sha256(raw).hexdigest(); assert manifest[src]==h,(src,h); dest=f'{f}_{role}.json'; (B/'original'/dest).write_bytes(raw);data[role]=json.loads(raw);reg.append(dict(family=f,role=role,archive_path=prefix+src,sha256=h,local_path='original/'+dest))
  a=data['same']['initial_evidence'];assert all(d['initial_evidence']==a and d['claim_text']==data['same']['claim_text'] for d in data.values());s=data['same']['added_evidence'];i=data['distinct']['added_evidence'];r=data['repeat']['added_evidence'];assert len({x['trial_id'] for x in a})==1 and s['trial_id']==r['trial_id']==a[0]['trial_id']!=i['trial_id'];assert r['passage_text'] in [x['passage_text'] for x in a];fams.append(dict(family=f,claim=data['same']['claim_text'],base=a,distinct=i,same=s,repeat=r))
 dump(B/'families.json',fams);dump(B/'source_register.json',reg)
if __name__=='__main__':build(sys.argv[1])
