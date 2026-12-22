"""What a pattern's grid costs, in the kernel's own steps (`test_pattern_batching`, `test_derived_batch`)."""
from collections import Counter

from aicad.kernel import feature_apply, nondestructive, op_guards
from aicad.kernel.evaluate import evaluate
from tests.helpers import counted


def assert_grid_steps(monkeypatch, make):
    """`make(n)`, a part with one n x n pattern on it, costs the same booleans at 100 instances as at 25, and at most
    two volume readings and one frame an instance more; the 100 one and its build."""
    def built(n):
        part, steps = make(n), Counter()
        with monkeypatch.context() as patch:
            counted(patch, steps, nondestructive, "_finished", "intersected")
            counted(patch, steps, op_guards, "_require_sound", "_guard_volume")
            counted(patch, steps, feature_apply, "_instance_frame", "fuse", "extrude_cut")
            return part, evaluate(part), steps

    _, _, few = built(5)
    part, result, many = built(10)
    grew = many - few
    assert grew == {"_instance_frame": 75, "_guard_volume": grew["_guard_volume"]}, (few, many)
    assert grew["_guard_volume"] <= 2 * 75, (few, many)
    return part, result
