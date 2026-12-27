"""Local synthetic text SSE backend; no model or GPU is involved."""
from __future__ import annotations

import argparse
import asyncio
import json
import math
from contextlib import suppress


class MockServer:
    def __init__(self, port: int = 0, first_delay: float = 0.03,
                 interval: float = 0.01, scenario: str = "normal",
                 fragment_bytes: int = 7) -> None:
        for value in (first_delay, interval):
            if not math.isfinite(value) or value < 0:
                raise ValueError("delays must be finite and nonnegative")
        if fragment_bytes < 1:
            raise ValueError("fragment_bytes must be positive")
        if scenario not in SCENARIOS:
            raise ValueError("unknown mock scenario")
        self.port = port
        self.first_delay = first_delay
        self.interval = interval
        self.scenario = scenario
        self.fragment_bytes = fragment_bytes
        self.server = None
        self.tasks = set()
        self.active = 0
        self.peak_active = 0

    @property
    def base_url(self) -> str:
        return "http://127.0.0.1:%d/v1" % self.port

    async def __aenter__(self):
        self.server = await asyncio.start_server(self._handle, "127.0.0.1", self.port)
        self.port = self.server.sockets[0].getsockname()[1]
        return self

    async def __aexit__(self, *args):
        self.server.close()
        await self.server.wait_closed()
        for task in list(self.tasks):
            task.cancel()
        await asyncio.gather(*list(self.tasks), return_exceptions=True)

    async def _write(self, writer, data: bytes) -> None:
        for offset in range(0, len(data), self.fragment_bytes):
            writer.write(data[offset:offset + self.fragment_bytes])
            await writer.drain()
            # Exercise split wire writes, without claiming TCP preserves them.
            await asyncio.sleep(0)

    async def _event(self, writer, value) -> None:
        data = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        await self._write(writer, ("data: " + data + "\r\n\r\n").encode("utf-8"))

    async def _handle(self, reader, writer) -> None:
        task = asyncio.current_task()
        self.tasks.add(task)
        self.active += 1
        self.peak_active = max(self.peak_active, self.active)
        try:
            header = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 5)
            lines = header.decode("ascii").split("\r\n")
            method, path, _ = lines[0].split()
            if method != "POST" or path != "/v1/chat/completions":
                writer.write(b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                await writer.drain()
                return
            headers = dict(line.lower().split(":", 1) for line in lines[1:] if ":" in line)
            length = int(headers.get("content-length", "0"))
            if not 0 < length <= 1_048_576:
                return
            body = await asyncio.wait_for(reader.readexactly(length), 5)
            payload = json.loads(body)
            token_count = min(int(payload.get("max_tokens", 4)), 4)
            if token_count < 1:
                return
            if self.scenario == "http-error":
                writer.write(b"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                await writer.drain()
                return
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-cache\r\nConnection: close\r\n\r\n")
            await writer.drain()
            await self._write(writer, b": heartbeat\r\n\r\n")
            await self._event(writer, {"choices": [{"index": 0, "delta": {"role": "assistant", "content": ""}, "finish_reason": None}]})
            if self.scenario == "stall":
                # Wait for the client deadline to close its connection.
                await reader.read()
                return
            await asyncio.sleep(self.first_delay)
            if self.scenario == "malformed":
                await self._event(writer, "{invalid-json")
                return
            if self.scenario == "error-event":
                await self._event(writer, {"error": {"message": "synthetic failure"}})
                return
            pieces = ["Prefill", " processes", " 输入", "; decode generates."][:token_count]
            if self.scenario == "coalesced":
                pieces = ["".join(pieces)]
            for i, piece in enumerate(pieces):
                if i:
                    await asyncio.sleep(self.interval)
                await self._event(writer, {"choices": [{"index": 0, "delta": {"content": piece}, "finish_reason": None}]})
                if self.scenario == "disconnect":
                    return
            await self._event(writer, {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
            if self.scenario != "no-usage":
                await self._event(writer, {"choices": [], "usage": {"completion_tokens": token_count}})
            await self._event(writer, "[DONE]")
        except (ConnectionError, asyncio.TimeoutError, asyncio.IncompleteReadError,
                asyncio.LimitOverrunError, ValueError, UnicodeError):
            pass
        finally:
            writer.close()
            with suppress(ConnectionError):
                await writer.wait_closed()
            self.active -= 1
            self.tasks.discard(task)


SCENARIOS = ("normal", "disconnect", "malformed", "http-error", "stall",
             "error-event", "no-usage", "coalesced")


async def serve(args) -> None:
    async with MockServer(args.port, args.first_delay_ms / 1000,
                          args.interval_ms / 1000, args.scenario) as server:
        print("Synthetic mock backend: " + server.base_url, flush=True)
        await asyncio.Future()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--first-delay-ms", type=float, default=30)
    parser.add_argument("--interval-ms", type=float, default=10)
    parser.add_argument("--scenario", choices=SCENARIOS, default="normal")
    try:
        asyncio.run(serve(parser.parse_args()))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
