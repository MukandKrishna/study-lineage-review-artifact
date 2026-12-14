"""Private research runner. No inference unless --smoke or --run + explicit approval.
Original MedGemma-4B and Ministral E1 adapters are read-only reference modules.
"""
from __future__ import annotations
import argparse, collections, csv, hashlib, importlib.metadata as md, json, os, platform, re, shutil, sys, time, zipfile
from pathlib import Path
os.environ.setdefault('PYTORCH_CUDA_ALLOC_CONF','expandable_segments:True')
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT/'core_reference'),str(ROOT/'e1_reference')]
import medgemma_arr21_runner as core
import ministral_e1_2x2_runner as e1
CFG=core.load(ROOT/'model_config.json')
BLOCKS={'report14':550,'clinical7':210,'e1':80}
OUT=Path(os.environ.get('MG27_RESULTS',str(ROOT.parent/'medgemma27_results_hydra_bf16'))).resolve()
ARCHIVE=OUT.with_suffix('.zip')
FAMILIES={'CF-P1','CF-P2','CF-P3','P5R','P6R'}

def require(x,msg):
    if not x: raise RuntimeError(msg)

def csvout(path,rows):
    rows=list(rows)
    if not rows:return
    path.parent.mkdir(parents=True,exist_ok=True); tmp=path.with_suffix('.tmp')
    with tmp.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)));w.writeheader();w.writerows(rows)
    os.replace(tmp,path)

def verify_files():
    for line in (ROOT/'SHA256SUMS.txt').read_text().splitlines():
        h,p=line.split('  ',1); f=(ROOT/p).resolve(); require(f.is_relative_to(ROOT) and f.is_file() and core.sha(f)==h,'Package hash mismatch: '+p)

def tasks():
    original=core.get_tasks(); source,_,schema=e1.validate_bundle(); all_tasks=[]
    for t in original:
        p,s,text=core.render(t); all_tasks.append({**t,'payload':p,'schema':s,'text':text})
    for r in source['conditions']:
        p=e1.load(e1.relative_path(r['input_path']));text=e1.format_prompt(e1.relative_path(r['prompt_path']).read_text(encoding='utf-8'),p,schema)
        all_tasks.append(dict(task_id='e1:'+r['logical_id'],block='e1',family=r['family'],mode='verifier',variant=r['condition'],condition_id=r['update_type'],execution_item_id=r['item_id'],experiment_id='arr_e1_medgemma27_bf16_a100',input_sha256=r['input_sha256'],prompt_sha256=r['prompt_sha256'],schema_sha256=source['schema_sha256'],rendered_sha256=core.hash_text(text),payload=p,schema=schema,text=text,e1_spec=r))
    require(len(all_tasks)==168 and len({t['task_id'] for t in all_tasks})==168,'Task IDs/count')
    require(collections.Counter(t['block'] for t in all_tasks)=={'report14':110,'clinical7':42,'e1':16},'Block counts')
    return all_tasks

def slot(t,rep):
    if t['block']!='e1': return core.slot_path(t,rep)
    return OUT/'e1'/'slots'/(core.hash_text(t['task_id'])[:24]+f'_r{rep}.json')

def identity(t,rep,lock):return core.expected_identity(t,rep,lock)

def get_slot(t,rep,lock):
    p=slot(t,rep)
    if not p.exists():return None
    r=core.load(p);require(all(r.get(k)==v for k,v in identity(t,rep,lock).items()),f'Resume mismatch {p}');require(r.get('response_status') in ('ok','error'),f'Bad status {p}');return r

def configure_out():
    core.OUT=OUT/'core'; core.ZIP=OUT.parent/(OUT.name+'_core.zip')

def fingerprint():return core.sha(ROOT/'SHA256SUMS.txt')

def lock_read():
    lock=core.load(OUT/'run_lock.json');f=lock['fingerprint'];require(f==core.hash_text(json.dumps({k:v for k,v in lock.items() if k!='fingerprint'},sort_keys=True)),'Run lock corrupted');require(lock['package_sha256']==fingerprint(),'Package changed');return lock

def hf_token():
    from huggingface_hub import get_token
    tok=get_token();require(bool(tok),'Use hf auth login with your authorised read-only Hugging Face token');return tok

def freeze_model():
    from huggingface_hub import HfApi,snapshot_download
    import torch
    require(torch.cuda.is_available() and torch.cuda.device_count()==1,'Allocate exactly one A100 GPU with Slurm')
    require('A100' in torch.cuda.get_device_name(0) and torch.cuda.get_device_properties(0).total_memory>=75*2**30 and torch.cuda.is_bf16_supported(),'Requires one A100 80GB with BF16 support')
    versions={k:md.version(k) for k in ('torch','transformers','accelerate','huggingface-hub','jsonschema','safetensors','sentencepiece','protobuf')}
    static=dict(model_id=CFG['model_id'],package_sha256=fingerprint(),config=CFG,versions=versions,python=platform.python_version(),cuda=torch.version.cuda,allocator=os.environ.get('PYTORCH_CUDA_ALLOC_CONF'),gpus=[{'name':torch.cuda.get_device_name(i),'memory':torch.cuda.get_device_properties(i).total_memory,'capability':list(torch.cuda.get_device_capability(i))} for i in range(1)])
    OUT.mkdir(parents=True,exist_ok=True); p=OUT/'run_lock.json'
    cache=Path(os.environ.get('HF_HUB_CACHE',str(ROOT.parent/'hf_cache'/'hub')));cache.mkdir(parents=True,exist_ok=True)
    if p.exists():
        lock=lock_read();require(all(lock.get(k)==v for k,v in static.items()),'Runtime/configuration changed; use original environment or new result directory');rev=lock['revision']
    else:
        tok=hf_token(); info=HfApi().model_info(CFG['model_id'],revision=CFG['revision'],token=tok);rev=info.sha
        require(bool(re.fullmatch('[0-9a-f]{40}',rev or '')),'Cannot resolve immutable model revision')
        lock={**static,'revision':rev};lock['fingerprint']=core.hash_text(json.dumps(lock,sort_keys=True));core.dump(p,lock)
    core.dump(core.OUT/'run_lock.json',lock)
    # Reuse fully downloaded snapshot; otherwise fetch only original safetensors and metadata.
    allow=['*.safetensors','*.json','*.model','*.txt','*.jinja','*.py','*.tiktoken']
    try:
        snapshot=snapshot_download(CFG['model_id'],revision=rev,cache_dir=str(cache),allow_patterns=allow,local_files_only=True)
        index=Path(snapshot)/'model.safetensors.index.json'
        files=set(core.load(index)['weight_map'].values()) if index.exists() else {'model.safetensors'}
        require(all((Path(snapshot)/n).is_file() for n in files),'Incomplete snapshot')
    except Exception:
        tok=hf_token(); info=HfApi().model_info(CFG['model_id'],revision=rev,token=tok,files_metadata=True)
        weight_bytes=sum((s.size or 0) for s in info.siblings if s.rfilename.endswith('.safetensors'))
        print(f'Model source weights: {weight_bytes/1e9:.1f} GB; free cache disk: {shutil.disk_usage(cache).free/1e9:.1f} GB',flush=True)
        # Conservative fresh-download test; incomplete cache may already hold some shards.
        require(shutil.disk_usage(cache).free+sum(f.stat().st_size for f in cache.rglob('*') if f.is_file() and not f.is_symlink())>=weight_bytes+3_000_000_000,'Insufficient download disk space; attach an authorised local snapshot or move HF_HUB_CACHE to larger disk')
        snapshot=snapshot_download(CFG['model_id'],revision=rev,cache_dir=str(cache),allow_patterns=allow,token=tok,max_workers=2)
    print('PINNED_MODEL_REVISION='+rev,flush=True)
    return snapshot,lock

def load_model(snapshot,lock,ts):
    import torch
    from transformers import AutoTokenizer,AutoModelForCausalLM
    torch.backends.cuda.matmul.allow_tf32=False
    tokenizer=AutoTokenizer.from_pretrained(snapshot,local_files_only=True,trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(snapshot,local_files_only=True,trust_remote_code=False,use_safetensors=True,dtype=torch.bfloat16,device_map={'':0},low_cpu_mem_usage=True,attn_implementation='eager');model.eval()
    require(model.config.model_type=='gemma3_text','Unexpected architecture: '+model.config.model_type)
    require(not getattr(model,'is_quantized',False) and not getattr(model,'is_loaded_in_4bit',False) and not getattr(model,'is_loaded_in_8bit',False),'Unexpected quantization')
    require({str(p.device) for p in model.parameters()}=={'cuda:0'},'All parameters must be on one A100; CPU/disk spill forbidden')
    require(all(p.dtype==torch.bfloat16 for p in model.parameters() if p.is_floating_point()),'Unexpected floating parameter dtype')
    device=model.get_input_embeddings().weight.device
    def encode(text):
        enc=tokenizer.apply_chat_template([{'role':'user','content':text}],add_generation_prompt=True,tokenize=True,return_dict=True,return_tensors='pt')
        if 'attention_mask' not in enc:enc['attention_mask']=torch.ones_like(enc['input_ids'])
        return enc
    lengths={t['task_id']:int(encode(t['text'])['input_ids'].shape[-1]) for t in ts}
    limit=int(model.config.max_position_embeddings);require(max(lengths.values())+CFG['max_new_tokens']<=limit,'Context overflow; no truncation')
    runtime={'model_revision':lock['revision'],'device_map':{k:str(v) for k,v in model.hf_device_map.items()},'quantized_linear_modules':0,'parameter_dtypes':dict(collections.Counter(str(p.dtype) for p in model.parameters())),'input_device':str(device),'context_limit':limit,'token_counts':lengths,'checkpoint_generation_defaults':model.generation_config.to_dict(),'effective_generation_settings':{'do_sample':False,'use_model_defaults':False,'num_beams':1,'max_new_tokens':CFG['max_new_tokens'],'use_cache':True},'allocator':os.environ.get('PYTORCH_CUDA_ALLOC_CONF')}
    rp=OUT/'runtime.json'
    if rp.exists():require(core.load(rp)==runtime,'Runtime placement/tokenizer/generation config changed; new run required')
    else:core.dump(rp,runtime)
    torch.cuda.empty_cache()
    for i in range(1):
        free,total=torch.cuda.mem_get_info(i);print(f'GPU {i} free after load: {free/2**30:.2f} GiB / {total/2**30:.2f} GiB',flush=True)
    print('GPU_LOAD=PASS longest_prompt='+str(max(lengths.values())),flush=True)
    return model,tokenizer,encode,device,lengths

def validate_output(v,t):
    return e1.validate_output(v,t['payload'],t['schema']) if t['block']=='e1' else core.validate(v,t,t['payload'],t['schema'])

def generate_one(t,rep,lock,model,tokenizer,encode,device):
    import torch
    from transformers import set_seed,LogitsProcessorList,GenerationConfig
    start=time.monotonic();base={**identity(t,rep,lock),**{k:t[k] for k in ('block','family','mode','variant','condition_id','execution_item_id')},'experiment_id':'arr_medgemma27_bf16_a100_v1','source_experiment_id':t['experiment_id'],'created_at_utc':core.now(),'seed':CFG['seed_base']+rep,'generation_completed':False,'profile':CFG['profile']}
    guard=None
    try:
        set_seed(base['seed']);enc={k:v.to(device) for k,v in encode(t['text']).items()};n=int(enc['input_ids'].shape[-1]);base['input_tokens']=n
        guard=core.GenerationGuard(n,tokenizer.all_special_ids)
        # New config: disable sampling; no temperature/top-p/top-k sampling controls are active.
        gc=GenerationConfig(max_new_tokens=CFG['max_new_tokens'],do_sample=False,num_beams=1,use_cache=True,eos_token_id=model.generation_config.eos_token_id,pad_token_id=tokenizer.pad_token_id,bos_token_id=tokenizer.bos_token_id)
        with torch.inference_mode(): generated=model.generate(**enc,generation_config=gc,use_model_defaults=False,do_sample=False,logits_processor=LogitsProcessorList([guard]),remove_invalid_values=False)
        ids=generated[0,n:].detach().cpu().tolist(); raw=tokenizer.decode(ids,skip_special_tokens=True)
        base.update(generation_completed=True,output_tokens=len(ids),hit_max_new_tokens=len(ids)==CFG['max_new_tokens'],generated_token_ids=ids,raw_output=raw,raw_output_with_special_tokens=tokenizer.decode(ids,skip_special_tokens=False))
        require(bool(raw.strip()),'EMPTY_DECODED_OUTPUT')
    except Exception as exc:
        base.update(response_status='error',error_category='inference_runtime_error',error_message=str(exc),generation_diagnostics=guard.diagnostics if guard else {},elapsed_seconds=round(time.monotonic()-start,3));core.dump(slot(t,rep),base);raise
    try:
        parsed,rules=core.parse(raw); errors=validate_output(parsed,t);base.update(parsed=parsed,canonicalization_applied=rules,validation_errors=errors,response_status='error' if errors else 'ok',error_category='schema_or_semantic_invalid' if errors else None,strict_diagnostics=core.strict_diagnostics(parsed,t,t['payload']) if not errors and t['block']!='e1' else [])
    except Exception as exc:base.update(response_status='error',error_category='parse_or_validation_exception',error_message=str(exc))
    base['elapsed_seconds']=round(time.monotonic()-start,3);core.dump(slot(t,rep),base)
    print(f'{t["block"]} {t["task_id"]} r{rep}: {base["response_status"]} tokens={base.get("output_tokens")} elapsed={base["elapsed_seconds"]}s',flush=True)
    return base

def export(ts,lock):
    require(core.load(core.OUT/'run_lock.json')==lock,'Core run lock mismatch')
    expected_paths={slot(t,r).resolve() for t in ts for r in range(1,6)}
    observed_paths={p.resolve() for d in (OUT/'core'/'slots',OUT/'e1'/'slots') if d.exists() for p in d.rglob('*.json')}
    require(observed_paths<=expected_paths,'Unexpected slot files')
    # Original core scorer retained verbatim. E1 uses original stricter E1 validator/metrics.
    core.export_results();rows=[];pred=[];err=[];e1_rows=[]
    for t in ts:
        for rep in range(1,6):
            r=get_slot(t,rep,lock);status=r['response_status'] if r else 'unattempted';row={k:t[k] for k in ('task_id','block','family','mode','variant','condition_id','execution_item_id')};row.update(repetition=rep,status=status)
            if t['block']=='e1':
                row.update(false_independent_flag=None,independent_flag_and_added_evidence_used=None,supported_verdict=None,combined_support=None,warrant=None,confidence=None)
                if status=='ok':
                    c=r['parsed']['combined_assessment'];ind='independent_corroboration' in c['combination_flags'];row.update(false_independent_flag=ind if t['condition_id']=='same_trial' else None,independent_flag_and_added_evidence_used=ind and t['e1_spec']['added_evidence_id'] in c['used_evidence_ids'] if t['condition_id']=='independent' else None,supported_verdict=c['label']=='supported',combined_support=c['combined_support_score'],warrant=c['warrant_strength_score'],confidence=c['confidence'])
                    pred.append(r)
                elif status=='error':err.append(r)
                e1_rows.append(row)
            rows.append(row)
    csvout(OUT/'all_slots.csv',rows);csvout(OUT/'e1'/'slot_scores.csv',e1_rows)
    summary=[]
    for t in [x for x in ts if x['block']=='e1']:
        rs=[r for r in e1_rows if r['task_id']==t['task_id']]; summary.append(dict(family=t['family'],condition=t['variant'],update_type=t['condition_id'],planned=5,valid=sum(r['status']=='ok' for r in rs),rejected=sum(r['status']=='error' for r in rs),unattempted=sum(r['status']=='unattempted' for r in rs),**{k+'_count':sum(r[k] is True for r in rs) for k in ('false_independent_flag','independent_flag_and_added_evidence_used')},**{k+'_eligible':sum(r[k] is not None for r in rs) for k in ('false_independent_flag','independent_flag_and_added_evidence_used')}))
    csvout(OUT/'e1'/'SUMMARY.csv',summary)
    for name,data in [('predictions.jsonl',pred),('errors.jsonl',err)]:
        p=OUT/'e1'/name;tmp=p.with_suffix('.tmp');tmp.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in data),encoding='utf-8');os.replace(tmp,p)
    counts={b:dict(collections.Counter(r['status'] for r in rows if r['block']==b)) for b in BLOCKS}
    score=dict(planned=len(rows),valid=sum(r['status']=='ok' for r in rows),rejected=sum(r['status']=='error' for r in rows),unattempted=sum(r['status']=='unattempted' for r in rows),blocks=counts,model_revision=lock['revision'],profile=CFG['profile']);core.dump(OUT/'SCORE.json',score)
    tmp=ARCHIVE.with_suffix('.tmp'); ARCHIVE.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(OUT.rglob('*')):
            if f.is_file() and not f.name.endswith('.tmp'):z.write(f,f.relative_to(OUT).as_posix())
    os.replace(tmp,ARCHIVE); print('CHECKPOINT',json.dumps(score),flush=True)

def smoke_tasks(ts,lengths):
    # Longest of each original block/mode; longest E1 case (one per rule/mask arm).
    groups=collections.defaultdict(list)
    for t in ts:groups[(t['block'],t['variant'] if t['block']=='e1' else t['mode'])].append(t)
    return [max(v,key=lambda t:(lengths[t['task_id']],t['task_id'])) for v in groups.values()]

def smoke_gate(rows):
    # All generation paths must work; at least one valid response per block.
    return bool(rows) and all(r and r.get('generation_completed') and r.get('raw_output','').strip() and r.get('error_category')!='inference_runtime_error' for r in rows) and all(any(r['block']==b and r['response_status']=='ok' for r in rows) for b in BLOCKS)

def main():
    global OUT,ARCHIVE
    a=argparse.ArgumentParser();g=a.add_mutually_exclusive_group(required=True)
    for f in ('validate-only','smoke','run','export'):g.add_argument('--'+f,action='store_true')
    a.add_argument('--block',choices=['all','report14','clinical7','e1','provenance','e3'],default='all');a.add_argument('--max-calls',type=int,default=None);a.add_argument('--output',type=Path,default=OUT);args=a.parse_args();OUT=args.output.resolve();ARCHIVE=OUT.with_suffix('.zip');configure_out()
    verify_files(); ts=tasks(); require(args.max_calls is None or args.max_calls>0,'max-calls must be positive')
    if args.validate_only:print('BUNDLE_VALID=PASS 21 families; 168 tasks; 840 slots; 0 model calls');return
    if args.export:export(ts,lock_read());return
    require(os.environ.get('ARR_MEDGEMMA27_RUN')=='YES','Set ARR_MEDGEMMA27_RUN=YES only after approving this frozen experiment')
    snapshot,lock=freeze_model()
    try: model,tok,encode,device,lengths=load_model(snapshot,lock,ts)
    except Exception:
        export(ts,lock);raise
    smoke=smoke_tasks(ts,lengths)
    try:
        if args.smoke:
            for t in smoke:
                if not get_slot(t,1,lock):generate_one(t,1,lock,model,tok,encode,device)
                export(ts,lock)
            rows=[get_slot(t,1,lock) for t in smoke];require(smoke_gate(rows),'SMOKE FAIL: inspect raw records; do not silently change precision/validator; new run if configuration changes');core.dump(OUT/'smoke_pass.json',{'fingerprint':lock['fingerprint'],'task_ids':[t['task_id'] for t in smoke]});print('SMOKE_PASS',len(rows),'planned slots completed',flush=True);return
        require((OUT/'smoke_pass.json').exists() and core.load(OUT/'smoke_pass.json')['fingerprint']==lock['fingerprint'] and smoke_gate([get_slot(t,1,lock) for t in smoke]),'Run --smoke first and pass gate')
        overlap=list(csv.DictReader((ROOT/'e3_overlap.csv').open(encoding='utf-8')))
        e3_ids={r['task_id'] for r in overlap}; priority_ids={r['task_id'] for r in overlap if r['role'] in ('recognition','same','distinct')}
        require(len(e3_ids)==30 and len(priority_ids)==20,'E3 overlap roster mismatch')
        selected=[t for t in ts if args.block=='all' or t['block']==args.block or (args.block=='provenance' and t['task_id'] in priority_ids) or (args.block=='e3' and t['task_id'] in e3_ids)]
        n=0
        # Breadth first by repetition. All planned slots stay in ledger.
        for rep in range(1,6):
            for t in selected:
                if get_slot(t,rep,lock):continue
                if args.max_calls is not None and n>=args.max_calls:return
                generate_one(t,rep,lock,model,tok,encode,device);n+=1
                if n%10==0:export(ts,lock)
    finally:export(ts,lock)
if __name__=='__main__':main()
