"""Fresh owner-side install from PyPI; exact immutable dev3 wheel hash."""
from __future__ import annotations
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import traceback
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
EXPECTED="1143608c81d3ce457ebcfa57e568414c8b48e6a8f4d17878984a295a20fab91b"


def command(args, out, name, *, stream=False):
    env=os.environ.copy(); env.pop("PYTHONPATH",None); env.pop("PYTHONHOME",None)
    with (out/(name+".log")).open("w",encoding="utf-8") as f:
        with subprocess.Popen([str(a) for a in args],cwd=out,env=env,stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace") as proc:
            for line in proc.stdout:
                f.write(line); f.flush()
                if stream: print(line,end="",flush=True)
            code=proc.wait()
    (out/(name+"-exit.txt")).write_text(str(code)+"\n",encoding="utf-8")
    if code:
        raise RuntimeError(name.upper()+"_FAILED_OR_INCOMPLETE")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model",choices=("qwen3.5:4b","llama3.2:3b"),default="qwen3.5:4b")
    ap.add_argument("--live",action="store_true",help="Opt in to CPU model inference after replay")
    ap.add_argument("--cpu-threads",choices=(1,2,4),type=int,default=2)
    ap.add_argument("--pause-seconds",choices=range(0,61),type=int,default=10)
    args=ap.parse_args()
    out=ROOT/"artifacts/local"/("helpdesk-pypi-"+uuid4().hex[:12]); out.mkdir(parents=True,exist_ok=False)
    print("Private evidence:",out,flush=True)
    try:
        if sys.version_info[:2]!=(3,12): raise RuntimeError("PYTHON_3_12_REQUIRED")
        print("Creating fresh environment and fetching only the exact PyPI dev3 wheel...",flush=True)
        command([sys.executable,"-m","venv",out/"venv"],out,"venv")
        py=out/"venv"/("Scripts/python.exe" if os.name=="nt" else "bin/python")
        download=out/"download"; download.mkdir()
        pip=[py,"-m","pip","--isolated"]
        index=["--index-url","https://pypi.org/simple","--no-cache-dir","--only-binary=:all:"]
        command([*pip,"download",*index,"--no-deps","--dest",download,"evidenarc==0.2.0.dev3"],out,"download")
        wheel=download/"evidenarc-0.2.0.dev3-py3-none-any.whl"
        actual=hashlib.sha256(wheel.read_bytes()).hexdigest()
        (out/"wheel-sha256.txt").write_text(actual+"\n",encoding="ascii")
        if actual!=EXPECTED: raise RuntimeError("PUBLIC_WHEEL_HASH_MISMATCH")
        print("Installing hash-verified wheel and pinned API dependencies...",flush=True)
        command([*pip,"install",*index,"-r",ROOT/"requirements-api.lock.txt"],out,"dependencies")
        command([*pip,"install","--no-deps",wheel],out,"wheel-install")
        command([py,"-m","pip","check"],out,"pip-check")
        entry=ROOT/"examples/helpdesk/run.py"
        print("Running real HTTP/SQLite application replay with installed SDK...",flush=True)
        command([py,entry,"--require-installed-sdk","--mode","replay","--output",out/"replay"],out,"replay",stream=True)
        if args.live:
            print("Running actual local model against the installed SDK:",args.model,flush=True)
            command([py,entry,"--require-installed-sdk","--mode","live","--model",args.model,
                     "--cpu-threads",args.cpu_threads,"--pause-seconds",args.pause_seconds,"--output",out/"live"],out,"live",stream=True)
        print("PASS: exact public wheel, application state, API boundaries and report verified.",flush=True)
        if not args.live: print("Replay only: no model inference.",flush=True)
        return 0
    except Exception:
        (out/"error.log").write_text(traceback.format_exc(),encoding="utf-8")
        print("FAILED OR INCOMPLETE: inspect private logs; no complete pass claimed.",flush=True)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
