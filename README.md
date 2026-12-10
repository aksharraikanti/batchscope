# BatchScope

A Python 3.9+ standard-library simulator for deterministic inference scheduling
experiments. Times represent an explicit synthetic cost model.

From a fresh checkout, no installation or dependencies are required:

```sh
python3 -m batchscope --version
python3 -m batchscope examples/baseline.jsonl
python3 -m batchscope examples/baseline.jsonl --overhead 1 --prompt-cost 3 --decode-cost 4
python3 -B -m unittest discover -s tests -v
```

The current `fifo-single` policy executes one request at a time. The example
starts requests at ticks 2, 8 and 20 and finishes at 8, 11 and 23 with default
coefficients; the second request misses its deadline of 8. Output is one JSON
object containing configuration and per-request arrival, start, finish, queue
time, latency and deadline result. Errors go to stderr with exit status 2 and
no partial JSON report. Output currently goes to stdout only.

Trace fields: unique string `id`, nonnegative integer `arrival`, positive
`prompt_tokens`, nonnegative `output_tokens`, optional nonnegative absolute
`deadline`. Input may be unsorted; simultaneous arrivals retain input order.
Malformed or infeasible requests reject the whole trace.

CLI options: `--max-requests`, `--max-padded-tokens`, `--max-wait`,
`--overhead`, `--prompt-cost`, `--decode-cost`. The single-request baseline
does not intentionally wait; max-wait will govern future batching policies.

See [the model specification](docs/model.md) for validation limits, capacity,
cost equations and frozen future dispatch rules, and [ROADMAP.md](ROADMAP.md)
for remaining work. Dynamic batching, buckets, aggregate metrics and comparative
demos remain pending. This project performs no real model inference and makes
no GPU speed claims.
