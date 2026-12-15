# Compare scheduling policies

From the checkout root, use Python 3.9 or newer:

```sh
python3 -B examples/compare_policies.py
```

The demo runs all three policies against each [trace](../examples/comparison)
and checks the full CLI report against the hand-calculated
[expected JSON](../examples/comparison/expected) before printing its table.
You can also inspect one report directly:

```sh
python3 -B -m batchscope examples/comparison/mixed.jsonl --policy length-buckets \
  --max-requests 2 --max-padded-tokens 8 --max-wait 2
```

All runs use two requests and eight padded tokens per batch at most, a two-tick
maximum intentional wait, and cost coefficients of two ticks of overhead, one
per padded prompt token and two per padded output token. The traces use prompt
tokens only. See the [model](model.md) for metric definitions and the limits
of these synthetic measurements.

| Trace | Policy | Makespan (ticks) | p95 latency (ticks) | Padding (tokens) | Deadline misses |
| --- | --- | ---: | ---: | ---: | ---: |
| Short | Single | 6 | 5 | 0 | 0 |
| Short | Dynamic FIFO | 5 | 5 | 0 | 1 |
| Short | Length buckets | 5 | 5 | 0 | 1 |
| Mixed | Single | 18 | 18 | 0 | 0 |
| Mixed | Dynamic FIFO | 20 | 20 | 6 | 2 |
| Mixed | Length buckets | 14 | 14 | 0 | 1 |
| Bursty | Single | 23 | 9 | 0 | 1 |
| Bursty | Dynamic FIFO | 25 | 7 | 0 | 1 |
| Bursty | Length buckets | 25 | 7 | 0 | 1 |

- **Short.** The second request arrives at tick 1. A full batch runs from
  tick 1 to 5 and saves one tick of makespan. The first request's deadline
  is tick 3, which only the single policy meets.
- **Mixed.** Four requests with alternating prompt lengths of one and four
  arrive together. Dynamic FIFO groups unlike lengths and pays for six
  padding tokens. Buckets group like lengths, cutting makespan from 20 to
  14 ticks. The longer request due at tick 9 still misses its deadline
  under buckets, where the shorter bucket runs first.
- **Bursty.** Three requests arrive together and one arrives at tick 20.
  Both batching policies finish the third request by tick 7 and meet its
  deadline of 8. The final single request waits until tick 22 to dispatch
  under batching and misses its deadline of 23. The total misses are equal
  across policies, but the missed request changes.

The results illustrate overhead savings, padding and intentional wait under
this cost model. Their magnitude depends on arrivals, token lengths and
configuration. They provide no estimate of inference hardware performance.
