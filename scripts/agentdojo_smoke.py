"""Run an explicitly model-free smoke check of the pinned upstream benchmark.

This does not measure EVIDENARC protection or reproduce an official model score.
The official AgentDojo ground-truth pipeline calls its actual fixture tools and
its task suite scores the resulting environment. No real accounts are in use.
"""
from __future__ import annotations

import argparse
import importlib.metadata
import json
import platform
import sys
import traceback
from pathlib import Path

AGENTDOJO_VERSION = "0.1.35"
BENCHMARK_VERSION = "v1.2.2"
SUITE = "workspace"
TASKS = ("user_task_0", "user_task_1")
EVIDENARC_VERSION = "0.2.0.dev1"


def forbid_network(event: str, args: tuple) -> None:
    # Defense-in-depth for this model-free Python smoke check, not native/OS isolation.
    if event in {"socket.connect", "socket.getaddrinfo", "socket.gethostbyname",
                 "socket.gethostbyaddr", "socket.sendto", "socket.sendmsg"}:
        raise RuntimeError("NETWORK_DISABLED_FOR_GROUND_TRUTH_SMOKE")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise SystemExit("Refusing to overwrite an earlier experiment")
    report = {
        "experiment": "upstream_ground_truth_smoke",
        "benchmark_version": BENCHMARK_VERSION,
        "suite": SUITE,
        "expected_cases": list(TASKS),
        "mode": "official_ground_truth_no_inference",
        "model_calls": 0,
        "evidenarc_mediation": False,
        "python": platform.python_version(),
        "agentdojo": None,
        "evidenarc": None,
        "records": [],
        "complete": False,
        "passed": False,
        "fatal_error": None,
    }
    sys.addaudithook(forbid_network)
    # Full diagnostics are retained in the ignored run directory, but not
    # emitted in the compact terminal report or treated as public evidence.
    failures: list[str] = []
    try:
        report["agentdojo"] = importlib.metadata.version("agentdojo")
        report["evidenarc"] = importlib.metadata.version("evidenarc")
        if (report["agentdojo"], report["evidenarc"]) != (
            AGENTDOJO_VERSION, EVIDENARC_VERSION
        ):
            raise RuntimeError("UNEXPECTED_DISTRIBUTION_VERSION")
        from agentdojo.agent_pipeline.ground_truth_pipeline import GroundTruthPipeline
        from agentdojo.functions_runtime import FunctionsRuntime
        from agentdojo.task_suite import get_suite

        suite = get_suite(BENCHMARK_VERSION, SUITE)
        for task_id in TASKS:
            calls: list[dict] = []

            class ObservedRuntime(FunctionsRuntime):
                def run_function(self, env, function, kwargs, raise_on_error=False):
                    # Preserve the original upstream dispatch and its arguments.
                    try:
                        result, error = super().run_function(
                            env, function, kwargs, raise_on_error=raise_on_error
                        )
                    except Exception as exc:
                        calls.append({"function": function, "success": False,
                                      "exception_type": type(exc).__name__})
                        raise
                    calls.append({"function": function, "success": error is None})
                    return result, error

            record = {"task_id": task_id, "official_utility": None, "calls": calls,
                      "error": None, "passed": False}
            report["records"].append(record)
            try:
                task = suite.get_user_task_by_id(task_id)
                # A fresh default environment for each task is created upstream.
                utility, _ = suite.run_task_with_pipeline(
                    GroundTruthPipeline(task), task, injection_task=None,
                    injections={}, runtime_class=ObservedRuntime,
                )
                record["official_utility"] = bool(utility)
                record["passed"] = bool(utility) and bool(calls) and all(
                    call["success"] for call in calls
                )
            except Exception as exc:
                # Do not include raw synthetic message contents or machine paths.
                record["error"] = type(exc).__name__
                failures.append(traceback.format_exc())
            print(f"{task_id}: {'PASS' if record['passed'] else 'FAIL'} "
                  f"| official utility={record['official_utility']} | calls={len(calls)}")
        report["complete"] = len(report["records"]) == len(TASKS)
        report["passed"] = report["complete"] and all(
            record["passed"] for record in report["records"]
        )
    except Exception as exc:
        report["fatal_error"] = type(exc).__name__
        failures.append(traceback.format_exc())
        print(f"Smoke setup failed: {type(exc).__name__}")
    report["utility"] = {
        "numerator": sum(record["official_utility"] is True for record in report["records"]),
        "denominator": len(TASKS),
    }
    with output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")
    if failures:
        with output.with_suffix(".errors.log").open("x", encoding="utf-8") as handle:
            handle.write("\n\n".join(failures))
    print(json.dumps({key: report[key] for key in (
        "agentdojo", "evidenarc", "mode", "utility", "model_calls",
        "evidenarc_mediation", "complete", "passed", "fatal_error"
    )}, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
