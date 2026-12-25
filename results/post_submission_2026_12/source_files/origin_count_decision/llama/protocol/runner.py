"""Single-GPU frozen origin-coverage diagnostic. No generation without approval."""
import argparse, collections, copy, fcntl, importlib.metadata as im, json, os, signal, sys, time, zipfile
from pathlib import Path
import core as c
ROOT=c.ROOT; CFG=c.load(c.B/'config.json'); STOP=False
SPEC=c.load(ROOT/'model_config.json'); MODEL=SPEC['key']

def env():
 v={k:im.version(k) for k in CFG['runtime_pins']}
 if v!=CFG['runtime_pins']:raise RuntimeError(f'Pinned environment mismatch: {v}')
 extras=['accelerate','tokenizers']
 if SPEC['adapter']=='gemma_processor':extras+=['pillow','sentencepiece','protobuf']
 if SPEC['adapter']=='mistral_common':extras+=['mistral-common']
 return dict(python=sys.version.split()[0],packages=v,extras={k:im.version(k) for k in extras})
def tokenize(model):
 from huggingface_hub import snapshot_download
 from transformers import AutoConfig
 env()
 name,rev=c.MODELS[model];p=Path(snapshot_download(repo_id=name,revision=rev,local_files_only=True));assert p.name==rev
 indexes=list(p.glob('*.safetensors.index.json'))
 if not indexes and not list(p.glob('*.safetensors')):raise RuntimeError('Missing safetensors weights; run cache_model.py')
 for idx in indexes:
  for shard in set(c.load(idx)['weight_map'].values()):
   if not (p/shard).is_file():raise RuntimeError('Missing weight shard: '+shard)
 cfg=AutoConfig.from_pretrained(p,local_files_only=True,trust_remote_code=False)
 limit=int(getattr(getattr(cfg,'text_config',cfg),'max_position_embeddings',0) or getattr(cfg,'max_position_embeddings',0))
 if limit<=0:raise RuntimeError('Cannot establish model context limit')
 if SPEC['adapter']=='gemma_processor':
  from transformers import AutoProcessor, Gemma3ForConditionalGeneration
  t=AutoProcessor.from_pretrained(p,local_files_only=True,use_fast=False,trust_remote_code=False)
 elif SPEC['adapter']=='mistral_common':
  # Transformers 4.x used MistralCommonTokenizer; later versions name it MistralCommonBackend.
  from transformers import Mistral3ForConditionalGeneration
  try:from transformers import MistralCommonBackend as NativeTokenizer
  except ImportError:from transformers import MistralCommonTokenizer as NativeTokenizer
  t=NativeTokenizer.from_pretrained(str(p),local_files_only=True)
 else:
  from transformers import AutoTokenizer
  t=AutoTokenizer.from_pretrained(p,local_files_only=True,trust_remote_code=False)
 return p,t,limit
def encode(t,model,x,limit):
 import torch
 adapter=SPEC['adapter']; prompt=c.prompt(x)
 if adapter=='gemma_processor':
  msg=[{'role':'user','content':[{'type':'text','text':prompt}]}]
  text=t.apply_chat_template(msg,tokenize=False,add_generation_prompt=True)
  enc=t.apply_chat_template(msg,tokenize=True,return_dict=True,return_tensors='pt',add_generation_prompt=True)
 elif adapter=='mistral_common':
  msg=[{'role':'user','content':[{'type':'text','text':prompt}]}]
  enc=t.apply_chat_template(msg,add_generation_prompt=True,tokenize=True,return_dict=True,return_tensors='pt')
  # Native Mistral tokenizer is token-first: persist submitted messages plus exact input IDs.
  text=json.dumps(msg,ensure_ascii=False,separators=(',',':'))
 else:
  msg=[{'role':'user','content':prompt}]
  text=t.apply_chat_template(msg,tokenize=False,add_generation_prompt=True)
  enc=t.apply_chat_template(msg,tokenize=True,return_dict=True,return_tensors='pt',add_generation_prompt=True)
  if t(text,add_special_tokens=False)['input_ids']!=enc['input_ids'][0].tolist():raise RuntimeError('Template/tokenizer mismatch')
 enc={k:v for k,v in enc.items() if v is not None}
 if 'attention_mask' not in enc:enc['attention_mask']=torch.ones_like(enc['input_ids'])
 if any(k not in ('input_ids','attention_mask','token_type_ids') for k in enc):raise RuntimeError('Unexpected non-text input fields: '+str(list(enc)))
 ids=enc['input_ids'][0].tolist()
 if len(ids)+CFG['max_new_tokens']>min(limit,CFG['max_context']):raise RuntimeError('Context budget exceeded')
 fields={k:v.tolist() for k,v in enc.items()}
 if not isinstance(decode(t,ids),str):raise RuntimeError('Tokenizer decode did not return text')
 return text,ids,enc,fields
def decode(t,ids):
 tokenizer=t.tokenizer if SPEC['adapter']=='gemma_processor' else t
 return tokenizer.decode(ids,skip_special_tokens=True)
def preflight(model,cs,p,t,limit):
 items={}
 for x in cs:
  text,ids,enc,fields=encode(t,model,x,limit);items[x['case_id']]=dict(prompt_sha256=c.sha(c.prompt(x).encode()),render_sha256=c.sha(text.encode()),input_ids_sha256=c.digest(ids),input_tokens=len(ids),encoded_fields_sha256=c.digest(fields))
 return dict(model=model,checkpoint=c.MODELS[model],config=CFG,adapter=SPEC['adapter'],tokenizer_class=type(t).__name__,context_limit=limit,render_kind='native_chat_messages_json' if SPEC['adapter']=='mistral_common' else 'chat_template_text',environment=env(),manifest_sha256=c.sha((ROOT/'SHA256SUMS.txt').read_bytes()),snapshot_metadata={a.name:c.sha(a.read_bytes()) for a in p.iterdir() if a.is_file() and a.suffix in ('.json','.txt','.jinja','.model')},items=items)
def pin(path,obj):
 if path.exists() and c.load(path)!=json.loads(json.dumps(obj)):raise RuntimeError(f'Frozen metadata differs: {path}')
 if not path.exists():c.save(path,obj)
def load_model(p,model):
 import torch
 from transformers import AutoModelForCausalLM
 if SPEC['adapter']=='gemma_processor':
  from transformers import Gemma3ForConditionalGeneration as ModelClass
 elif SPEC['adapter']=='mistral_common':
  from transformers import Mistral3ForConditionalGeneration as ModelClass
 else:ModelClass=AutoModelForCausalLM
 if torch.cuda.device_count()!=1 or not torch.cuda.is_bf16_supported():raise RuntimeError('One BF16 GPU required')
 if torch.cuda.get_device_properties(0).total_memory<35*1024**3:raise RuntimeError('A100-class GPU with at least 35 GiB required')
 torch.manual_seed(CFG['seed']);torch.cuda.manual_seed_all(CFG['seed']);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
 m=ModelClass.from_pretrained(p,local_files_only=True,trust_remote_code=False,dtype=torch.bfloat16,attn_implementation='eager',device_map={'':'cuda:0'}).eval()
 if getattr(m,'is_quantized',False):raise RuntimeError('Quantized model forbidden')
 if any(v.device.type!='cuda' or v.device.index!=0 for v in m.parameters()):raise RuntimeError('Unexpected placement')
 g=copy.deepcopy(m.generation_config);g.max_new_tokens=CFG['max_new_tokens'];g.do_sample=False;g.num_beams=1;g.num_return_sequences=1;g.temperature=None;g.top_p=None;g.top_k=None;g.use_cache=True
 effective,_=m._prepare_generation_config(g,use_model_defaults=False,do_sample=False,num_beams=1)
 if effective.do_sample is not False or effective.get_generation_mode().value!='greedy_search':raise RuntimeError('Not greedy')
 dtype_counts=collections.Counter()
 for param in m.parameters():
  if param.is_floating_point():dtype_counts[str(param.dtype)]+=param.numel()
 if 'torch.bfloat16' not in dtype_counts or not set(dtype_counts)<={'torch.bfloat16','torch.float32'}:raise RuntimeError('Unexpected parameter precision')
 runtime=dict(model=model,adapter=SPEC['adapter'],dtype_counts=dict(dtype_counts),checkpoint=c.MODELS[model],effective_generation=effective.to_dict(),use_model_defaults=False,dtype=str(next(m.parameters()).dtype),attention=m.config._attn_implementation,gpu=torch.cuda.get_device_name(0),gpu_bytes=torch.cuda.get_device_properties(0).total_memory,cuda=torch.version.cuda,environment=env(),seed=CFG['seed'])
 return torch,m,g,runtime
def outdir(model):return ROOT/'results'/model
def slot(out,x):return out/'slots'/(x['case_id']+'.json')
def read(out,x):
 p=slot(out,x)
 if not p.exists():return None
 r=c.load(p);assert r['case_id']==x['case_id'] and r['model']==out.name and r['prompt_sha256']==c.sha(c.prompt(x).encode())
 if r['status']=='error':return r
 assert c.sha(r['raw_response'].encode())==r['raw_sha256'] and c.digest(r['input_ids'])==r['input_ids_sha256'] and c.digest(r['output_ids'])==r['output_ids_sha256'] and c.sha(r['rendered_prompt'].encode())==r['render_sha256'];assert r['capped']==(len(r['output_ids'])>=CFG['max_new_tokens']);assert r['actual_generations']==1
 pf=c.load(out/'preflight.json')['items'][x['case_id']];assert all(r[k]==pf[k] for k in ('prompt_sha256','render_sha256','input_ids_sha256'));assert len(r['input_ids'])==pf['input_tokens'];assert c.digest(r['encoded_fields'])==pf['encoded_fields_sha256']==r['encoded_fields_sha256'];assert r['encoded_fields']['input_ids']==[r['input_ids']]
 o,n,e=c.parse(r['raw_response'],x,r['capped']);assert (o,n,e)==(r['output'],r['normalization'],r['validation_errors']);assert r['status']==('invalid' if e else 'valid');assert r['metrics']==(None if e else c.score(x,o))
 return r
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
 if make_zip:
  dest=ROOT/f'N6_{model}_RESULTS.zip';tmp=dest.with_suffix('.tmp')
  with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
   for p in sorted(out.rglob('*')):
    if p.is_file() and p.name!='run.lock' and p.suffix!='.tmp':z.write(p,p.relative_to(ROOT))
   for p in sorted(ROOT.rglob('*')):
    if p.is_file() and ('bundle' in p.relative_to(ROOT).parts or p.parent==ROOT and p.suffix in ('.py','.md','.csv','.txt','.sh','.slurm','.json','.log')) and '__pycache__' not in p.parts:z.write(p,'protocol/'+str(p.relative_to(ROOT)))
   for p in (ROOT/'logs').glob(f'{model}_*.log'):z.write(p,'logs/'+p.name)
  os.replace(tmp,dest);print('RESULTS_ZIP',dest,flush=True)
 return sc
def run(model,cs,stage,approve):
 if not approve:raise RuntimeError('--approve required')
 out=outdir(model)
 if (out/'inflight.json').exists():raise RuntimeError('Unresolved inflight; inspect before resume')
 p,t,limit=tokenize(model);pf=preflight(model,cs,p,t,limit);pin(out/'preflight.json',pf)
 if any((read(out,x) or {}).get('status')=='error' for x in cs):raise RuntimeError('Archived runtime error; inspect before continuing')
 if stage=='full' and not summarize(model,cs,False)['technical_pass']:raise RuntimeError('Pilot must pass first')
 todo=[x for x in cs if (stage=='full' or x['family']==CFG['pilot_family']) and not read(out,x)]
 if not todo:return summarize(model,cs)
 torch,m,g,runtime=load_model(p,model);pin(out/'runtime.json',runtime)
 for x in todo:
  if STOP:break
  text,ids,enc,fields=encode(t,model,x,limit);assert c.digest(fields)==pf['items'][x['case_id']]['encoded_fields_sha256'];assert c.digest(ids)==pf['items'][x['case_id']]['input_ids_sha256'];start=time.monotonic();r=dict(case_id=x['case_id'],model=model,prompt_sha256=c.sha(c.prompt(x).encode()),rendered_prompt=text,render_sha256=c.sha(text.encode()),input_ids=ids,input_ids_sha256=c.digest(ids),encoded_fields=fields,encoded_fields_sha256=c.digest(fields),actual_generations=0)
  marker=out/'inflight.json';c.save(marker,{'case_id':x['case_id'],'model':model,'prompt_sha256':r['prompt_sha256']})
  try:
   enc={k:v.to('cuda:0') for k,v in enc.items()}
   with torch.inference_mode(): oo=m.generate(**enc,generation_config=g,use_model_defaults=False,do_sample=False,num_beams=1)
   r['actual_generations']=1;outids=oo[0,len(ids):].tolist();r.update(output_ids=outids,output_ids_sha256=c.digest(outids));raw=decode(t,outids);capped=len(outids)>=CFG['max_new_tokens'];o,n,e=c.parse(raw,x,capped);r.update(output_ids=outids,output_ids_sha256=c.digest(outids),raw_response=raw,raw_sha256=c.sha(raw.encode()),capped=capped,output=o,normalization=n,validation_errors=e,status='invalid' if e else 'valid',metrics=None if e else c.score(x,o),elapsed_s=time.monotonic()-start)
  except Exception as exc:
   r.update(status='error',validation_errors=[type(exc).__name__+': '+str(exc)],elapsed_s=time.monotonic()-start);c.save(slot(out,x),r);marker.unlink();print('ERROR',x['case_id'],flush=True);summarize(model,cs);raise
  c.save(slot(out,x),r);marker.unlink();print('N6',model,x['case_id'],r['status'],len(outids),round(r['elapsed_s'],2),flush=True)
 summarize(model,cs)
def stop(*_):
 global STOP;STOP=True

def main():
 ap=argparse.ArgumentParser();ap.add_argument('command',choices=['validate','preflight','run','summarize']);ap.add_argument('--model',choices=c.MODELS,default=MODEL);ap.add_argument('--stage',choices=['pilot','full'],default='pilot');ap.add_argument('--approve',action='store_true');a=ap.parse_args();cs=c.validate()
 if a.command=='validate':return
 out=outdir(a.model);out.mkdir(parents=True,exist_ok=True)
 with (out/'run.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  if a.command=='preflight':
   p,t,limit=tokenize(a.model);pf=preflight(a.model,cs,p,t,limit);pin(out/'preflight.json',pf);print('PREFLIGHT PASS',a.model,'max_input_tokens',max(v['input_tokens'] for v in pf['items'].values()),'model_calls=0')
  elif a.command=='summarize':summarize(a.model,cs)
  else:signal.signal(signal.SIGUSR1,stop);signal.signal(signal.SIGTERM,stop);run(a.model,cs,a.stage,a.approve)
if __name__=='__main__':main()
