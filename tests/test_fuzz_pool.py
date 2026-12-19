"""The M2b success criterion 4's "with their fuzz" (spec §10, §8.8): the
random-operation pool draws the M2b operations, and each M2b operation has
its own fuzz module running Hypothesis in the suite's `ci` profile."""
import importlib

import pytest
from hypothesis import settings

M2B_OPS = {"taper", "revolve", "loft", "split", "draft"}


def test_the_fuzz_op_pool_includes_every_m2b_operation():
    from tests.kernel.test_fuzz_ops import op_choice

    assert M2B_OPS <= set(op_choice.elements)


@pytest.mark.parametrize("module", [f"tests.kernel.test_fuzz_{op}" for op in sorted(M2B_OPS)])
def test_each_m2b_fuzz_module_runs_hypothesis_in_the_ci_profile(module):
    loaded = importlib.import_module(module)
    given = [name for name, f in vars(loaded).items()
             if name.startswith("test_") and getattr(f, "is_hypothesis_test", False)]
    assert given, f"{module} has no Hypothesis test"
    assert settings.get_profile("ci") == settings.default  # the suite's loaded profile
    assert settings.default.derandomize
