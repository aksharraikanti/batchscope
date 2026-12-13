import argparse
import sys
from dataclasses import asdict

from batchscope import __version__
from batchscope.model import Config, load_trace
from batchscope.simulator import simulate_fifo, simulate_dynamic, simulate_buckets
from batchscope.reporting import summarize, encode_report, write_report


def main(argv=None):
    parser = argparse.ArgumentParser(prog="batchscope")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("trace", help="UTF-8 JSONL request trace")
    parser.add_argument("--policy", choices=["fifo-single", "fifo-dynamic", "length-buckets"], default="fifo-single")
    for name in ("max_requests", "max_padded_tokens", "max_wait",
                 "overhead", "prompt_cost", "decode_cost"):
        parser.add_argument("--" + name.replace("_", "-"), type=int,
                            default=getattr(Config(), name))
    parser.add_argument("--output", help="atomically replace a JSON report file")
    args = parser.parse_args(argv)
    try:
        config = Config(**{name: getattr(args, name) for name in
                           ("max_requests", "max_padded_tokens", "max_wait",
                            "overhead", "prompt_cost", "decode_cost")})
        simulator = {"fifo-single": simulate_fifo, "fifo-dynamic": simulate_dynamic,
                     "length-buckets": simulate_buckets}[args.policy]
        requests = load_trace(args.trace)
        report = simulator(requests, config)
        report["aggregate"] = summarize(report, requests, config)
        report["config"] = asdict(config)
        # Validate and simulate the entire bounded trace before emitting a report.
        if args.output is not None:
            write_report(args.output, report)
        else:
            sys.stdout.write(encode_report(report))
    except (OSError, ValueError) as exc:
        parser.exit(2, "batchscope: %s\n" % exc)
    return 0


if __name__ == "__main__":
    main()
