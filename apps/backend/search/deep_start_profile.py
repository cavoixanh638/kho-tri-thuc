"""Opt-in, request-local timings for the G05 offline SearchService benchmark.

No logging, payloads, model warm-up or process-wide switches. Inactive unless
the caller explicitly opens capture(); durations include failed stages.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import wraps
from time import perf_counter_ns


_active = ContextVar("deep_start_profile", default=None)


@dataclass
class Profile:
    stages: dict = field(default_factory=dict)
    counts: dict = field(default_factory=dict)
    _stack: list = field(default_factory=list, repr=False)

    def report(self):
        return {
            "stages": {name: dict(values) for name, values in sorted(self.stages.items())},
            "counts": dict(sorted(self.counts.items())),
        }


@contextmanager
def capture():
    """Collect a single synchronous request; nested captures stay independent."""
    profile = Profile()
    token = _active.set(profile)
    try:
        yield profile
    finally:
        _active.reset(token)


def count(name, amount=1):
    profile = _active.get()
    if profile is not None:
        profile.counts[name] = profile.counts.get(name, 0) + amount


@contextmanager
def stage(name):
    profile = _active.get()
    if profile is None:
        yield
        return
    start = perf_counter_ns()
    frame = [0]
    profile._stack.append(frame)
    failed = False
    try:
        yield
    except BaseException:
        failed = True
        raise
    finally:
        elapsed = perf_counter_ns() - start
        profile._stack.pop()
        if profile._stack:
            profile._stack[-1][0] += elapsed
        values = profile.stages.setdefault(name, {
            "calls": 0, "inclusive_ns": 0, "exclusive_ns": 0, "errors": 0,
        })
        values["calls"] += 1
        values["inclusive_ns"] += elapsed
        values["exclusive_ns"] += elapsed - frame[0]
        values["errors"] += int(failed)


def timed(name):
    """Keep the normal call path unchanged apart from one context lookup."""
    def decorate(function):
        @wraps(function)
        def wrapped(*args, **kwargs):
            if _active.get() is None:
                return function(*args, **kwargs)
            with stage(name):
                return function(*args, **kwargs)
        return wrapped
    return decorate
