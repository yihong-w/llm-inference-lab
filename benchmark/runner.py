"""Fixed-concurrency closed-loop workload runner; warmup is excluded."""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import time
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import httpx

from .client import measure_request
from .metrics import summarize
from .mock_server import MockServer, SCENARIOS
from .report import render
from .workloads import Workload


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def provenance() -> dict:
    root = Path(__file__).resolve().parent.parent

    def git(*args):
        try:
            return subprocess.check_output(["git", *args], cwd=root, timeout=5,
                                           stderr=subprocess.DEVNULL, text=True).strip()
        except (OSError, subprocess.SubprocessError):
            return None

    status = git("status", "--porcelain")
    return {
        "git_commit": git("rev-parse", "HEAD"),
        "worktree_dirty": status != "" if status is not None else None,
        "source_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in sorted((root / "benchmark").glob("*.py"))},
        "python_version": platform.python_version(),
        "client_platform": platform.system(),
        "httpx_version": importlib.metadata.version("httpx"),
    }


async def run_workload(workload: Workload, output: Path, kind: str,
                       metadata: dict, mock_settings=None) -> dict:
    # Refuse to overwrite evidence from a previous run.
    output.mkdir(parents=True, exist_ok=False)
    manifest = {
        "schema_version": 1,
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "running", "benchmark_kind": kind,
        "workload_mode": "closed_loop_fixed_concurrency",
        "config": workload.to_dict(), "provenance": provenance(),
        "backend_metadata_user_supplied": metadata,
        "mock_settings": mock_settings,
        "metric_contract": {
            "ttfc_ms": "dispatch to first nonempty text delta; proxy for TTFT",
            "e2e_ms": "dispatch to DONE; includes connection/pool wait and trailing usage",
            "tpot_proxy_ms": "first-to-last content span / (completion_tokens - 1); only with >1 content events and tokens",
            "tokens": "server-reported completion_tokens; never SSE event count",
            "throughput": "successful requests or output tokens / measured wall seconds, including failure time",
            "percentiles": "successful requests only; linear interpolation at (n-1)*p",
            "warmup": "sequential; excluded from measured results and wall time",
        },
    }
    write_json(output / "manifest.json", manifest)
    headers = {}
    api_key = os.environ.get("INFERENCE_API_KEY")
    if api_key and kind != "synthetic_mock":
        headers["Authorization"] = "Bearer " + api_key
    try:
        workers_count = min(workload.concurrency, workload.requests)
        limits = httpx.Limits(max_connections=workers_count,
                             max_keepalive_connections=workers_count)
        async with httpx.AsyncClient(headers=headers, limits=limits,
                                    timeout=None, trust_env=False) as client:
            with (output / "warmup.jsonl").open("w", encoding="utf-8") as file:
                for i in range(workload.warmup):
                    result = await measure_request(client, workload.endpoint,
                                                   workload.payload(), i, workload.timeout_s)
                    file.write(json.dumps(result.to_dict()) + "\n")
                    file.flush()
                    if not result.success:
                        raise ValueError("warmup failed: " + result.error)
            results = []
            jobs = iter(range(workload.requests))
            with (output / "requests.jsonl").open("w", encoding="utf-8") as file:
                async def worker():
                    for request_id in jobs:
                        result = await measure_request(client, workload.endpoint,
                                                       workload.payload(), request_id,
                                                       workload.timeout_s)
                        results.append(result)
                        file.write(json.dumps(result.to_dict(), allow_nan=False) + "\n")
                        file.flush()

                start = time.perf_counter()
                await asyncio.gather(*(worker() for _ in range(workers_count)))
                wall_seconds = time.perf_counter() - start
        summary = summarize(results, wall_seconds)
        write_json(output / "summary.json", summary)
        manifest["status"] = "completed"
        manifest["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
        write_json(output / "manifest.json", manifest)
        return summary
    except BaseException:
        manifest["status"] = "aborted"
        write_json(output / "manifest.json", manifest)
        raise


async def execute(args) -> dict:
    config = json.loads(args.config.read_text(encoding="utf-8")) if args.config else {}
    if not isinstance(config, dict):
        raise ValueError("config must be a JSON object")
    for name in ("base_url", "model", "requests", "concurrency", "warmup", "timeout_s"):
        if getattr(args, name) is not None:
            config[name] = getattr(args, name)
    workload = Workload(**config)
    metadata = json.loads(args.metadata.read_text(encoding="utf-8")) if args.metadata else {}
    if not isinstance(metadata, dict):
        raise ValueError("metadata must be a JSON object")
    if args.mock:
        settings = {"first_delay_ms": args.mock_first_delay_ms,
                    "interval_ms": args.mock_interval_ms, "scenario": args.mock_scenario,
                    "synthetic_token_count_max": 4}
        async with MockServer(first_delay=args.mock_first_delay_ms / 1000,
                              interval=args.mock_interval_ms / 1000,
                              scenario=args.mock_scenario) as server:
            return await run_workload(replace(workload, base_url=server.base_url),
                                      args.output, "synthetic_mock", metadata, settings)
    return await run_workload(workload, args.output, "external_backend", metadata)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path)
    parser.add_argument("--metadata", type=Path, help="JSON model/hardware/backend provenance")
    parser.add_argument("--output", type=Path, required=True, help="new run directory")
    parser.add_argument("--mock", action="store_true", help="start an in-process synthetic server")
    parser.add_argument("--mock-scenario", choices=SCENARIOS, default="normal")
    parser.add_argument("--mock-first-delay-ms", type=float, default=30)
    parser.add_argument("--mock-interval-ms", type=float, default=10)
    for flag in ("base-url", "model"):
        parser.add_argument("--" + flag)
    for flag in ("requests", "concurrency", "warmup"):
        parser.add_argument("--" + flag, type=int)
    parser.add_argument("--timeout-s", type=float)
    args = parser.parse_args()
    try:
        summary = asyncio.run(execute(args))
    except (ValueError, TypeError, OSError) as exc:
        parser.exit(2, "benchmark could not complete: %s\n" % exc)
    print("SYNTHETIC MOCK — no model/GPU measurements" if args.mock else "EXTERNAL BACKEND")
    print(render(summary))
    print("Results: " + str(args.output))
    if summary["failed_requests"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
