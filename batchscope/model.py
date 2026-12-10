"""Validated input and deterministic integer cost model (no inference runtime)."""
import json
from dataclasses import dataclass
from typing import Optional

MAX_REQUESTS = 100_000
MAX_LINE_BYTES = 16_384
MAX_VALUE = 10**12


def integer(name, value, minimum=0):
    if type(value) is not int or not minimum <= value <= MAX_VALUE:
        raise ValueError("%s must be an integer in [%d, %d]" %
                         (name, minimum, MAX_VALUE))
    return value


@dataclass(frozen=True)
class Request:
    id: str
    arrival: int
    prompt_tokens: int
    output_tokens: int
    deadline: Optional[int] = None

    def __post_init__(self):
        if not isinstance(self.id, str) or not self.id or len(self.id) > 128:
            raise ValueError("id must be a nonempty string of at most 128 characters")
        integer("arrival", self.arrival)
        integer("prompt_tokens", self.prompt_tokens, 1)
        integer("output_tokens", self.output_tokens)
        if self.deadline is not None:
            integer("deadline", self.deadline)

    @property
    def tokens(self):
        return self.prompt_tokens + self.output_tokens


@dataclass(frozen=True)
class Config:
    max_requests: int = 8
    max_padded_tokens: int = 8192
    max_wait: int = 10
    overhead: int = 2
    prompt_cost: int = 1
    decode_cost: int = 2

    def __post_init__(self):
        integer("max_requests", self.max_requests, 1)
        integer("max_padded_tokens", self.max_padded_tokens, 1)
        for name in ("max_wait", "overhead", "prompt_cost", "decode_cost"):
            integer(name, getattr(self, name))
        if self.overhead == self.prompt_cost == self.decode_cost == 0:
            raise ValueError("at least one cost coefficient must be positive")

    def padded_tokens(self, batch):
        if not batch:
            raise ValueError("batch must not be empty")
        return len(batch) * (max(r.prompt_tokens for r in batch) +
                             max(r.output_tokens for r in batch))

    def duration(self, batch):
        padded = self.padded_tokens(batch)
        if len(batch) > self.max_requests or padded > self.max_padded_tokens:
            raise ValueError("batch exceeds capacity")
        return (self.overhead +
                self.prompt_cost * len(batch) * max(r.prompt_tokens for r in batch) +
                self.decode_cost * len(batch) * max(r.output_tokens for r in batch))


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field: " + key)
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError("non-finite JSON number: " + value)


def load_trace(path):
    """Read bounded UTF-8 JSONL; ties preserve physical input order."""
    requests = []
    seen = set()
    fields = {"id", "arrival", "prompt_tokens", "output_tokens", "deadline"}
    required = fields - {"deadline"}
    with open(path, "rb") as stream:
        line_number = 0
        while True:
            raw = stream.readline(MAX_LINE_BYTES + 1)
            if not raw:
                break
            line_number += 1
            try:
                if len(raw) > MAX_LINE_BYTES:
                    raise ValueError("line exceeds %d bytes" % MAX_LINE_BYTES)
                if len(requests) >= MAX_REQUESTS:
                    raise ValueError("trace exceeds %d requests" % MAX_REQUESTS)
                row = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object,
                                 parse_constant=_reject_constant)
                if not isinstance(row, dict) or not required <= row.keys() <= fields:
                    raise ValueError("expected request fields: " + ", ".join(sorted(fields)))
                if "deadline" in row and row["deadline"] is None:
                    raise ValueError("omit deadline instead of null")
                request = Request(**row)
                if request.id in seen:
                    raise ValueError("duplicate request id: " + request.id)
                seen.add(request.id)
                requests.append(request)
            except (ValueError, UnicodeError) as exc:
                raise ValueError("line %d: %s" % (line_number, exc)) from exc
    return requests
