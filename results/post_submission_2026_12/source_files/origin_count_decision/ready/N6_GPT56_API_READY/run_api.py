"""Direct API only; no model calls unless --approve is supplied."""
import argparse,csv,datetime,hashlib,importlib.metadata,json,os,sys,time,zipfile
from pathlib import Path
import core as c
import api_records as rec
import summary
ROOT=c.ROOT; CFG=rec.CFG

def validate():
    for line in (ROOT/'SHA256SUMS.txt').read_text().splitlines():
        digest,name=line.split('  ',1); assert c.sha((ROOT/name).read_bytes())==digest,name
    cs=c.validate()
    with (ROOT/'source_prompt_index.csv').open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
    assert len(rows)==len(cs)==60
    for x,row in zip(cs,rows):
        assert row['case_id']==x['case_id'] and row['prompt_sha256']==c.sha(c.prompt(x).encode()) and row['item_id']==c.opaque_id(x)
        assert int(row['gold_count'])==x['gold_count'] and row['gold_decision']==x['gold_decision']
    assert CFG['efforts']==['medium','high'] and CFG['total_planned_requests']==120 and CFG['max_retries']==0 and CFG['store'] is False
    print('Frozen prompt parity: 60/60. Planned requests: 120. No inference.',flush=True)
    return cs

def pack(cs):
    for effort in CFG['efforts']: summary.summarize('gpt56_'+effort,cs,False)
    dest=ROOT/'N6_GPT56_API_RESULTS.zip'; tmp=dest.with_suffix('.tmp')
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        for path in sorted((ROOT/'results').rglob('*')):
            if path.is_file() and path.name!='run.lock' and path.suffix!='.tmp': z.write(path,path.relative_to(ROOT))
        for line in (ROOT/'SHA256SUMS.txt').read_text().splitlines():
            name=line.split('  ',1)[1]; z.write(ROOT/name,'protocol/'+name)
        z.write(ROOT/'SHA256SUMS.txt','protocol/SHA256SUMS.txt')
    os.replace(tmp,dest); print('RESULTS_ZIP',dest,flush=True)

def run(client,cs,efforts,stage):
    for effort in efforts:
        model='gpt56_'+effort; out=rec.outdir(model); out.mkdir(parents=True,exist_ok=True)
        if (out/'inflight.json').exists(): raise RuntimeError('Unresolved request: '+str(out/'inflight.json')+'; inspect manually; do not repeat.')
        meta=dict(config=CFG,python=sys.version.split()[0],sdk=importlib.metadata.version('openai'),endpoint='https://api.openai.com/v1/responses')
        runtime=out/'runtime.json'
        if runtime.exists(): assert c.load(runtime)==meta,'Runtime drift; review before resuming'
        else: c.save(runtime,meta)
        if stage=='full' and not summary.summarize(model,cs,False)['technical_pass']: raise RuntimeError('Pilot must pass first: '+model)
        for x in cs:
            if stage=='pilot' and x['family']!=CFG['pilot_family']: continue
            if rec.read(out,x): continue
            req=rec.request(x,effort); marker=out/'inflight.json'; start=time.monotonic()
            c.save(marker,dict(case_id=x['case_id'],request=req,utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
            print('REQUEST',model,x['case_id'],flush=True)
            # An exception or interruption leaves the marker; never auto-repeat an ambiguous paid call.
            response=client.responses.create(**req)
            payload=response.model_dump(mode='json')
            row=dict(case_id=x['case_id'],model=model,prompt_sha256=c.sha(c.prompt(x).encode()),request=req,response=payload,response_sha256=c.digest(payload),request_id=getattr(response,'_request_id',None),actual_generations=1,elapsed_s=time.monotonic()-start,**rec.interpret(payload,x))
            c.save(rec.slot(out,x),row); marker.unlink()
            print('N6',model,x['case_id'],row['status'],round(row['elapsed_s'],2),payload.get('usage'),flush=True)
            # Stop on unexpected backend model, after saving the response.
            if payload.get('model')!=CFG['model'] and not str(payload.get('model','')).startswith(CFG['model']+'-'):
                raise RuntimeError('Unexpected returned model: '+str(payload.get('model')))
        summary.summarize(model,cs,False)

def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['validate','summarize','run']);p.add_argument('--effort',choices=['both','medium','high'],default='both');p.add_argument('--stage',choices=['pilot','full','all'],default='all');p.add_argument('--approve',action='store_true'); a=p.parse_args();cs=validate()
    if a.command=='validate': return
    lock=ROOT/'run.lock'
    try: fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError: raise SystemExit('Run lock exists. Another run may be active. Inspect before manual removal.')
    with os.fdopen(fd,'w') as f: f.write(str(os.getpid()))
    try:
        if a.command=='summarize': pack(cs);return
        if not a.approve: raise RuntimeError('--approve required for paid API calls')
        if not os.getenv('OPENAI_API_KEY'): raise RuntimeError('OPENAI_API_KEY missing; use existing local credential securely')
        from openai import OpenAI
        client=OpenAI(base_url='https://api.openai.com/v1',max_retries=0,timeout=CFG['timeout_seconds'])
        efforts=CFG['efforts'] if a.effort=='both' else [a.effort]
        for stage in (['pilot','full'] if a.stage=='all' else [a.stage]): run(client,cs,efforts,stage)
    finally:
        try: pack(cs)
        finally: lock.unlink(missing_ok=True)
if __name__=='__main__':main()
