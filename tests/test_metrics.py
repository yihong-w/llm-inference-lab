import unittest

from benchmark.metrics import RequestResult, percentile, summarize
from benchmark.workloads import Workload


class MetricsTests(unittest.TestCase):
    def test_percentile_contract(self):
        self.assertIsNone(percentile([], 0.95))
        self.assertEqual(percentile([10], 0.95), 10)
        self.assertEqual(percentile([10, 30], 0.5), 20)
        self.assertEqual(percentile([10, 30], 0.95), 29)

    def test_failure_time_in_denominator_but_not_success_population(self):
        results = [RequestResult(0, success=True, e2e_ms=10, ttfc_ms=5, output_tokens=4),
                   RequestResult(1, success=True, e2e_ms=30, ttfc_ms=15, output_tokens=6),
                   RequestResult(2, success=False, e2e_ms=900, output_tokens=100)]
        summary = summarize(results, 2)
        self.assertEqual(summary["successful_requests_per_second"], 1)
        self.assertEqual(summary["successful_output_tokens_per_second"], 5)
        self.assertEqual(summary["e2e_ms"]["p50"], 20)
        self.assertEqual(summary["failed_requests"], 1)

    def test_partial_usage_makes_run_token_throughput_unavailable(self):
        results = [RequestResult(0, success=True, output_tokens=4),
                   RequestResult(1, success=True)]
        summary = summarize(results, 1)
        self.assertIsNone(summary["successful_output_tokens_per_second"])
        self.assertEqual(summary["successful_requests_with_token_counts"], 1)

    def test_all_failures_have_no_success_latency_or_token_rate(self):
        summary = summarize([RequestResult(0, error="timeout")], 1)
        self.assertIsNone(summary["ttfc_ms"]["p95"])
        self.assertIsNone(summary["successful_output_tokens_per_second"])
        self.assertEqual(summary["successful_requests_per_second"], 0)

    def test_invalid_configuration_fails_before_run(self):
        cases = [{"concurrency": 0}, {"requests": True}, {"warmup": -1},
                 {"timeout_s": float("nan")}, {"timeout_s": 0},
                 {"base_url": "http://user:secret@localhost/v1"},
                 {"base_url": "http://localhost/v1?api_key=secret"},
                 {"model": ""}, {"prompt": None}]
        for config in cases:
            with self.subTest(config=config), self.assertRaises(ValueError):
                Workload(**config)


if __name__ == "__main__":
    unittest.main()
