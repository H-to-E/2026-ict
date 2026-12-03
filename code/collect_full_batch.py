"""Run: python collect_full_batch.py. Keys are kept only in process memory."""
import argparse,datetime,getpass,json,os,re,sys,zipfile
from pathlib import Path
from src.api_clients.client import Client,APIError
from src.api_clients.full_collection import collect_all,make_outputs,atomic_json
ROOT=Path(__file__).resolve().parent
SERVICES=['bundle','shortage','approval_list','approval_detail','ingredients']

def zip_service(folder,output):
    temp=output.with_suffix('.zip.tmp')
    with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
        for p in sorted(folder.iterdir()):
            if p.is_file() and (p.name.endswith('.gz') or p.name in ('manifest.json','quality.json')):
                z.write(p,folder.name+'/'+p.name,compress_type=zipfile.ZIP_STORED if p.suffix=='.gz' else zipfile.ZIP_DEFLATED)
    os.replace(temp,output)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--new-run',action='store_true',help='Start a separate snapshot without deleting earlier runs')
    ap.add_argument('--services',nargs='+',choices=SERVICES,default=SERVICES);args=ap.parse_args()
    cfg=json.loads((ROOT/'config/services.json').read_text(encoding='utf-8'))
    home=ROOT/'data/full_collection';home.mkdir(parents=True,exist_ok=True);pointer=home/'current_run.txt'
    if args.new_run or not pointer.exists():
        stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ');pointer.write_text(stamp,encoding='utf-8')
    else:stamp=pointer.read_text(encoding='utf-8').strip()
    if not re.fullmatch(r'\d{8}T\d{12}Z',stamp):raise APIError('Invalid run identifier')
    base=home/stamp;exports=ROOT/'exports'/stamp;exports.mkdir(parents=True,exist_ok=True)
    print('FULL COLLECTION / 전체 수집. 각 서비스의 Decoding 키를 입력하세요. 키는 표시·저장되지 않습니다.')
    print('Run:',stamp);print('중단 후 같은 명령으로 재개할 수 있습니다. 새로운 스냅샷은 --new-run 옵션을 사용하세요.')
    labels={'MFDS_APPROVAL_KEY':'의약품 제품 허가정보 15095677','MFDS_BUNDLE_KEY':'묶음의약품정보 15063908','MFDS_SHORTAGE_KEY':'의약품공급부족 15056886'}
    keys={}
    for env in ['MFDS_APPROVAL_KEY','MFDS_BUNDLE_KEY','MFDS_SHORTAGE_KEY']:
        if not any(cfg[s]['key_env']==env for s in args.services):continue
        keys[env]=os.environ.get(env) or getpass.getpass(labels[env]+' 인증키: ').strip()
        if not keys[env]:raise APIError('Missing key: '+env)
    status_path=exports/'collection_status.json'
    status=json.loads(status_path.read_text(encoding='utf-8')) if status_path.exists() else {}
    for service in args.services:
        print('\n['+service+']',flush=True)
        try:
            out=base/service
            m=collect_all(Client(cfg[service],key=keys[cfg[service]['key_env']]),out,progress=lambda msg:print(msg,flush=True))
            q=make_outputs(out,service,cfg[service]);archive=exports/f'full_{service}.zip';zip_service(out,archive)
            status[service]={'complete':True,'rows':m['rows'],'totalCount':m['totalCount'],'duplicate_key_rows':q['duplicate_key_rows'],'archive':archive.name}
            print('Saved:',archive,flush=True)
        except KeyboardInterrupt:
            status[service]={'complete':False,'error':'Interrupted; rerun same command to resume'};atomic_json(status_path,status)
            print('중단했습니다. 완료된 파일:',exports);return 130
        except (APIError,OSError,ValueError) as e:
            status[service]={'complete':False,'error':str(e)};print('Stopped service:',str(e),flush=True)
        atomic_json(status_path,status)
    print('\nUpload ZIP files in:',exports)
    print('complete=true인 파일부터 첨부하세요. 오류가 있으면 collection_status.json도 첨부하세요.')
    return 0 if all(status[s].get('complete') for s in args.services) else 2
if __name__=='__main__':
    try:raise SystemExit(main())
    except (APIError,EOFError,KeyboardInterrupt) as e:print('Stopped:',str(e));raise SystemExit(2)
