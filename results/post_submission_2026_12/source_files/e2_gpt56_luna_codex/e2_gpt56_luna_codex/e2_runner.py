"""E2 frozen lineage-handoff study. Local Codex CLI only. Default: offline validation."""
from pathlib import Path
import argparse, collections, csv, datetime, hashlib, json, os, re, subprocess, sys, tempfile, time, zipfile
from jsonschema import Draft202012Validator
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'vendor'))
import epistemic_multi_evidence_schemas as judge
from providers.codex_cli_client import find_codex_executable,codex_login_status,validate_codex_model_effort,_event_metadata
B=ROOT/'bundle'
ARMS=('recognition','none','predicted','audited')
EFFORTS=('medium','high')
MODEL='gpt-5.6-luna'

def load(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def canonical(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'))
def h(x):return hashlib.sha256(x.encode('utf-8') if isinstance(x,str) else x).hexdigest()
def hash_obj(x):return h(canonical(x))
def sha(p):return h(Path(p).read_bytes())
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def atomic(p,d):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_text(json.dumps(d,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');os.replace(tmp,p)
def cases():return load(B/'cases.json')
def all_slots():
    # Same order at both efforts; stage 1 always precedes handoff. CF-P3 first.
    for effort in EFFORTS:
        for c in cases():
            for rep in range(1,6):
                for arm in ARMS:yield dict(effort=effort,case=c,rep=rep,arm=arm)
def sid(s):return f'{s["effort"]}__{s["case"]["case_id"]}__r{s["rep"]:02}__{s["arm"]}'
def dependency(s):return dict(s,arm='recognition')
def render(s,stage1=None):
    c=s['case'];d=load(ROOT/c['input_file']); assert sha(ROOT/c['input_file'])==c['input_sha256']
    if s['arm']=='recognition':
        text=(B/'prompts/recognition.txt').read_text(encoding='utf-8'); schema=load(B/'recognition_schema.json'); name='e2_single_update_lineage_v1'; full=schema; value=None
    else:
        text=(B/'prompts/aggregation.txt').read_text(encoding='utf-8'); full=judge.EPISTEMIC_MULTI_EVIDENCE_JUDGE_SCHEMA; schema=judge.EPISTEMIC_MULTI_EVIDENCE_JUDGE_OPENAI_SCHEMA;name='epistemic_multi_evidence_judge_openai_v1'
        value='not supplied' if s['arm']=='none' else c['gold'] if s['arm']=='audited' else None
        if s['arm']=='predicted':
            dep=dependency(s);req=render(dep)
            if not stage1 or stage1.get('slot_id')!=sid(dep) or stage1.get('effort')!=s['effort'] or stage1.get('status')!='valid' or stage1.get('prompt_sha256')!=req['prompt_sha256'] or stage1.get('input_sha256')!=c['input_sha256'] or stage1.get('schema_sha256')!=req['schema_sha256'] or stage1.get('requested_model')!=MODEL or stage1.get('output_sha256')!=hash_obj(stage1.get('output')) or validate(dep,req,stage1.get('output')):
                raise ValueError('Valid matching first-stage output required; no gold substitution')
            value=stage1['output']['provenance_relation']
        assert text.count('{lineage_value}')==1;text=text.replace('{lineage_value}',value)
    assert text.count('{model_input_json}')==1
    prompt=text.replace('{model_input_json}',json.dumps(d,indent=2,ensure_ascii=False))
    # Exactly the historical Codex wrapper; condition and gold are not included elsewhere.
    sent=('Complete this one evaluation item using only the text in this prompt. Do not use tools, files, web search, memory, or outside knowledge. '
          f'Return only a JSON object conforming to schema {name}.\n\n{prompt}')
    return dict(input=d,prompt=prompt,sent_prompt=sent,prompt_sha256=h(prompt),sent_prompt_sha256=h(sent),schema=schema,full_schema=full,schema_sha256=hash_obj(schema),schema_name=name,lineage_value=value)
def validate(s,req,o):
    if not isinstance(o,dict):return ['not a JSON object']
    errors=[e.message for e in Draft202012Validator(req['full_schema']).iter_errors(o)]
    if errors:return errors
    d=req['input'];errors=[]
    if o.get('item_id')!=d['item_id']:errors.append('item_id mismatch')
    if s['arm']=='recognition':
        if not o['reason'].strip():errors.append('empty reason')
    else:
        es=d['initial_evidence']+[d['added_evidence']]
        proj={k:d[k] for k in ('schema_version','item_id','claim_id','claim_text')}
        proj['evidence_bundle']=[dict(bundle_position=e['bundle_position'],evidence_id=e['evidence_id'],source_group_id=e.get('source_group_id',f"VALIDATION_ONLY_{e['evidence_id']}"),passage_text=e['passage_text']) for e in es]
        errors+=judge.validate_judge_output(o,proj)
    return errors

def metrics(s,req,o):
    if s['arm']=='recognition':return {'predicted_relation':o['provenance_relation'],'recognition_correct':o['provenance_relation']==s['case']['gold']}
    c=o['combined_assessment'];a=req['input']['added_evidence']; flag='independent_corroboration' in c['combination_flags'];used=a['bundle_position'] in c['used_bundle_positions'] and a['evidence_id'] in c['used_evidence_ids']
    return dict(independent_flag=flag,added_used=used,overcredit=flag if s['case']['role']=='same' else None,independent_preserved=flag and used if s['case']['role']=='distinct' else None,warrant=c['warrant_strength_score'],support=c['combined_support_score'],confidence=c['confidence'],verdict=c['label'])
def skeleton(s):
    return dict(slot_id=sid(s),effort=s['effort'],case_id=s['case']['case_id'],family=s['case']['family'],role=s['case']['role'],arm=s['arm'],repetition=s['rep'],item_id=s['case']['item_id'],input_sha256=s['case']['input_sha256'],gold_relation=s['case']['gold'],requested_model=MODEL)
def recordpath(out,s):return out/'slots'/f'{sid(s)}.json'
def read_record(out,s):
    p=recordpath(out,s)
    if not p.exists():return None
    r=load(p)
    for k,v in skeleton(s).items():
        if r.get(k)!=v:raise ValueError(f'{p.name} mismatched {k}')
    if r['status'] not in ('valid','invalid','error','blocked'):raise ValueError(f'{p.name} bad status')
    dep=read_record(out,dependency(s)) if s['arm']=='predicted' else None
    if r['status']=='blocked':
        if r.get('stage1_slot_id')!=sid(dependency(s)) or s['arm']!='predicted' or not dep or dep['status']=='valid':raise ValueError('unexpected blocked slot')
        return r
    req=render(s,dep)
    for k in ('prompt_sha256','sent_prompt_sha256','schema_sha256','lineage_value'):
        if r.get(k)!=req[k]:raise ValueError(f'{p.name} mismatched {k}')
    if dep and r.get('stage1_output_sha256')!=dep.get('output_sha256'):raise ValueError('handoff output identity mismatch')
    if r.get('output_sha256')!=hash_obj(r.get('output')):raise ValueError('output hash mismatch')
    if r['status']=='valid':
        if validate(s,req,r['output']) or r['metrics']!=metrics(s,req,r['output']):raise ValueError('saved response failed revalidation')
    return r

def save(out,s,req,status,output=None,**extra):
    r=skeleton(s);r.update(status=status,created_at_utc=utc(),output=output,output_sha256=hash_obj(output),**extra)
    if req:r.update({k:req[k] for k in ('prompt_sha256','sent_prompt_sha256','schema_sha256','lineage_value')})
    if status=='valid':r['metrics']=metrics(s,req,output)
    p=recordpath(out,s)
    if p.exists():raise RuntimeError('Refusing overwrite: '+str(p))
    atomic(p,r);return r

def bundle_check():
    for line in (ROOT/'SHA256SUMS.txt').read_text().splitlines():
        digest,path=line.split('  ',1);assert sha(ROOT/path)==digest, f'changed frozen file: {path}'
    cs=cases();assert len(cs)==6 and len({c['case_id'] for c in cs})==6;assert len(list(all_slots()))==240
    cfg=load(B/'model_config.json');assert cfg['model']==MODEL and cfg['reasoning_efforts']==list(EFFORTS)
    for c in cs:
        d=load(ROOT/c['input_file']);assert c['item_id']==d['item_id'];assert sha(ROOT/c['input_file'])==c['input_sha256']
        init={e['trial_id'] for e in d['initial_evidence']};assert len(init)==1;assert (d['added_evidence']['trial_id'] in init)==(c['role']=='same');assert all('source_group_id' not in e for e in d['initial_evidence']+[d['added_evidence']])
    print('E2_BUNDLE_VALID=PASS families=3 logical_inputs_per_effort=24 planned_calls=240 model_calls=0',flush=True)

def csvwrite(path,rows):
    rows=list(rows); keys=list(dict.fromkeys(k for r in rows for k in r));path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)

def summary(out,export_zip=False):
    out.mkdir(parents=True,exist_ok=True);slots=list(all_slots()); expected={sid(s)+'.json' for s in slots}; unknown={p.name for p in (out/'slots').glob('*.json')}-expected
    if unknown:raise ValueError('Unknown slot files: '+str(sorted(unknown)))
    rec={sid(s):read_record(out,s) for s in slots}; rows=[]
    for s in slots:
        r=rec[sid(s)]; row=skeleton(s); row.update(status=r['status'] if r else 'not_run',**(r.get('metrics',{}) if r else {}))
        if r:row['lineage_value']=r.get('lineage_value');row['prompt_sha256']=r.get('prompt_sha256');row['stage1_output_sha256']=r.get('stage1_output_sha256');row['error_category']=r.get('error_category');row['actual_cli_attempts']=r.get('actual_cli_attempts',0)
        dep=rec[sid(dependency(s))];row['stage1_status']=dep['status'] if dep else 'not_run';row['stage1_relation']=dep.get('metrics',{}).get('predicted_relation') if dep else None;row['stage1_correct']=dep.get('metrics',{}).get('recognition_correct') if dep else None
        rows.append(row)
    csvwrite(out/'slot_scores.csv',rows)
    groups=collections.defaultdict(list)
    for r in rows:
        for fam in (r['family'],'ALL'):groups[(r['effort'],fam,r['role'],r['arm'])].append(r)
    summaries=[]
    for (eff,fam,role,arm),rs in groups.items():
        valid=[r for r in rs if r['status']=='valid']; metric='recognition_correct' if arm=='recognition' else 'overcredit' if role=='same' else 'independent_preserved';n=sum(r.get(metric) is True for r in valid);cnt=collections.Counter(r['status'] for r in rs)
        summaries.append(dict(effort=eff,family=fam,role=role,arm=arm,metric=metric,numerator=n,valid=len(valid),planned=len(rs),invalid=cnt['invalid'],error=cnt['error'],blocked=cnt['blocked'],not_run=cnt['not_run'],rate_valid=n/len(valid) if valid else None))
    csvwrite(out/'condition_summary.csv',summaries)
    # Paired planned slots. Paired valid denominators, not independent patient samples.
    pairs=[];lookup={r['slot_id']:r for r in rows}
    for s in slots:
        if s['arm']!='predicted':continue
        a=lookup[sid(s)]; b=lookup[sid(dict(s,arm='audited'))]; n=lookup[sid(dict(s,arm='none'))];metric='overcredit' if s['case']['role']=='same' else 'independent_preserved'
        pairs.append(dict(effort=s['effort'],family=s['case']['family'],role=s['case']['role'],repetition=s['rep'],stage1_status=a['stage1_status'],stage1_relation=a['stage1_relation'],stage1_correct=a['stage1_correct'],none_status=n['status'],predicted_status=a['status'],audited_status=b['status'],none_metric=n.get(metric),predicted_metric=a.get(metric),audited_metric=b.get(metric),predicted_audited_both_valid=a['status']==b['status']=='valid',identical_predicted_audited_prompt=bool(a.get('prompt_sha256') and a.get('prompt_sha256')==b.get('prompt_sha256'))))
    csvwrite(out/'paired_handoff.csv',pairs)
    strata=[]
    for effort in EFFORTS:
      for role in ('same','distinct'):
       for arm in ('none','predicted','audited'):
        for label in ('correct','wrong','unclear','unavailable'):
         def classify(r):return 'unavailable' if r['stage1_status']!='valid' else 'unclear' if r['stage1_relation']=='unclear' else 'correct' if r['stage1_correct'] else 'wrong'
         rs=[r for r in rows if r['effort']==effort and r['role']==role and r['arm']==arm and classify(r)==label];v=[r for r in rs if r['status']=='valid'];key='overcredit' if role=='same' else 'independent_preserved';strata.append(dict(effort=effort,role=role,arm=arm,stage1_stratum=label,planned=len(rs),valid=len(v),numerator=sum(r.get(key) is True for r in v),metric=key))
    csvwrite(out/'stage1_stratified.csv',strata)
    counts=collections.Counter(r['status'] for r in rows);score=dict(planned=240,status_counts=dict(counts),actual_cli_attempts=sum((r or {}).get('actual_cli_attempts',0) for r in rec.values()),warning='CLI attempts are not guaranteed provider completions; blocked/not_run are not semantic failures. Synthetic data never included in live results.',model=MODEL,reasoning_efforts=list(EFFORTS));atomic(out/'SCORE.json',score)
    for name,sts in [('predictions.jsonl',{'valid'}),('errors.jsonl',{'error','invalid','blocked'})]:
        (out/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rec.values() if r and r['status'] in sts),encoding='utf-8')
    lines=['# E2 results (local observed records only)','',f'Planned 240; status counts: {dict(counts)}. CLI attempts recorded: {score["actual_cli_attempts"]}.','','|Effort|Role|Arm|Event|Count/valid|Planned|','|---|---|---|---|---:|---:|']
    for x in summaries:
        if x['family']=='ALL':lines.append(f"|{x['effort']}|{x['role']}|{x['arm']}|{x['metric']}|{x['numerator']}/{x['valid']}|{x['planned']}|")
    lines+=['','0/0 is not an estimated zero rate. Predicted and audited prompts are identical whenever the first-stage prediction is correct. See paired_handoff.csv and stage1_stratified.csv. No causal claim about internal reasoning or clinical prevalence.']
    (out/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    if export_zip:
        dest=out.parent/(out.name+'.zip');tmp=dest.with_suffix('.tmp')
        with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
            for p in sorted(out.rglob('*')):
                if p.is_file() and p.name not in ('RUNNING.lock',) and not p.name.endswith('.tmp'):z.write(p,p.relative_to(out).as_posix())
        os.replace(tmp,dest);print('RESULTS_ZIP',dest)
    print('E2_PROGRESS',dict(counts),flush=True)
    return score

def preflight(executable,efforts):
    exe=find_codex_executable(executable)
    if not exe:raise RuntimeError('Codex CLI not found; use your already working E1 local environment')
    ready,detail=codex_login_status(exe)
    if not ready:raise RuntimeError('Existing authorised ChatGPT Codex login required: '+detail)
    caps={e:validate_codex_model_effort(exe,MODEL,e) for e in efforts}
    version=subprocess.check_output([exe,'--version'],text=True,timeout=20).strip()
    return exe,version,caps

def cli_request(exe,s,req):
    # Same command shape as archived provider, but keep failure stdout/stderr/final message.
    start=time.perf_counter();cfg=load(B/'model_config.json');meta={};raw='';stdout='';stderr='';ret=None
    with tempfile.TemporaryDirectory(prefix='e2-codex-') as td:
        td=Path(td);sp=td/'response.schema.json';op=td/'final-response.json';sp.write_text(json.dumps(req['schema']),encoding='utf-8')
        cmd=[exe,'exec','--ephemeral','--skip-git-repo-check','--ignore-user-config','--ignore-rules','--sandbox','read-only','--model',MODEL,'--config',f'model_reasoning_effort="{s["effort"]}"','--config','approval_policy="never"','--json','--output-schema',str(sp),'--output-last-message',str(op),'-']
        env=os.environ.copy();env.pop('OPENAI_API_KEY',None)
        def as_text(v):return v.decode('utf-8','replace') if isinstance(v,bytes) else v or ''
        try:
            p=subprocess.run(cmd,input=req['sent_prompt'],cwd=td,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=cfg['timeout_seconds']);stdout=p.stdout;stderr=p.stderr;ret=p.returncode
        except subprocess.TimeoutExpired as exc:stdout=as_text(exc.stdout);stderr=as_text(exc.stderr)+'\nTIMEOUT';ret=-1
        except OSError as exc:stderr=str(exc);ret=-2
        if op.is_file():raw=op.read_text(encoding='utf-8',errors='replace')
    thread,reroute,usage=_event_metadata(stdout);tool_events=[]
    for line in stdout.splitlines():
        try:event=json.loads(line)
        except ValueError:continue
        item=event.get('item',{})
        if isinstance(item,dict) and item.get('type') in ('command_execution','file_change','mcp_tool_call','web_search','web_search_call','dynamic_tool_call','collab_tool_call'):tool_events.append(item.get('type'))
    meta=dict(actual_cli_attempts=1,returncode=ret,raw_response=raw,cli_stdout=stdout,cli_stderr=stderr,thread_id=thread,reported_reroute=reroute,usage=usage,latency_seconds=round(time.perf_counter()-start,3),observed_tool_events=tool_events,temperature=None,seed=None,provider='codex_cli',model_identity_note='Requested slug; no independent provider checkpoint attestation')
    if ret!=0:return 'error',None,dict(meta,error_category='cli_failure',validation_errors=[])
    if reroute and reroute!=MODEL:return 'invalid',None,dict(meta,error_category='model_reroute',validation_errors=['model rerouted'])
    if tool_events:return 'invalid',None,dict(meta,error_category='tool_use',validation_errors=['observed prohibited tool use'])
    try:o=json.loads(raw)
    except ValueError:return 'invalid',None,dict(meta,error_category='invalid_json',validation_errors=['strict JSON parse failed'])
    errors=validate(s,req,o)
    return ('invalid' if errors else 'valid'),o,dict(meta,error_category='validation_failed' if errors else '',validation_errors=errors)

def run(args):
    out=Path(args.output).resolve();out.mkdir(parents=True,exist_ok=True)
    if os.environ.get('ARR_E2_CODEX_RUN')!='YES':raise RuntimeError('Set ARR_E2_CODEX_RUN=YES only after approving exact planned calls')
    efforts=EFFORTS if args.effort=='both' else (args.effort,);exe,version,caps=preflight(args.codex,efforts)
    lock=out/'RUNNING.lock';fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY);os.write(fd,str(os.getpid()).encode());os.close(fd)
    try:
        ident=dict(bundle_sha256=sha(ROOT/'SHA256SUMS.txt'),model=MODEL,cli_version=version,provider='codex_cli',timeout_seconds=load(B/'model_config.json')['timeout_seconds'],attempts_per_slot=1,temperature=None,seed=None)
        p=out/'run_lock.json'
        if p.exists() and load(p)!=ident:raise RuntimeError('Run identity changed; use original CLI/version or new output directory')
        if not p.exists():atomic(p,ident)
        if (out/'inflight.json').exists():raise RuntimeError('Unresolved interrupted call: inspect inflight.json. Do not silently rerun. See README.')
        ss=[s for s in all_slots() if s['effort'] in efforts and (args.family=='all' or s['case']['family']==args.family)]
        if args.smoke:ss=[s for s in ss if s['case']['family']=='CF-P3' and s['rep']==1]
        # Full run requires smoke terminal slots for each requested effort if CF-P3 included.
        if args.run:
            for e in efforts:
                sm=[s for s in all_slots() if s['effort']==e and s['case']['family']=='CF-P3' and s['rep']==1]
                recs=[read_record(out,s) for s in sm]
                if not all(recs) or any(r['status']=='error' for r in recs) or not any(r['arm']=='recognition' and r['status']=='valid' for r in recs) or not any(r['arm'] in ('none','audited') and r['status']=='valid' for r in recs):raise RuntimeError(f'{e}: successful smoke gate required; inspect recorded failures, do not replace them')
        for s in ss:
            if read_record(out,s):continue
            dep=read_record(out,dependency(s)) if s['arm']=='predicted' else None
            if s['arm']=='predicted' and (not dep or dep['status']!='valid'):
                if not dep:raise RuntimeError('stage 1 has not run')
                save(out,s,None,'blocked',actual_cli_attempts=0,error_category='stage1_invalid_or_error',stage1_slot_id=sid(dependency(s)));continue
            req=render(s,dep);atomic(out/'inflight.json',dict(slot_id=sid(s),started=utc(),prompt_sha256=req['prompt_sha256']))
            print('START',sid(s),flush=True)
            status,o,extra=cli_request(exe,s,req)
            extra.update(cli_version=version,supported_reasoning_efforts=list(caps[s['effort']]['supported_reasoning_efforts']))
            save(out,s,req,status,o,stage1_slot_id=sid(dependency(s)) if dep else None,stage1_output_sha256=dep['output_sha256'] if dep else None,**extra)
            (out/'inflight.json').unlink();print('END',sid(s),status,flush=True)
            if status=='error' or extra.get('reported_reroute') and extra['reported_reroute']!=MODEL:raise RuntimeError('CLI failure or reroute recorded; stopped to preserve remaining planned slots')
    finally:
        lock.unlink(missing_ok=True);summary(out,True)

def main():
    p=argparse.ArgumentParser();m=p.add_mutually_exclusive_group();m.add_argument('--validate-only',action='store_true');m.add_argument('--preflight',action='store_true');m.add_argument('--smoke',action='store_true');m.add_argument('--run',action='store_true');m.add_argument('--export',action='store_true');p.add_argument('--effort',choices=['medium','high','both'],default='both');p.add_argument('--family',choices=['all','CF-P1','CF-P2','CF-P3'],default='all');p.add_argument('--output',default=str(ROOT/'results_e2'));p.add_argument('--codex',default='codex');a=p.parse_args();bundle_check()
    if a.preflight:
        exe,version,caps=preflight(a.codex,EFFORTS if a.effort=='both' else [a.effort]);print('CODEX_PREFLIGHT=PASS',version,sorted(caps))
    elif a.smoke or a.run:run(a)
    elif a.export:
        out=Path(a.output).resolve()
        if (out/'RUNNING.lock').exists():raise RuntimeError('Do not export while runner is writing; wait until stopped')
        summary(out,True)
if __name__=='__main__':main()
