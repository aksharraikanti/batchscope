import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from batchscope.model import Config, Request, load_trace
from batchscope.simulator import simulate_fifo


class TraceTests(unittest.TestCase):
    def load(self, raw):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trace.jsonl"
            path.write_bytes(raw)
            return load_trace(path)

    def test_unsorted_unicode_and_optional_deadline(self):
        rows = self.load(
            '{"id":"late","arrival":5,"prompt_tokens":1,"output_tokens":0}\n'
            '{"id":"早","arrival":0,"prompt_tokens":2,"output_tokens":1,"deadline":0}'
            .encode("utf-8"))
        self.assertEqual([r.id for r in rows], ["late", "早"])
        self.assertEqual(rows[1].deadline, 0)
        self.assertEqual(self.load(b""), [])

    def test_invalid_rows(self):
        valid = dict(id="a", arrival=0, prompt_tokens=1, output_tokens=0)
        cases = [b"\n", b"[]", b"{", b"\xff",
                 b'{"id":"a","id":"b"}', b'{"arrival":NaN}']
        for key, value in [("arrival", True), ("arrival", -1),
                           ("arrival", 1.5), ("prompt_tokens", 0),
                           ("output_tokens", -1), ("id", ""),
                           ("deadline", None), ("extra", 1),
                           ("arrival", 10**12 + 1)]:
            cases.append(json.dumps(dict(valid, **{key: value})).encode())
        missing = dict(valid)
        del missing["arrival"]
        cases.append(json.dumps(missing).encode())
        for raw in cases:
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, "line 1:"):
                self.load(raw)

    def test_duplicate_id_and_line_bound(self):
        row = b'{"id":"a","arrival":0,"prompt_tokens":1,"output_tokens":0}\n'
        with self.assertRaisesRegex(ValueError, "line 2: duplicate request"):
            self.load(row + row)
        with self.assertRaisesRegex(ValueError, "line exceeds"):
            self.load(b" " * 16385)
        with patch("batchscope.model.MAX_REQUESTS", 1):
            with self.assertRaisesRegex(ValueError, "trace exceeds"):
                self.load(row + row.replace(b'"a"', b'"b"'))

    def test_config_rejects_invalid_values(self):
        for kwargs in ({"max_requests": 0}, {"max_padded_tokens": True},
                       {"max_wait": -1}, {"decode_cost": 0.5},
                       {"overhead": 0, "prompt_cost": 0, "decode_cost": 0}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                Config(**kwargs)

    def test_padding_and_duration_are_explicit(self):
        config = Config(overhead=3, prompt_cost=2, decode_cost=5)
        batch = [Request("a", 0, 2, 7), Request("b", 0, 5, 1)]
        self.assertEqual(config.padded_tokens(batch), 24)
        self.assertEqual(config.duration(batch), 93)
        with self.assertRaises(ValueError):
            Config(max_padded_tokens=23).duration(batch)
        with self.assertRaises(ValueError):
            Config(max_requests=1).duration(batch)
        with self.assertRaises(ValueError):
            config.duration([])


class TimelineTests(unittest.TestCase):
    def test_hand_calculated_busy_idle_and_stable_ties(self):
        requests = [Request("later", 20, 1, 0, 23),
                    Request("first", 2, 2, 1, 8),
                    Request("second", 2, 1, 0, 8)]
        rows = simulate_fifo(requests)["requests"]
        self.assertEqual(rows, [
            dict(id="first", arrival=2, start=2, finish=8, queue_time=0,
                 latency=6, deadline=8, deadline_missed=False),
            dict(id="second", arrival=2, start=8, finish=11, queue_time=6,
                 latency=9, deadline=8, deadline_missed=True),
            dict(id="later", arrival=20, start=20, finish=23, queue_time=0,
                 latency=3, deadline=23, deadline_missed=False)])

    def test_worker_completion_at_arrival_and_zero_duration(self):
        rows = simulate_fifo([Request("a", 0, 1, 0),
                              Request("b", 3, 1, 0)])["requests"]
        self.assertEqual([r["start"] for r in rows], [0, 3])
        rows = simulate_fifo([Request("a", 7, 1, 0)],
                             Config(overhead=0, prompt_cost=0, decode_cost=1))["requests"]
        self.assertEqual(rows[0]["finish"], 7)

    def test_empty_exact_capacity_and_invalid_library_input(self):
        self.assertEqual(simulate_fifo([])["requests"], [])
        self.assertEqual(simulate_fifo([Request("a", 0, 2, 3)],
                                      Config(max_padded_tokens=5))["requests"][0]["finish"], 10)
        for requests in ([Request("a", 0, 2, 3)],
                         [Request("a", 0, 1, 0)] * 2, [object()]):
            with self.assertRaises(ValueError):
                simulate_fifo(requests, Config(max_padded_tokens=4))
