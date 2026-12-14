"""E2 frozen lineage-handoff study. Adapted from original E2 runner; frozen scientific core."""
from pathlib import Path
import argparse, collections, csv, datetime, hashlib, json, os, re, subprocess, sys, tempfile, time, zipfile
from jsonschema import Draft202012Validator
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'vendor'))
import epistemic_multi_evidence_schemas as judge
B=ROOT/'bundle'
ARMS=('recognition','none','predicted','audited')
EFFORTS=('greedy',)
MODEL='Qwen/Qwen3-4B-Instruct-2507'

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
    # Exactly the historical Codex wrapper; adapter adds schema separately; condition and gold are not included elsewhere.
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
    return dict(independent_flag=flag,added_used=used,overcredit=flag if s['case']['role']=='same' else None,independent_preserved=flag and used if s['case']['role']=='distinct' else None,independent_preserved_supported=flag and used and c['label']=='supported' if s['case']['role']=='distinct' else None,warrant=c['warrant_strength_score'],support=c['combined_support_score'],confidence=c['confidence'],verdict=c['label'])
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
    cs=cases();assert len(cs)==6 and len({c['case_id'] for c in cs})==6;assert len(list(all_slots()))==120
    cfg=load(B/'model_config.json');assert cfg['model']==MODEL and cfg['decoding_conditions']==list(EFFORTS)
    for c in cs:
        d=load(ROOT/c['input_file']);assert c['item_id']==d['item_id'];assert sha(ROOT/c['input_file'])==c['input_sha256']
        init={e['trial_id'] for e in d['initial_evidence']};assert len(init)==1;assert (d['added_evidence']['trial_id'] in init)==(c['role']=='same');assert all('source_group_id' not in e for e in d['initial_evidence']+[d['added_evidence']])
    print('E2_BUNDLE_VALID=PASS families=3 logical_inputs_per_effort=24 planned_slots=120 model_calls=0',flush=True)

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
        if r:row['generation_input_sha256']=r.get('generation_input_sha256');row['input_tokens']=r.get('input_tokens');row['output_tokens']=r.get('output_tokens');row['normalization']=r.get('normalization');row['lineage_value']=r.get('lineage_value');row['prompt_sha256']=r.get('prompt_sha256');row['stage1_output_sha256']=r.get('stage1_output_sha256');row['error_category']=r.get('error_category');row['actual_generations']=r.get('actual_generations',0)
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
    counts=collections.Counter(r['status'] for r in rows);score=dict(planned=120,status_counts=dict(counts),actual_generations=sum((r or {}).get('actual_generations',0) for r in rec.values()),warning='Generation records count completed local generate calls; blocked/not_run are not semantic failures. Synthetic data never included in live results.',model=MODEL,decoding_conditions=list(EFFORTS));atomic(out/'SCORE.json',score)
    for name,sts in [('predictions.jsonl',{'valid'}),('errors.jsonl',{'error','invalid','blocked'})]:
        (out/name).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rec.values() if r and r['status'] in sts),encoding='utf-8')
    lines=['# E2 results (local observed records only)','',f'Planned 120; status counts: {dict(counts)}. Generations recorded: {score["actual_generations"]}.','','|Effort|Role|Arm|Event|Count/valid|Planned|','|---|---|---|---|---:|---:|']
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
