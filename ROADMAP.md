# BatchScope roadmap

## Milestones

- [x] Freeze event ordering, integer-time cost model, JSONL schema and capacity semantics in a roadmap; implement validated trace loading, FIFO reference execution and CLI with hand-calculated timeline tests.
- [x] Implement FIFO dynamic batching with max-wait dispatch and padded-token/request caps; verify simultaneous arrivals, exact capacity, idle gaps, deadlines, oversized requests and final partial batches against an independent small reference simulator.
- [x] Implement deterministic length buckets with bounded waiting and stable tie rules; add seeded differential/invariant tests for no loss/duplication, no early execution, serial worker exclusivity and capacity compliance. Implement per-request and aggregate JSON reports with exact metric fixtures and atomic output/error tests.
- [x] Publish reproducible short, mixed-length and bursty traces plus a dependency-free demo comparing policies; retain exact synthetic result JSON and interpretation, setup/architecture/limitations docs, and complete release review within ten development runs.

## Release criteria

- Complete all four milestones and pass the controller-defined BatchScope offline suite required CI check plus offline unittest suite on supported runtime.
- Verify hand-calculated event timelines, seeded differential reference cases, starvation/max-wait behavior when worker availability permits, capacity boundaries, malformed input and atomic report failure cases.
- From a fresh checkout run a dependency-free demo on at least three contrasting traces and retain reproducible per-request/aggregate JSON; show at least one batching benefit and one padding or deadline tradeoff without promising universal improvement.
- Review architecture, setup, deterministic replay and all documented metrics; every accepted request completes exactly once, reported quantiles/deadlines match independent fixtures, and zero release-blocking defects remain.
- Synthetic model validation replaces hardware benchmarks for v1: no GPU/runtime inference is implemented, so GPU speed claims are inapplicable. Publish model assumptions and exact reproducible outputs; validate merged release tree and unused v1.0.0 tag through the controller.

## Milestone 1 evidence and next work

The model contract is frozen in docs/model.md. Validated bounded JSONL loading,
integer padded-work cost calculation and the fifo-single serial baseline are
implemented. Hand-calculated tests cover stable ties, busy/idle periods, exact
deadline completion, misses, arrival at worker completion, empty input,
zero-duration work and exact capacity. Validation tests cover malformed input,
duplicate IDs/JSON fields, Unicode, bounds and infeasible requests; subprocess
tests cover the CLI and whole-trace error reporting.

examples/baseline.jsonl is a reproducible baseline fixture, not the final
multi-policy demonstration. Milestone 2 implements dynamic batching and an
independent reference comparison. Milestone 3 adds buckets, aggregate metrics
and atomic file reports. Milestone 4 retains comparative synthetic reports and
completes release review. No release readiness is claimed.

## Milestone 2 implementation and validation

FIFO dynamic batching and CLI policy selection implement stable maximal prefixes,
request/padded-token caps, wait expiry, busy-worker overdue dispatch and final
partial batches. Hand-calculated tests cover simultaneous arrivals, expiry and
completion ties, padding blockers, idle gaps, deadlines, zero-duration work and
large timestamps. A separate tick-driven oracle recomputes capacity and costs
for 300 seeded traces; invariants cover FIFO identity, worker exclusivity,
capacity and no early execution. Subprocess tests check dynamic JSON and
whole-trace infeasibility rejection. These checks run through the offline suite;
buckets, aggregate metrics, atomic reports and retained comparative demos remain. 

## Milestone 3 implementation and validation

Length buckets implement power-of-two total lengths, stable oldest-head selection,
per-bucket FIFO capacity dispatch and bounded intentional wait. Independent tick
reference comparisons cover 300 seeded traces, plus explicit padding-block,
overdue-head, zero-time and large-gap fixtures. Aggregate tests pin nearest-rank
quantiles, deadlines, makespan, throughput and capacity/padding denominators,
including empty and zero-duration reports. Atomic output tests inject fsync and
replace failures, preserve existing output on serialization/validation errors,
and verify temporary-file cleanup. CLI tests cover bucket file reports and errors.
Comparative short/mixed/bursty demos, retained exact outputs, architecture release
review and release evidence remain milestone 4; completion is not claimed.

## Milestone 4 comparison and release evidence

Three contrasting traces and nine hand-calculated full JSON reports are checked
in under examples/comparison. The fresh-checkout replay invokes the public CLI
for each trace and policy and verifies the complete output against those reports.
The offline suite exercises the replay. The comparison guide explains the
modeled makespan, padding and deadline results. Source release review is recorded
below; publication remains conditional on the controller release gates.

## v1.0.0 release review

Reviewed the merged milestone-4 tree af067b07790a4c02cfa546e6ededabec75bcd368
and the version-only release metadata changes. Earlier milestone sections above
record the work remaining at each historical checkpoint.

- Functionality: model.py validates bounded UTF-8 JSONL and integer cost/capacity
  configuration; simulator.py implements single, dynamic FIFO and length-bucket
  policies with stable ties and prevalidated feasibility. Every dispatch consumes
  a nonempty fitting prefix; each accepted request completes exactly once.
- Coverage: test_model.py pins malformed input, capacity and baseline timelines;
  test_dynamic.py and test_buckets.py each compare 300 seeded traces with an
  independent tick reference and check identity, capacity and worker exclusivity.
  Explicit fixtures cover expired heads, final waits, zero cost, large gaps,
  padding blockers and deadlines. test_reporting.py independently pins metrics,
  nearest ranks, empty populations and atomic failure preservation. CLI tests
  exercise whole-trace rejection, report files and the released version.
- Architecture: scheduling jumps between events after stable sorting, buffers
  at most the bounded trace and report, and runs a serial nonpreemptive worker.
  Buckets use total-length powers of two and oldest-head priority. max_wait bounds
  intentional delay only; busy work can exceed it. Reporting is separate from
  scheduling; same-directory temporary files provide atomic visibility, with
  documented durability and permission limitations.
- Reproducibility: README commands need only Python 3.9+ and its standard library.
  The offline suite's comparison test launches the demo, which calls the public
  CLI nine times and compares complete serialized reports with retained fixtures.
  CI runs the same unittest discovery with a read-only workflow token.
- Documentation: README, docs/model.md and docs/comparison.md cover setup,
  schema, formulas, denominator/quantile rules, event ordering and limitations.
  The three checked-in traces and nine raw JSON reports match the reviewed
  merged-tree blob identities; the comparison table agrees with their aggregates.
- Benchmark rationale: hardware benchmarks are inapplicable because no inference
  runtime or GPU is implemented. Exact synthetic outputs replace speed claims.
  Short batching saves one tick while missing an earlier deadline; mixed-length
  dynamic batching wastes six tokens, whereas buckets reduce modeled makespan
  from 20 to 14 ticks. Bursty final waits worsen makespan. No universal win is claimed.
- Defects: source, test and documentation review found no release-blocking defect
  in the frozen scope. Performance outside the bounded input and real inference
  behavior remain non-goals. No project code was executed during source review.
- Release gate: the public repository was accessible and v1.0.0 was unused at
  review time. Version metadata is synchronized at 1.0.0. The controller must
  rerun offline tests, require green exact-head CI, merge, validate the merged
  release tree and create the immutable tag before recording completion.
