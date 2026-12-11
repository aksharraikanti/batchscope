import random
import unittest
from unittest.mock import patch

from batchscope.model import Config, Request
from batchscope.simulator import simulate_dynamic


def reference(requests, config):
    """Deliberately slow tick-by-tick oracle for tiny traces.

    Rebuild the available FIFO prefix every tick; calculate capacity and cost
    independently instead of calling the production model's batch helpers.
    """
    pending = sorted(requests, key=lambda r: r.arrival)
    result = []
    now = 0
    while pending:
        available = [r for r in pending if r.arrival <= now]
        prefix = []
        for r in available:
            trial = prefix + [r]
            tokens = len(trial) * (max(x.prompt_tokens for x in trial) +
                                   max(x.output_tokens for x in trial))
            if len(trial) > config.max_requests or tokens > config.max_padded_tokens:
                break
            prefix = trial
        ready = prefix and (len(prefix) == config.max_requests or
                            len(prefix) < len(available) or
                            now - prefix[0].arrival >= config.max_wait)
        if not ready:
            now += 1
            continue
        end = (now + config.overhead +
               config.prompt_cost * len(prefix) * max(r.prompt_tokens for r in prefix) +
               config.decode_cost * len(prefix) * max(r.output_tokens for r in prefix))
        result.append(([r.id for r in prefix], now, end))
        pending = pending[len(prefix):]
        now = end
    return result


class DynamicTests(unittest.TestCase):
    def timeline(self, requests, config):
        return [(b['request_ids'], b['start'], b['finish'])
                for b in simulate_dynamic(requests, config)['batches']]

    def test_capacity_arrivals_and_final_partial(self):
        requests = [Request('late', 30, 1, 0), Request('a', 0, 1, 0),
                    Request('b', 3, 1, 0), Request('c', 3, 1, 0)]
        self.assertEqual(self.timeline(requests, Config(max_requests=2, max_wait=5)),
                         [(['a', 'b'], 3, 7), (['c'], 8, 11), (['late'], 35, 38)])

    def test_padding_block_does_not_skip_head(self):
        requests = [Request('a', 0, 4, 1), Request('b', 0, 1, 4),
                    Request('c', 0, 1, 0)]
        report = simulate_dynamic(requests, Config(max_padded_tokens=10, max_wait=5))
        self.assertEqual([(b['request_ids'], b['padded_tokens']) for b in report['batches']],
                         [(['a'], 5), (['b', 'c'], 10)])
        self.assertEqual([b['start'] for b in report['batches']], [0, 8])

    def test_arrivals_at_expiry_and_worker_completion_are_admitted(self):
        self.assertEqual(self.timeline([Request('a', 0, 1, 0), Request('b', 5, 1, 0)],
                                       Config(max_requests=2, max_wait=5)),
                         [(['a', 'b'], 5, 9)])
        requests = [Request('a', 0, 1, 0), Request('b', 3, 1, 0), Request('c', 4, 1, 0)]
        self.assertEqual(self.timeline(requests, Config(max_requests=1, max_wait=0)),
                         [(['a'], 0, 3), (['b'], 3, 6), (['c'], 6, 9)])

    def test_busy_worker_overdue_wait_and_deadlines(self):
        report = simulate_dynamic([Request('a', 0, 10, 0), Request('b', 1, 1, 0, 15),
                                   Request('c', 1, 1, 0, 14)],
                                  Config(max_requests=2, max_padded_tokens=10, max_wait=2))
        self.assertEqual([(r['id'], r['start'], r['finish'], r['deadline_missed'])
                          for r in report['requests']],
                         [('a', 1, 13, False), ('b', 13, 17, True), ('c', 13, 17, True)])

    def test_exact_deadline_zero_wait_zero_duration_and_large_gap(self):
        cfg = Config(max_requests=2, max_wait=0, overhead=0, prompt_cost=0, decode_cost=1)
        rows = simulate_dynamic([Request('a', 10**12, 1, 0, 10**12),
                                 Request('b', 10**12, 1, 0)], cfg)['requests']
        self.assertEqual([r['finish'] for r in rows], [10**12, 10**12])
        self.assertFalse(rows[0]['deadline_missed'])
        self.assertEqual([r['id'] for r in rows], ['a', 'b'])

    def test_library_validation_and_empty(self):
        self.assertEqual(simulate_dynamic([])['batches'], [])
        for rows in ([object()], [Request('a', 0, 1, 0)] * 2,
                     [Request('a', 0, 11, 0)]):
            with self.assertRaises(ValueError):
                simulate_dynamic(rows, Config(max_padded_tokens=10))
        with patch('batchscope.simulator.MAX_REQUESTS', 1):
            with self.assertRaises(ValueError):
                simulate_dynamic([Request('a', 0, 1, 0), Request('b', 0, 1, 0)])

    def test_seeded_reference_and_invariants(self):
        rng = random.Random(439)
        for case in range(300):
            requests = [Request(str(i), rng.randrange(15), rng.randrange(1, 5),
                                rng.randrange(4), rng.randrange(30))
                        for i in range(rng.randrange(13))]
            rng.shuffle(requests)
            cfg = Config(max_requests=rng.randrange(1, 5), max_padded_tokens=rng.randrange(7, 25),
                         max_wait=rng.randrange(6), overhead=rng.randrange(3),
                         prompt_cost=rng.randrange(3), decode_cost=1)
            with self.subTest(case=case):
                report = simulate_dynamic(requests, cfg)
                self.assertEqual(self.timeline(requests, cfg), reference(requests, cfg))
                self.assertEqual([r['id'] for r in report['requests']],
                                 [r.id for r in sorted(requests, key=lambda r: r.arrival)])
                previous = 0
                for b in report['batches']:
                    self.assertGreaterEqual(b['start'], previous)
                    self.assertLessEqual(len(b['request_ids']), cfg.max_requests)
                    self.assertLessEqual(b['padded_tokens'], cfg.max_padded_tokens)
                    previous = b['finish']
                for row in report['requests']:
                    self.assertGreaterEqual(row['start'], row['arrival'])
                    self.assertEqual(row['latency'], row['finish'] - row['arrival'])
                    self.assertEqual(row['deadline_missed'], row['finish'] > row['deadline'])
