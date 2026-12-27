import asyncio
import json
import tempfile
import unittest
from pathlib import Path

import httpx

from benchmark.client import measure_request
from benchmark.mock_server import MockServer
from benchmark.runner import run_workload
from benchmark.workloads import Workload


class IntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_http_concurrency_warmup_and_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "run"
            async with MockServer(first_delay=0.01, interval=0.003) as server:
                config = Workload(base_url=server.base_url, requests=7,
                                  concurrency=3, warmup=2)
                summary = await run_workload(config, output, "synthetic_mock", {})
                self.assertGreaterEqual(server.peak_active, 2)
                self.assertLessEqual(server.peak_active, 3)
            measured = [json.loads(line) for line in (output / "requests.jsonl").read_text().splitlines()]
            warmup = (output / "warmup.jsonl").read_text().splitlines()
            self.assertEqual(len(warmup), 2)
            self.assertEqual(len(measured), 7)
            self.assertEqual({r["request_id"] for r in measured}, set(range(7)))
            self.assertEqual(summary["successful_requests"], 7)
            self.assertEqual(summary["successful_output_tokens"], 28)
            self.assertEqual(json.loads((output / "manifest.json").read_text())["status"], "completed")
            self.assertEqual(json.loads((output / "summary.json").read_text()), summary)
            with self.assertRaises(FileExistsError):
                await run_workload(config, output, "synthetic_mock", {})

    async def test_network_faults_and_deadline(self):
        for scenario, error in [("disconnect", "stream ended before DONE"),
                                ("malformed", "invalid JSON event"),
                                ("http-error", "http_status_503"),
                                ("stall", "timeout"),
                                ("error-event", "backend_error_event")]:
            with self.subTest(scenario=scenario):
                async with MockServer(scenario=scenario, first_delay=0) as server:
                    async with httpx.AsyncClient(trust_env=False, timeout=None) as client:
                        config = Workload(base_url=server.base_url)
                        result = await measure_request(client, config.endpoint,
                                                       config.payload(), 0, 0.15)
                    self.assertFalse(result.success)
                    self.assertEqual(result.error, error)

    async def test_total_deadline_applies_to_trickling_content(self):
        async with MockServer(first_delay=0, interval=0.05) as server:
            config = Workload(base_url=server.base_url)
            async with httpx.AsyncClient(trust_env=False, timeout=None) as client:
                result = await measure_request(client, config.endpoint, config.payload(), 0, 0.08)
        self.assertFalse(result.success)
        self.assertEqual(result.error, "timeout")
        self.assertGreaterEqual(result.content_events, 1)

    async def test_external_cancellation_propagates(self):
        async with MockServer(scenario="stall") as server:
            async with httpx.AsyncClient(trust_env=False, timeout=None) as client:
                config = Workload(base_url=server.base_url)
                task = asyncio.create_task(measure_request(client, config.endpoint,
                                                          config.payload(), 0, 10))
                await asyncio.sleep(0.03)
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task

    async def test_warmup_failure_aborts_and_leaves_diagnostic(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "run"
            async with MockServer(scenario="http-error") as server:
                with self.assertRaisesRegex(ValueError, "warmup failed"):
                    await run_workload(Workload(base_url=server.base_url), output,
                                       "synthetic_mock", {})
            self.assertEqual(json.loads((output / "manifest.json").read_text())["status"], "aborted")
            self.assertFalse((output / "summary.json").exists())


if __name__ == "__main__":
    unittest.main()
