"""Validated fixed-prompt, closed-loop workload configuration."""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Workload:
    base_url: str = "http://127.0.0.1:8000/v1"
    model: str = "mock-model"
    prompt: str = "Explain prefill and decode in two sentences."
    requests: int = 12
    concurrency: int = 3
    warmup: int = 1
    max_tokens: int = 32
    timeout_s: float = 10.0
    temperature: float = 0.0

    def __post_init__(self) -> None:
        for name in ("requests", "concurrency", "max_tokens"):
            value = getattr(self, name)
            if type(value) is not int or value < 1:
                raise ValueError(name + " must be a positive integer")
        if type(self.warmup) is not int or self.warmup < 0:
            raise ValueError("warmup must be a nonnegative integer")
        for name in ("timeout_s", "temperature"):
            value = getattr(self, name)
            if (type(value) not in (float, int) or not math.isfinite(value)
                    or value < 0 or (name == "timeout_s" and value == 0)):
                raise ValueError(name + " must be finite and in range")
        if not isinstance(self.model, str) or not self.model.strip():
            raise ValueError("model must be a nonempty string")
        if not isinstance(self.prompt, str) or not self.prompt.strip():
            raise ValueError("prompt must be a nonempty string")
        if not isinstance(self.base_url, str):
            raise ValueError("base_url must be a string")
        url = urlsplit(self.base_url)
        if (url.scheme not in ("http", "https") or not url.hostname
                or url.username or url.password or url.query or url.fragment):
            raise ValueError("base_url must be HTTP(S) without credentials/query/fragment")

    @property
    def endpoint(self) -> str:
        return self.base_url.rstrip("/") + "/chat/completions"

    def payload(self) -> dict:
        return {"model": self.model, "messages": [{"role": "user", "content": self.prompt}],
                "stream": True, "stream_options": {"include_usage": True},
                "max_tokens": self.max_tokens, "temperature": self.temperature, "n": 1}

    def to_dict(self) -> dict:
        return asdict(self)
