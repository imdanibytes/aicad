"""`aicad help addressing` (D1 Task 8, spec §5): one page, every snippet in it built (tests/addressing/parts.py); the
refusals that touch its rules end "(aicad help addressing)"; Holes.through(<a datum>) drills from its plane."""
from pathlib import Path

import pytest

from aicad import Box, Holes, Part, build, hole, M3, mm, xyz
from aicad.help.pages import ADDRESSING, SNIPPETS, addressing_text
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import volume
from aicad.profile import Profile
from tests.addressing.parts import Base, Joined, Pad, Plate

FDM = Profile(process="fdm")
WORKED = (Path(__file__).parent / "parts.py").read_text(encoding="utf-8")


def test_every_snippet_is_in_the_page_and_the_worked_file():
    text = addressing_text()
    for snippet in SNIPPETS:
        assert snippet in text and snippet in WORKED, snippet
    for rule in ("split", "xyz", "at_each", "Pose", "through(", "port", "screw_fits", "one through hole per into hole"):
        assert rule in text, rule


@pytest.mark.parametrize("part", [Joined, Plate], ids=lambda c: c.__name__)
def test_the_worked_parts_build_clean(part):
    result = build(part(), FDM)
    assert result.ok, [d.message for d in result.diagnostics]
    assert not [d for d in result.diagnostics if d.level in ("error", "warning")], \
        [(d.code, d.message) for d in result.diagnostics]
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]


def test_holes_through_a_datum_drill_from_its_plane():
    with_traps, plain = evaluate(Base()), evaluate(type("NoTraps", (Base,), {"build": _no_traps})())
    assert volume(plain.body.shape) - volume(with_traps.body.shape) > 2 * 30  # two traps (pockets and bores)


def _no_traps(self):
    self.block = Box(40 * mm, 20 * mm, 10 * mm)
    self.pedestal = Box(6 * mm, 20 * mm, 6 * mm).on(self.block.top)


def test_a_split_face_refusal_ends_with_the_page():
    class Split(Part):
        def build(self):
            self.block = Box(40 * mm, 20 * mm, 10 * mm)
            self.pedestal = Box(6 * mm, 20 * mm, 6 * mm).on(self.block.top)
            self.cap = Box(4 * mm, 4 * mm, 2 * mm).on(self.block.top)

    from aicad.refs.faceset import ReferenceCardinalityError

    with pytest.raises(ReferenceCardinalityError) as exc:
        evaluate(Split())
    assert exc.value.message.endswith(ADDRESSING), exc.value.message


def test_an_xyz_on_a_pattern_ends_with_the_page():
    from aicad.core.xyz import PointError

    class Pattern(Plate):
        def build(self):
            super().build()
            self.more = Holes(hole.clearance(M3), at=[xyz(x=1 * mm, y=1 * mm)]).through(self.bosses.top)

    with pytest.raises(PointError) as exc:
        Pattern().record()
    assert exc.value.message.endswith(ADDRESSING), exc.value.message


def test_a_childs_port_as_a_features_input_ends_with_the_page():
    from aicad.core.graph import EncapsulationError

    class Perched(Part):
        def build(self):
            self.pad = Pad()
            self.cap = Box(2 * mm, 2 * mm, 2 * mm).on(self.pad.slab.top)

    with pytest.raises(EncapsulationError) as exc:
        Perched().record()
    assert exc.value.message.endswith(ADDRESSING), exc.value.message


def test_screw_fits_on_a_grandchild_ends_with_the_page():
    from aicad import Assembly, screw_fits

    class Inner(Assembly):
        def build(self):
            self.base = Base()

    class Outer(Assembly):
        def build(self):
            self.inner = Inner()
            self.pad = Pad()

        def checks(self):
            yield screw_fits(M3, 10 * mm, through=self.pad.screw, into=self.inner.base.left_trap)

    [check] = [c for c in build(Outer(), FDM).checks if "screw" in c.name or c.code == "encapsulation"]
    assert check.status == "fail" and check.message.endswith(ADDRESSING), check.message
