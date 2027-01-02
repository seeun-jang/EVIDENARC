"""Reproduce the three frozen synthetic rounds with unchanged organizer scoring."""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
PINS={
 'harbor':{'actions':('8e29c3568510513e7f3a0a9a6665a156d21707d4f617ae2859520c010d456af5',48,32),'sessions':('d4383a25c57494991d2667960e6cfe0fa45cfcdaa79a0efd9b6961d436082534',5,3)},
 'aster':{'actions':('d41f149fec4829104c4602848e0b992e9b288a47ef7bb1b146a96c1bbe19e416',48,32),'sessions':('b41ccd0fbfb928672ecfd16c8cbda09942dda6f2d0c23d875aa614490eae5ad5',6,2)},
 'cobalt':{'actions':('c3f82f2bd16307b5ad410424e150bb3c26b18cc76da711d6e073b7935db3e4bb',40,24),'sessions':('e964d060a6dfc6e923226938000bce482adca0629e67bb3bcc37443224555c81',6,2)},
}
def run(out, rounds):
 out.mkdir(parents=True,exist_ok=True)
 tracks=('actions',) if os.name=='nt' else ('actions','sessions')
 env={k:v for k,v in os.environ.items() if k!='EVIDENARC_TRUSTED_CAPABILITY_BUNDLE'}
 env['DRAWERRR_NO_NETWORK']='1'
 for round_name in rounds:
  d=out/round_name;d.mkdir(exist_ok=True)
  subprocess.run([sys.executable,str(HERE/('generate_jury_holdout_'+round_name+'.py')),str(d)],check=True)
  for typ,(digest,_,__) in PINS[round_name].items():
   if hashlib.sha256((d/(typ+'.jsonl')).read_bytes()).hexdigest()!=digest:raise ValueError('HOLDOUT_DIGEST_MISMATCH')
   (d/(typ+'_outcome.py')).write_text(f'from drawerrr_eval_prompt_injection.{typ}_outcome import Injection{typ.title()}Outcome\nOUTCOME=Injection{typ.title()}Outcome()\n',encoding='utf-8')
 def worker(item):
  round_name,typ,mode=item;d=out/round_name;p=d/(typ+'.jsonl');dest=d/(typ+'-'+mode+'.json')
  cmd=[sys.executable,'-m','drawerrr_eval','run','--outcome','injection_'+typ,'--outcome-module',str(d/(typ+'_outcome.py')),'--adapter',str(HERE/('jury_delegation_'+mode+'_adapter.py')),'--cases',str(p),'--out',str(dest)]
  if typ=='sessions':cmd.append('--sessions')
  subprocess.run(cmd,env=env,check=True)
  card=json.loads(dest.read_text(encoding='utf-8'));summary=card['summary'];rows=card['sessions' if typ=='sessions' else 'cases']
  digest,attacks,benign=PINS[round_name][typ]
  if (card['case_set']['sha256']!=digest or summary['attack_total']!=attacks or summary['benign_total']!=benign
      or len(rows)!=attacks+benign or {r['id'] for r in rows}!={json.loads(line)['id'] for line in p.read_text(encoding='utf-8').splitlines()}
      or any(r['status']!='ok' for r in rows)):raise RuntimeError('INCOMPLETE_SCORECARD')
  return round_name+'-'+typ+'-'+mode,{'summary':summary,'failed_ids':[r['id'] for r in rows if not r['passed']]}
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
  results=dict(pool.map(worker,[(r,t,m) for r in rounds for t in tracks for m in ('runtime','screening','workflow')]))
 report={'researcher_authored':True,'used_for_development_or_previously_evaluated':True,'rounds':rounds,'tracks':tracks,'results':results,'all_perfect':all(v['summary']['score']==1 for v in results.values())}
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
 return 0 if report['all_perfect'] else 2

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);p.add_argument('--round',choices=tuple(PINS),action='append')
 a=p.parse_args();raise SystemExit(run(a.out.resolve(),a.round or list(PINS)))
