# BatchScope

A Python 3.9+ standard-library simulator for deterministic inference scheduling
experiments. Times represent an explicit synthetic cost model.

From a fresh checkout, no installation or dependencies are required:

```sh
python3 -m batchscope --version
python3 -m batchscope examples/baseline.jsonl
python3 -m batchscope examples/baseline.jsonl --policy fifo-dynamic --max-wait 5
python3 -m batchscope examples/baseline.jsonl --overhead 1 --prompt-cost 3 --decode-cost 4
python3 -B -m unittest discover -s tests -v
```

The current `fifo-single` policy executes one request at a time. The example
starts requests at ticks 2, 8 and 20 and finishes at 8, 11 and 23 with default
coefficients; the second request misses its deadline of 8. Output is one JSON
object containing configuration and per-request arrival, start, finish, queue
time, latency and deadline result. Errors go to stderr with exit status 2 and
no partial JSON report. Use `--output report.json` for atomic file replacement; file mode emits no stdout.

Trace fields: unique string `id`, nonnegative integer `arrival`, positive
`prompt_tokens`, nonnegative `output_tokens`, optional nonnegative absolute
`deadline`. Input may be unsorted; simultaneous arrivals retain input order.
Malformed or infeasible requests reject the whole trace.

CLI options: `--max-requests`, `--max-padded-tokens`, `--max-wait`,
`--overhead`, `--prompt-cost`, `--decode-cost`. The single-request baseline
does not intentionally wait. Use `--policy fifo-dynamic` to enable FIFO prefix
batching: dispatch on a full request count, a queued successor that cannot fit,
or the oldest arrival plus max-wait. Final partial batches also wait. Worker
occupancy can make queue time exceed max-wait; deadlines do not change priority.
Dynamic reports add `batch_id` to each request and a `batches` array with IDs,
start/finish ticks and padded-token counts. For three one-prompt-token requests arriving at 0, 3, 3, with max-requests 2
and max-wait 5, batches execute at [3, 7] and [8, 11] under default costs.
See the model for exact dispatch semantics.

See [the model specification](docs/model.md) for validation limits, capacity,
cost equations and frozen future dispatch rules, and [ROADMAP.md](ROADMAP.md)
for release progress. The simulator models synthetic ticks without running inference.

Use `--policy length-buckets` to group requests by the smallest enclosing
power of two of total token length. The oldest bucket head wins; requests in
the same bucket retain arrival/input order and use the same wait/capacity rules.
Every CLI report includes nearest-rank latency p50/p95/p99, queue totals,
deadline counts/misses, modeled throughput, padding waste and capacity utilization
in `aggregate`. See the model specification for denominator and empty-input rules.

```sh
python3 -m batchscope examples/baseline.jsonl --policy length-buckets --output report.json
```

Compare policies on short, mixed-length and bursty traces. The demo checks
all nine full CLI reports before printing its results:

```sh
python3 -B examples/compare_policies.py
```

See [the comparison guide](docs/comparison.md) for expected results and tradeoffs.
