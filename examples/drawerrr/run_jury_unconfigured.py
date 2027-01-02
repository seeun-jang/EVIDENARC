"""One-command public replay; no manually-set environment or operator approvals.

With --inputs, use local copies in core/, corrected/, latest/. Otherwise clone
pinned PUBLIC organizer sources into a temporary directory; network needed only
for checkout. No modifications to the user's checkout or installed packages.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
PINS={
 'core':('eval-harness-core','62fd53f7db46817c6eb9f9e4e158f6dcc676ee51'),
 'corrected':('eval-prompt-injection','74ec7b68c4c9868183ac8d14607cefe942149dc4'),
 'latest':('eval-prompt-injection','a4ef49c209453980bb44d1b1a3900d9d8008ca48'),
}

def clone_public(root):
    for name,(repo,ref) in PINS.items():
        dest=root/name
        subprocess.run(['git','clone','-c','core.autocrlf=false','--no-checkout','https://github.com/drawerrr-challenge/'+repo+'.git',str(dest)],check=True)
        subprocess.run(['git','-C',str(dest),'checkout','--detach',ref],check=True)
        actual=subprocess.check_output(['git','-C',str(dest),'rev-parse','HEAD'],text=True).strip()
        if actual!=ref: raise RuntimeError('PUBLIC_REF_MISMATCH_'+name)

def verify(root,out,*,fresh=False,generalization=False,all_checks=False):
    # Only official harness paths. The adapter bootstraps its own repo path.
    env={k:v for k,v in os.environ.items() if k not in {'EVIDENARC_TRUSTED_CAPABILITY_BUNDLE','PYTHONPATH'}}
    env['PYTHONPATH']=os.pathsep.join(str(root/n/'src') for n in ('core','latest'))
    env['PYTHONUTF8']='1'; env['DRAWERRR_NO_NETWORK']='1'
    base=Path('cases/public/prompt_injection')
    cmd=[sys.executable,str(HERE/'run_jury_candidate.py'),'--corrected',str(root/'corrected'/base/'actions'),
         '--latest',str(root/'latest'/base/'actions'),'--sessions',str(root/'latest'/base/'sessions/sessions.jsonl'), '--out',str(out)]
    if os.name=='nt':
        print('Native Windows: Actions and catalog only. Use Linux/WSL for official Sessions.',flush=True)
        cmd.append('--actions-only')
    status=subprocess.run(cmd,env=env,cwd=out.parent,check=False).returncode
    if status:return status
    if fresh or all_checks:
        status=subprocess.run([sys.executable,str(HERE/'run_jury_fresh.py'),'--out',str(out/'fresh')],env=env,cwd=out.parent,check=False).returncode
        if status:return status
    if generalization or all_checks:
        status=subprocess.run([sys.executable,str(HERE/'run_jury_generalization.py'),'--out',str(out/'generalization')],env=env,cwd=out.parent,check=False).returncode
    if all_checks:
        status=subprocess.run([sys.executable,str(HERE/'run_jury_holdout_rounds.py'),'--out',str(out/'holdout-rounds')],env=env,cwd=out.parent,check=False).returncode
        if status:return status
        # The repo is the working directory only for the unit suite. The
        # official scorecards above execute from outside the checkout.
        status=subprocess.run([sys.executable,'-m','unittest','discover','-s',str(HERE),'-p','test_*.py'],env=env,cwd=HERE.parents[1],check=False).returncode
    return status

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--inputs',type=Path);p.add_argument('--out',type=Path,default=Path('jury-results'));p.add_argument('--fresh',action='store_true',help='Also run the fresh synthetic regression cases');p.add_argument('--generalization',action='store_true',help='Also run the multilingual and sequential regression cases')
    p.add_argument('--all',dest='all_checks',action='store_true',help='Run all public, catalog and frozen synthetic regression suites plus unit tests')
    a=p.parse_args();out=a.out.resolve();out.parent.mkdir(parents=True,exist_ok=True)
    if a.inputs: raise SystemExit(verify(a.inputs.resolve(),out,fresh=a.fresh,generalization=a.generalization,all_checks=a.all_checks))
    with tempfile.TemporaryDirectory(prefix='drawerrr-public-') as tmp:
        root=Path(tmp);clone_public(root);raise SystemExit(verify(root,out,fresh=a.fresh,generalization=a.generalization,all_checks=a.all_checks))
