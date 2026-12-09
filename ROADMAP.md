# BatchScope roadmap

## Milestones

- [ ] Freeze event ordering, integer-time cost model, JSONL schema and capacity semantics in a roadmap; implement validated trace loading, FIFO reference execution and CLI with hand-calculated timeline tests.
- [ ] Implement FIFO dynamic batching with max-wait dispatch and padded-token/request caps; verify simultaneous arrivals, exact capacity, idle gaps, deadlines, oversized requests and final partial batches against an independent small reference simulator.
- [ ] Implement deterministic length buckets with bounded waiting and stable tie rules; add seeded differential/invariant tests for no loss/duplication, no early execution, serial worker exclusivity and capacity compliance. Implement per-request and aggregate JSON reports with exact metric fixtures and atomic output/error tests.
- [ ] Publish reproducible short, mixed-length and bursty traces plus a dependency-free demo comparing policies; retain exact synthetic result JSON and interpretation, setup/architecture/limitations docs, and complete release review within ten development runs.

## Release criteria

- Complete all four milestones and pass the controller-defined BatchScope offline suite required CI check plus offline unittest suite on supported runtime.
- Verify hand-calculated event timelines, seeded differential reference cases, starvation/max-wait behavior when worker availability permits, capacity boundaries, malformed input and atomic report failure cases.
- From a fresh checkout run a dependency-free demo on at least three contrasting traces and retain reproducible per-request/aggregate JSON; show at least one batching benefit and one padding or deadline tradeoff without promising universal improvement.
- Review architecture, setup, deterministic replay and all documented metrics; every accepted request completes exactly once, reported quantiles/deadlines match independent fixtures, and zero release-blocking defects remain.
- Synthetic model validation replaces hardware benchmarks for v1: no GPU/runtime inference is implemented, so GPU speed claims are inapplicable. Publish model assumptions and exact reproducible outputs; validate merged release tree and unused v1.0.0 tag through the controller.
