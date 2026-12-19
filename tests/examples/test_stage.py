"""The stage example (`examples/stage`): its golden (`tests/examples/golden.py`)."""
from tests.examples.golden import golden_test

test_unchanged = golden_test("stage/parts/carriage.py", "stage/parts/frame.py", "stage/parts/plate.py", "stage/parts/stage.py")
