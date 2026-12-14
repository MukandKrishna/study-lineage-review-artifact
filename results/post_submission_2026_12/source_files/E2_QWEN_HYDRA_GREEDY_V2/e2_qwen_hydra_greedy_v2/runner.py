"""E2 local Qwen single GPU runner. No inference without --approve; no retries of terminal results."""
import argparse, collections, copy, fcntl, importlib.metadata as im, json, os, re, signal, sys, time, zipfile
from pathlib import Path
import e2_core as c
ROOT=c.ROOT
CFG=c.load(c.B/'model_config.json')
STOP=False

def strict_parse(text):
    t=text.strip(); norm=None
    m=re.fullmatch(r'```(?:json)?\s*([\s\S]*?)\s*```',t,flags=re.I)
    if m:t=m.group(1);norm='outer_json_fence'
    def unique(pairs):
        if len(pairs)!=len(dict(pairs)):raise ValueError('duplicate JSON key')
        return dict(pairs)
    def bad(x):raise ValueError('nonfinite JSON number: '+x)
    try:return json.loads(t,object_pairs_hook=unique,parse_constant=bad),norm,None
    except (ValueError,TypeError) as e:return None,norm,str(e)

def adapted(req):
    return req['sent_prompt'].rstrip()+'\n\nFORMAT CONTRACT (local provider adapter; scientific content unchanged):\nReturn one JSON object only. It must validate against this JSON Schema:\n'+json.dumps(req['full_schema'],ensure_ascii=False,separators=(',',':'))

def synthetic_rec(s,relation):
    q=c.render(s);o={'item_id':s['case']['item_id'],'provenance_relation':relation,'reason':'SYNTHETIC PREFLIGHT ONLY'}
    return dict(c.skeleton(s),status='valid',output=o,output_sha256=c.hash_obj(o),**{k:q[k] for k in ('prompt_sha256','sent_prompt_sha256','schema_sha256','lineage_value')})

def variants():
    for case in c.cases():
        s=dict(effort='greedy',case=case,rep=1,arm='recognition')
        yield case['case_id']+'__recognition',c.render(s)
        for arm in ('none','audited'):
            yield case['case_id']+'__'+arm,c.render(dict(s,arm=arm))
        for rel in ('independent','not_independent','unclear'):
            yield case['case_id']+'__predicted__'+rel,c.render(dict(s,arm='predicted'),synthetic_rec(s,rel))

def environment():
    versions={k:im.version(k) for k in CFG['runtime_pins']}
    if versions!=CFG['runtime_pins']:raise RuntimeError(f'Pinned environment differs: {versions}; use existing Hydra environment, no silent upgrades')
    return {'python':sys.version.split()[0],'packages':versions,'jsonschema':im.version('jsonschema'),'accelerate':im.version('accelerate')}

def tokenizer():
    from huggingface_hub import snapshot_download
    from transformers import AutoTokenizer
    snap=Path(snapshot_download(repo_id=CFG['model'],revision=CFG['revision'],local_files_only=True))
    if snap.name!=CFG['revision']:raise RuntimeError('Snapshot revision mismatch')
    tok=AutoTokenizer.from_pretrained(snap,local_files_only=True,trust_remote_code=False)
    return snap,tok

def encode(tok,req):
    msg=[{'role':'user','content':adapted(req)}]
    text=tok.apply_chat_template(msg,tokenize=False,add_generation_prompt=True,enable_thinking=False)
    ids=tok(text,add_special_tokens=False)['input_ids']
    direct=tok.apply_chat_template(msg,tokenize=True,return_dict=False,add_generation_prompt=True,enable_thinking=False)
    if ids!=direct:raise RuntimeError('Chat template tokenization mismatch')
    if len(ids)+CFG['max_new_tokens']>CFG['max_context']:raise RuntimeError('Context cap exceeded, no truncation permitted')
    return text,ids

def preflight(snap,tok):
    metadata={p.name:c.sha(p) for p in sorted(snap.iterdir()) if p.is_file() and p.suffix in ('.json','.txt','.jinja')}
    items=[]
    for name,q in variants():
        text,ids=encode(tok,q);items.append(dict(variant=name,input_tokens=len(ids),input_ids_sha256=c.hash_obj(ids),generation_input_sha256=c.h(text),prompt_sha256=q['prompt_sha256']))
    return dict(config=CFG,environment=environment(),bundle_manifest_sha256=c.sha(ROOT/'SHA256SUMS.txt'),snapshot_metadata_sha256=metadata,tokenizer_class=type(tok).__name__,items=items,max_input_tokens=max(x['input_tokens'] for x in items))

def pin(path,obj):
    obj=json.loads(json.dumps(obj,ensure_ascii=False))
    if path.exists():
        if c.load(path)!=obj:raise RuntimeError('Frozen metadata changed: '+str(path))
    else:c.atomic(path,obj)

def verify_greedy(model,gc):
    # Transformers 4.57.3 can reapply model defaults even to an explicit GenerationConfig.
    # Use the same config resolution path as generate, without running inference.
    effective,_=model._prepare_generation_config(gc,use_model_defaults=False,do_sample=False,num_beams=1)
    if effective.do_sample is not False or effective.num_beams!=1 or effective.get_generation_mode().value!='greedy_search':
        raise RuntimeError('Effective generation is not greedy; refusing all model calls')
    return effective

def load_model(snap):
    import torch
    from transformers import AutoModelForCausalLM
    if not torch.cuda.is_available() or torch.cuda.device_count()!=1:raise RuntimeError('Exactly one visible CUDA GPU required')
    if not torch.cuda.is_bf16_supported():raise RuntimeError('BF16 GPU support required')
    torch.manual_seed(CFG['seed']);torch.cuda.manual_seed_all(CFG['seed']);torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    m=AutoModelForCausalLM.from_pretrained(snap,local_files_only=True,trust_remote_code=False,dtype=torch.bfloat16,attn_implementation='eager',device_map={'':'cuda:0'}).eval()
    if any(p.device.type!='cuda' or p.device.index!=0 for p in m.parameters()):raise RuntimeError('Unexpected model placement')
    gc=copy.deepcopy(m.generation_config);gc.max_new_tokens=CFG['max_new_tokens'];gc.do_sample=False;gc.temperature=None;gc.top_p=None;gc.top_k=None;gc.num_beams=1;gc.num_return_sequences=1;gc.use_cache=True
    effective=verify_greedy(m,gc)
    runtime=dict(effective_generation=effective.to_dict(),use_model_defaults=False,explicit_do_sample=False,environment=environment(),model=CFG['model'],revision=CFG['revision'],gpu=torch.cuda.get_device_name(0),gpu_bytes=torch.cuda.get_device_properties(0).total_memory,cuda=torch.version.cuda,dtype=str(next(m.parameters()).dtype),attention=m.config._attn_implementation,seed=CFG['seed'],generation=gc.to_dict(),tf32=False,device_map={'':'cuda:0'})
    return torch,m,gc,runtime

def parse_result(s,q,text,capped):
    o,n,err=strict_parse(text);errors=[] if err is None else [err]
    if capped:errors.append('hit_max_new_tokens')
    if not errors:errors=c.validate(s,q,o)
    return o,n,errors

# Extend original read checks to bind generation and raw output to each saved slot.
original_read=c.read_record

def checked_read(out,s):
    r=original_read(out,s)
    if not r or r['status']=='blocked':return r
    if r['status']=='error':return r
    dep=checked_read(out,c.dependency(s)) if s['arm']=='predicted' else None
    q=c.render(s,dep)
    for field in ('input_ids','output_ids'):
        if c.hash_obj(r[field])!=r[field+'_sha256']:raise ValueError('token hash mismatch')
    if c.h(r['rendered_prompt'])!=r['generation_input_sha256'] or c.h(r['raw_response'])!=r['raw_response_sha256']:raise ValueError('raw hash mismatch')
    if c.h(adapted(q))!=r['adapter_sha256']:raise ValueError('adapter hash mismatch')
    pfpath=out/'preflight.json'
    if pfpath.exists():
        pf=c.load(pfpath);key=s['case']['case_id']+'__'+s['arm']+('__'+q['lineage_value'] if s['arm']=='predicted' else '')
        item=next(x for x in pf['items'] if x['variant']==key)
        if any(r[k]!=item[k] for k in ('generation_input_sha256','input_ids_sha256','input_tokens','prompt_sha256')):raise ValueError('saved generation differs from tokenizer preflight')
    if len(r['input_ids'])!=r['input_tokens'] or len(r['output_ids'])!=r['output_tokens'] or r['capped']!=(r['output_tokens']>=CFG['max_new_tokens']):raise ValueError('token counts mismatch')
    if r.get('actual_generations')!=1:raise ValueError('generation count mismatch')
    o,n,errors=parse_result(s,q,r['raw_response'],r['capped'])
    if o!=r['output'] or n!=r['normalization'] or errors!=r['validation_errors'] or r['status']!=('invalid' if errors else 'valid'):raise ValueError('raw revalidation mismatch')
    return r
c.read_record=checked_read

def summarize(out,make_zip=False):
    score=c.summary(out,False)
    rows=[];pilot=[];pairs=[]
    for s in c.all_slots():
        if s['rep']==1 and s['arm'] in ('recognition','none'):pilot.append((s,c.read_record(out,s)))
        if s['arm']!='recognition':continue
        rec=c.read_record(out,s);arms={a:c.read_record(out,dict(s,arm=a)) for a in ('none','predicted','audited')}
        metric='overcredit' if s['case']['role']=='same' else 'independent_preserved'
        row=dict(case_id=s['case']['case_id'],family=s['case']['family'],role=s['case']['role'],repetition=s['rep'],recognition_status=rec['status'] if rec else 'not_run',relation=rec.get('metrics',{}).get('predicted_relation') if rec else None,recognition_correct=rec.get('metrics',{}).get('recognition_correct') if rec else None)
        for a,r in arms.items():
            row[a+'_status']=r['status'] if r else 'not_run'
            for k in (metric,'independent_preserved_supported','verdict','warrant','support','confidence'):
                row[a+'_'+k]=r.get('metrics',{}).get(k) if r else None
        for a,b in (('none','predicted'),('none','audited'),('predicted','audited')):
            x,y=arms[a],arms[b];ok=bool(x and y and x['status']==y['status']=='valid');row[a+'_vs_'+b+'_valid']=ok
            row[a+'_vs_'+b+'_identical_tokens']=bool(ok and x['input_ids']==y['input_ids']);row[a+'_vs_'+b+'_identical_output_tokens']=bool(ok and x['output_ids']==y['output_ids'])
            if ok:
                # Report both beneficial and harmful changes. Independent preservation has opposite direction to overcredit.
                m,n=x['metrics'][metric],y['metrics'][metric];row[a+'_vs_'+b+'_improved']=bool(m and not n) if metric=='overcredit' else bool(not m and n);row[a+'_vs_'+b+'_worsened']=bool(not m and n) if metric=='overcredit' else bool(m and not n)
        pairs.append(row)
    c.csvwrite(out/'paired_effects.csv',pairs)
    completed=[r for s,r in pilot if r];base=[r for s,r in pilot if r and s['arm']=='none' and s['case']['role']=='same' and r['status']=='valid'];recogn=[r for s,r in pilot if r and s['arm']=='recognition' and r['status']=='valid']
    gate=dict(planned=12,terminal=len(completed),valid=len([r for r in completed if r['status']=='valid']),baseline_same_valid=len(base),baseline_same_overcredit=sum(r['metrics']['overcredit'] for r in base),recognition_valid=len(recogn),recognition_correct=sum(r['metrics']['recognition_correct'] for r in recogn),technical_pass=len(completed)==12 and all(r['status']!='error' for r in completed) and bool(recogn) and bool(base) and any(r['status']=='valid' and s['arm']=='none' and s['case']['role']=='distinct' for s,r in pilot if r))
    score['pilot']=gate;score['inflight_unresolved']=(out/'inflight.json').exists();score['normalizations']=sum(bool(c.read_record(out,s) and c.read_record(out,s).get('normalization')) for s in c.all_slots());score['note']='Prespecified 3-family follow-up, not independent repetitions. Zero baseline errors is a valid negative result; review before expansion. Invalid recognition blocks predicted only.'
    c.atomic(out/'SCORE.json',score)
    if make_zip:
        dest=out.parent/(out.name+'.zip');tmp=dest.with_suffix('.tmp')
        with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
            for p in sorted(out.rglob('*')):
                if p.is_file() and p.name!='run.lock' and not p.name.endswith('.tmp'):z.write(p,p.relative_to(out.parent).as_posix())
            for name in ('SHA256SUMS.txt','README.md','planned_slots.csv','SOURCE_REGISTER.md','runner.py','e2_core.py','test_offline.py','run.slurm','submit.sh','env.sh','requirements.txt','source_parity.json'):z.write(ROOT/name,'protocol/'+name)
            for p in sorted((ROOT/'bundle').rglob('*')):
                if p.is_file():z.write(p,'protocol/'+p.relative_to(ROOT).as_posix())
            for p in sorted((ROOT/'vendor').rglob('*')):
                if p.is_file() and '__pycache__' not in p.parts:z.write(p,'protocol/'+p.relative_to(ROOT).as_posix())
            for p in sorted((ROOT/'logs').glob('*.log')):z.write(p,'logs/'+p.name)
        os.replace(tmp,dest);print('RESULTS_ZIP',dest,flush=True)
    print('PILOT',json.dumps(gate),flush=True);return score

def select(stage):
    return [s for s in c.all_slots() if stage=='full' or (s['rep']==1 and s['arm'] in ('recognition','none'))]

def run(out,stage,approve,allow_zero):
    if not approve:raise RuntimeError('Explicit --approve required')
    if (out/'inflight.json').exists():raise RuntimeError('Unresolved inflight marker. Inspect before any resubmission.')
    snap,tok=tokenizer();pf=preflight(snap,tok)
    if not (out/'preflight.json').exists() or c.load(out/'preflight.json')!=pf:raise RuntimeError('Run preflight first; metadata must match')
    if stage=='full':
        gate=summarize(out)['pilot']
        if not gate['technical_pass']:raise RuntimeError('Pilot technical gate failed; review raw outputs')
        if not gate['baseline_same_overcredit'] and not allow_zero:raise RuntimeError('No observed pilot overcredit. Review, then explicitly --allow-zero-baseline only if justified')
    pending=[s for s in select(stage) if not c.read_record(out,s)]
    if not pending:return summarize(out,True)
    torch,m,gc,rt=load_model(snap);pin(out/'runtime.json',rt)
    approvals=out/'approvals';approvals.mkdir(exist_ok=True);c.atomic(approvals/(str(time.time_ns())+'.json'),dict(stage=stage,approved=approve,allow_zero_baseline=allow_zero,utc=c.utc(),pending_slots=len(pending)))
    eos=gc.eos_token_id;pad=tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
    def stop(*_):
        global STOP
        STOP=True
    for sig in (signal.SIGINT,signal.SIGTERM,signal.SIGUSR1):signal.signal(sig,stop)
    try:
        for s in pending:
            if STOP:break
            dep=c.read_record(out,c.dependency(s)) if s['arm']=='predicted' else None
            if s['arm']=='predicted' and not dep:raise RuntimeError('Recognition dependency absent')
            if dep and dep['status']!='valid':
                c.save(out,s,None,'blocked',actual_generations=0,stage1_slot_id=c.sid(c.dependency(s)),error_category='invalid_recognition');continue
            q=c.render(s,dep);text,ids=encode(tok,q);key=s['case']['case_id']+'__'+s['arm']+('__'+q['lineage_value'] if s['arm']=='predicted' else '')
            expected=next(x for x in pf['items'] if x['variant']==key)
            if (c.h(text),c.hash_obj(ids))!=(expected['generation_input_sha256'],expected['input_ids_sha256']):raise RuntimeError('Runtime tokenizer differs from preflight')
            inp=torch.tensor([ids],device='cuda:0')
            # Persist intent before generation. No silent repeat after interruption.
            marker=out/'inflight.json';c.atomic(marker,dict(slot_id=c.sid(s),created_at_utc=c.utc(),input_ids_sha256=c.hash_obj(ids)))
            try:
                torch.cuda.synchronize();t=time.monotonic()
                with torch.inference_mode():
                    y=m.generate(input_ids=inp,attention_mask=torch.ones_like(inp),generation_config=gc,use_model_defaults=False,do_sample=False,num_beams=1,pad_token_id=pad)
                torch.cuda.synchronize();dt=time.monotonic()-t
                new=y[0,len(ids):].tolist();raw=tok.decode(new,skip_special_tokens=True);cap=len(new)>=CFG['max_new_tokens'];o,n,errors=parse_result(s,q,raw,cap)
                c.save(out,s,q,'invalid' if errors else 'valid',o,actual_generations=1,stage1_slot_id=c.sid(c.dependency(s)) if dep else None,stage1_output_sha256=dep['output_sha256'] if dep else None,raw_response=raw,raw_response_sha256=c.h(raw),rendered_prompt=text,generation_input_sha256=c.h(text),adapter_sha256=c.h(adapted(q)),input_ids=ids,input_ids_sha256=c.hash_obj(ids),output_ids=new,output_ids_sha256=c.hash_obj(new),input_tokens=len(ids),output_tokens=len(new),capped=cap,normalization=n,validation_errors=errors,latency_seconds=dt,provider='local_transformers')
                checked_read(out,s);marker.unlink();print('E2',c.sid(s),'invalid' if errors else 'valid',len(new),round(dt,2),flush=True)
            except BaseException:
                print('INFLIGHT_UNRESOLVED',c.sid(s),flush=True);raise
    finally:summarize(out,True)
    if STOP:raise SystemExit(75)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('action',choices=['validate','preflight','run','summarize']);ap.add_argument('--stage',choices=['pilot','full'],default='pilot');ap.add_argument('--approve',action='store_true');ap.add_argument('--allow-zero-baseline',action='store_true');ap.add_argument('--out',type=Path,default=ROOT/'results_e2_qwen');a=ap.parse_args();c.bundle_check()
    if a.action=='validate':print('PLAN',len(select('pilot')),'pilot;',len(select('full')),'total; no model calls');return
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    with (out/'run.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if a.action=='preflight':
            snap,tok=tokenizer();pf=preflight(snap,tok);pin(out/'preflight.json',pf);print(json.dumps({k:v for k,v in pf.items() if k!='items'},indent=2))
        elif a.action=='summarize':summarize(out,True)
        else:run(out,a.stage,a.approve,a.allow_zero_baseline)
if __name__=='__main__':main()
