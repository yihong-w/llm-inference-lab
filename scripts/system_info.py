"""Create a local, sanitized-by-default machine inventory for reproducibility.

Output is local; paths and results/ are gitignored. Avoid capturing hostnames,
IP addresses, environment variables, tokens or usernames.
"""
from __future__ import annotations

import argparse
import json
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def command_output(args: list[str]) -> str | None:
    if not shutil.which(args[0]):
        return None
    try:
        completed = subprocess.run(
            args, capture_output=True, text=True, timeout=15, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.strip() or None


def collect_inventory() -> dict:
    """Collect hardware/software versions without network or identifiable data."""
    info = {
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "platform": platform.system(),
        "architecture": platform.machine(),
        "python_version": platform.python_version(),
        "nvidia_gpus": None,
        "nvidia_driver": None,
        "cuda_compiler": None,
        "macos_version": None,
    }
    if platform.system() == "Darwin":
        info["macos_version"] = platform.mac_ver()[0]
    if platform.system() in ("Linux", "Windows"):
        info["nvidia_gpus"] = command_output([
            "nvidia-smi", "--query-gpu=name,memory.total,compute_cap",
            "--format=csv,noheader",
        ])
        info["nvidia_driver"] = command_output([
            "nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader",
        ])
    # nvcc is optional: a driver/runtime can exist without a toolkit.
    version = command_output(["nvcc", "--version"])
    if version:
        info["cuda_compiler"] = version.splitlines()[-1]
    return info


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    result = json.dumps(collect_inventory(), indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result, encoding="utf-8")
        print(f"Wrote hardware inventory to {args.output}")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
