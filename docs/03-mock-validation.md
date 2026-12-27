# Mock-backed benchmark validation

Validated locally on Apple Silicon macOS with Python 3.9.6 and HTTPX 0.28.1.
Dependencies are pinned in `requirements.lock`. No model, NVIDIA GPU, vLLM,
or SGLang instance was used in these runs.

## Automated checks

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Result: **19 tests passed**, including the two existing system inventory tests.
Coverage includes byte-fragmented UTF-8 and CRLF, comments/multiline SSE,
role/empty events, missing usage, coalesced output, invalid/incomplete streams,
HTTP errors, deadline expiration during a trickling response, cancellation,
warmup exclusion, concurrency bounds, and artifact persistence.

Loopback socket permission is needed for the integration tests. In an agent
sandbox these may need a networking-enabled test execution context.

## Three synthetic repetitions

Each run used `examples/mock.json`: 12 measured requests, concurrency 3, one
sequential warmup. Mock first-content delay was 30 ms and the interval between
four synthetic content units was 10 ms. Network writes were fragmented.

| Run | Successful / failed | TTFC p50 (ms) | E2E p95 (ms) |
| --- | --- | --- | --- |
| mock-demo | 12 / 0 | 38.48 | 83.21 |
| mock-repeat-02 | 12 / 0 | 37.78 | 81.32 |
| mock-repeat-03 | 12 / 0 | 37.82 | 80.22 |

These timings include local HTTP/event-loop overhead and mock fragmentation.
They verify the tool's operation; they are not LLM serving performance claims
or an optimization result. Exact timings vary by machine and system load.

## Fault runs

| Scenario | Observed behavior |
| --- | --- |
| disconnect, warmup 0 | 12 failures; exit 1; no successful latency population |
| stall, deadline 0.2 s, warmup 0 | 12 timeouts; exit 1 |
| no-usage | 12 successes; token throughput unavailable |
| coalesced | 12 successes; TPOT unavailable despite reported token counts |

Raw manifests, warmup/measurement JSONL, and summaries are retained locally
under `results/` (gitignored). Reproduce with the commands in
[the benchmark guide](02-streaming-benchmark.md).

The added GitHub Actions workflow runs tests and a mock smoke test on Python
3.9 and 3.12 when pushed. That remote workflow has not been executed as part
of this local validation.
