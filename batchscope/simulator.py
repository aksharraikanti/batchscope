"""Deterministic serial FIFO scheduling policies."""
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


def simulate_dynamic(requests, config=None):
    """FIFO prefix batching, jumping directly between relevant events.

    A partially assembled batch is still queued: it consumes no worker time
    until a dispatch condition holds. New arrivals can extend it while waiting.
    """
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
    requests.sort(key=lambda r: r.arrival)
    index = 0
    clock = 0
    rows = []
    batches = []
    while index < len(requests):
        clock = max(clock, requests[index].arrival)
        batch = []
        prompt = output = 0
        expires = requests[index].arrival + config.max_wait
        while True:
            blocked = False
            while index < len(requests) and requests[index].arrival <= clock:
                candidate = requests[index]
                next_prompt = max(prompt, candidate.prompt_tokens)
                next_output = max(output, candidate.output_tokens)
                if (len(batch) + 1) * (next_prompt + next_output) > config.max_padded_tokens:
                    blocked = True
                    break
                batch.append(candidate)
                prompt, output = next_prompt, next_output
                index += 1
                if len(batch) == config.max_requests:
                    break
            if blocked or len(batch) == config.max_requests or clock >= expires:
                break
            # No queued successor exists yet. Even the final partial batch waits.
            clock = min(expires, requests[index].arrival) if index < len(requests) else expires
        finish = clock + config.duration(batch)
        batch_id = len(batches)
        batches.append({"batch_id": batch_id, "request_ids": [r.id for r in batch],
                        "start": clock, "finish": finish,
                        "padded_tokens": config.padded_tokens(batch)})
        for request in batch:
            rows.append({
                "id": request.id, "arrival": request.arrival,
                "start": clock, "finish": finish,
                "queue_time": clock - request.arrival,
                "latency": finish - request.arrival,
                "deadline": request.deadline,
                "deadline_missed": (request.deadline is not None and
                                    finish > request.deadline),
                "batch_id": batch_id,
            })
        clock = finish
    return {"schema_version": 1, "policy": "fifo-dynamic",
            "time_unit": "synthetic_tick", "requests": rows, "batches": batches}


def simulate_buckets(requests, config=None):
    """Power-of-two length queues; oldest head wins, including expired heads."""
    from collections import deque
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
    ordered = sorted(enumerate(requests), key=lambda pair: pair[1].arrival)
    queues = {}
    index = clock = 0
    rows, batches = [], []

    def admit():
        nonlocal index
        while index < len(ordered) and ordered[index][1].arrival <= clock:
            ordinal, request = ordered[index]
            bucket = (request.tokens - 1).bit_length()
            queues.setdefault(bucket, deque()).append((ordinal, request))
            index += 1

    while index < len(ordered) or any(queues.values()):
        if not any(queues.values()):
            clock = max(clock, ordered[index][1].arrival)
        admit()
        bucket = min((key for key in queues if queues[key]),
                     key=lambda key: (queues[key][0][1].arrival, queues[key][0][0]))
        queue = queues[bucket]
        expires = queue[0][1].arrival + config.max_wait
        batch = []
        prompt = output = 0
        while True:
            admit()
            blocked = False
            while queue and len(batch) < config.max_requests:
                candidate = queue[0][1]
                next_prompt = max(prompt, candidate.prompt_tokens)
                next_output = max(output, candidate.output_tokens)
                if (len(batch) + 1) * (next_prompt + next_output) > config.max_padded_tokens:
                    blocked = True
                    break
                batch.append(queue.popleft()[1])
                prompt, output = next_prompt, next_output
            if blocked or len(batch) == config.max_requests or clock >= expires:
                break
            clock = min(expires, ordered[index][1].arrival) if index < len(ordered) else expires
        finish = clock + config.duration(batch)
        batch_id = len(batches)
        batches.append({"batch_id": batch_id, "request_ids": [r.id for r in batch],
                        "start": clock, "finish": finish,
                        "padded_tokens": config.padded_tokens(batch)})
        for request in batch:
            rows.append({"id": request.id, "arrival": request.arrival,
                         "start": clock, "finish": finish,
                         "queue_time": clock - request.arrival,
                         "latency": finish - request.arrival,
                         "deadline": request.deadline,
                         "deadline_missed": (request.deadline is not None and
                                             finish > request.deadline),
                         "batch_id": batch_id})
        clock = finish
    return {"schema_version": 1, "policy": "length-buckets",
            "time_unit": "synthetic_tick", "requests": rows, "batches": batches}
