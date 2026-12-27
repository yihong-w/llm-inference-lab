"""Explicit client-observed metrics; never infer token counts from chunks."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Optional, Sequence


@dataclass
class RequestResult:
    request_id: int
    success: bool = False
    e2e_ms: float = 0.0
    ttfc_ms: Optional[float] = None
    content_span_ms: Optional[float] = None
    tpot_proxy_ms: Optional[float] = None
    output_tokens: Optional[int] = None
    content_events: int = 0
    finish_reason: Optional[str] = None
    http_status: Optional[int] = None
    error: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


def percentile(values: Sequence[float], p: float) -> Optional[float]:
    """Linear interpolation at (n - 1) * p; null for no samples."""
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * p
    lo, hi = math.floor(position), math.ceil(position)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (position - lo)


def distribution(values: Sequence[float]) -> dict:
    return {"samples": len(values), "p50": percentile(values, 0.50),
            "p95": percentile(values, 0.95)}


def summarize(results: Sequence[RequestResult], wall_seconds: float) -> dict:
    successful = [r for r in results if r.success]
    counted = [r for r in successful if r.output_tokens is not None]
    # A partial token total must not masquerade as whole-run throughput.
    all_counted = bool(successful) and len(counted) == len(successful)
    tokens = sum(r.output_tokens for r in counted) if all_counted else None
    return {
        "requests": len(results),
        "successful_requests": len(successful),
        "failed_requests": len(results) - len(successful),
        "wall_seconds": wall_seconds,
        "successful_requests_per_second": len(successful) / wall_seconds,
        "successful_output_tokens": tokens,
        "successful_requests_with_token_counts": len(counted),
        "successful_output_tokens_per_second": (
            tokens / wall_seconds if tokens is not None else None),
        "e2e_ms": distribution([r.e2e_ms for r in successful]),
        "ttfc_ms": distribution([r.ttfc_ms for r in successful
                                  if r.ttfc_ms is not None]),
        "tpot_proxy_ms": distribution([r.tpot_proxy_ms for r in successful
                                        if r.tpot_proxy_ms is not None]),
        "latency_population": "successful requests only; failures in requests.jsonl",
    }
