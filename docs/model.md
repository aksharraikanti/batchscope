# Frozen v1 model

BatchScope models one serial, nonpreemptive worker. All times are integer
synthetic ticks, unrelated to hardware speed. Deadlines are absolute completion
times; finishing exactly at a deadline succeeds. Deadlines never change priority.

## Trace contract

UTF-8 JSONL, one object per physical line: required `id`, `arrival`,
`prompt_tokens`, `output_tokens`; optional `deadline` (omit when absent).
IDs are unique nonempty strings of at most 128 characters. Times and counts are
integers from 0 through 10^12, with prompt_tokens at least 1. Booleans, floats,
null deadlines, unknown/missing fields, duplicate JSON keys, blank lines, invalid
UTF-8 and nonfinite numbers are errors. Input order need not follow arrival time.
Limits are 100,000 requests and 16,384 encoded bytes per line including newline.
An empty trace is valid. The loader buffers this bounded trace in memory.

## Capacity and synthetic cost

For a batch of n requests:
- P = n * max(prompt_tokens); D = n * max(output_tokens).
- Padded capacity usage = P + D; it must be <= max_padded_tokens.
- n must be <= max_requests.
- Duration = overhead + prompt_cost * P + decode_cost * D.

Coefficients and max_wait are nonnegative integers through 10^12; at least one
cost coefficient is positive. Capacity limits are positive integers through
10^12. Defaults: max_requests=8, max_padded_tokens=8192, max_wait=10,
overhead=2, prompt_cost=1, decode_cost=2. A zero-duration batch is possible
when its actual token counts multiply only zero coefficients. Python integer
arithmetic prevents overflow in derived times. A request that cannot fit alone
is rejected before any execution/reporting. Requests are never split.

This cost model charges linearly for padded work; overhead amortization is the
only modeled batching benefit. It deliberately makes no GPU parallelism,
memory allocation, KV-cache or real throughput prediction.

## Ordering and dispatch

The implemented baseline `fifo-single` sorts by (arrival, physical input order).
Each request starts at max(arrival, previous completion); the worker is initially
idle at tick 0. It uses batches of one and does not intentionally wait.
max_wait and max_requests are retained in configuration but do not delay this
baseline. queue_time = start - arrival; latency = finish - arrival.
A missed deadline means finish > deadline. Missing deadlines are reported null
with deadline_missed=false.

Implemented FIFO dynamic batching and frozen bucket semantics:
1. At each event timestamp, free the worker, then admit all arrivals at that time
   in physical input order, then dispatch if eligible.
2. FIFO dynamic batching takes the maximal fitting FIFO prefix. It never skips a
   head request. Dispatch when request capacity is reached, the next queued
   request cannot fit, or the oldest queued request reaches arrival + max_wait.
   A final partial batch also waits to that threshold.
3. A busy worker cannot satisfy a queue-wait bound until available. At availability
   it dispatches immediately if a dispatch condition already holds.
4. Length buckets use powers of two of total unpadded tokens (smallest enclosing
   power); within a bucket use arrival/input order. Expired bucket heads have
   priority by oldest head arrival/input order; otherwise choose the bucket with
   the oldest head. Build a fitting prefix within that bucket and apply the same
   dispatch conditions. These rules prevent newer requests from overtaking
   expired heads indefinitely.

## Report evolution and remaining scope

Schema version 1 emits config and per-request timeline JSON to stdout after
all validation succeeds. fifo-dynamic adds per-request batch_id and a batches
array (zero-based batch_id, request_ids in stable FIFO order, start, finish,
padded_tokens). The baseline schema is unchanged. No aggregate quantiles,
bucket policy, output-file writer or demo comparison are implemented yet. Later work
adds nearest-rank quantiles (ceil(p*n), with empty populations null), makespan
from first arrival to last completion, request throughput per synthetic tick,
batch capacity utilization and padding waste with explicit empty/zero rules.
File output will require atomic replacement and failure tests.

v1 excludes real inference, GPUs, network serving, distributed workers,
preemption, API providers, learned policies and hardware performance claims.

## FIFO dynamic implementation

The simulator sorts the validated bounded trace once and consumes a fitting
prefix incrementally. It jumps to the next arrival, oldest wait expiration or
worker completion instead of iterating over ticks. Each request joins one batch;
prefix capacity uses running prompt/decode maxima. After sorting, scheduling
is linear in the number of requests, with O(n) trace/report storage. Arrivals
at wait expiration or completion are eligible before dispatch. Filling exactly
the token cap alone does not trigger dispatch: wait for expiration or a queued
successor that cannot fit (or the request-count cap). Deadlines are reported
from completion and do not trigger early dispatch. A test-only tick reference
rebuilds prefixes and computes costs independently on 300 seeded tiny traces.
