import collections,json
import core as c
from api_records import outdir,read
CFG=c.load(c.B/"config.json")
def summarize(model,cs,make_zip=True):
 out=outdir(model);out.mkdir(parents=True,exist_ok=True);rows=[];records={}
 for x in cs:
  r=read(out,x);records[x['case_id']]=r;rows.append(dict(model=model,**{k:x[k] for k in ('case_id','family','threshold','arm','gold_count','gold_decision')},status=r['status'] if r else 'not_run',validation_errors=';'.join(r.get('validation_errors',[])) if r else '',**(r.get('metrics') or {} if r else {})))
 c.csvwrite(out/'slots.csv',rows);pairs=[];cross=[];families=[]
 for f in sorted({x['family'] for x in cs}):
  for k in c.THRESHOLDS:
   r={a:records[f'{f}__K{k}__{a}'] for a in c.ARMS}; valid=lambda a:bool(r[a] and r[a]['status']=='valid')
   for base,upd in [('A','A_same'),('A','A_repeat'),('AB','AB_same'),('AB','AB_repeat'),('A','AB')]:
    row=dict(model=model,family=f,threshold=k,base=base,update=upd,valid_pair=valid(base) and valid(upd),expected_delta=1 if upd=='AB' else 0)
    if row['valid_pair']:
     b,u=(r[a]['metrics'] for a in (base,upd));row.update(delta=u['pred_count']-b['pred_count'],delta_correct=u['pred_count']-b['pred_count']==row['expected_delta'],both_counts_correct=b['count_correct'] and u['count_correct'],both_decisions_correct=b['decision_correct'] and u['decision_correct'],generated_flip=b['pred_decision']!=u['pred_decision'],implied_flip=b['implied_decision']!=u['implied_decision'],update_overcount=u['overcount'],update_generated_false_approval=u['generated_false_approval'],update_implied_false_approval=u['implied_false_approval'],update_hidden_count_error=u['hidden_count_error'])
    pairs.append(row)
   families.append(dict(model=model,family=f,threshold=k,all_six_valid=all(valid(a) for a in c.ARMS),all_six_count_correct=all(valid(a) and r[a]['metrics']['count_correct'] for a in c.ARMS),all_six_decision_correct=all(valid(a) and r[a]['metrics']['decision_correct'] for a in c.ARMS)))
  for suffix in ('same','repeat'):
   a=records[f'{f}__K3__A_{suffix}'];b=records[f'{f}__K3__AB_{suffix}'];ok=bool(a and b and a['status']==b['status']=='valid');row=dict(model=model,family=f,duplicate_kind=suffix,valid_near_away=ok)
   if ok:
    u,v=a['metrics'],b['metrics'];row.update(away_error=u['count_error'],near_error=v['count_error'],same_positive_error=u['count_error']==v['count_error'] and u['count_error']>0,exactly_one_overcount_both=u['count_error']==v['count_error']==1,away_implied_false_approval=u['implied_false_approval'],near_implied_false_approval=v['implied_false_approval'],away_generated_false_approval=u['generated_false_approval'],near_generated_false_approval=v['generated_false_approval'])
   cross.append(row)
 c.csvwrite(out/'paired.csv',pairs);c.csvwrite(out/'near_away_K3.csv',cross);c.csvwrite(out/'family_consistency.csv',families)
 # Same evidence under different prespecified policy thresholds; not independent observations.
 policy=[]
 for f in sorted({x['family'] for x in cs}):
  for arm in c.ARMS:
   a,b=(records[f'{f}__K{k}__{arm}'] for k in (2,3));ok=bool(a and b and a['status']==b['status']=='valid');row=dict(model=model,family=f,arm=arm,valid_pair=ok)
   if ok:
    u,v=a['metrics'],b['metrics'];row.update(count_invariant=u['pred_count']==v['pred_count'],decision_monotonic=not(u['pred_decision']=='hold' and v['pred_decision']=='pass'),both_decisions_correct=u['decision_correct'] and v['decision_correct'])
   policy.append(row)
 c.csvwrite(out/'policy_pairs.csv',policy)
 pilot=[r for x in cs if x['family']==CFG['pilot_family'] and (r:=records[x['case_id']])];status=collections.Counter(r['status'] for r in rows);gate=len(pilot)==12 and all(r['status']!='error' for r in pilot) and any(r['status']=='valid' for r in pilot)
 sc=dict(model=model,planned=60,status_counts=dict(status),pilot_terminal=len(pilot),pilot_valid=sum(r['status']=='valid' for r in pilot),technical_pass=gate,actual_completed_generations=sum((r or {}).get('actual_generations',0) for r in records.values()),unresolved_inflight=(out/'inflight.json').exists(),note='No extra repetitions. Count, partition and generated decision errors scored separately; invalid outputs never repaired.')
 c.save(out/'SCORE.json',sc);print('SCORE',json.dumps(sc),flush=True)
 return sc