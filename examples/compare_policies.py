"""Replay the checked-in comparison traces from a fresh checkout."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "examples" / "comparison"
TRACES = ("short", "mixed", "bursty")
POLICIES = ("fifo-single", "fifo-dynamic", "length-buckets")


def main():
    rows = []
    for trace in TRACES:
        for policy in POLICIES:
            command = [
                sys.executable, "-B", "-m", "batchscope", str(DATA / (trace + ".jsonl")),
                "--policy", policy, "--max-requests", "2", "--max-padded-tokens", "8",
                "--max-wait", "2", "--overhead", "2", "--prompt-cost", "1", "--decode-cost", "2",
            ]
            name = trace + "." + policy
            try:
                result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                                        encoding="utf-8", check=True)
                expected = json.loads((DATA / "expected" / (name + ".json")).read_text(
                    encoding="utf-8"))
                if result.stdout != json.dumps(expected, sort_keys=True, allow_nan=False) + "\n":
                    raise ValueError("report differs from the checked-in expected report")
            except subprocess.CalledProcessError as error:
                print("{}: {}".format(name, error.stderr.strip()), file=sys.stderr)
                return 1
            except (OSError, ValueError) as error:
                print("{}: {}".format(name, error), file=sys.stderr)
                return 1
            metrics = expected["aggregate"]
            rows.append((trace, policy, metrics["makespan"], metrics["latency_p95"],
                         metrics["padding_waste_tokens"], metrics["deadline_misses"]))

    print("{:<8} {:<15} {:>8} {:>8} {:>8} {:>8}".format(
        "trace", "policy", "makespan", "p95", "padding", "misses"))
    for row in rows:
        print("{:<8} {:<15} {:>8} {:>8} {:>8} {:>8}".format(*row))
    return 0


if __name__ == "__main__":
    sys.exit(main())
