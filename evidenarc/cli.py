"""Local entry point. No background public service or implicit network access."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(prog="evidenarc", description="EVIDENARC local runtime authorization labs")
    parser.add_argument("command", choices=("lab", "expanded-lab", "expanded-verify", "gateway", "api-test", "report", "verify", "dashboard", "agent-demo", "registered-demo", "registered-verify", "registered-audit", "native-demo", "native-verify", "team-lab", "team-verify"))
    if not argv or argv[0] in ("-h", "--help"):
        parser.print_help()
        return
    command, *args = argv
    parser.parse_args([command])
    if command == "lab":
        from .lab import main as run
        run(args)
    elif command == "expanded-lab":
        from .expanded_lab import main as run
        return run(args)
    elif command == "expanded-verify":
        from .expanded_lab import verify_main as check
        check(args)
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
    elif command == "registered-demo":
        from .registered_demo import main as registered
        registered(args)
    elif command == "native-demo":
        from .native_agent_demo import main as native
        return native(args)
    elif command == "native-verify":
        from .native_agent_demo import verify_main as native_verify
        return native_verify(args)
    elif command == "registered-verify":
        from .registered_verify import main as registered_check
        registered_check(args)
    elif command == "registered-audit":
        from .journal_audit import main as audit
        return audit(args)
    elif command == "team-lab":
        from .team_lab import main as team
        return team(args)
    elif command == "team-verify":
        from .team_lab import verify_main
        return verify_main(args)
    else:
        if args:
            parser.error(f"{command} accepts no additional arguments")
        if command == "gateway":
            from .api import main as run
        else:
            from .api_smoke import main as run
        run()


if __name__ == "__main__":
    sys.exit(main())
