"""The enclosure example (`examples/enclosure`): its golden (`tests/examples/golden.py`)."""
from tests.examples.golden import golden_test

test_unchanged = golden_test("enclosure/parts/enclosure.py", "enclosure/parts/pcb.py")
