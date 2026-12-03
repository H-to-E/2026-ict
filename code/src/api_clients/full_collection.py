"""Resumable page snapshots. Counts/completeness are not scientific validity."""
import collections,datetime,gzip,hashlib,json,os
from pathlib import Path
from .client import APIError,decode_payload,validate_record_schema

def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def atomic_json(path,obj):
    tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(tmp,path)
def signature(items):return hashlib.sha256(json.dumps(items,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def read_page(path):return gzip.decompress(path.read_bytes())
def collect_all(client,out,page_size=100,max_pages=4000,delay=.35,progress=print):
    if not 1<=page_size<=100 or max_pages<1:raise APIError('Invalid page size or max pages')
    out=Path(out);out.mkdir(parents=True,exist_ok=True);mp=out/'manifest.json'
    if mp.exists():
        m=json.loads(mp.read_text(encoding='utf-8'))
        if m['service']!=client.service['endpoint'] or m['page_size']!=page_size:raise APIError('Checkpoint configuration differs; use --new-run')
        # Verify all saved bytes before trusting a checkpoint.
        actual_rows=0;seen=set()
        for expected_page,entry in enumerate(m['pages'],1):
            if entry['page']!=expected_page:raise APIError('Checkpoint page sequence invalid')
            raw=read_page(out/entry['file'])
            if hashlib.sha256(raw).hexdigest()!=entry['sha256']:raise APIError('Checkpoint hash mismatch')
            items,total=decode_payload(raw);validate_record_schema(items,client.service)
            if total!=m['totalCount'] or len(items)!=entry['rows'] or signature(items)!=entry['signature']:raise APIError('Checkpoint content mismatch')
            if items and entry['signature'] in seen:raise APIError('Repeated checkpoint page')
            seen.add(entry['signature']);actual_rows+=len(items)
        if actual_rows!=m['rows']:raise APIError('Checkpoint row count mismatch')
        if m['complete']:
            if actual_rows!=m['totalCount']:raise APIError('Invalid complete checkpoint')
            return m
        if m['pages']:
            raw,items,total=client.fetch(dict(pageNo=1,numOfRows=page_size,type='json'))
            if total!=m['totalCount'] or signature(items)!=m['pages'][0]['signature']:
                raise APIError('Source first page/count changed; use --new-run (do not mix snapshots)')
            m.setdefault('resume_checks',[]).append(now())
    else:
        m={'service':client.service['endpoint'],'key_env':client.service['key_env'],'page_size':page_size,
           'started_at':now(),'rows':0,'totalCount':None,'pages':[],'complete':False,'parser_version':'2',
           'snapshot_caveat':'Page count/hash checks cannot prove a transactionally consistent snapshot'}
        seen=set()
    try:
        for page in range(len(m['pages'])+1,max_pages+1):
            raw,items,total=client.fetch(dict(pageNo=page,numOfRows=page_size,type='json'))
            if m['totalCount'] is None:m['totalCount']=total
            if total!=m['totalCount']:raise APIError('totalCount changed; use --new-run')
            sig=signature(items)
            if items and sig in seen:raise APIError('Repeated page; stopped to avoid a false complete dataset')
            if not items and m['rows']<total:raise APIError('Empty page before totalCount')
            if m['rows']+len(items)>total:raise APIError('Rows exceed totalCount')
            filename=f'page_{page:06d}.response.gz';tmp=out/(filename+'.tmp')
            tmp.write_bytes(gzip.compress(raw,compresslevel=6,mtime=0));os.replace(tmp,out/filename)
            m['pages'].append({'page':page,'rows':len(items),'file':filename,'sha256':hashlib.sha256(raw).hexdigest(),'signature':sig,'fetched_at':now()})
            seen.add(sig);m['rows']+=len(items);m['complete']=m['rows']==total;m['last_checkpoint_at']=now()
            atomic_json(mp,m)
            if page==1 or page%10==0 or m['complete']:progress(f'page {page}/{(total+page_size-1)//page_size} | rows {m["rows"]}/{total}')
            if m['complete']:break
            client.sleep(delay)
        if not m['complete']:raise APIError('Page budget reached; checkpoint retained')
    finally:
        m['last_attempt_finished_at']=now();atomic_json(mp,m)
    return m

KEYS={'bundle':['trustIndutyCode','cnsgnItemSeq','trustManuf','cnsgnManuf'],
 'shortage':['SHORT_SUPPLY_REPORT_SEQ'],'approval_list':['ITEM_SEQ'],'approval_detail':['ITEM_SEQ'],
 'ingredients':['ITEM_SEQ','TAMT_SEQ','MTRAL_SN']}
STATUS_FIELDS={'CANCEL_NAME','trustCancelName','cnsgnCancelName','REPORT_PGS_CODE','MAKE_MATERIAL_FLAG'}

def make_outputs(out,service,config):
    """Rebuild normalized outputs from checked saved pages, one page at a time."""
    out=Path(out);m=json.loads((out/'manifest.json').read_text(encoding='utf-8'))
    if not m['complete']:raise APIError('Cannot finalize incomplete collection')
    n=0;present=collections.Counter();nonempty=collections.Counter();types=collections.defaultdict(collections.Counter)
    statuses=collections.defaultdict(collections.Counter);seen_rows=set();seen_keys=set();dup_rows=0;dup_keys=0;missing_keys=0
    record_tmp=out/'records.jsonl.gz.tmp'
    with gzip.open(record_tmp,'wt',encoding='utf-8',newline='\n') as dest:
        for page in m['pages']:
            raw=read_page(out/page['file'])
            if hashlib.sha256(raw).hexdigest()!=page['sha256']:raise APIError('Raw hash mismatch while finalizing')
            items,total=decode_payload(raw);validate_record_schema(items,config)
            for row in items:
                n+=1;dest.write(json.dumps(row,ensure_ascii=False)+'\n')
                sig=signature(row);dup_rows+=sig in seen_rows;seen_rows.add(sig)
                key=tuple(str(row.get(k) or '').strip() for k in KEYS[service]);missing_keys+=any(not v for v in key)
                dup_keys+=key in seen_keys;seen_keys.add(key)
                for k,v in row.items():
                    present[k]+=1;types[k][type(v).__name__]+=1
                    if v is not None and str(v).strip() not in ('','null','None'):nonempty[k]+=1
                    if k in STATUS_FIELDS:statuses[k][str(v)]+=1
    if n!=m['totalCount']:raise APIError('Final output count mismatch')
    os.replace(record_tmp,out/'records.jsonl.gz')
    q={'n_rows':n,'n_columns':len(present),'duplicate_full_rows':dup_rows,'key_fields':KEYS[service],
       'duplicate_key_rows':dup_keys,'rows_missing_key_component':missing_keys,
       'missing_count':{k:n-nonempty[k] for k in sorted(present)},
       'missing_rate':{k:(n-nonempty[k])/n if n else None for k in sorted(present)},
       'observed_types':{k:dict(v) for k,v in types.items()},'status_counts':{k:dict(v) for k,v in statuses.items()},
       'complete_download':True,'analysis_ready':False,'note':'Requires scope, entity and grouping review; ingredient compound key is a diagnostic candidate'}
    atomic_json(out/'quality.json',q);return q
