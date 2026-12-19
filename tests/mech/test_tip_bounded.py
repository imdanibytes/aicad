"""R2 fix C (T4 I3 and T7 I1, the controller's decision): an unclassified joint in `tip_ok`'s loop (the router's
machined foot angles) gets a finite, labelled soft end, EN 1993-1-8's nominally pinned limit S·L/(E·I) = 0.5 over the
member it joins (typical): never rigid at the soft end, never pinned inside the band; pinned stays the outer bound. It
was rigid at every end, so a pass "even at the soft end" could rest on a joint only pinning would fail."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")


@pytest.fixture(scope="module")
def wood(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("b") / "router", ignore=IGNORE))
    [c] = [c for c in build_file("parts/router.py", root=root, only=["tip_ok wood"]).checks
           if c.name == "tip_ok wood"]
    return c


def _ends(value: str) -> tuple:
    """A term input's stiff and soft ends (µm): "0.0332µm–19.6µm, 8% (bounded): ..."."""
    lo, hi = value.split(",")[0].split("–")
    return float(lo.removesuffix("µm")), float(hi.removesuffix("µm"))


def test_the_feet_are_bounded_rigid_to_ec3s_nominally_pinned_limit(wood):
    feet = [i for i in wood.inputs if i.name.endswith(": the Base–FootBracket joints")]
    assert len(feet) == 3, [i.name for i in wood.inputs]
    for i in feet:
        assert "rigid to EN 1993-1-8's nominally pinned limit, S·L/(E·I) = 0.5 over the member each joins (" in \
            i.value and " kN·m/rad), typical; pinned only in the outer bound" in i.value, i.value
    [z] = [i for i in feet if i.name.startswith("along z")]
    stiff, soft = _ends(z.value)
    # a finite soft end that moves the tip, not rigid; its stiff end rigid. R2 fix D: with the feet's brackets sliced
    # (no longer blocks) the rigid end's share reads 0.115µm, not 0.0122, against 6.07µm soft (53x): was 100x
    assert soft > 1.0 and stiff < 0.2 and soft > 30 * stiff, z.value
    assert "outer bounds a mechanism at " in wood.message  # pinned stays the outer bound
