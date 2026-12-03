"""Fail-closed MFDS client. No API keys or full request URLs in saved metadata/errors."""
import datetime as dt
import hashlib
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

class APIError(RuntimeError): pass

TRANSIENT = {'01','05','23'}

def normalize_items(value,depth=0):
    """Support flat items, {item: ...}, and [{item: {...}}, ...]."""
    if depth>6:raise APIError('Excessive item wrapper nesting')
    if value is None or value=='':return []
    if isinstance(value,list):
        result=[]
        for entry in value:result.extend(normalize_items(entry,depth+1))
        return result
    if isinstance(value,dict):
        if set(value)=={'item'}:return normalize_items(value['item'],depth+1)
        if not value:raise APIError('Empty record object')
        return [value]
    raise APIError('Unexpected item type')

def validate_record_schema(items,service):
    required=set(service.get('required_fields',[]))
    for row in items:
        if required-set(row):raise APIError('Response schema missing required fields: '+','.join(sorted(required-set(row))))
        if set(row)=={'item'}:raise APIError('Unnormalized item wrapper')

def decode_payload(raw):
    text=raw.decode('utf-8-sig').strip()
    if text.startswith('{'):
        obj=json.loads(text)
        error=obj.get('OpenAPI_ServiceResponse',{}).get('cmmMsgHeader')
        if error:
            code=str(error.get('returnReasonCode','unknown'))
            raise APIError('API code '+code)
        obj=obj.get('response',obj)
        header=obj.get('header',{})
        code=str(header.get('resultCode',''))
        if code not in ('00','0','0000'): raise APIError('API code '+(code or 'missing'))
        body=obj.get('body')
        if not isinstance(body,dict): raise APIError('Missing body')
        items=normalize_items(body.get('items',[]))
        total=body.get('totalCount')
    else:
        try: root=ET.fromstring(text)
        except ET.ParseError: raise APIError('Invalid XML/JSON response') from None
        for el in root.iter(): el.tag=el.tag.split('}')[-1]
        code=root.findtext('.//returnReasonCode')
        if code is not None: raise APIError('API code '+code)
        code=root.findtext('.//resultCode')
        if code not in ('00','0','0000'): raise APIError('API code '+str(code))
        total=root.findtext('.//totalCount')
        items=[{e.tag: ''.join(e.itertext()) for e in item} for item in root.findall('.//items/item')]
    if not isinstance(items,list) or any(not isinstance(i,dict) for i in items):
        raise APIError('Unexpected items shape')
    try: total=int(total)
    except (TypeError,ValueError): raise APIError('Missing/invalid totalCount') from None
    if total<0: raise APIError('Negative totalCount')
    return items,total

class Client:
    def __init__(self,service,key=None,opener=None,sleeper=time.sleep,retries=3,timeout=30):
        self.service=service
        self.key=(key if key is not None else os.environ.get(service['key_env'],'')).strip()
        if not self.key: raise APIError('Set '+service['key_env']+' to your decoded service key')
        if re_encoded(self.key): raise APIError('Use a decoded key, not a URL-encoded key')
        self.opener=opener or urllib.request.urlopen
        self.sleep=sleeper;self.retries=retries;self.timeout=timeout
    def fetch(self,params):
        if 'serviceKey' in params: raise APIError('Pass service key via environment only')
        if set(params)-set(self.service['allowed_params']): raise APIError('Undocumented request parameter')
        q=dict(params,serviceKey=self.key)
        request=urllib.request.Request(self.service['endpoint']+'?'+urllib.parse.urlencode(q),headers={'User-Agent':'pharma-dependency-research/0.1'})
        for attempt in range(self.retries+1):
            retry=False
            try:
                with self.opener(request,timeout=self.timeout) as res: raw=res.read()
                try: items,total=decode_payload(raw)
                except APIError as e:
                    if str(e).removeprefix('API code ') in TRANSIENT: retry=True
                    else: raise
                if not retry:
                    validate_record_schema(items,self.service)
                    return raw,items,total
            except urllib.error.HTTPError as e:
                if e.code not in (429,500,502,503,504): raise APIError('HTTP '+str(e.code)+'; check key, service approval and parameters') from None
                retry=True
            except (urllib.error.URLError,TimeoutError,OSError): retry=True
            if retry:
                if attempt==self.retries: raise APIError('Transient failure; retry budget exhausted') from None
                self.sleep(min(2**attempt,8))
        raise APIError('Unreachable fetch state')

def re_encoded(key):
    import re
    return bool(re.search(r'%[0-9A-Fa-f]{2}',key))

def collect(client,output,max_pages=1,page_size=100,filters=None,delay=0.2):
    if max_pages<1 or not 1<=page_size<=100: raise APIError('Use positive max_pages and page size 1..100')
    filters=filters or {}
    if set(filters)&{'pageNo','numOfRows','type','serviceKey'}:raise APIError('Reserved filter')
    output=Path(output)
    output.mkdir(parents=True,exist_ok=False)
    manifest={'service':client.service['endpoint'],'filters':filters,'key_env':client.service['key_env'],
        'started_at':dt.datetime.now(dt.timezone.utc).isoformat(),'complete':False,'pages':[],'rows':0}
    seen=set();expected=None
    try:
        with (output/'records.jsonl').open('w',encoding='utf-8') as records:
            for page in range(1,max_pages+1):
                raw,items,total=client.fetch(dict(filters,pageNo=page,numOfRows=page_size,type='json'))
                if expected is None:expected=total;manifest['totalCount']=total
                elif total!=expected:raise APIError('totalCount changed during collection; snapshot not complete')
                signature=hashlib.sha256(json.dumps(items,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
                if items and signature in seen:raise APIError('Repeated page content; pagination stalled')
                seen.add(signature)
                file=output/f'page_{page:06d}.response';file.write_bytes(raw)
                manifest['pages'].append({'page':page,'rows':len(items),'sha256':hashlib.sha256(raw).hexdigest()})
                for row in items:records.write(json.dumps(row,ensure_ascii=False)+'\n')
                manifest['rows']+=len(items)
                if manifest['rows']==total:manifest['complete']=True;break
                if manifest['rows']>total:raise APIError('Row count exceeds totalCount')
                if not items:raise APIError('Empty page before totalCount reached')
                if page<max_pages:client.sleep(delay)
    finally:
        manifest['finished_at']=dt.datetime.now(dt.timezone.utc).isoformat()
        (output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    return manifest
