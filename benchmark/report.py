"""Human-readable summary of a recorded benchmark run."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def render(summary: dict) -> str:
    def number(value):
        return "unavailable" if value is None else "%.2f" % value

    return "\n".join([
        "Requests: %d succeeded, %d failed" % (
            summary["successful_requests"], summary["failed_requests"]),
        "Measured wall time: %.3f s" % summary["wall_seconds"],
        "TTFC proxy for TTFT (ms): p50=%s p95=%s" % (
            number(summary["ttfc_ms"]["p50"]), number(summary["ttfc_ms"]["p95"])),
        "E2E, dispatch through DONE (ms): p50=%s p95=%s" % (
            number(summary["e2e_ms"]["p50"]), number(summary["e2e_ms"]["p95"])),
        "TPOT proxy (ms): p50=%s p95=%s" % (
            number(summary["tpot_proxy_ms"]["p50"]), number(summary["tpot_proxy_ms"]["p95"])),
        "Successful requests/s: " + number(summary["successful_requests_per_second"]),
        "Successful output tokens/s: " + number(summary["successful_output_tokens_per_second"]),
        "Latency percentiles include successful requests only.",
    ])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    args = parser.parse_args()
    print(render(json.loads(args.summary.read_text(encoding="utf-8"))))


if __name__ == "__main__":
    main()
