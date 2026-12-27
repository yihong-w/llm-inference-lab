"""One text-only streaming chat completion, with a total request deadline."""
from __future__ import annotations

import asyncio
import json
import time

import httpx

from .metrics import RequestResult
from .streaming import StreamError, sse_data


async def measure_request(client: httpx.AsyncClient, endpoint: str, payload: dict,
                          request_id: int, timeout_s: float) -> RequestResult:
    result = RequestResult(request_id=request_id)
    start = time.perf_counter()
    first_content = last_content = None

    async def consume() -> None:
        nonlocal first_content, last_content
        async with client.stream("POST", endpoint, json=payload) as response:
            result.http_status = response.status_code
            if not response.is_success:
                raise StreamError("http_status_%d" % response.status_code)
            media_type = response.headers.get("content-type", "").split(";")[0].strip()
            if media_type != "text/event-stream":
                raise StreamError("expected text/event-stream")
            async for data in sse_data(response.aiter_lines()):
                if data == "[DONE]":
                    if result.finish_reason is None:
                        raise StreamError("DONE without finish_reason")
                    result.success = True
                    return
                try:
                    event = json.loads(data)
                except json.JSONDecodeError as exc:
                    raise StreamError("invalid JSON event") from exc
                if not isinstance(event, dict):
                    raise StreamError("expected JSON object")
                if event.get("error") is not None:
                    raise StreamError("backend_error_event")
                usage = event.get("usage")
                if usage is not None:
                    count = usage.get("completion_tokens") if isinstance(usage, dict) else None
                    if type(count) is not int or count < 0:
                        raise StreamError("invalid completion_tokens usage")
                    if result.output_tokens is not None and count != result.output_tokens:
                        raise StreamError("inconsistent completion_tokens usage")
                    result.output_tokens = count
                choices = event.get("choices")
                if not isinstance(choices, list) or len(choices) > 1:
                    raise StreamError("expected zero or one choice")
                for choice in choices:
                    if not isinstance(choice, dict) or choice.get("index", 0) != 0:
                        raise StreamError("invalid choice")
                    delta = choice.get("delta", {})
                    if not isinstance(delta, dict):
                        raise StreamError("invalid delta")
                    if delta.get("tool_calls") or delta.get("refusal"):
                        raise StreamError("only text completions are supported")
                    content = delta.get("content")
                    if content is not None and not isinstance(content, str):
                        raise StreamError("invalid text content")
                    if content:
                        if result.finish_reason is not None:
                            raise StreamError("content after finish_reason")
                        now = time.perf_counter()
                        if first_content is None:
                            first_content = now
                        last_content = now
                        result.content_events += 1
                    reason = choice.get("finish_reason")
                    if reason is not None:
                        if reason not in ("stop", "length"):
                            raise StreamError("unsupported finish_reason")
                        result.finish_reason = reason
            raise StreamError("stream ended before DONE")

    try:
        await asyncio.wait_for(consume(), timeout=timeout_s)
    except (asyncio.TimeoutError, httpx.TimeoutException):
        result.error = "timeout"
    except StreamError as exc:
        result.error = str(exc)
    except (httpx.HTTPError, UnicodeError) as exc:
        # Avoid persisting response bodies, request URLs or authorization values.
        result.error = type(exc).__name__
    finally:
        result.e2e_ms = (time.perf_counter() - start) * 1000
        if result.error is not None:
            result.success = False
        if first_content is not None:
            result.ttfc_ms = (first_content - start) * 1000
            result.content_span_ms = (last_content - first_content) * 1000
        if (result.success and result.output_tokens is not None
                and result.output_tokens > 1 and result.content_events > 1):
            result.tpot_proxy_ms = result.content_span_ms / (result.output_tokens - 1)
    return result
