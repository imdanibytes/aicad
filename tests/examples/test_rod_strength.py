"""The engine's connecting rod under its sims (`examples/engine/parts/rod_strength.py`), its model and lighter checks held
to their recorded result. Its stress solve takes 44 minutes on 4 CPUs, so no test runs it (`golden.LEVELS`): by hand, on
23 December 2026, it read the rod at 182% of what it can take for ever. `tests/solid` holds the solver itself to
published answers."""
from tests.examples.golden import golden_test

test_unchanged = golden_test("engine/parts/rod_strength.py")
