"""`Loft` as recorded (M2b Task 4, spec §3.4): pure Python, no geometry.
Its sections, whether its sides are keyed, its roles, and argument checks.
Evaluation is in `tests/kernel/test_loft.py`."""
import pytest

from aicad.core.datums import Datum
from aicad.core.features import Box, Loft
from aicad.core.graph import ModelError, Ref, SideRef
from aicad.core.part import Assembly, Part
from aicad.core.pattern import Pose
from aicad.core.sketch import Sketch
from aicad.core.units import mm
from aicad.errors import UnknownRoleError


def _bad_args(make) -> ModelError:
    with pytest.raises(ModelError) as exc:
        make()
    assert exc.value.code == "bad-feature-args"
    return exc.value


def _tray(make):
    class Tray(Part):
        def build(self):
            self.transition = make(self)

    return Tray()


RECT = lambda: Sketch.rect(40 * mm, 40 * mm)  # noqa: E731
TOP = lambda: Sketch.rect(20 * mm, 20 * mm).at(0 * mm, 0 * mm, 30 * mm)  # noqa: E731


# --- argument checks -------------------------------------------------------------------------------


def test_a_loft_needs_two_sections():
    err = _bad_args(lambda: Loft([Sketch.rect(4 * mm, 4 * mm)]))
    assert err.message == "a Loft needs at least 2 sections, got 1"
    assert err.source is not None and err.source.startswith(__file__)


def test_a_loft_section_must_be_a_sketch():
    err = _bad_args(lambda: Loft([Sketch.rect(4 * mm, 4 * mm), Box(4 * mm, 4 * mm, 4 * mm)]))
    assert err.message == "Loft section 1 must be a Sketch, got a Box"


def test_loft_sections_must_be_a_list():
    err = _bad_args(lambda: Loft(Sketch.rect(4 * mm, 4 * mm)))
    assert err.message == "Loft sections must be a list of placed Sketches, got a Sketch"


def test_an_unclosed_path_section_is_refused_as_extrude_refuses_it():
    open_path = Sketch.path(start=(0 * mm, 0 * mm)).line_to((10 * mm, 0 * mm)).line_to((10 * mm, 5 * mm))
    with pytest.raises(ModelError) as exc:
        Loft([Sketch.rect(4 * mm, 4 * mm), open_path])
    assert exc.value.code == "invalid-sketch"
    assert str(exc.value) == open_path.not_closed(None).message
    assert exc.value.source.startswith(__file__)


def test_ruled_and_cut_must_be_bools():
    assert _bad_args(lambda: Loft([RECT(), TOP()], ruled=1)).message == "Loft ruled= must be True or False, got 1"
    assert _bad_args(lambda: Loft([RECT(), TOP()], cut="yes")).message == (
        "Loft cut= must be True or False, got 'yes'")


REPEAT = ("a Loft section is one placed sketch; to repeat a loft, put it in a Part and pattern the part "
          "(Part(...).at_each(poses))")


def test_a_section_placed_at_each_is_refused():
    err = _bad_args(lambda: Loft([RECT(), Sketch.rect(20 * mm, 20 * mm).at_each([Pose(0 * mm, 0 * mm, 30 * mm),
                                                                             Pose(5 * mm, 0 * mm, 30 * mm)])]))
    assert err.message == REPEAT


def test_a_section_placed_on_a_datum_pattern_is_refused():
    class Levels(Part):
        def build(self):
            self.levels = Datum.offsets(self.origin, [10 * mm, 20 * mm])
            self.transition = Loft([RECT(), Sketch.rect(20 * mm, 20 * mm).on(self.levels)])

    with pytest.raises(ModelError) as exc:
        Levels().record()
    assert exc.value.code == "bad-feature-args"
    assert exc.value.message == REPEAT


def test_a_loft_has_no_placement_of_its_own():
    p = _tray(lambda s: Loft([RECT(), TOP()])).record()
    with pytest.raises(ModelError) as exc:
        p.transition.at(0 * mm, 0 * mm)
    assert exc.value.code == "bad-feature-args"
    assert "place its sections instead" in str(exc.value)


# --- keys and roles --------------------------------------------------------------------------------


def test_rect_to_rect_is_keyed():
    p = _tray(lambda s: Loft([RECT(), TOP()])).record()
    assert p.transition.keyed
    assert p.transition.role_names() == ["start", "end", "side[+u]", "side[-u]", "side[+v]", "side[-v]"]
    assert isinstance(p.transition.side, SideRef)
    assert p.transition.side["+u"].tag == Ref(p.transition, "side", key="+u").tag
    assert isinstance(p.transition.start, Ref) and p.transition.end.role == "end"
    assert len(p.transition.sections) == 2 and isinstance(p.transition.sections, tuple)


def test_rect_to_circle_is_not_keyed():
    p = _tray(lambda s: Loft([RECT(), Sketch.circle(10 * mm).at(0 * mm, 0 * mm, 30 * mm)])).record()
    assert not p.transition.keyed
    assert p.transition.role_names() == ["start", "end", "side"]


def test_circle_to_circle_is_keyed_with_plain_side():
    p = _tray(lambda s: Loft([Sketch.circle(20 * mm), Sketch.circle(10 * mm).at(0 * mm, 0 * mm, 30 * mm)])).record()
    assert p.transition.keyed
    assert p.transition.role_names() == ["start", "end", "side"]


def test_hexagon_to_hexagon_is_keyed():
    p = _tray(lambda s: Loft([Sketch.polygon(6, across_flats=40 * mm),
                              Sketch.polygon(6, across_flats=20 * mm).at(0 * mm, 0 * mm, 30 * mm)])).record()
    assert p.transition.keyed
    assert p.transition.role_names() == ["start", "end", *(f"side[{i}]" for i in range(6))]
    assert p.transition.side[3].key == 3


def test_keys_compare_by_type_too():
    """Keys 0, 1, 2 (a triangle's) and "0", "1", "2" have the same text
    but are not the same keys."""
    import dataclasses

    tri = Sketch.polygon(3, across_flats=40 * mm)
    texts = dataclasses.replace(Sketch.polygon(3, across_flats=20 * mm), keys=("0", "1", "2"))
    p = _tray(lambda s: Loft([tri, texts.at(0 * mm, 0 * mm, 30 * mm)])).record()
    assert not p.transition.keyed
    q = _tray(lambda s: Loft([tri, Sketch.polygon(3, across_flats=20 * mm).at(0 * mm, 0 * mm, 30 * mm)])).record()
    assert q.transition.keyed


def test_side_key_of_an_unkeyed_loft_is_unknown_role_saying_why():
    p = _tray(lambda s: Loft([RECT(), Sketch.circle(10 * mm).at(0 * mm, 0 * mm, 30 * mm)])).record()
    with pytest.raises(UnknownRoleError) as exc:
        p.transition.side["+u"]
    assert exc.value.code == "unknown-role"
    assert str(exc.value) == (
        "tray.transition.side has no key '+u': its sections have different keys (section 0 rect: +u, -u, +v, -v; "
        "section 1 circle: none), so its sides are only side")


def test_side_key_a_keyed_loft_lacks_lists_its_keys():
    p = _tray(lambda s: Loft([RECT(), TOP()])).record()
    with pytest.raises(UnknownRoleError, match=r"tray.transition.side has no key 7 \(keys: \+u, -u, \+v, -v\)"):
        p.transition.side[7]
    q = _tray(lambda s: Loft([Sketch.circle(20 * mm), Sketch.circle(10 * mm).at(0 * mm, 0 * mm, 30 * mm)])).record()
    with pytest.raises(UnknownRoleError, match=r"its sections are circles, with one side: use side"):
        q.transition.side["+u"]


def test_inputs_are_every_sections_placement():
    class OnBlock(Part):
        def build(self):
            self.block = Box(40 * mm, 40 * mm, 20 * mm)
            self.pocket = Loft([Sketch.rect(20 * mm, 20 * mm).on(self.block.top),
                                Sketch.rect(10 * mm, 10 * mm).on(self.block.top, lift=-10 * mm)], cut=True)

    p = OnBlock().record()
    assert [r.tag for r in p.pocket.inputs()] == [p.block.top.tag, p.block.top.tag]
    assert p.pocket.cut and not p.pocket.ruled


def test_an_assembly_cannot_record_a_loft():
    class Tray(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    class Kit(Assembly):
        def build(self):
            self.tray = Tray()
            self.transition = Loft([RECT(), TOP()])

    with pytest.raises(ModelError) as exc:
        Kit().record()
    assert exc.value.code == "assembly-feature"
    assert str(exc.value).startswith("kit.transition: an Assembly has no body, so it cannot record the Loft "
                                     "'transition'")
