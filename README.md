# BatchScope

Deterministic offline inference batching simulator with latency, padding and deadline tradeoff reports.

Build a Python 3.9+ standard-library CLI and library for deterministic discrete-event simulation of one serial inference worker over JSONL request traces. Requests have unique IDs, integer arrival times, prompt/output token counts and optional deadlines. Compare FIFO dynamic batching and length-bucket batching under maximum request count, padded-token capacity and maximum queue wait. Publish an explicit configurable synthetic cost model: batch overhead plus separate prompt and decode coefficients applied to padded token counts. Report per-request queue/completion latency, p50/p95/p99 with a documented quantile rule, deadline misses, batch utilization, padding waste and throughput. Reject invalid traces and infeasible requests deterministically; stable ties and bounded trace limits prevent ambiguous behavior. Rank 1 eligible option after reviewing existing distsys-lab (88) and localLLM (82), both controller-ineligible. Fits cloud/AI systems interests and adds scheduling tradeoffs beyond completed eval/CSV projects. Target 8-10 development runs over 2-3 weeks. Non-goals: real model inference, GPU or KV-cache simulation, network serving, distributed workers, preemption, API providers, learned policies and GPU performance claims.

Run `python3 -m batchscope --version` from a checkout. See [ROADMAP.md](ROADMAP.md) for implementation milestones.

Run the suite with `python3 -B -m unittest discover -s tests -v`.
