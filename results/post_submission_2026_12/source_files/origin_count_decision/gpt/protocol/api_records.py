import core as c
ROOT=c.ROOT
CFG=c.load(ROOT/'api_config.json')
def outdir(model): return ROOT/'results'/model
def slot(out,x): return out/'slots'/(x['case_id']+'.json')
def request(x,effort):
    return dict(model=CFG['model'],input=c.prompt(x),reasoning={'effort':effort},max_output_tokens=CFG['max_output_tokens'],store=False,tools=[])
def interpret(payload,x):
    texts=[]; refusal=False
    for item in payload.get('output',[]):
        if item.get('type')=='message':
            for part in item.get('content',[]):
                if part.get('type')=='output_text': texts.append(part['text'])
                if part.get('type')=='refusal': refusal=True
    raw=''.join(texts)
    capped=(payload.get('incomplete_details') or {}).get('reason')=='max_output_tokens'
    o,n,e=c.parse(raw,x,capped)
    if payload.get('status')!='completed': e.append('api_status:'+str(payload.get('status')))
    if refusal: e.append('api_refusal')
    return dict(raw_response=raw,raw_sha256=c.sha(raw.encode()),capped=capped,output=o,normalization=n,validation_errors=e,status='invalid' if e else 'valid',metrics=None if e else c.score(x,o))
def read(out,x):
    p=slot(out,x)
    if not p.exists(): return None
    r=c.load(p); effort=out.name.removeprefix('gpt56_')
    assert r['case_id']==x['case_id'] and r['model']==out.name
    assert r['prompt_sha256']==c.sha(c.prompt(x).encode())
    assert r['request']==request(x,effort)
    assert r['response_sha256']==c.digest(r['response']) and r['actual_generations']==1
    for k,v in interpret(r['response'],x).items(): assert r[k]==v,(p,k)
    return r
