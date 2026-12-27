"""SSE framing, independent of HTTP packet boundaries."""
from __future__ import annotations

from typing import AsyncIterable, AsyncIterator


class StreamError(ValueError):
    pass


async def sse_data(lines: AsyncIterable[str]) -> AsyncIterator[str]:
    """Yield data fields from blank-line-terminated events, per SSE framing.

    HTTPX supplies decoded universal-newline lines, including split UTF-8 input.
    Ignore comments and unknown fields; join repeated data fields with newlines.
    An unterminated event at EOF is discarded, as required by the SSE format.
    """
    data = []
    size = 0
    first = True
    async for line in lines:
        if first:
            line = line.removeprefix("\ufeff")
            first = False
        if line == "":
            if data:
                yield "\n".join(data)
            data, size = [], 0
        elif not line.startswith(":"):
            field, sep, value = line.partition(":")
            if field == "data":
                if sep and value.startswith(" "):
                    value = value[1:]
                size += len(value)
                if size > 1_048_576:
                    raise StreamError("SSE event exceeds 1 MiB character limit")
                data.append(value)
