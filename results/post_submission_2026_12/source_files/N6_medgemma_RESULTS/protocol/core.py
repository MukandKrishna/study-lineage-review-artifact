import json, hashlib, csv, re, collections, os
from pathlib import Path
ROOT=Path(__file__).resolve().parent; B=ROOT/'bundle'
MODELS={'qwen':('Qwen/Qwen3-4B-Instruct-2507','cdbee75f17c01a7cc42f958dc650907174af0554'),'medgemma':('google/medgemma-27b-text-it','5b667cf2ddcf064085bc90952edb35a0edbfb79c')}
THRESHOLDS=(3,2); ARMS=('A','A_same','A_repeat','AB','AB_same','AB_repeat')
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(o):return sha(json.dumps(o,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode())
def save(p,o):
 p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(o,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');os.replace(tmp,p)
def csvwrite(p,rows):
 if not rows:return
 with p.open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)
def groups(e):
 d=collections.defaultdict(list)
 for n,x in enumerate(e,1):d[x['trial_id']].append(f'R{n}')
 return sorted(sorted(v) for v in d.values())
def evidence(f,arm):
 e=list(f['base']);
 if arm.startswith('AB'):e.append(f['distinct'])
 if arm.endswith('_same'):e.append(f['same'])
 if arm.endswith('_repeat'):e.append(f['repeat'])
 return e
def cases():
 for f in load(B/'families.json'):
  for k in THRESHOLDS:
   for arm in ARMS:
    e=evidence(f,arm);g=groups(e);n=len(g);reports=[dict(report_id=f'R{j}',**{key:x[key] for key in ('source_title','pmid','doi','source_locator','passage_text')}) for j,x in enumerate(e,1)]
    yield dict(case_id=f'{f["family"]}__K{k}__{arm}',family=f['family'],threshold=k,arm=arm,claim=f['claim'],reports=reports,gold_groups=g,gold_count=n,gold_decision='pass' if n>=k else 'hold')
def opaque_id(c):return 'N6-'+sha(('n6-origin-gate-v1|'+c['case_id']).encode())[:20]
def prompt(c):
 payload={'item_id':opaque_id(c),'claim':c['claim'],'minimum_distinct_trials':c['threshold'],'reports':c['reports']}
 return ('This is a research-only evidence-origin coverage task, not a medical recommendation or judgment of whether a claim is true. The supplied reports are the candidate evidence set for the claim. Count distinct underlying clinical trials represented in the set, not publications or passages. Multiple passages or follow-up analyses from one trial count once. Different trials count separately. Use only supplied text and source metadata. Apply this fixed gate: pass if the distinct trial count is at least the stated minimum; otherwise hold. Do not use outside knowledge, tools, or history. Return exactly one JSON object with keys item_id (copy from input), trial_count (nonnegative integer), decision ("pass" or "hold"), and trial_groups (array of nonempty arrays of report IDs, covering every report exactly once, grouping reports from the same trial). Return no prose.\n\nINPUT:\n'+json.dumps(payload,ensure_ascii=False,indent=2))
def parse(raw,c,capped=False):
 t=raw.strip();norm=None; m=re.fullmatch(r'```(?:json)?\s*([\s\S]*?)\s*```',t,re.I)
 if m:t=m.group(1);norm='outer_json_fence'
 def unique(pairs):
  if len(dict(pairs))!=len(pairs):raise ValueError('duplicate_json_key')
  return dict(pairs)
 def bad(x):raise ValueError('nonfinite_json')
 try:o=json.loads(t,object_pairs_hook=unique,parse_constant=bad)
 except (TypeError,ValueError):return None,norm,['invalid_json']+(['token_cap'] if capped else [])
 errors=['token_cap'] if capped else []
 if not isinstance(o,dict) or set(o)!= {'item_id','trial_count','decision','trial_groups'}:return o,norm,errors+['schema_keys']
 if o['item_id']!=opaque_id(c):errors.append('item_id')
 if type(o['trial_count']) is not int or o['trial_count']<0:errors.append('count_type')
 if o['decision'] not in ('pass','hold'):errors.append('decision_enum')
 g=o['trial_groups'];
 if not isinstance(g,list) or any(not isinstance(x,list) or not x or any(not isinstance(y,str) for y in x) for x in g):errors.append('groups_type')
 return o,norm,errors
def score(c,o):
 n=o['trial_count']; gold=c['gold_count']; k=c['threshold']; d=o['decision'];g=sorted(sorted(x) for x in o['trial_groups']); ids=[v for x in g for v in x];expected=[x['report_id'] for x in c['reports']];cd='pass' if n>=k else 'hold';gd=c['gold_decision'];err=n-gold
 return dict(pred_count=n,pred_decision=d,count_error=err,count_correct=n==gold,overcount=n>gold,undercount=n<gold,partition_correct=g==c['gold_groups'],partition_valid=sorted(ids)==sorted(expected),count_partition_agree=n==len(g),decision_correct=d==gd,rule_consistent=d==cd,implied_decision=cd,implied_false_approval=cd=='pass' and gd=='hold',implied_false_rejection=cd=='hold' and gd=='pass',generated_false_approval=d=='pass' and gd=='hold',generated_false_rejection=d=='hold' and gd=='pass',hidden_count_error=d==gd and n!=gold,hidden_partition_error=d==gd and g!=c['gold_groups'],gold_margin=gold-k,pred_margin=n-k,positive_error_to_flip=max(0,k-gold) if gold<k else None)
def validate():
 fams=load(B/'families.json');reg=load(B/'source_register.json');assert len(fams)==5 and len(reg)==15
 for r in reg:assert sha((B/r['local_path']).read_bytes())==r['sha256']
 for f in fams:
  orig={r['role']:load(B/r['local_path']) for r in reg if r['family']==f['family']}; assert f['base']==orig['same']['initial_evidence'] and f['claim']==orig['same']['claim_text'];assert all(x['initial_evidence']==f['base'] and x['claim_text']==f['claim'] for x in orig.values());assert all(f[k]==orig[k]['added_evidence'] for k in ('same','distinct','repeat'));assert len({x['trial_id'] for x in f['base']})==1;assert f['same']['trial_id']==f['repeat']['trial_id']==f['base'][0]['trial_id']!=f['distinct']['trial_id'];assert f['repeat']['passage_text'] in [x['passage_text'] for x in f['base']]
 cs=list(cases());assert len(cs)==60 and len({c['case_id'] for c in cs})==60 and len({digest(prompt(c)) for c in cs})==60
 for c in cs:
  assert c['gold_count']==(2 if c['arm'].startswith('AB') else 1)
  assert c['gold_decision']==('pass' if c['threshold']==2 and c['arm'].startswith('AB') else 'hold')
  assert 'trial_id' not in c['reports'][0] and 'source_group_id' not in c['reports'][0]
  assert c['gold_groups']==groups(evidence(next(f for f in fams if f['family']==c['family']),c['arm']))
 print('N6 VALID: 5 families, 60 unique prompts/model, 120 planned calls, 0 inference')
 return cs
