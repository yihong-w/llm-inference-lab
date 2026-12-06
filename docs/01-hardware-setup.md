# Day 1 — Hardware inventory and first local model

## 1. Clone the project

```bash
git clone https://github.com/yihong-w/llm-inference-lab.git
cd llm-inference-lab
git fetch origin
git switch milestone/00-hardware-setup
```

## 2. On the RTX PRO 6000 machine (Linux recommended)

Run these commands **on the machine containing the NVIDIA GPU**, not on the Mac unless connected through SSH.

```bash
uname -a
nvidia-smi
nvidia-smi --query-gpu=name,memory.total,driver_version,compute_cap,power.limit --format=csv
python3 --version
which python3
nvcc --version || true
docker --version || true
python3 scripts/system_info.py --output results/gpu-system-info.json
```

Do not install a new NVIDIA driver or CUDA toolkit yet. First inspect the outputs. The RTX PRO 6000 Blackwell is an SM120 GPU: framework wheels compiled only for older architectures may not work. Current vLLM GPU setup instructions: https://docs.vllm.ai/en/latest/getting_started/installation/gpu/ . We will choose a compatible vLLM/PyTorch/container version **after** examining the driver and OS. Blackwell compatibility must not be assumed from package installation succeeding.

## 3. On the 64 GB Mac (Apple Silicon required for MLX)

```bash
uname -m
sw_vers
sysctl -n hw.memsize
python3 --version
python3 scripts/system_info.py --output results/mac-system-info.json
```

If `uname -m` reports `arm64`, create a clean virtual environment and install MLX LM:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install mlx-lm
python -m pip freeze > results/mac-pip-freeze.txt
python -m mlx_lm.generate --help
```

If the final command does not work in your installed version, try `mlx_lm.generate --help` (entry point syntax can vary). For a first small local model:

```bash
mlx_lm.generate --model mlx-community/Qwen2.5-1.5B-Instruct-4bit --prompt "Explain the difference between prefill and decode in LLM inference." --max-tokens 128
```

The model is downloaded from Hugging Face on first run. If a model identifier is unavailable, choose a current small MLX-compatible instruct model from https://huggingface.co/mlx-community and record its exact revision. MLX LM docs: https://github.com/ml-explore/mlx-lm . This command is an **inference smoke test**, not a throughput benchmark.

## 4. Verify inventory script

```bash
python3 -m unittest discover -s tests -v
```

## 5. Deliverables

- Share the **sanitized** `nvidia-smi`, OS, and `nvcc` output from the GPU machine (omit hostname/user/IP if desired).
- Share `uname -m`, `sw_vers`, and Python version from the Mac.
- Confirm the MLX first-generation command succeeds and note the observed generation speed.
- Do not commit raw machine inventory or secrets. The `results/` folder is gitignored.

## Next

We will trace prefill and autoregressive decode in a tiny inference script on the Mac, then start a streaming benchmark harness with comparable input/output workloads for vLLM and SGLang on the RTX PRO 6000.
