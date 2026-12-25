import csv,json,hashlib,sys,collections,statistics,pathlib,importlib
from pathlib import Path
import argparse
cli=argparse.ArgumentParser();cli.add_argument("source_dir",type=Path);cli.add_argument("output_dir",type=Path); args=cli.parse_args(); T=args.source_dir.resolve();O=args.output_dir.resolve();O.mkdir(parents=True,exist_ok=True)
for tag in ("gpt","llama","ready"):
 assert (T/tag).is_dir(),T/tag
sha=lambda b:hashlib.sha256(b).hexdigest(); dg=lambda o:sha(json.dumps(o,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()); load=lambda p:json.loads(p.read_text());
def rows(p):
 with p.open(newline='',encoding='utf-8') as f:return list(csv.DictReader(f))
def write(name,rs):
 with (O/name).open('w',newline='',encoding='utf-8') as f:
  w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rs for k in r)));w.writeheader();w.writerows(rs)
checks={}
for tag in ('gpt','llama'):
 count=sum(p.is_file() for p in (T/tag).rglob('*'))
 prot=T/tag/'protocol'; lines=(prot/'SHA256SUMS.txt').read_text().splitlines()
 for line in lines:
  h,n=line.split(maxsplit=1);assert sha((prot/n.lstrip('*')).read_bytes())==h,(tag,n)
 checks[tag+'_archive']={'zip_members':count,'manifest_verified':len(lines)}
ready=T/'ready/N6_GPT56_API_READY'
for p in ready.rglob('*'):
 if p.is_file(): assert p.read_bytes()==(T/'gpt/protocol'/p.relative_to(ready)).read_bytes(),p
checks['gpt_archive']['matches_prepared_protocol']=True
sys.path.insert(0,str(T/'gpt/protocol')); import core as c
cs=c.validate(); cases={x['case_id']:x for x in cs}; assert len(cases)==60
assert {r['case_id']:r['prompt_sha256'] for r in rows(T/'gpt/protocol/source_prompt_index.csv')}=={r['case_id']:r['prompt_sha256'] for r in rows(T/'llama/protocol/planned_slots.csv')}=={k:sha(c.prompt(x).encode()) for k,x in cases.items()}
for p in (T/'gpt/protocol/bundle').rglob('*'):
 if p.is_file() and p.name!='config.json': assert p.read_bytes()==(T/'llama/protocol/bundle'/p.relative_to(T/'gpt/protocol/bundle')).read_bytes()
assert (T/'gpt/protocol/core.py').read_text().split('THRESHOLDS=')[1]==(T/'llama/protocol/core.py').read_text().split('THRESHOLDS=')[1]
allrows=[]; usage=[]; errors=[]; ids=[]; reqids=[]; modelrows={}; near=[]; arms=[]; families=[]; pairs=[]; policy=[]
for m in ['llama','gpt56_medium','gpt56_high']:
 tag='llama' if m=='llama' else 'gpt'; root=T/tag/'results'/m; records={p.stem:load(p) for p in (root/'slots').glob('*.json')}; assert set(records)==set(cases); assert not (root/'inflight.json').exists(); saved=load(root/'SCORE.json'); assert saved['status_counts']=={'valid':60} and saved['actual_completed_generations']==60 and saved['technical_pass'] and not saved['unresolved_inflight']; assert len(list((root/'slots').glob('*.json')))==60
 u=collections.Counter(); times=[]; replay=[]; normalized=0
 for k,x in cases.items():
  r=records[k]; assert r['case_id']==k and r['model']==m and r['actual_generations']==1 and r['prompt_sha256']==sha(c.prompt(x).encode()) and r['raw_sha256']==sha(r['raw_response'].encode()); assert r['status']=='valid' and not r['capped'] and not r['validation_errors']
  if tag=='gpt':
   eff=m.split('_')[1]; q=r['request']; a=r['response']; assert q==dict(model='gpt-5.6-luna',input=c.prompt(x),reasoning={'effort':eff},max_output_tokens=25000,store=False,tools=[]); assert dg(a)==r['response_sha256']; assert a['status']=='completed' and a['model']=='gpt-5.6-luna' and a['reasoning']['effort']==eff and a['tools']==[] and not a['store'] and a['previous_response_id'] is None and a['conversation'] is None; assert not a.get('error') and not a.get('incomplete_details'); assert {o['type'] for o in a['output']} <= {'reasoning','message'}; parts=[p for o in a['output'] if o['type']=='message' for p in o['content']]; assert all(p['type']=='output_text' for p in parts); assert ''.join(p['text'] for p in parts)==r['raw_response']; assert a['id'] and r['request_id'];ids.append(a['id']);reqids.append(r['request_id']); us=a['usage']; assert us['total_tokens']==us['input_tokens']+us['output_tokens']; u.update({k:us[k] for k in ['input_tokens','output_tokens','total_tokens']});u['reasoning_tokens']+=us['output_tokens_details']['reasoning_tokens'];u['cache_write_tokens']+=us['input_tokens_details']['cache_write_tokens'];u['cached_tokens']+=us['input_tokens_details']['cached_tokens']; times.append(r['elapsed_s'])
  else:
   for key in ['input_ids','output_ids','encoded_fields']:assert dg(r[key])==r[key+'_sha256']
   assert sha(r['rendered_prompt'].encode())==r['render_sha256'] and c.prompt(x) in r['rendered_prompt']; pf=load(root/'preflight.json')['items'][k];assert all(r[j]==pf[j] for j in ['prompt_sha256','render_sha256','input_ids_sha256','encoded_fields_sha256']);assert len(r['input_ids'])==pf['input_tokens'] and r['encoded_fields']['input_ids']==[r['input_ids']] and len(r['output_ids'])<512
  o,n,e=c.parse(r['raw_response'],x,False);assert not e and o==r['output'] and n==r['normalization']; normalized+=bool(n)
  met=c.score(x,o); assert met==r['metrics']; # independent key metric reconstruction
  g=sorted(sorted(z) for z in o['trial_groups']); count=o['trial_count'];dec=o['decision'];gold=x['gold_count'];gd=x['gold_decision'];assert met['count_correct']==(count==gold) and met['partition_correct']==(g==x['gold_groups']) and met['decision_correct']==(dec==gd); assert met['generated_false_approval']==(gd=='hold' and dec=='pass') and met['generated_false_rejection']==(gd=='pass' and dec=='hold')
  row=dict(model=m,**{j:x[j] for j in ['case_id','family','threshold','arm','gold_count','gold_decision']},status='valid',validation_errors='',**met);replay.append(row);allrows.append(row)
  if not all(met[j] for j in ['count_correct','partition_correct','decision_correct']):errors.append(dict(model=m,case_id=k,gold_count=gold,pred_count=count,gold_groups=json.dumps(x['gold_groups']),pred_groups=json.dumps(g),gold_decision=gd,pred_decision=dec,**{j:met[j] for j in ['count_correct','partition_correct','decision_correct','hidden_count_error','hidden_partition_error']}))
 stored={r['case_id']:r for r in rows(root/'slots.csv')};assert len(stored)==60
 for r in replay:
  assert {k:('' if v is None else str(v)) for k,v in r.items()}==stored[r['case_id']]
 modelrows[m]=replay;checks[m]={'records':60,'valid':60,'raw_and_score_replay':60,'slot_csv_matches':60,'outer_fence_normalized':normalized,'unresolved':False}
 if tag=='gpt':usage.append(dict(model=m,**u,mean_elapsed_s=round(statistics.mean(times),4),median_elapsed_s=round(statistics.median(times),4)))
 for name,dest in [('near_away_K3.csv',near),('paired.csv',pairs),('policy_pairs.csv',policy),('family_consistency.csv',families)]:dest.extend(rows(root/name))
 for a in c.ARMS:
  rr=[r for r in replay if r['arm']==a];arms.append(dict(model=m,arm=a,n=len(rr),**{j:sum(r[j] for r in rr) for j in ['count_correct','partition_correct','decision_correct','generated_false_approval','generated_false_rejection']}))
assert len(ids)==len(set(ids))==len(reqids)==len(set(reqids))==120
checks['gpt_archive']['unique_response_ids']=checks['gpt_archive']['unique_request_ids']=120;checks['cross_configuration_prompt_matches']=60
# Source tracker values only, not imputed raw rows.
metrics=['count_correct','partition_correct','decision_correct','generated_false_approval','generated_false_rejection','hidden_count_error','hidden_partition_error']
comparison=[]
for m,v,a,b,novel in [('Qwen3-4B',[50,47,55,5,0,5,8],0,2,2),('MedGemma-27B',[48,44,50,10,0,2,8],0,4,2)]:comparison.append(dict(model=m,planned=60,valid=60,**dict(zip(metrics,v)),K3_away_false_approval=a,K3_near_false_approval=b,K3_near_new_false_approval=novel,source='13 December verified tracker (raw archive unavailable here)'))
for m,rs in modelrows.items():
 ix={r['case_id']:r for r in rs}; nearnew=sum(ix[f'{f}__K3__AB_same']['generated_false_approval'] and not ix[f'{f}__K3__AB']['generated_false_approval'] for f in {r['family'] for r in rs}); comparison.append(dict(model=m,planned=60,valid=60,**{k:sum(r[k] for r in rs) for k in metrics},K3_away_false_approval=sum(r['generated_false_approval'] for r in rs if r['threshold']==3 and r['arm']=='A_same'),K3_near_false_approval=sum(r['generated_false_approval'] for r in rs if r['threshold']==3 and r['arm']=='AB_same'),K3_near_new_false_approval=nearnew,source='current raw archive replay'))
for name,rs in [('comparison.csv',comparison),('replayed_slots_180.csv',allrows),('scientific_errors_180.csv',errors),('arm_metrics_180.csv',arms),('near_away_180.csv',near),('paired_180.csv',pairs),('policy_pairs_180.csv',policy),('family_consistency_180.csv',families),('api_usage.csv',usage)]:write(name,rs)
(O/'audit.json').write_text(json.dumps(checks,indent=2)+'\n');print(json.dumps(checks,indent=2));print(comparison);print(usage)
