from pathlib import Path
import subprocess
import sys
import unittest


class ComparisonDemoTests(unittest.TestCase):
    def test_replay_matches_all_nine_full_reports(self):
        root = Path(__file__).resolve().parent.parent
        result = subprocess.run(
            [sys.executable, "-B", str(root / "examples" / "compare_policies.py")],
            cwd=root, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        rows = [tuple(line.split()) for line in result.stdout.splitlines()[1:]]
        self.assertEqual(rows, [
            ("short", "fifo-single", "6", "5", "0", "0"),
            ("short", "fifo-dynamic", "5", "5", "0", "1"),
            ("short", "length-buckets", "5", "5", "0", "1"),
            ("mixed", "fifo-single", "18", "18", "0", "0"),
            ("mixed", "fifo-dynamic", "20", "20", "6", "2"),
            ("mixed", "length-buckets", "14", "14", "0", "1"),
            ("bursty", "fifo-single", "23", "9", "0", "1"),
            ("bursty", "fifo-dynamic", "25", "7", "0", "1"),
            ("bursty", "length-buckets", "25", "7", "0", "1"),
        ])
