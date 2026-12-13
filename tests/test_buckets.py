import random
import unittest
from batchscope.model import Config, Request
from batchscope.simulator import simulate_buckets


def reference(requests, cfg):
    pending = list(enumerate(requests))
    now = 0
    result = []
    while pending:
        available = [(i, r) for i, r in pending if r.arrival <= now]
        if not available:
            now += 1
            continue
        head = min(available, key=lambda pair: (pair[1].arrival, pair[0]))[1]
        ceiling = 1
        while ceiling < head.tokens:
            ceiling *= 2
        group = sorted([(i, r) for i, r in available
                        if (ceiling == 1 and r.tokens == 1) or
                        ceiling // 2 < r.tokens <= ceiling],
                       key=lambda pair: (pair[1].arrival, pair[0]))
        batch = []
        for pair in group:
            trial = batch + [pair]
            tokens = len(trial) * (max(r.prompt_tokens for _, r in trial) +
                                   max(r.output_tokens for _, r in trial))
            if len(trial) > cfg.max_requests or tokens > cfg.max_padded_tokens:
                break
            batch = trial
        if (len(batch) < cfg.max_requests and len(batch) == len(group)
                and now < head.arrival + cfg.max_wait):
            now += 1
            continue
        end = (now + cfg.overhead + cfg.prompt_cost * len(batch) *
               max(r.prompt_tokens for _, r in batch) + cfg.decode_cost * len(batch) *
               max(r.output_tokens for _, r in batch))
        result.append(([r.id for _, r in batch], now, end))
        indices = {i for i, _ in batch}
        pending = [(i, r) for i, r in pending if i not in indices]
        now = end
    return result


class BucketTests(unittest.TestCase):
    def test_oldest_bucket_waits_then_overdue_head_wins(self):
        rows = [Request('a', 0, 1, 0), Request('long', 0, 8, 0),
                Request('b', 2, 1, 0), Request('c', 4, 1, 0)]
        report = simulate_buckets(rows, Config(max_requests=2, max_wait=3))
        self.assertEqual([(b['request_ids'], b['start'], b['finish']) for b in report['batches']],
                         [(['a', 'b'], 2, 6), (['long'], 6, 16), (['c'], 16, 19)])

    def test_same_total_different_shapes_can_block_padding(self):
        rows = [Request('p', 0, 4, 0), Request('d', 0, 1, 3)]
        report = simulate_buckets(rows, Config(max_requests=2, max_padded_tokens=8, max_wait=2))
        self.assertEqual([b['request_ids'] for b in report['batches']], [['p'], ['d']])
        self.assertEqual([b['start'] for b in report['batches']], [0, 6])

    def test_large_gap_zero_duration_and_validation(self):
        cfg = Config(max_wait=0, overhead=0, prompt_cost=0, decode_cost=1)
        report = simulate_buckets([Request('a', 10**12, 1, 0, 10**12)], cfg)
        self.assertEqual(report['requests'][0]['finish'], 10**12)
        self.assertFalse(report['requests'][0]['deadline_missed'])
        self.assertEqual(simulate_buckets([])['batches'], [])
        for rows in ([object()], [Request('x', 0, 1, 0)] * 2,
                     [Request('x', 0, 8193, 0)]):
            with self.assertRaises(ValueError):
                simulate_buckets(rows)

    def test_seeded_independent_reference_and_invariants(self):
        rng = random.Random(913)
        for case in range(300):
            rows = [Request(str(i), rng.randrange(12), rng.randrange(1, 5),
                            rng.randrange(4), rng.randrange(30))
                    for i in range(rng.randrange(14))]
            rng.shuffle(rows)
            cfg = Config(max_requests=rng.randrange(1, 5), max_padded_tokens=rng.randrange(7, 25),
                         max_wait=rng.randrange(6), overhead=rng.randrange(3),
                         prompt_cost=rng.randrange(3), decode_cost=1)
            with self.subTest(case=case):
                report = simulate_buckets(rows, cfg)
                self.assertEqual([(b['request_ids'], b['start'], b['finish'])
                                  for b in report['batches']], reference(rows, cfg))
                self.assertCountEqual([r['id'] for r in report['requests']], [r.id for r in rows])
                previous = 0
                for batch in report['batches']:
                    self.assertGreaterEqual(batch['start'], previous)
                    self.assertLessEqual(len(batch['request_ids']), cfg.max_requests)
                    self.assertLessEqual(batch['padded_tokens'], cfg.max_padded_tokens)
                    previous = batch['finish']
                for row in report['requests']:
                    self.assertGreaterEqual(row['start'], row['arrival'])
                    self.assertEqual(row['deadline_missed'], row['finish'] > row['deadline'])
