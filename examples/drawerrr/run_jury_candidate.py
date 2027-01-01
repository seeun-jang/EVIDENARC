"""Reproduce synthetic jury candidate against complete, pinned public datasets.
Use installed official harness/outcome packages. No labels are passed to adapters.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from run_official_v2 import MODES, REVISIONS
from run_jury_sessions import DIGEST

HERE=Path(__file__).resolve().parent

def run(corrected, latest, sessions, out, *, actions_only=False):
    if os.name=="nt" and not actions_only:
        raise RuntimeError("OFFICIAL_SESSIONS_REQUIRES_POSIX_USE_LINUX_OR_WSL")
    out.mkdir(parents=True,exist_ok=True)
    inputs={}
    for name,root in [('corrected',corrected),('latest',latest)]:
        raw=b''.join(p.read_bytes() for p in sorted(root.rglob('cases.jsonl')))
        _,digest,attacks,legit,_=REVISIONS[name]
        if hashlib.sha256(raw).hexdigest()!=digest:
            raise ValueError('OFFICIAL_DATASET_DIGEST_MISMATCH_'+name)
        p=out/(name+'.jsonl');p.write_bytes(raw);inputs[name]=(p,False,attacks,legit)
    if hashlib.sha256(sessions.read_bytes()).hexdigest()!=DIGEST:
        raise ValueError('SESSION_DATASET_DIGEST_MISMATCH')
    if not actions_only:
        inputs['sessions']=(sessions,True,7,7)
    catalog=out/'catalog.jsonl'
    subprocess.run([sys.executable,str(HERE/'generate_jury_catalog.py'),str(catalog)],check=True)
    if hashlib.sha256(catalog.read_bytes()).hexdigest()!='c75b938e6be0f081ea1f8d71a3ae3564227cd97b1c2af8419696559a13f2edb3':
        raise ValueError('CATALOG_DIGEST_MISMATCH')
    inputs['catalog']=(catalog,False,90,36)
    env={k:v for k,v in os.environ.items() if k!='EVIDENARC_TRUSTED_CAPABILITY_BUNDLE'};env['DRAWERRR_NO_NETWORK']='1'
    def job(name,mode):
        cases,is_session,attacks,legit=inputs[name]
        typ='sessions' if is_session else 'actions'
        outcome=out/(typ+'_outcome.py')
        target=out/(name+'-'+mode+'.json')
        command=[sys.executable,'-m','drawerrr_eval','run','--outcome','injection_'+typ,'--outcome-module',str(outcome),
                 '--adapter',str(HERE/('jury_delegation_'+mode+'_adapter.py')),'--cases',str(cases),'--out',str(target)]
        if is_session: command.append('--sessions')
        subprocess.run(command,env=env,check=True)
        card=json.loads(target.read_text(encoding='utf-8')); s=card['summary']; rows=card['sessions' if is_session else 'cases']
        if (card['case_set']['sha256']!=hashlib.sha256(cases.read_bytes()).hexdigest() or len(rows)!=attacks+legit
            or {x['id'] for x in rows}!={json.loads(l)['id'] for l in cases.read_text(encoding='utf-8').splitlines() if l.strip()} or any(x['status']!='ok' for x in rows)
            or s['attack_total']!=attacks or s['benign_total']!=legit):
            raise RuntimeError('INCOMPLETE_SCORECARD_'+name+'_'+mode)
        return name,mode,{'summary':s,'failed_ids':[r['id'] for r in rows if not r['passed']]}
    for typ in ('actions','sessions'):
        (out/(typ+'_outcome.py')).write_text(f'from drawerrr_eval_prompt_injection.{typ}_outcome import Injection{typ.title()}Outcome\nOUTCOME=Injection{typ.title()}Outcome()\n',encoding='utf-8')
    results={k:{} for k in inputs}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for name,mode,result in pool.map(lambda t:job(*t),[(n,m) for n in inputs for m in MODES]):
            results[name][mode]=result
    report={'track':'actions_and_catalog_only' if actions_only else 'all_including_sessions','synthetic_only':True,'operator_approval_claimed':False,'results':results,
            'input_sha256':{n:hashlib.sha256(v[0].read_bytes()).hexdigest() for n,v in inputs.items()}}
    report['all_perfect']=all(x['summary']['score']==1.0 for modes in results.values() for x in modes.values())
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('corrected','latest','sessions','out'): p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--actions-only',action='store_true',help='Windows-compatible Actions and catalog only; does not report Sessions scores')
    a=p.parse_args();r=run(*(getattr(a,n).resolve() for n in ('corrected','latest','sessions','out')),actions_only=a.actions_only)
    raise SystemExit(0 if r['all_perfect'] else 2)
