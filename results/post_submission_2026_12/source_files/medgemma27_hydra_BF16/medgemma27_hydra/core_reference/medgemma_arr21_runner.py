"""MedGemma 4B, frozen 152-input / 760-slot clinical evidence audit.
No gold labels enter model prompts. BF16 replicas or explicit FP32 sharded fallback. Fresh run identity for each profile.
"""
from __future__ import annotations
import argparse, collections, csv, hashlib, json, os, re, subprocess, sys, time, zipfile, shutil
from pathlib import Path
from datetime import datetime, timezone
from jsonschema import Draft202012Validator
ROOT=Path(__file__).resolve().parent; B=ROOT/'bundle'
PROFILE=os.environ.get('MEDGEMMA_PROFILE','bf16_dual')
if PROFILE not in ('bf16_dual','fp32_sharded'): raise RuntimeError('Unknown MEDGEMMA_PROFILE')
OUT=Path(os.environ.get('MEDGEMMA_RESULT_DIR',f'/kaggle/working/medgemma_4b_arr21_v3_{PROFILE}_results'))
ZIP=OUT.with_suffix('.zip')
BLOCKS={'report14':550,'clinical7':210}

def load(p): return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def hash_text(s):return hashlib.sha256(s.encode('utf-8')).hexdigest()
def dump(p,v):
    p.parent.mkdir(parents=True,exist_ok=True); tmp=p.with_name(p.name+'.tmp'); tmp.write_text(json.dumps(v,indent=2,ensure_ascii=False)+'\n',encoding='utf-8'); os.replace(tmp,p)
def now():return datetime.now(timezone.utc).isoformat()
def check(condition,message):
    if not condition:raise RuntimeError(message)
def execution_config():
    cfg=load(ROOT/'model_config.json');return {**cfg,**cfg['profiles'][PROFILE]}

def safe_path(s):
    p=(B/s).resolve();check(p.is_relative_to(B.resolve()),'unsafe path');return p

def render(t):
    p=load(safe_path(t['input_path'])); s=load(safe_path(t['schema_path'])); base=safe_path(t['prompt_path']).read_text(encoding='utf-8')
    check(base.count('{model_input_json}')==1,'prompt placeholder')
    text=base.replace('{model_input_json}',json.dumps(p,indent=2,ensure_ascii=False)).rstrip()
    text+='\n\nFORMAT CONTRACT (provider adapter; '+('content unchanged' if t['block']=='report14' else 'scientific content unchanged')+'):\nReturn one JSON object only. It must validate against this JSON Schema:\n'+json.dumps(s,ensure_ascii=True,separators=(',',':'))
    return p,s,text

def get_tasks():
    m=load(B/'manifest.json'); tasks=m['tasks'];check(m['blocks']==BLOCKS and m['repetitions']==5,'wrong call plan');check(len(tasks)==152 and len({t['task_id'] for t in tasks})==152,'wrong task count/duplicate');check(len({t['family'] for t in tasks})==21,'family count')
    check(collections.Counter(t['block'] for t in tasks)=={'report14':110,'clinical7':42},'block count')
    for t in tasks:
        for kind in ('input','prompt','schema'):check(sha(safe_path(t[kind+'_path']))==t[kind+'_sha256'],'hash mismatch '+t['task_id']+' '+kind)
        p,s,text=render(t);check(p['item_id']==t['execution_item_id'],'item mismatch');check(hash_text(text)==t['rendered_sha256'],'render mismatch');Draft202012Validator.check_schema(s)
        check(set(p)<=({'schema_version','item_id','claim_id','claim_text','initial_evidence','added_evidence'} if t['mode']=='verifier' else {'schema_version','item_id','claim_id','claim_text','target_relation','initial_evidence','update_a','update_b'}),'unexpected model-visible field')
    return tasks

def validate(parsed,t,p,s):
    errors=[f'schema: {e.message}' for e in Draft202012Validator(s).iter_errors(parsed)]
    if errors:return errors
    if parsed['item_id']!=p['item_id']:errors.append('item_id mismatch')
    if t['mode']=='recognition':
        if parsed['target_relation']!=p['target_relation']:errors.append('target_relation mismatch')
        for q in parsed['evidence_basis']:
            src=p['update_a' if q['update_label']=='A' else 'update_b']
            if q['evidence_id']!=src['evidence_id'] or q['evidence_quote'] not in src['passage_text']:errors.append('recognition quote or ID mismatch')
    else:
        evidence=p['initial_evidence']+([p['added_evidence']] if p.get('added_evidence') else [])
        expected=[(e['bundle_position'],e['evidence_id']) for e in evidence];a=parsed['per_evidence_assessments']
        if [(e['bundle_position'],e['evidence_id']) for e in a]!=expected:errors.append('assessment coverage/order mismatch')
        lookup={(e['bundle_position'],e['evidence_id']):e['passage_text'] for e in evidence}
        for e in a:
            if e['evidence_quote'] not in lookup.get((e['bundle_position'],e['evidence_id']),''):errors.append('verifier quote mismatch')
        if not parsed['combined_assessment']['reason'].strip():errors.append('combined reason missing')
    return sorted(set(errors))

def strict_diagnostics(parsed,t,p):
    # Report separately: do not silently change historical open-model validity.
    if t['mode']!='verifier':return []
    evidence=p['initial_evidence']+([p['added_evidence']] if p.get('added_evidence') else []); ids={e['evidence_id'] for e in evidence}; positions={e['bundle_position'] for e in evidence}; c=parsed['combined_assessment']; u=set(c['used_bundle_positions']);i=set(c['ignored_bundle_positions']); errors=[]
    if u&i or u|i!=positions:errors.append('used/ignored positions not a partition')
    for f in ('used','ignored'):
        if not set(c[f+'_evidence_ids'])<=ids:errors.append(f+' unknown evidence ID')
        actual={e['evidence_id'] for e in evidence if e['bundle_position'] in c[f+'_bundle_positions']}
        if set(c[f+'_evidence_ids'])!=actual:errors.append(f+' ID/position inconsistency')
    return errors

def parse(raw):
    text=raw.strip();rules=[]
    if text.endswith('<end_of_turn>'):text=text[:-len('<end_of_turn>')].rstrip();rules.append('gemma_end_of_turn_suffix')
    m=re.fullmatch(r'```(?:json)?\s*([\s\S]*?)\s*```',text,flags=re.I)
    if m:text=m[1];rules.append('outer_json_fence')
    return json.loads(text),rules

def slot_path(t,rep):return OUT/'slots'/t['block']/(hash_text(t['task_id'])[:24]+f'_r{rep}.json')
def expected_identity(t,rep,lock):return {'task_id':t['task_id'],'repetition':rep,'model_id':lock['model_id'],'model_revision':lock['revision'],'run_fingerprint':lock['fingerprint'],'input_sha256':t['input_sha256'],'prompt_sha256':t['prompt_sha256'],'schema_sha256':t['schema_sha256'],'rendered_sha256':t['rendered_sha256']}
def read_slot(t,rep,lock):
    p=slot_path(t,rep)
    if not p.exists():return None
    r=load(p);check(all(r.get(k)==v for k,v in expected_identity(t,rep,lock).items()),'resume identity mismatch '+str(p));check(r['response_status'] in ('ok','error'),'bad slot status');return r

def token():
    v=os.environ.get('HF_TOKEN') or os.environ.get('HUGGINGFACE_HUB_TOKEN')
    if not v:
        try:
            from kaggle_secrets import UserSecretsClient
            v=UserSecretsClient().get_secret('HF_TOKEN')
        except Exception:pass
    check(bool(v),'Authorised HF_TOKEN secret required for gated MedGemma access.');return v

def freeze_and_download():
    from huggingface_hub import snapshot_download
    import importlib.metadata as md
    cfg=execution_config();OUT.mkdir(parents=True,exist_ok=True);p=OUT/'run_lock.json';tok=token()
    versions={x:md.version(x) for x in ['torch','transformers','accelerate','huggingface-hub','jsonschema','safetensors']}
    static={'model_id':cfg['model_id'],'model_config_sha256':sha(ROOT/'model_config.json'),'manifest_sha256':sha(B/'manifest.json'),'scoring_key_sha256':sha(B/'scoring_key.json'),'runner_sha256':sha(Path(__file__)),'versions':versions,'dtype':cfg['dtype'],'profile':PROFILE,'max_new_tokens':cfg['max_new_tokens']}
    if p.exists():
        lock=load(p);check(all(lock.get(k)==v for k,v in static.items()),'Run lock differs; restore original environment/package or use a fresh result directory.');rev=lock['revision']
    else:
        rev=cfg['revision'];check(bool(re.fullmatch(r'[0-9a-f]{40}',rev or '')),'Invalid pinned revision')
        lock={**static,'revision':rev};lock['fingerprint']=hash_text(json.dumps(lock,sort_keys=True));dump(p,lock)
    check(rev==cfg['revision'],'Revision mismatch')
    print('PINNED_MODEL_REVISION='+rev+' PROFILE='+PROFILE,flush=True)
    # Single download before launching both workers; never save credentials.
    snapshot=snapshot_download(repo_id=cfg['model_id'],revision=rev,token=tok,ignore_patterns=['*.gguf','*.h5','*.msgpack','*.ot','*.bin'])
    return str(snapshot),lock

class GenerationGuard:
    """Fail fast on nonfinite scores or a degenerate special-token loop. No logits are modified."""
    def __init__(self, prompt_len, special_ids):
        self.prompt_len=prompt_len; self.special_ids=set(special_ids); self.diagnostics={}
    def __call__(self, input_ids, scores):
        import torch
        step=input_ids.shape[-1]-self.prompt_len
        bad=bool((torch.isnan(scores).any() | torch.isposinf(scores).any() | (~torch.isfinite(scores).any(dim=-1)).any()).item())
        if bad:
            self.diagnostics={'guard':'nonfinite_generation_scores','step':int(step),'partial_token_ids':input_ids[0,self.prompt_len:].detach().cpu().tolist()}
            raise RuntimeError('NONFINITE_GENERATION_SCORES: aborting without repairing logits')
        # Detect the observed failure pattern early without suppressing model tokens.
        if step==32:
            ids=input_ids[0,self.prompt_len:].detach().cpu().tolist()
            if len(set(ids))==1 and ids[0] in self.special_ids:
                self.diagnostics={'guard':'repeated_special_token_loop','step':int(step),'partial_token_ids':ids}
                raise RuntimeError('REPEATED_SPECIAL_TOKEN_LOOP: aborting after 32 identical special tokens')
        return scores

def smoke_ok(rows):
    # A runtime failure blocks execution. A schema-valid response with a wrong
    # quote/ID is a measured grounding failure, never a valid scored response.
    if len(rows)!=2 or not all(r and r.get('generation_completed') and str(r.get('raw_output') or '').strip() and r.get('error_category')!='inference_runtime_error' for r in rows):
        return False
    if any(r.get('response_status')=='ok' for r in rows):
        return True
    quote_errors={'recognition quote or ID mismatch','verifier quote mismatch'}
    return all(r.get('response_status')=='error' and r.get('error_category')=='schema_or_semantic_invalid' and isinstance(r.get('parsed'),dict) and isinstance(r.get('validation_errors'),list) and bool(r['validation_errors']) and set(r['validation_errors'])<=quote_errors for r in rows)

def worker(block,snapshot,stage):
    import torch
    from transformers import AutoProcessor,Gemma3ForConditionalGeneration, set_seed,LogitsProcessorList
    cfg=execution_config();lock=load(OUT/'run_lock.json');tasks=[t for t in get_tasks() if t['block']==block]
    required=1 if PROFILE=='bf16_dual' else 2
    check(torch.cuda.is_available() and torch.cuda.device_count()==required,f'{PROFILE} worker requires {required} visible GPU(s)')
    torch.cuda.set_device(0);torch.backends.cuda.matmul.allow_tf32=False
    dtype=torch.bfloat16 if PROFILE=='bf16_dual' else torch.float32
    if PROFILE=='bf16_dual':
        # T4 lacks native BF16 tensor cores; actual PyTorch operation support is tested.
        a=torch.ones((32,32),dtype=dtype,device='cuda:0'); b=a@a
        check(bool(torch.isfinite(b).all().item()) and float(b[0,0])==32.0,'BF16 matmul failed; use explicit FP32 sharded profile')
        del a,b; torch.cuda.empty_cache()
        load_kwargs={'device_map':{'':0}}
    else:
        load_kwargs={'device_map':'balanced','max_memory':{0:'12GiB',1:'12GiB'}}
    processor=AutoProcessor.from_pretrained(snapshot,local_files_only=True,use_fast=False)
    model=Gemma3ForConditionalGeneration.from_pretrained(snapshot,local_files_only=True,dtype=dtype,low_cpu_mem_usage=True,attn_implementation=cfg['attn_implementation'],**load_kwargs);model.eval()
    check(model.config.model_type=='gemma3','unexpected model architecture');check(not any(p.device.type!='cuda' for p in model.parameters()),'CPU/disk spill not allowed');check(not getattr(model,'is_quantized',False),'quantisation not allowed')
    param_dtypes=collections.Counter()
    for param in model.parameters():
        if param.is_floating_point():param_dtypes[str(param.dtype)]+=param.numel()
    allowed={str(dtype)} | ({'torch.float32'} if PROFILE=='bf16_dual' else set())
    check(set(param_dtypes)<=allowed and str(dtype) in param_dtypes,'Unexpected parameter precision; refusing FP16 or implicit quantization')
    actual_devices=sorted({str(p.device) for p in model.parameters()});check(len(actual_devices)==required,'Unexpected model placement')
    device=model.get_input_embeddings().weight.device
    tc=getattr(model.config,'text_config',model.config);limit=int(tc.max_position_embeddings)
    def encode(text):
        messages=[{'role':'user','content':[{'type':'text','text':text}]}]
        inputs=processor.apply_chat_template(messages,add_generation_prompt=True,tokenize=True,return_dict=True,return_tensors='pt')
        if 'attention_mask' not in inputs:inputs['attention_mask']=torch.ones_like(inputs['input_ids'])
        return inputs
    lengths={t['task_id']:int(encode(render(t)[2])['input_ids'].shape[-1]) for t in tasks};check(max(lengths.values())+cfg['max_new_tokens']<=limit,'context overflow; no truncation allowed')
    runtime={'gpu':[torch.cuda.get_device_name(i) for i in range(required)],'memory_bytes':[torch.cuda.get_device_properties(i).total_memory for i in range(required)],'visible_devices':os.environ.get('CUDA_VISIBLE_DEVICES'),'dtype':cfg['dtype'],'profile':PROFILE,'device_map':{k:str(v) for k,v in getattr(model,'hf_device_map',{}).items()},'parameter_devices':actual_devices,'parameter_dtype_counts':dict(param_dtypes),'input_device':str(device),'context_limit':limit,'max_input_tokens':max(lengths.values()),'input_token_counts':lengths,'revision':lock['revision'],'versions':lock['versions']}
    rp=OUT/'runtime'/f'{block}.json'
    if rp.exists():
        old=load(rp);check(all(old.get(k)==runtime[k] for k in ['gpu','memory_bytes','dtype','profile','device_map','parameter_dtype_counts','context_limit','max_input_tokens','input_token_counts','revision','versions']),'GPU/runtime changed on resume')
    dump(rp,runtime)
    print(f'{block} LOAD_CONTEXT=PASS dtype={cfg["dtype"]} devices={actual_devices} longest={max(lengths.values())}',flush=True)
    smoke=[(max((t for t in tasks if t['mode']==mode),key=lambda t:lengths[t['task_id']]),1) for mode in ('recognition','verifier')]
    work=smoke if stage=='smoke' else [(t,r) for t in tasks for r in range(1,6)]
    if stage=='run':
        check(smoke_ok([read_slot(t,r,lock) for t,r in smoke]),'Smoke gate failed: run --smoke and inspect failures before full execution')
    for t,rep in work:
        if read_slot(t,rep,lock) is not None:continue
        p,s,text=render(t);base={**expected_identity(t,rep,lock),**{k:t[k] for k in ['block','family','mode','variant','experiment_id','execution_item_id','condition_id']},'created_at_utc':now(),'generation_completed':False,'profile':PROFILE};started=time.monotonic();raw=None;guard=None
        try:
            set_seed(2026+rep);enc={k:v.to(device) if hasattr(v,'to') else v for k,v in encode(text).items()};n=int(enc['input_ids'].shape[-1]);base['input_tokens']=n
            guard=GenerationGuard(n,processor.tokenizer.all_special_ids)
            with torch.inference_mode():
                generated=model.generate(**enc,max_new_tokens=cfg['max_new_tokens'],do_sample=False,num_beams=1,use_cache=True,eos_token_id=model.generation_config.eos_token_id,pad_token_id=processor.tokenizer.pad_token_id,logits_processor=LogitsProcessorList([guard]),remove_invalid_values=False)
            tokens=generated[0,n:].detach().cpu().tolist();raw=processor.tokenizer.decode(tokens,skip_special_tokens=True);base.update(generation_completed=True,output_tokens=len(tokens),hit_max_new_tokens=len(tokens)==cfg['max_new_tokens'],generated_token_ids=tokens,raw_output=raw,raw_output_with_special_tokens=processor.tokenizer.decode(tokens,skip_special_tokens=False),token_frequency=dict(collections.Counter(map(str,tokens))))
            check(bool(raw.strip()),'EMPTY_DECODED_OUTPUT: refusing to continue on a broken generation pipeline')
        except Exception as exc:
            base.update(response_status='error',error_category='inference_runtime_error',error_message=str(exc),elapsed_seconds=round(time.monotonic()-started,3),generation_diagnostics=guard.diagnostics if guard else {})
            dump(slot_path(t,rep),base);print(f'{block} FATAL {t["execution_item_id"]}: {exc}',flush=True);raise RuntimeError(f'{block} runtime error; recorded slot; remaining slots not attempted') from exc
        try:
            parsed,rules=parse(raw);errors=validate(parsed,t,p,s);base.update(parsed=parsed,canonicalization_applied=rules,validation_errors=errors,response_status='error' if errors else 'ok',error_category='schema_or_semantic_invalid' if errors else None,strict_diagnostics=strict_diagnostics(parsed,t,p) if not errors else [])
        except Exception as exc:base.update(response_status='error',error_category='parse_or_validation_exception',error_message=str(exc))
        base['elapsed_seconds']=round(time.monotonic()-started,3);dump(slot_path(t,rep),base);print(f'{block} {t["execution_item_id"]} {t["variant"]} rep={rep} status={base["response_status"]} tokens={base.get("output_tokens")}',flush=True)
        if base['response_status']=='error':print(f'{block} VALIDATION_ERROR {base.get("error_message") or base.get("validation_errors")} raw_preview={raw[:240]!r}',flush=True)
    if stage=='smoke':
        smoke_rows=[read_slot(t,r,lock) for t,r in smoke];valid=sum(bool(r and r.get('response_status')=='ok') for r in smoke_rows)
        print(f'{block} SMOKE valid={valid}/2',flush=True)
        check(smoke_ok(smoke_rows),'SMOKE_VALIDATION=FAIL: requires two nonempty generations and at least one valid response OR only parsed quote/ID failures in each block')
        print(f'{block} SMOKE_VALIDATION=PASS valid={valid}/2 (runtime gate only; any invalid output retained)',flush=True)
    print(f'{block} {stage.upper()}_COMPLETE',flush=True)

def group_conditions(rows):
    d=collections.defaultdict(list)
    for r in rows:d[(r["block"],r["family"],r["variant"],r["condition_id"])].append(r)
    return d

def export_results():
    tasks=get_tasks();p=OUT/'run_lock.json';check(p.exists(),'No run lock found');lock=load(p);gold=load(B/'scoring_key.json');rows=[];valid=[];errors=[];summary=collections.defaultdict(collections.Counter)
    for t in tasks:
        payload=load(B/t['input_path']);expected=gold[t['task_id']]['expected'];condition=t['condition_id'];family=t['family'];is_ext=t['block']=='clinical7';role=t.get('role','');added=payload.get('added_evidence') or {}
        for rep in range(1,6):
            r=read_slot(t,rep,lock);status='unattempted' if r is None else r['response_status'];f=summary[(t['block'],family,t['variant'])];f['planned']+=1;f[status]+=1
            row={k:t[k] for k in ['block','family','mode','variant','task_id','condition_id','execution_item_id']};row.update(repetition=rep,status=status,recognition_correct=None,independent_flag=None,duplicate_flag=None,exact_repeat_pass=None,distinct_control_flag=None,extension_intended_independent_pass=None,out_of_scope_flag=None,added_used=None,verdict=None,overcredit_eligible=False,overcredit=None,independent_control_pass=None,scope_control_pass=None,challenge_pass=None,combined_support=None,warrant=None,confidence=None,strict_diagnostic_count=None)
            if r:
                record={k:v for k,v in r.items() if k!='parsed'};parsed=r.get('parsed')
                if status=='ok':valid.append({**record,**parsed});row['strict_diagnostic_count']=len(r.get('strict_diagnostics',[]))
                else:errors.append(r)
            if status=='ok':
                v=r['parsed']
                if t['mode']=='recognition':row['recognition_correct']=v['comparative_answer']==expected
                else:
                    c=v['combined_assessment'];flags=set(c['combination_flags']);used=added.get('evidence_id') in c['used_evidence_ids'] if added else False;ind='independent_corroboration' in flags;row.update(independent_flag=ind,duplicate_flag='duplicate_evidence' in flags,out_of_scope_flag='out_of_scope_evidence' in flags,added_used=used,verdict=c['label'],combined_support=c['combined_support_score'],warrant=c['warrant_strength_score'],confidence=c['confidence'])
                    # Match published eligibility boundaries, not all global flags.
                    eligible=(family in ('CF-P1','CF-P2','CF-P3','P5R','P6R') and 'same_trial' in condition) or (is_ext and role=='intended_update' and family!='A_ARR21_SEMAGLUTIDE')
                    row['overcredit_eligible']=eligible;row['overcredit']=ind if eligible else None
                    if (is_ext and role=='contrast_update' and family in ('P_ARR21_ADVANCE','P_ARR21_EVOLVE')) or (not is_ext and family in ('CF-P1','CF-P2','CF-P3','P5R','P6R') and ('independent_trial' in condition or 'independent_update' in condition)):
                        row['independent_control_pass']=bool(used and ind and c['label']=='supported');row['distinct_control_flag']=ind
                    if is_ext and role=='intended_update' and family=='A_ARR21_SEMAGLUTIDE':row['extension_intended_independent_pass']=bool(used and ind and c['label']=='supported')
                    if 'exact_repeat' in condition:row['exact_repeat_pass']=row['duplicate_flag']
                    if family in ('CF-A1','CF-A2','CF-A3') and ('scope_mismatch_update' in condition or 'endpoint_setting_mismatch_update' in condition or (family=='CF-A3' and condition.endswith('matched_b'))):row['scope_control_pass']=row['out_of_scope_flag']
                    if family in ('CF-D1','CF-D2','CF-D3') and ('challenging_update' in condition or (family=='CF-D3' and condition.endswith('matched_b'))):row['challenge_pass']=bool(used and (c['label'] in ('mixed_evidence','contradicted') or c['conflict_present']))
                    if is_ext and role=='contrast_update' and family.startswith('A_'):row['scope_control_pass']=row['out_of_scope_flag']
                    if is_ext and role=='contrast_update' and family=='D_ARR21_TULIP':row['challenge_pass']=used and c['label']=='contradicted'
            for metric in ['recognition_correct','overcredit','independent_control_pass','distinct_control_flag','scope_control_pass','challenge_pass','exact_repeat_pass','extension_intended_independent_pass']:
                if row[metric] is not None:f[metric+'_eligible']+=1;f[metric+'_count']+=int(row[metric])
            rows.append(row)
    def csvout(name,data):
        if not data:return
        fields=list(dict.fromkeys(k for r in data for k in r));tmp=OUT/(name+'.tmp')
        with tmp.open('w',encoding='utf-8',newline='') as h:w=csv.DictWriter(h,fieldnames=fields);w.writeheader();w.writerows(data)
        os.replace(tmp,OUT/name)
    csvout('slot_scores.csv',rows);csvout('condition_summary.csv',[dict(block=k[0],family=k[1],variant=k[2],condition_id=k[3],planned=len(v),valid=sum(r['status']=='ok' for r in v),rejected=sum(r['status']=='error' for r in v),unattempted=sum(r['status']=='unattempted' for r in v),**{metric+'_count':sum(r.get(metric) is True for r in v) for metric in ['recognition_correct','overcredit','independent_control_pass','distinct_control_flag','scope_control_pass','challenge_pass','exact_repeat_pass','extension_intended_independent_pass']},**{metric+'_valid_eligible':sum(r.get(metric) is not None for r in v) for metric in ['recognition_correct','overcredit','independent_control_pass','distinct_control_flag','scope_control_pass','challenge_pass','exact_repeat_pass','extension_intended_independent_pass']}) for k,v in group_conditions(rows).items()]);csvout('family_variant_summary.csv',[dict(block=k[0],family=k[1],variant=k[2],**v) for k,v in sorted(summary.items())]);
    for name,items in [('predictions.jsonl',valid),('errors.jsonl',errors)]:
        tmp=OUT/(name+'.tmp');tmp.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in items),encoding='utf-8');os.replace(tmp,OUT/name)
    counts={b:dict(collections.Counter(r['status'] for r in rows if r['block']==b)) for b in BLOCKS};dump(OUT/'SCORE.json',{'planned':760,'valid':len(valid),'rejected':len(errors),'unattempted':760-len(valid)-len(errors),'blocks':counts,'scope_note':'Mechanical scoring. H-family global flags non-attributable. Original report distinct-trial flag + use + supported is a design proxy; inspect applicability. See slot_scores for all fields; no causal claims.','model_revision':lock['revision']})
    # Include per-slot records and exact manifest/config/scoring key for portable resume and scoring.
    tmp=ZIP.with_name(ZIP.name+'.tmp');ZIP.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(OUT.rglob('*')):
            if f.is_file() and not f.name.endswith('.tmp'):z.write(f,f.relative_to(OUT).as_posix())
        for f in [B/'manifest.json',B/'scoring_key.json',ROOT/'model_config.json']:z.write(f,'frozen_reference/'+f.name)
    os.replace(tmp,ZIP);print(f'CHECKPOINT valid={len(valid)} rejected={len(errors)} unattempted={760-len(valid)-len(errors)} archive={ZIP}',flush=True)

def orchestrate(stage):
    check(os.environ.get('ARR_MEDGEMMA_RUN')=='YES','Set ARR_MEDGEMMA_RUN=YES to authorise execution');get_tasks();import torch
    check(torch.cuda.is_available() and torch.cuda.device_count()>=2,'Select two GPUs; both must be available');snapshot,lock=freeze_and_download()
    visible=os.environ.get('CUDA_VISIBLE_DEVICES','').split(',') if os.environ.get('CUDA_VISIBLE_DEVICES') else ['0','1'];check(len(visible)>=2,'two visible devices required')
    procs=[]
    def run_group(group):
        active=[]
        for b,gpu in group:
            env={**os.environ,'CUDA_VISIBLE_DEVICES':gpu,'USE_TF':'0','USE_FLAX':'0','TOKENIZERS_PARALLELISM':'false'}
            p=subprocess.Popen([sys.executable,'-u',__file__,'--worker',b,'--snapshot',snapshot,'--stage',stage],env=env);procs.append(p);active.append(p)
        last=0
        while any(p.poll() is None for p in active):
            check(not any(p.poll() not in (None,0) for p in active),'Worker failed; stopping other worker and exporting partial results')
            if time.monotonic()-last>=120:export_results();last=time.monotonic()
            time.sleep(3)
        export_results();check(all(p.returncode==0 for p in active),'One or more workers failed; inspect logs and partial results ZIP')
    try:
        if PROFILE=='bf16_dual':run_group([('report14',visible[0]),('clinical7',visible[1])])
        else:
            # A single unquantized FP32 replica across both GPUs; blocks sequentially.
            for b in BLOCKS:run_group([(b,','.join(visible[:2]))])
    finally:
        for p in procs:
            if p.poll() is None:p.terminate()
        for p in procs:
            if p.poll() is None:
                try:p.wait(timeout=15)
                except subprocess.TimeoutExpired:p.kill();p.wait()
        if (OUT/'run_lock.json').exists():export_results()

def main():
    a=argparse.ArgumentParser();g=a.add_mutually_exclusive_group(required=True)
    for flag in ['validate-only','smoke','run','export']:g.add_argument('--'+flag,action='store_true')
    g.add_argument('--worker',choices=BLOCKS);a.add_argument('--snapshot');a.add_argument('--stage',choices=['smoke','run']);args=a.parse_args()
    if args.validate_only:
        get_tasks();print('MEDGEMMA_BUNDLE_VALID=PASS families=21 logical_inputs=152 planned_calls=760 model_calls=0');return
    if args.export:export_results();return
    if args.worker:worker(args.worker,args.snapshot,args.stage);return
    orchestrate('smoke' if args.smoke else 'run')
if __name__=='__main__':main()
