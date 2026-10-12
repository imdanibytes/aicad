"""`joint()` (spec §3.6), `mate()` as its deprecated alias (§3.7), and the
frame-valued ports it joins (§3.2): the recording side. Geometry is in
tests/kernel/test_joint.py."""
import pytest

import aicad
from aicad import Assembly, Box, Datum, Part, deg, joint, mate, mm
from aicad.core.graph import AicadError, EncapsulationError, ModelError
from aicad.core.part import Joint, Mate, Port


class Plate(Part):
    def build(self):
        self.base = Box(20 * mm, 10 * mm, 2 * mm)
        self.level = Datum.offset(self.base.top, 5 * mm)
        self.tilt = Datum.frame(at=(1 * mm, 2 * mm, 3 * mm), normal="+x")
        self.port("top", self.base.top)
        self.port("bottom", self.base.bottom)


class Exposed(Part):
    """A part that exposes its origin as a port (spec §3.2)."""

    def build(self):
        self.base = Box(20 * mm, 10 * mm, 2 * mm)
        self.port("origin", self.origin)
        self.port("top", self.base.top)


def _error(part) -> AicadError:
    with pytest.raises(AicadError) as info:
        part.record()
    return info.value


def _line(fn, offset: int) -> str:
    return f"test_joint.py:{fn.__code__.co_firstlineno + offset}"


# --- joint() -------------------------------------------------------------------------------------------


def test_joint_records_its_offset_turn_and_flip():
    class Kit(Assembly):
        def build(self):
            self.a, self.b = Plate(), Plate()
            joint(self.a.top, self.b.bottom, offset=(5 * mm, 0 * mm, 2 * mm), turn=90 * deg, flip=True)

    kit = Kit()
    (j,) = kit.joints
    assert isinstance(j, Joint) and Mate is Joint
    assert (j.anchor, j.moving) == (kit.a.top, kit.b.bottom)
    assert (j.offset, j.turn, j.flip) == ((5.0, 0.0, 2.0), 90.0, True)
    assert j._source.endswith(_line(Kit.build, 2))


def test_joint_is_exported():
    assert aicad.joint is joint and "joint" in aicad.__all__ and "mate" in aicad.__all__


def test_joint_outside_build_is_bad_joint():
    a = Plate()
    with pytest.raises(ModelError) as info:
        joint(a.top, a.bottom)
    assert info.value.code == "bad-joint" and "joint() can only be called inside build()" in info.value.message


def test_joint_of_a_box_is_bad_joint():
    class Kit(Assembly):
        def build(self):
            self.a, self.b = Plate(), Plate()
            joint(self.a.base, self.b.bottom)

    err = _error(Kit())
    assert err.code == "bad-joint" and "joint() takes ports or datums" in err.message


def test_joint_of_a_non_reference_is_bad_joint():
    class Kit(Assembly):
        def build(self):
            self.a = Plate()
            joint(42, self.a.bottom)

    assert _error(Kit()).code == "bad-joint"


def test_a_child_placed_by_at_then_jointed_names_the_at_line():
    class Kit(Assembly):
        def build(self):
            self.a = Plate()
            self.b = Plate().at(10 * mm, 0 * mm)
            joint(self.a.top, self.b.bottom)

    err = _error(Kit())
    assert err.code == "bad-joint"
    assert err.message.startswith("kit.b is already placed (by .at() at ")
    assert _line(Kit.build, 2) in err.message
    assert err.source.endswith(_line(Kit.build, 3))


def test_two_joints_moving_one_child_is_bad_joint_naming_the_first():
    class Kit(Assembly):
        def build(self):
            self.a, self.b, self.c = Plate(), Plate(), Plate()
            joint(self.a.top, self.c.bottom)
            joint(self.b.top, self.c.bottom)

    err = _error(Kit())
    assert err.code == "bad-joint"
    assert "kit.c is already placed by another joint" in err.message and _line(Kit.build, 2) in err.message


def test_at_after_a_joint_names_the_joint():
    class Kit(Assembly):
        def build(self):
            self.a, self.b = Plate(), Plate()
            joint(self.a.top, self.b.bottom)
            self.b.at(1 * mm, 0 * mm)

    err = _error(Kit())
    assert err.code == "bad-joint" and err.message.startswith("kit.b is already placed (by joint() at ")


def test_a_part_jointed_to_itself_is_bad_joint():
    class Kit(Assembly):
        def build(self):
            self.a = Plate()
            joint(self.a.top, self.a.bottom)

    err = _error(Kit())
    assert err.code == "bad-joint" and "cannot joint kit.a to itself" in err.message


def test_a_childs_datum_as_anchor_is_encapsulation():
    class Kit(Assembly):
        def build(self):
            self.a, self.b = Plate(), Plate()
            joint(self.a.level, self.b.bottom)

    err = _error(Kit())
    assert isinstance(err, EncapsulationError) and err.code == "encapsulation"
    assert "kit.a.level" in err.message and "top, bottom" in err.message


def test_a_childs_face_is_encapsulation():
    class Kit(Assembly):
        def build(self):
            self.a, self.b = Plate(), Plate()
            joint(self.a.base.top, self.b.bottom)

    err = _error(Kit())
    assert err.code == "encapsulation" and "joint() takes ports or datums" in err.message


def test_a_childs_origin_is_encapsulation_without_an_origin_port():
    class Kit(Assembly):
        def build(self):
            self.a, self.b = Plate(), Plate()
            joint(self.a.origin, self.b.bottom)

    err = _error(Kit())
    assert err.code == "encapsulation" and 'self.port("origin", self.origin)' in err.message


def test_an_origin_port_makes_a_childs_origin_usable():
    class Kit(Assembly):
        def build(self):
            self.a, self.b, self.c = Exposed(), Exposed(), Exposed()
            joint(self.a.origin, self.b.top)  # child.origin is the port the child declared on it
            joint(self.a.top, self.c.ports["origin"])

    kit = Kit()
    first, second = kit.joints
    assert first.anchor is kit.a.ports["origin"] and isinstance(first.anchor, Port)
    assert second.moving is kit.c.ports["origin"]


def test_an_origin_port_makes_on_a_childs_origin_usable():
    class Kit(Assembly):
        def build(self):
            self.a = Exposed()
            self.b = Plate().on(self.a.origin, offset=(1 * mm, 0 * mm))

    kit = Kit()
    assert kit.b._placement.ref is kit.a.ports["origin"]


def test_own_datum_is_an_anchor_but_never_moving():
    class Kit(Assembly):
        def build(self):
            self.level = Datum.offset(self.origin, 10 * mm)
            self.a = Plate()
            joint(self.level, self.a.bottom)

    (j,) = Kit().joints
    assert str(j.anchor) == "kit.level"

    class Bad(Assembly):
        def build(self):
            self.level = Datum.offset(self.origin, 10 * mm)
            self.a = Plate()
            joint(self.a.bottom, self.level)

    assert _error(Bad()).code in ("bad-joint", "encapsulation")


def test_joint_hardware_mismatch_is_port_mismatch():
    from aicad import M3, M4, Bolt

    class Bolted(Part):
        bolt: Bolt = M3

        def build(self):
            self.base = Box(10 * mm, 10 * mm, 2 * mm)
            self.port("mount", self.base.top, hardware=self.bolt)

    class Kit(Assembly):
        def build(self):
            self.a, self.b = Bolted(), Bolted(bolt=M4)
            joint(self.a.mount, self.b.mount)

    assert _error(Kit()).code == "port-mismatch"


def test_joint_offset_must_be_three_lengths():
    class Kit(Assembly):
        def build(self):
            self.a, self.b = Plate(), Plate()
            joint(self.a.top, self.b.bottom, offset=(1 * mm, 2 * mm))

    assert _error(Kit()).code == "bad-joint"


# --- ports ---------------------------------------------------------------------------------------------


def test_port_kinds():
    class Kinds(Part):
        def build(self):
            self.base = Box(20 * mm, 10 * mm, 2 * mm)
            self.level = Datum.offset(self.base.top, 5 * mm)
            self.levels = Datum.offsets(self.base.top, [1 * mm, 2 * mm])
            self.tilt = Datum.frame(at=(1 * mm, 2 * mm, 3 * mm), normal="+x")
            self.port("face", self.base.top)
            self.port("sel", self.base.face("-z"))
            self.port("lvl", self.level)
            self.port("lvl1", self.levels[1])
            self.port("origin", self.origin)
            self.port("frm", self.tilt)

    kinds = {name: p.kind for name, p in Kinds().ports.items()}
    assert kinds == {"face": "face", "sel": "face", "lvl": "datum", "lvl1": "datum", "origin": "datum",
                     "frm": "frame"}


def test_a_forwarded_port_keeps_its_kind():
    class Kit(Assembly):
        def build(self):
            self.a = Plate()
            self.port("fwd", self.a.top)

    class Framed(Part):
        def build(self):
            self.tilt = Datum.frame(normal="+y")
            self.port("f", self.tilt)

    class Kit2(Assembly):
        def build(self):
            self.a = Framed()
            self.port("fwd", self.a.f)
            self.level = Datum.offset(self.origin, 3 * mm)
            self.port("lvl", self.level)

    assert Kit().ports["fwd"].kind == "face"
    kit2 = Kit2()
    assert kit2.ports["fwd"].kind == "frame" and kit2.ports["fwd"].via is kit2.a.f
    assert kit2.ports["lvl"].kind == "datum"


def test_port_of_a_box_feature_is_bad_port():
    class Bracket(Part):
        def build(self):
            self.base = Box(20 * mm, 10 * mm, 2 * mm)
            self.port("mount", self.base)

    err = _error(Bracket())
    assert err.code == "bad-port"
    assert str(err).startswith("bracket.mount: ")
    assert err.message == ("port() takes a face, a datum, a frame, a Holes feature, a child part or a mech motion, "
                           "got the Box 'base'")


def test_port_of_a_part_not_below_is_bad_port():
    # A1: a port on a child part is an export (tests/core/test_exports.py); one on a part not below is refused
    class Kit(Assembly):
        def build(self):
            self.port("mount", Plate())

    err = _error(Kit())
    assert err.code == "bad-port" and "which is not below kit" in err.message


def test_port_of_a_non_reference_is_bad_port():
    class Bad(Part):
        def build(self):
            self.base = Box(20 * mm, 10 * mm, 2 * mm)
            self.port("mount", 42)

    assert _error(Bad()).code == "bad-port"


def test_port_of_a_whole_datum_pattern_is_bad_port():
    class Bad(Part):
        def build(self):
            self.base = Box(20 * mm, 10 * mm, 2 * mm)
            self.levels = Datum.offsets(self.base.top, [1 * mm, 2 * mm])
            self.port("lv", self.levels)

    err = _error(Bad())
    assert err.code == "bad-port" and "levels[i]" in err.message


def test_port_of_a_childs_datum_is_encapsulation():
    class Kit(Assembly):
        def build(self):
            self.a = Plate()
            self.port("lvl", self.a.level)

    assert _error(Kit()).code == "encapsulation"


def test_port_of_a_selector_is_a_face_port_and_a_feature_cannot_use_it():
    class Post(Part):
        def build(self):
            self.post = Box(4 * mm, 4 * mm, 10 * mm)
            self.port("floor", self.post.face("-z"))

    class Bad(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 2 * mm)
            self.p = Post()
            self.cap = Box(1 * mm, 1 * mm, 1 * mm).on(self.p.floor.ref)

    assert Post().ports["floor"].kind == "face"
    err = _error(Bad())
    assert err.code == "encapsulation" and "the face of port bad.p.floor" in err.message


# --- mate() --------------------------------------------------------------------------------------------


def test_mate_is_joint_with_one_deprecated_warning_at_its_line():
    class Kit(Assembly):
        def build(self):
            self.a, self.b, self.c = Plate(), Plate(), Plate()
            mate(self.a.top, self.b.bottom)
            joint(self.b.top, self.c.bottom)

    result = aicad.build(Kit())
    rows = [d for d in result.diagnostics if d.code == "deprecated"]
    assert len(rows) == 1
    (d,) = rows
    assert d.level == "warning" and d.path == "kit"
    assert d.message == "mate() is deprecated: use joint(), which means the same (mate() is removed in M3)"
    assert d.source.endswith(_line(Kit.build, 2))
    first, second = Kit().joints
    assert (first.offset, first.turn, first.flip) == ((0.0, 0.0, 0.0), 0.0, False)


def test_mate_reports_once_per_call_site():
    class Kit(Assembly):
        def build(self):
            self.a = Plate()
            self.b = Plate()
            self.c = Plate()
            for moving in (self.b, self.c):
                mate(self.a.top, moving.bottom)

    class Outer(Assembly):
        def build(self):
            self.one, self.two = Kit(), Kit().at(100 * mm, 0 * mm)

    rows = [d for d in aicad.build(Outer()).diagnostics if d.code == "deprecated"]
    assert len(rows) == 1 and rows[0].source.endswith(_line(Kit.build, 5))


def test_mate_errors_are_bad_joint():
    a = Plate()
    with pytest.raises(ModelError) as info:
        mate(a.top, a.bottom)
    assert info.value.code == "bad-joint"


def test_part_mates_is_part_joints():
    class Kit(Assembly):
        def build(self):
            self.a, self.b = Plate(), Plate()
            joint(self.a.top, self.b.bottom)

    kit = Kit()
    assert kit.mates == kit.joints and len(kit.joints) == 1


# --- fix round 1 ---------------------------------------------------------------------------------------


def test_an_origin_port_makes_a_childs_origin_a_datum_base():
    class Kit(Assembly):
        def build(self):
            self.a = Exposed()
            self.lvl = Datum.offset(self.a.origin, 5 * mm)
            self.f = Datum.frame(self.a.origin, at=(1 * mm, 0 * mm, 0 * mm), normal="+x")

    kit = Kit()
    assert kit.lvl.plane is kit.a.ports["origin"] and kit.f.ref is kit.a.ports["origin"]


def test_a_childs_origin_as_a_datum_base_without_a_port_lists_its_ports():
    class Kit(Assembly):
        def build(self):
            self.a = Plate()
            self.lvl = Datum.offset(self.a.origin, 5 * mm)

    err = _error(Kit())
    assert err.code == "encapsulation" and "(top, bottom)" in err.message


def test_a_holes_port_is_a_pattern_port():
    # Task 9 refused it ("not supported yet"); Task 10 makes it a hole-pattern port (spec §3.6)
    from aicad import Holes

    class Drilled(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.h = Holes(3 * mm, at=[(0 * mm, 0 * mm)]).through(self.body.top)
            self.port("hp", self.h)

    drilled = Drilled()
    drilled.record()
    assert drilled.hp.kind == "pattern" and drilled.hp.ref is drilled.h and drilled.hp.face is None


def test_face_is_refused_on_a_non_pattern_port():
    class Framed(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.f = Datum.frame(at=(0 * mm, 0 * mm, 10 * mm))
            self.port("fp", self.f, face=self.body.top)

    err = _error(Framed())
    assert err.code == "bad-port" and "face= is for a hole-pattern port" in err.message
