#!/usr/bin/env python3
"""Run repeatable command benchmarks and emit JSON metrics."""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import time

try:
    import resource
except ImportError:
    resource = None  # type: ignore[assignment]


def parse_arguments(arguments: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Benchmark a CodexOS, Docker, or Ubuntu command"
    )
    parser.add_argument("--name", required=True)
    parser.add_argument("--iterations", type=int, default=5)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    return parser.parse_args(arguments)


def run_once(command: list[str]) -> dict[str, object]:
    started = time.perf_counter()
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        check=False,
    )
    elapsed_ms = (time.perf_counter() - started) * 1000
    rss_kb = 0
    if resource is not None:
        rss_kb = int(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)

    parsed_output: dict[str, object] = {}
    try:
        parsed = json.loads(completed.stdout)
        if isinstance(parsed, dict):
            parsed_output = parsed
    except json.JSONDecodeError:
        pass

    return {
        "wall_ms": round(elapsed_ms, 3),
        "exit_code": completed.returncode,
        "peak_rss_kb": rss_kb,
        "command_output": parsed_output,
    }


def main(arguments: list[str] | None = None) -> int:
    args = parse_arguments(sys.argv[1:] if arguments is None else arguments)
    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        print("benchmark: command is required after --", file=sys.stderr)
        return 2
    if args.iterations < 1:
        print("benchmark: iterations must be >= 1", file=sys.stderr)
        return 2

    samples = [run_once(command) for _ in range(args.iterations)]
    failures = [sample for sample in samples if sample["exit_code"] != 0]
    wall_values = [float(sample["wall_ms"]) for sample in samples]
    rss_values = [int(sample["peak_rss_kb"]) for sample in samples]
    result = {
        "name": args.name,
        "iterations": args.iterations,
        "command": command,
        "wall_ms_mean": round(statistics.mean(wall_values), 3),
        "wall_ms_min": round(min(wall_values), 3),
        "wall_ms_max": round(max(wall_values), 3),
        "peak_rss_kb": max(rss_values),
        "failures": len(failures),
        "samples": samples,
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(
            f"{args.name}: mean={result['wall_ms_mean']} ms "
            f"min={result['wall_ms_min']} ms "
            f"max={result['wall_ms_max']} ms "
            f"failures={result['failures']}"
        )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
