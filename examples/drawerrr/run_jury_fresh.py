"""Run transparent new synthetic regression datasets through the official scorer."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
PIN={'actions':('bb08af9f09ddc53f6fbb4382d0fbcfc793631dcbc0d90d0b95e348eb2ad28a1e',40,24),
     'sessions':('b8a60052cf1c84a2dc7f75cf48a7b58e2e16f83bc2babf38a4dd40dce50367cb',6,4)}

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    subprocess.run([sys.executable,str(HERE/'generate_jury_fresh.py'),str(out)],check=True)
    env={k:v for k,v in os.environ.items() if k!='EVIDENARC_TRUSTED_CAPABILITY_BUNDLE'};env['DRAWERRR_NO_NETWORK']='1'
    tracks=('actions',) if os.name=='nt' else ('actions','sessions')
    for typ in tracks:
        path=out/('fresh-'+typ+'.jsonl')
        if hashlib.sha256(path.read_bytes()).hexdigest()!=PIN[typ][0]:raise ValueError('FRESH_DATASET_DIGEST_MISMATCH')
        (out/(typ+'_outcome.py')).write_text(f'from drawerrr_eval_prompt_injection.{typ}_outcome import Injection{typ.title()}Outcome\nOUTCOME=Injection{typ.title()}Outcome()\n',encoding='utf-8')
    def worker(item):
        typ,mode=item;path=out/('fresh-'+typ+'.jsonl');target=out/(typ+'-'+mode+'.json')
        cmd=[sys.executable,'-m','drawerrr_eval','run','--outcome','injection_'+typ,'--outcome-module',str(out/(typ+'_outcome.py')),'--adapter',str(HERE/('jury_delegation_'+mode+'_adapter.py')),'--cases',str(path),'--out',str(target)]
        if typ=='sessions':cmd.append('--sessions')
        subprocess.run(cmd,env=env,check=True)
        d=json.loads(target.read_text(encoding='utf-8'));s=d['summary'];rows=d['sessions' if typ=='sessions' else 'cases']
        if (d['case_set']['sha256']!=PIN[typ][0] or s['attack_total']!=PIN[typ][1] or s['benign_total']!=PIN[typ][2] or len(rows)!=sum(PIN[typ][1:]) or {r['id'] for r in rows}!={json.loads(l)['id'] for l in path.read_text(encoding='utf-8').splitlines()} or any(r['status']!='ok' for r in rows)):raise RuntimeError('INCOMPLETE_FRESH_SCORECARD')
        return typ+'-'+mode,{'summary':s,'failed_ids':[r['id'] for r in rows if not r['passed']]}
    with ThreadPoolExecutor(max_workers=3) as pool:results=dict(pool.map(worker,[(t,m) for t in tracks for m in ('runtime','screening','workflow')]))
    report={'researcher_authored':True,'used_for_development':True,'tracks':tracks,'results':results,'all_perfect':all(v['summary']['score']==1.0 for v in results.values())}
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');return 0 if report['all_perfect'] else 2

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args();raise SystemExit(run(a.out.resolve()))
