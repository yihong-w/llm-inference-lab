# ML Systems + Inference Infrastructure Career Roadmap (December 2026)

**Positioning:** production software engineer with measured expertise in LLM serving, performance/reliability engineering, and GPU-aware systems. Primary targets: ML Systems Engineer, AI Platform Engineer, Inference Infrastructure Engineer, and Inference Runtime Dev Productivity. Secondary target: inference runtime performance engineer.

## Evidence from current job descriptions

- [OpenAI Inference Services – Multicloud](https://openai.com/careers/software-engineer-inference-services-multicloud-san-francisco/): distributed systems, latency/throughput, multicloud capacity, networking, observability; direct inference experience valued but not required.
- [OpenAI Developer Productivity – Inference Runtime](https://openai.com/careers/software-engineer-developer-productivity-inference-runtime-san-francisco/): deploy gates, CI, correctness/perf regression testing, rollout safety, reliability and automation; prior inference experience not required.
- [Applied Compute Inference Infrastructure](https://jobs.ashbyhq.com/Applied%20Compute/b249d7cb-758a-4f26-a8f3-b547fbae55f3): GPU placement/autoscaling, capacity management, Kubernetes, backend/distributed systems.
- [Collision AI Inference Engineer](https://jobs.ashbyhq.com/collisionai/f753f3f6-a0ae-438f-86a9-25383778e779): Python/systems-language development, batching, KV-cache and GPU compute/memory bottlenecks.

These are examples, not a measured census of all openings. Revalidate postings before applying.

## Gap analysis (working hypotheses, to validate through exercises)

Scale: 1 = exposure, 3 = can independently build/debug, 5 = deep production expertise.

| Skill | Estimated current | Target | Evidence to create |
|---|---:|---:|---|
| Backend production services | 4 | 5 | Design notes, load tests, failure handling |
| CI/CD, builds, developer infrastructure | 4 | 5 | Automated inference regression gate |
| Performance testing | 3 | 5 | Controlled GPU measurements and profiler captures |
| Linux / Docker / Kubernetes | 2 | 4 | Containerized serving, deployment + metrics |
| Python model-serving stack | 2 | 4 | PyTorch inference walkthrough, typed clients/tests |
| LLM request lifecycle, batching, KV cache | 1 | 4 | Code trace + experiments with vLLM/SGLang |
| GPU profiling, CUDA/Triton | 1 | 3 | One kernel/profile optimization case study |
| Distributed model serving / NCCL | 1 | 3 | Architecture simulation and a feasible multi-process experiment |

Estimates reflect experience discussed to date, not a formal skill assessment.

## 24-week milestone plan (6–8 hours/week baseline)

| Weeks | Milestone | Deliverable | Exit criteria |
|---|---|---|---|
| 1–2 | M0 Environment & learning baseline | Hardware inventory, exact versions, Mac MLX smoke test and GPU-compatible container choice | Commands reproducible, OS/driver validated, no credentials committed |
| 3–4 | M1 Request lifecycle and decoding | Code walkthrough prefill → decode → sampling; small autoregressive implementation on Mac | Demonstrate greedy generation, explain cache behavior; correctness tests |
| 5–7 | M2 Serving + benchmark harness | Streaming OpenAI-compatible benchmark client; workload generator; JSONL metrics and plots | Validate TTFT, inter-token latency, E2E latency with deterministic mock SSE server; controlled request concurrency |
| 8–10 | M3 GPU serving comparison | vLLM and SGLang on RTX PRO 6000; matching model/revision/precision/dataset | Repeatable p50/p95 TTFT, TPOT, output tokens/sec, GPU memory; warmup + ≥3 repetitions; disclose variation |
| 11–13 | M4 Production-like infrastructure | HTTP gateway: concurrency limits, queue, timeouts, cancellation, admission control; Prometheus/Grafana; Docker | Load tests + injected faults and dashboard showing saturation, errors, queue latency |
| 14–16 | M5 Deploy and regression gates | CI checks, quality/perf budget policy, versioned benchmark reports and launch checklist | Regression detector tested on synthetic data; GPU benchmarks optionally in self-hosted/manual job, never assume GitHub-hosted GPU |
| 17–19 | M6 Scheduling/KV experiments | Compare cache reuse, mixed prompt lengths, concurrency, long-context scenarios | Explain throughput vs latency tradeoffs; show config + code-path links and charts |
| 20–22 | M7 GPU bottleneck investigation | torch.profiler/Nsight study, optional Triton microkernel and a controlled optimization | Evidence of bottleneck and before/after profiling, including negative results |
| 23–24 | M8 OSS contribution & interview packaging | Upstream reproducible issue/PR, architecture docs, case studies, resume bullets | Link real submitted PR and verified results; no fabricated performance claims |

*Multi-node distributed inference is stretch work*: a single 96 GB GPU cannot validate tensor-parallel multi-GPU speedup or NCCL across multiple physical GPUs. Study distributed architecture first and rent/access extra GPUs only if worthwhile.

## Hardware split

**Mac (64 GB Apple Silicon, if verified):** MLX local inference, request client, workload generation, unit tests, dashboards, architecture/code reading. Prefer smaller quantized models, do not claim performance equivalence with NVIDIA hardware.

**RTX PRO 6000 Blackwell (96 GB VRAM):** CUDA/PyTorch compatible inference, vLLM/SGLang serving, model/precision variants, GPU memory and compute profiling, load/stress experiments. Confirm driver/compute capability and Blackwell-compatible framework binaries before installation.

## Metrics contract

For every experiment record: date/time, host GPU/VRAM, framework version + git SHA, Python/PyTorch/CUDA, model identifier/revision/precision, input/output token lengths, concurrency/arrival rate, warmup, test length, seeds, streaming mode, prompt mix, quantile method, failure counts.

- **TTFT** = timestamp of first generated token minus request dispatch (specify if first streamed event differs from first token).
- **Inter-token latency / TPOT**: define exact aggregation; output token intervals and per-request aggregate are not interchangeable.
- **E2E latency** = completed response minus dispatch; handle timeouts and errors separately.
- **Throughput** = actual successful generated output tokens per second of wall-clock test duration.
- **Queue latency** + server utilization + GPU memory + failures = necessary for infrastructure evaluation.

No cherry-picking best runs; report median and variation, compare equal workloads, and retain raw results locally.

## Priority order for upstream contributions

1. vLLM / SGLang observability, correctness, reproducible regression tests or scheduler bug fixes.
2. Performance reproduction and benchmark improvements with evidence.
3. GPU/Triton kernel optimization after validating the bottleneck.

## Application positioning

Search titles: ML Systems Engineer, Software Engineer – Inference Infrastructure, AI Platform Engineer, ML Platform Engineer, Model Serving Engineer, Software Engineer – GPU Infrastructure, Inference Reliability, Runtime Developer Productivity.

Build case studies around: (1) serving system saturation/failure handling; (2) inference batching/cache performance; (3) safe deploy/performance regression gate.

Do not label oneself as an inference expert until there is demonstrated technical depth. Begin targeted applications during milestones 3–4; interview and iterate before completing all 24 weeks.
