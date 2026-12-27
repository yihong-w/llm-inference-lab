import asyncio
import json
import unittest

import httpx

from benchmark.client import measure_request
from benchmark.streaming import sse_data


async def lines(values):
    for value in values:
        yield value


class FragmentedBytes(httpx.AsyncByteStream):
    def __init__(self, body):
        self.body = body

    async def __aiter__(self):
        for byte in self.body:
            yield bytes([byte])


def event(value):
    return "data: " + (value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)) + "\r\n\r\n"


def choice(content=None, finish=None):
    return {"choices": [{"index": 0, "delta": {"content": content}, "finish_reason": finish}]}


class StreamingTests(unittest.IsolatedAsyncioTestCase):
    async def measure(self, body, status=200, content_type="text/event-stream"):
        async def handler(request):
            self.assertTrue(json.loads(request.content)["stream"])
            return httpx.Response(status, headers={"content-type": content_type},
                                  stream=FragmentedBytes(body.encode("utf-8")))

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await measure_request(client, "http://mock/v1/chat/completions",
                                         {"stream": True}, 0, 1)

    async def test_sse_comments_bom_multiline_and_unterminated_eof(self):
        source = ["\ufeff: heartbeat", "", "event: message", "data: first", "data: second",
                  "", "data", "", "data: discarded"]
        self.assertEqual([data async for data in sse_data(lines(source))],
                         ["first\nsecond", ""])

    async def test_every_byte_fragmented_utf8_crlf_and_usage(self):
        body = ": heartbeat\r\n\r\n" + event(choice(""))
        body += event(choice("你")) + event(choice("好")) + event(choice(finish="stop"))
        body += event({"choices": [], "usage": {"completion_tokens": 7}}) + event("[DONE]")
        result = await self.measure(body)
        self.assertTrue(result.success)
        self.assertEqual(result.content_events, 2)
        self.assertEqual(result.output_tokens, 7)
        self.assertIsNotNone(result.ttfc_ms)
        self.assertIsNotNone(result.tpot_proxy_ms)

    async def test_missing_usage_never_counts_events_as_tokens(self):
        result = await self.measure(event(choice("text")) + event(choice(finish="stop")) + event("[DONE]"))
        self.assertTrue(result.success)
        self.assertIsNone(result.output_tokens)
        self.assertIsNone(result.tpot_proxy_ms)

    async def test_coalesced_tokens_have_no_tpot(self):
        body = event(choice("many tokens")) + event(choice(finish="length"))
        body += event({"choices": [], "usage": {"completion_tokens": 9}}) + event("[DONE]")
        result = await self.measure(body)
        self.assertTrue(result.success)
        self.assertIsNone(result.tpot_proxy_ms)

    async def test_invalid_and_incomplete_streams_fail(self):
        cases = [
            (event(choice("partial")), "stream ended before DONE"),
            (event("[DONE]"), "DONE without finish_reason"),
            (event("{broken"), "invalid JSON event"),
            (event({"error": {"message": "private backend details"}}), "backend_error_event"),
            (event([]), "expected JSON object"),
            (event({"choices": "bad"}), "expected zero or one choice"),
            (event({"choices": [None]}), "invalid choice"),
            (event({"choices": [], "usage": {"completion_tokens": True}}), "invalid completion_tokens usage"),
            (event(choice(finish="stop")) + event(choice("late")), "content after finish_reason"),
            (event(choice(finish="stop")) + "data: [DONE]", "stream ended before DONE"),
        ]
        for body, error in cases:
            with self.subTest(error=error):
                result = await self.measure(body)
                self.assertFalse(result.success)
                self.assertEqual(result.error, error)

    async def test_http_error_and_wrong_content_type(self):
        result = await self.measure("secret body", status=503)
        self.assertEqual(result.error, "http_status_503")
        result = await self.measure("{}", content_type="application/json")
        self.assertEqual(result.error, "expected text/event-stream")

    async def test_role_and_empty_content_do_not_start_clock(self):
        class DelayedStream(httpx.AsyncByteStream):
            async def __aiter__(self):
                yield event(choice("")).encode()
                await asyncio.sleep(0.04)
                yield event(choice("hello")).encode()
                yield event(choice(finish="stop")).encode()
                yield event("[DONE]").encode()

        async def handler(request):
            return httpx.Response(200, headers={"content-type": "text/event-stream"},
                                  stream=DelayedStream())

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            result = await measure_request(client, "http://mock", {}, 0, 1)
        self.assertTrue(result.success)
        self.assertGreaterEqual(result.ttfc_ms, 30)
        self.assertEqual(result.content_events, 1)


if __name__ == "__main__":
    unittest.main()
