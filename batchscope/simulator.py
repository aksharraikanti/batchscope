"""One-request FIFO baseline; batching policies follow in later milestones."""
from .model import Config, MAX_REQUESTS, Request


def simulate_fifo(requests, config=None):
    config = Config() if config is None else config
    requests = list(requests)
    if len(requests) > MAX_REQUESTS:
        raise ValueError("too many requests")
    seen = set()
    for request in requests:
        if not isinstance(request, Request):
            raise ValueError("requests must contain Request values")
        if request.id in seen:
            raise ValueError("duplicate request id: " + request.id)
        seen.add(request.id)
        if request.tokens > config.max_padded_tokens:
            raise ValueError("request exceeds padded-token capacity: " + request.id)
    clock = 0
    rows = []
    # Python's stable sort retains input order for simultaneous arrivals.
    for request in sorted(requests, key=lambda r: r.arrival):
        start = max(clock, request.arrival)
        finish = start + config.duration([request])
        rows.append({
            "id": request.id, "arrival": request.arrival,
            "start": start, "finish": finish,
            "queue_time": start - request.arrival,
            "latency": finish - request.arrival,
            "deadline": request.deadline,
            "deadline_missed": (request.deadline is not None and
                                finish > request.deadline),
        })
        clock = finish
    return {"schema_version": 1, "policy": "fifo-single",
            "time_unit": "synthetic_tick", "requests": rows}
