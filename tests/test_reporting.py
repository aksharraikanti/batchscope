import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from batchscope.model import Config, Request
from batchscope.simulator import simulate_dynamic, simulate_fifo
from batchscope.reporting import summarize, write_report


class ReportingTests(unittest.TestCase):
    def test_exact_aggregate_fixture(self):
        rows = [Request('a', 0, 2, 0, 6), Request('b', 1, 1, 0, 5), Request('c', 10, 1, 0)]
        cfg = Config(max_requests=2, max_wait=2, max_padded_tokens=8)
        metrics = summarize(simulate_dynamic(rows, cfg), rows, cfg)
        self.assertEqual(metrics, {
            'request_count': 3, 'batch_count': 2, 'latency_p50': 6,
            'latency_p95': 7, 'latency_p99': 7, 'queue_time_total': 3,
            'deadline_count': 2, 'deadline_misses': 2, 'makespan': 15,
            'throughput': 3 / 15, 'worker_busy_ticks': 9,
            'padded_tokens': 5, 'actual_tokens': 4, 'padding_waste_tokens': 1,
            'padding_waste_fraction': 1 / 5, 'request_capacity_utilization': 3 / 4,
            'token_capacity_utilization': 5 / 16})

    def test_nearest_rank_and_empty_zero_rules(self):
        cfg = Config(max_wait=0, overhead=0, prompt_cost=0, decode_cost=1)
        rows = [Request('x', 3, 1, 0, 3)]
        metrics = summarize(simulate_fifo(rows, cfg), rows, cfg)
        self.assertEqual(metrics['latency_p99'], 0)
        self.assertEqual(metrics['deadline_misses'], 0)
        self.assertIsNone(metrics['throughput'])
        empty = summarize(simulate_fifo([], cfg), [], cfg)
        for name in ('latency_p50', 'latency_p95', 'latency_p99', 'throughput',
                     'padding_waste_fraction', 'request_capacity_utilization',
                     'token_capacity_utilization'):
            self.assertIsNone(empty[name])
        # n=20 puts p95 at rank 19, not the maximum or interpolated value.
        rows = [Request(str(i), 0, 1, 0) for i in range(20)]
        metrics = summarize(simulate_fifo(rows, Config()), rows, Config())
        self.assertEqual((metrics['latency_p50'], metrics['latency_p95'], metrics['latency_p99']),
                         (30, 57, 60))

    def test_atomic_success_and_errors_preserve_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'report.json'
            path.write_text('old')
            for target in ('os.fsync', 'os.replace'):
                with patch('batchscope.reporting.' + target, side_effect=OSError('injected')):
                    with self.assertRaises(OSError):
                        write_report(path, {'complete': True})
                self.assertEqual(path.read_text(), 'old')
                self.assertEqual(list(Path(directory).iterdir()), [path])
            with self.assertRaises(ValueError):
                write_report(path, {'bad': float('nan')})
            self.assertEqual(path.read_text(), 'old')
            write_report(path, {'complete': True})
            self.assertEqual(json.loads(path.read_text()), {'complete': True})
            self.assertEqual(list(Path(directory).iterdir()), [path])
            with self.assertRaises(OSError):
                write_report(Path(directory) / 'missing' / 'report.json', {})
