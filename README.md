# LLM Inference Lab

A reproducible, systems-focused laboratory for understanding and measuring high-performance large-language-model inference.

## Objectives

- Trace the full request lifecycle: tokenization, prefill, decode, KV-cache management, scheduling, attention kernels, sampling, and response streaming.
- Compare serving backends under **controlled conditions** (same model, dataset, generation parameters, and hardware).
- Measure time to first token (TTFT), time per output token (TPOT), end-to-end latency, generated tokens/sec, and request throughput.
- Profile and optimize real bottlenecks. Document every performance claim with an experiment configuration and reproducible raw results.
- Contribute meaningful fixes and performance work to upstream inference engines (vLLM, SGLang, FlashInfer).

## Milestones

| Milestone | Deliverable | Status |
| --- | --- | --- |
| M0 | Hardware/system inventory and reproducible experiment setup | In progress |
| M1 | Minimal autoregressive decode and KV-cache study on Mac | Planned |
| M2 | Streaming benchmark client with JSONL results, TTFT/TPOT metrics | Mock-backed implementation; real backend validation pending |
| M3 | vLLM/SGLang on NVIDIA GPU with controlled comparisons | Planned |
| M4 | Scheduling/continuous batching and KV-cache experiments | Planned |
| M5 | GPU profiling and one documented optimization | Planned |
| M6 | Upstream issue + reviewed open-source PR | Planned |

## Getting started

### Run the streaming benchmark locally

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m benchmark.runner --mock --config examples/mock.json --output results/mock-demo
.venv/bin/python -m benchmark.report results/mock-demo/summary.json
```

The demo starts and stops its own loopback SSE server. It needs no model, GPU,
or API key. Use a new output directory for each run. These are **synthetic**
measurements of the benchmark plumbing, not GPU/model performance numbers.

See [the benchmark guide](docs/02-streaming-benchmark.md) for the metric contract,
fault scenarios, external serving commands, and how this fits AI infrastructure.
See [local validation results](docs/03-mock-validation.md) for tests and three
synthetic repetitions.

### Collect hardware information

**Start with [`docs/01-hardware-setup.md`](docs/01-hardware-setup.md).** It contains the first commands for both an NVIDIA GPU machine and a 64 GB Apple Silicon Mac. Do not publish credentials, host IPs, or model access tokens in experiment logs.

Run the small, dependency-free hardware inventory tool:

```bash
python3 scripts/system_info.py --output results/system-info.json
```

Raw result files in `results/` are ignored by Git; commit curated, anonymized experiment summaries instead.

## Principles

1. Prefer evidence and comprehension over boilerplate demos.
2. Never claim an optimization without profiling and a documented baseline.
3. Use pull requests for each milestone and record what changed, why, and how it was tested.
4. Track software versions, model revision, precision, prompt/output lengths, concurrency, warm-up, and hardware with every benchmark.

## Scope

This is an educational research/engineering project, not an independently validated inference engine or benchmark leaderboard. Hardware results will be measured on the machines themselves; the repository does not imply tests were run on the owner's devices.
