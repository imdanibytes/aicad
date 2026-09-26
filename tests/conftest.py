"""Hypothesis profiles. `ci` (loaded by default) is small and derandomized so
the normal suite stays fast and deterministic (spec §5.4); `fuzz` is a long
random hunt, different on every run unless `--hypothesis-seed` is given:

    uv run pytest tests/kernel/test_fuzz_ops.py -k random --hypothesis-profile=fuzz

Do not register a profile named "default": that mutates Hypothesis's built-in
default, which every other profile then inherits (e.g. derandomize=True).
"""
from hypothesis import HealthCheck, settings

settings.register_profile(
    "ci", max_examples=25, deadline=None, derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.register_profile(
    "fuzz", max_examples=1000, deadline=None, derandomize=False,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.load_profile("ci")
