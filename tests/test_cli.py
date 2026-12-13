import subprocess
import sys
import unittest


class CommandLineTests(unittest.TestCase):
    def test_version(self):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "batchscope", "--version"],
            check=True, capture_output=True, text=True,
        )
        self.assertRegex(result.stdout, r"^\d+\.\d+\.\d+\n$")


class SimulationCliTests(unittest.TestCase):
    def run_trace(self, contents, *args):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "trace.jsonl"
            trace.write_text(contents, encoding="utf-8")
            return subprocess.run(
                [sys.executable, "-B", "-m", "batchscope", str(trace), *args],
                capture_output=True, text=True)

    def test_exact_cli_report(self):
        import json
        result = self.run_trace(
            '{"id":"x","arrival":4,"prompt_tokens":2,"output_tokens":1}',
            "--overhead", "1", "--prompt-cost", "3", "--decode-cost", "4")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["policy"], "fifo-single")
        self.assertEqual(report["requests"][0]["finish"], 15)
        self.assertEqual(report["config"]["prompt_cost"], 3)

    def test_invalid_trace_emits_no_partial_report(self):
        result = self.run_trace(
            '{"id":"x","arrival":0,"prompt_tokens":1,"output_tokens":0}\n{}')
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("line 2:", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_infeasible_and_invalid_options(self):
        for args in (("--max-padded-tokens", "1"), ("--max-wait", "-1"),
                     ("--policy", "unknown"), ("--overhead", "1.5")):
            with self.subTest(args=args):
                result = self.run_trace(
                    '{"id":"x","arrival":0,"prompt_tokens":2,"output_tokens":0}',
                    *args)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")

    def test_missing_file(self):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "batchscope", "/nonexistent/batchscope.jsonl"],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("Traceback", result.stderr)


class DynamicCliTests(unittest.TestCase):
    run_trace = SimulationCliTests.run_trace
    def test_dynamic_batch_and_final_wait(self):
        import json
        trace = ('{"id":"a","arrival":0,"prompt_tokens":1,"output_tokens":0}\n'
                 '{"id":"b","arrival":3,"prompt_tokens":1,"output_tokens":0}\n'
                 '{"id":"c","arrival":3,"prompt_tokens":1,"output_tokens":0}\n')
        result = self.run_trace(trace, "--policy", "fifo-dynamic", "--max-requests", "2", "--max-wait", "5")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["policy"], "fifo-dynamic")
        self.assertEqual([(b["start"], b["finish"]) for b in report["batches"]], [(3, 7), (8, 11)])
        self.assertEqual([r["batch_id"] for r in report["requests"]], [0, 0, 1])

    def test_dynamic_late_infeasible_request_emits_nothing(self):
        result = self.run_trace(
            '{"id":"a","arrival":0,"prompt_tokens":1,"output_tokens":0}\n'
            '{"id":"b","arrival":100,"prompt_tokens":20,"output_tokens":0}',
            "--policy", "fifo-dynamic", "--max-padded-tokens", "10")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("request exceeds", result.stderr)


class BucketReportCliTests(unittest.TestCase):
    def test_file_report_and_invalid_trace_preservation(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / 'trace.jsonl'
            output = Path(directory) / 'out.json'
            trace.write_text('{"id":"a","arrival":0,"prompt_tokens":1,"output_tokens":0}\n')
            command = [sys.executable, '-B', '-m', 'batchscope', str(trace),
                       '--policy', 'length-buckets', '--output', str(output)]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, '')
            report = json.loads(output.read_text())
            self.assertEqual(report['policy'], 'length-buckets')
            self.assertEqual(report['aggregate']['request_count'], 1)
            self.assertEqual(report['requests'][0]['finish'], 13)
            previous = output.read_bytes()
            trace.write_text('{}')
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, '')
            self.assertEqual(output.read_bytes(), previous)
            trace.write_text('')
            result = subprocess.run(command[:-1] + [directory], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn('Traceback', result.stderr)
            self.assertFalse(any(p.name.startswith('.batchscope-') for p in Path(directory).iterdir()))
