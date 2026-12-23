"""Local entry point. No background public service or implicit network access."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(prog="evidenarc", description="EVIDENARC local synthetic Security Lab")
    parser.add_argument("command", choices=("lab", "gateway", "api-test", "report", "verify", "dashboard", "agent-demo"))
    if not argv or argv[0] in ("-h", "--help"):
        parser.print_help()
        return
    command, *args = argv
    parser.parse_args([command])
    if command == "lab":
        from .lab import main as run
        run(args)
    elif command == "report":
        p = argparse.ArgumentParser(prog="evidenarc report")
        p.add_argument("path", type=Path)
        report = json.loads(p.parse_args(args).path.read_text(encoding="utf-8"))
        print(json.dumps({key: report.get(key) for key in ("mode", "split", "runtime", "case_count", "metrics", "actual_model_calls")}, indent=2))
    elif command == "dashboard":
        from .dashboard import main as render
        render(args)
    elif command == "verify":
        from .evidence import main as check
        check(args)
    elif command == "agent-demo":
        from .agent_example import demo_main
        demo_main(args)
    else:
        if args:
            parser.error(f"{command} accepts no additional arguments")
        if command == "gateway":
            from .api import main as run
        else:
            from .api_smoke import main as run
        run()


if __name__ == "__main__":
    main()
