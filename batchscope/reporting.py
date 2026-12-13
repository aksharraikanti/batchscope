"""Aggregate modeled results and atomically publish complete JSON reports."""
import json
import os
import tempfile
from pathlib import Path


def summarize(report, requests, config):
    """Nearest-rank latency quantiles and weighted capacity/padding metrics."""
    rows = report["requests"]
    latencies = sorted(row["latency"] for row in rows)
    count = len(rows)
    batches = report.get("batches")
    by_id = {r.id: r for r in requests}
    if batches is None:
        batches = [{"request_ids": [row["id"]],
                    "padded_tokens": by_id[row["id"]].tokens,
                    "start": row["start"], "finish": row["finish"]} for row in rows]
    padded = sum(b["padded_tokens"] for b in batches)
    actual = sum(r.tokens for r in requests)
    makespan = max((r["finish"] for r in rows), default=0) - min(
        (r["arrival"] for r in rows), default=0)
    def quantile(percent):
        return latencies[(percent * count + 99) // 100 - 1] if count else None
    return {"request_count": count, "batch_count": len(batches),
            "latency_p50": quantile(50), "latency_p95": quantile(95),
            "latency_p99": quantile(99),
            "queue_time_total": sum(r["queue_time"] for r in rows),
            "deadline_count": sum(r["deadline"] is not None for r in rows),
            "deadline_misses": sum(r["deadline_missed"] for r in rows),
            "makespan": makespan,
            "throughput": count / makespan if makespan else None,
            "worker_busy_ticks": sum(b["finish"] - b["start"] for b in batches),
            "padded_tokens": padded, "actual_tokens": actual,
            "padding_waste_tokens": padded - actual,
            "padding_waste_fraction": (padded - actual) / padded if padded else None,
            "request_capacity_utilization": count / (len(batches) * config.max_requests)
                if batches else None,
            "token_capacity_utilization": padded / (len(batches) * config.max_padded_tokens)
                if batches else None}


def encode_report(report):
    return json.dumps(report, ensure_ascii=True, sort_keys=True, allow_nan=False) + "\n"


def write_report(path, report):
    """Replace the destination only after serialization, flush and fsync succeed.

    The temporary regular file is created alongside the destination. Replacing a
    symlink replaces the link itself. This is atomic visibility, not a promise
    of directory durability across power loss; parent directories must exist.
    """
    contents = encode_report(report)
    destination = Path(path)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         dir=str(destination.parent),
                                         prefix=".batchscope-", delete=False) as stream:
            temporary = stream.name
            stream.write(contents)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, destination)
    finally:
        if temporary is not None:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
