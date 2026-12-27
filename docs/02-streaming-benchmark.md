# Streaming benchmark: the measurement layer for InferenceLab

This milestone builds a client that can measure text streaming from an
OpenAI-compatible chat completions endpoint. A local synthetic backend makes
the client testable before connecting a real model server.

## Why this matters for AI infrastructure

An inference platform has to deliver useful responses under latency, throughput,
resource, and reliability constraints. Before changing scheduling, caching, or
admission control, we need a measurement tool whose own behavior we understand.

```mermaid
flowchart LR
    W[Fixed workload] --> C[Async benchmark client]
    C --> M[Mock SSE server today]
    C --> G[Inference gateway later]
    G --> V[vLLM or SGLang on GPU]
    C --> R[Raw request results and summary]
```

| Component | Implementation | AI infrastructure use |
| --- | --- | --- |
| Workload | Fixed prompt, output cap, warmup, request count, bounded concurrency | Reproduce the same offered work across experiments |
| Streaming client | Async HTTP, SSE framing, text deltas, usage, total deadlines | Observe streaming behavior across serving endpoints |
| Mock backend | Controlled delays, fragmented writes, missing usage, disconnects, stalls, errors | Verify the measuring tool and exercise failure paths without GPU costs |
| Metrics | First content, E2E, token timing proxy, success throughput, errors | Establish baselines and expose latency/reliability tradeoffs |
| Artifacts | Manifest, per-request JSONL, summary JSON | Audit results and prepare future regression checks |

## Quick start

From the repository root, using Python 3.9 or newer:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m benchmark.runner --mock --config examples/mock.json --output results/mock-demo
.venv/bin/python -m benchmark.report results/mock-demo/summary.json
```

`requirements.txt` declares the direct dependency; `requirements.lock` pins the
resolved environment. The mock listens only on `127.0.0.1`, on an ephemeral
port for `--mock`. The runner closes it on completion or failure. The standalone
server defaults to port 8000:

```bash
.venv/bin/python -m benchmark.mock_server --port 8000
```

In another terminal:

```bash
.venv/bin/python -m benchmark.runner --config examples/mock.json --output results/standalone-mock
```

Only `--mock` labels a run as `synthetic_mock` automatically. A standalone mock
is reached via the external-backend path; record its identity in metadata.

## Files and responsibilities

- `benchmark/streaming.py`: SSE comments, BOM, multiline data, event boundaries.
- `benchmark/client.py`: HTTP streaming, text-only response validation, usage,
  finish reason, DONE marker, total deadline, request measurements.
- `benchmark/workloads.py`: configuration validation and request payload.
- `benchmark/metrics.py`: request schema, percentiles, throughput aggregation.
- `benchmark/runner.py`: warmup, fixed worker pool, artifacts and provenance.
- `benchmark/report.py`: readable summary from a saved result.
- `benchmark/mock_server.py`: synthetic backend and fault scenarios.

## Measurement contract

All durations use a monotonic client clock. Dispatch starts immediately before
opening the HTTP stream; connection establishment and pool wait are included.
There are no retries. `timeout_s` is a total deadline, including response
headers and the entire stream; trickling data cannot extend it indefinitely.

| Field | Definition and limits |
| --- | --- |
| `ttfc_ms` | Dispatch to first nonempty `delta.content`. Role, heartbeat, and empty text events do not start this clock. This is a client-visible **proxy for TTFT**, not an engine token-generation timestamp. |
| `e2e_ms` | Dispatch through processing `[DONE]` and closing the response, including trailing usage. Failed requests retain elapsed time too. |
| `content_span_ms` | Time from first to last nonempty content delta. |
| `output_tokens` | Server-reported `usage.completion_tokens`. Missing usage is null; never substitute text length or SSE event count. The mock reports synthetic counts, not tokenizer results. |
| `tpot_proxy_ms` | Content span divided by `(output_tokens - 1)` when both token and content-event counts exceed one. A coalesced single-content-event response has null TPOT. This is not a distribution of true per-token intervals; buffering and reasoning-token accounting can distort it. |
| Request throughput | Successful completions divided by measured wall seconds, including time spent on failed requests. |
| Output token throughput | Successful reported output tokens divided by the same wall time. Null if any successful request lacks a count, or if there are no successes. |
| p50/p95 | Successful requests only, using linear interpolation at `(n-1)*p`. Each distribution includes its sample count. Inspect failure counts alongside latency to avoid a misleading survivor-only picture. |

A successful text stream must contain a `stop` or `length` finish reason and
`[DONE]`. HTTP errors, backend error events, malformed JSON, unsupported choices,
tool calls/refusals, and incomplete streams fail explicitly. Partial content
and usage can remain on a failed record, but never enter successful throughput.
Text itself and response bodies are not stored.

Warmup requests are sequential and recorded separately. Their time and results
are excluded from measured latency and throughput. A warmup failure aborts the
run with a diagnostic artifact. During measurement, each worker immediately
starts its next request after completion: this is a **closed-loop** workload.
It does not model a fixed arrival rate, queue wait before dispatch, or prove
overload behavior; an arrival-rate generator is a later milestone.

## Output

Every run requires a new directory and writes:

- `manifest.json`: configuration, UTC timestamp, client Python/HTTPX versions,
  git revision, dirty state, benchmark source hashes, metric definitions,
  optional backend metadata, and run status.
- `warmup.jsonl`: warmup records, excluded from aggregates.
- `requests.jsonl`: one measured request per line, in completion order.
- `summary.json`: aggregate success/failure counts, throughput and percentiles.

Exit codes: 0 for a completed run with no failures, 1 for a completed measured
run with failed requests, 2 for configuration/setup/warmup errors. An aborted
run can have partial JSONL and no summary; check `manifest.status` first.

Raw outputs are gitignored. Configuration records the prompt and base URL, so
review artifacts before publishing. `INFERENCE_API_KEY` is read from the
environment for external requests only and never saved. URLs cannot embed
credentials, query strings, or fragments. TLS verification stays enabled;
environment HTTP proxies are disabled for predictable local behavior.

## Test fault scenarios

```bash
.venv/bin/python -m benchmark.runner --mock --mock-scenario disconnect --warmup 0 --output results/disconnect-demo
.venv/bin/python -m benchmark.runner --mock --mock-scenario stall --timeout-s 0.2 --warmup 0 --output results/timeout-demo
.venv/bin/python -m benchmark.runner --mock --mock-scenario no-usage --output results/no-usage-demo
.venv/bin/python -m benchmark.runner --mock --mock-scenario coalesced --output results/coalesced-demo
```

Disconnect and stall runs deliberately exit 1. Their summaries must show failed
requests. Missing usage must yield unavailable token throughput; a single
coalesced content delta must yield unavailable TPOT. Other scenarios are
`normal`, `malformed`, `http-error`, and `error-event`.

## Connect a real model server next

Point at an already running OpenAI-compatible server. Supply its actual served
model ID, and use the same workload for matched comparisons:

```bash
.venv/bin/python -m benchmark.runner \
  --config examples/mock.json \
  --base-url http://127.0.0.1:8000/v1 \
  --model YOUR_SERVED_MODEL_ID \
  --metadata backend-metadata.json \
  --output results/gpu-baseline-01
```

`backend-metadata.json` is a user-supplied JSON object. Before claiming a GPU
baseline, record model ID/revision, tokenizer revision, precision/quantization,
engine version/git SHA and launch flags, GPU model, driver/CUDA/PyTorch versions,
and cache configuration. Backend metadata is not auto-verified. The actual
input token count is not measured yet; the fixed text prompt is recorded.

Run at least three repetitions for each controlled configuration. Inspect raw
failures and variation. This milestone has been validated against its mock,
not a real vLLM/SGLang deployment. It does not yet collect GPU memory/utilization,
implement a gateway, generate open-loop load, or enforce CI performance thresholds.

The next milestone is a real single-GPU baseline with this same client. After
that, inserting a bounded gateway lets us measure queueing, rejection, deadlines,
and cancellation under load against an established direct-to-backend baseline.
