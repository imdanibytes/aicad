"""Hypothesis profiles. `default` is small and derandomized so the normal
suite stays fast and deterministic (spec §5.4); `fuzz` is a long random hunt:

    uv run pytest tests/kernel/test_fuzz_ops.py --hypothesis-profile=fuzz
"""
from hypothesis import HealthCheck, settings

settings.register_profile(
    "default", max_examples=25, deadline=None, derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.register_profile(
    "fuzz", max_examples=1000, deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.load_profile("default")
