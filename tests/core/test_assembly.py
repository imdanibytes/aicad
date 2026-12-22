"""`Assembly` (spec §3.1), the deprecated `Part` with child parts (§3.7) and
the recording side of placing children with `.at()` / `.on()` (§3.3).
Geometry is in tests/kernel/test_child_placement.py."""
import pytest

import aicad
from aicad import Box, Datum, Part, deg, fits, mm
from aicad.core.graph import EncapsulationError, ModelError, ReservedNameError
from aicad.core.part import Assembly
from aicad.core.part_class import makes_body
from aicad.diagnostics import ADVISORY, allowable, STOPPING, WARNING
from aicad.project import load_part_class


class Plate(Part):
    def build(self):
        self.plate = Box(20 * mm, 10 * mm, 2 * mm)
        self.port("top", self.plate.top)


class Leaf(Part):
    def build(self):
        self.plate = Box(20 * mm, 10 * mm, 2 * mm)


class Kit(Assembly):
    def build(self):
        self.a = Leaf()
        self.b = Leaf().at(30 * mm, 0 * mm)


def _record_error(part) -> ModelError:
    with pytest.raises(aicad.core.graph.AicadError) as info:
        part.record()
    return info.value


# --- Assembly ------------------------------------------------------------------------------------------


def test_assembly_is_a_part_subclass_and_exported():
    assert issubclass(Assembly, Part)
    assert aicad.Assembly is Assembly
    assert "Assembly" in aicad.__all__


def test_kind_is_part_or_assembly():
    assert Plate().kind == "part"
    assert Kit().kind == "assembly"


def test_kind_is_reserved():
    class Bad(Part):
        def build(self):
            self.kind = Box(1 * mm, 1 * mm, 1 * mm)

    with pytest.raises(ReservedNameError):
        Bad().record()


def test_every_feature_but_an_assemblys_own_makes_a_body():
    from aicad import Skin, StepFile, Thread, WrenchFlats, Wrap
    from aicad.core.boolean import Cut, Meeting
    from aicad.core.features import Chamfer, Cylinder, Extrude, Fillet, Holes, Shell

    for cls in (Box, Cylinder, Extrude, Holes, Fillet, Chamfer, Shell, Skin, StepFile, Thread, WrenchFlats, Wrap):
        assert makes_body(object.__new__(cls)), cls
    for cls in (Datum, Cut, Meeting, Part):
        assert not makes_body(object.__new__(cls)), cls


def test_an_assembly_recording_a_box_is_assembly_feature():
    class Enclosure(Assembly):
        def build(self):
            self.plate = Box(10 * mm, 10 * mm, 1 * mm)

    err = _record_error(Enclosure())
    assert err.code == "assembly-feature"
    assert str(err) == ("enclosure.plate: an Assembly has no body, so it cannot record the Box 'plate'; put it in a "
                        "Part and add that part here")
    assert err.source.endswith(f"test_assembly.py:{Enclosure.build.__code__.co_firstlineno + 1}")


def test_assembly_feature_is_stopping():
    assert "assembly-feature" in STOPPING


def test_an_assembly_may_record_a_datum():
    class Rack(Assembly):
        def build(self):
            self.level = Datum.offset(self.origin, 10 * mm)
            self.a = Plate()

    rack = Rack().record()
    assert [f.name for f in rack.features] == ["level"]
    built = aicad.evaluate(rack)
    assert built.body is None
    assert built.frame_of(rack.level).origin == pytest.approx((0, 0, 10))


def test_an_assembly_builds_with_no_body_and_no_deprecation():
    result = aicad.build(Kit())
    assert result.ok, result
    assert result.built.body is None
    assert result.diagnostics == []


# --- the deprecated Part with children -----------------------------------------------------------------


class Enclosure(Part):
    def build(self):
        self.a = Leaf()
        self.b = Leaf().at(30 * mm, 0 * mm)


class BracketKit(Part):
    def build(self):
        self.base = Box(50 * mm, 20 * mm, 2 * mm)
        self.a = Leaf()


def _deprecated(result):
    return [d for d in result.diagnostics if d.code == "deprecated"]


def test_a_part_with_children_and_no_body_is_deprecated():
    result = aicad.build(Enclosure())
    assert result.ok, result
    (d,) = _deprecated(result)
    assert d.level == WARNING and d.path == "enclosure" and d.source == Enclosure._source
    assert d.message == ("enclosure is a Part with child parts and no body: declare it class Enclosure(Assembly) "
                         "(a Part with child parts is an error from M3)")
    assert result.diagnostics == [d]


def test_a_part_with_a_body_and_children_is_deprecated():
    result = aicad.build(BracketKit())
    assert result.ok, result
    (d,) = _deprecated(result)
    assert d.path == "bracket_kit" and d.source == BracketKit._source
    assert d.message == ("bracket_kit has a body and child parts: move the body into its own Part and make "
                         "bracket_kit an Assembly (a Part with child parts is an error from M3)")


def test_a_part_without_children_is_not_deprecated():
    assert _deprecated(aicad.build(Plate())) == []


def test_a_nested_deprecated_part_reports_at_its_own_path():
    class Outer(Assembly):
        def build(self):
            self.inner = Enclosure()

    result = aicad.build(Outer())
    assert [(d.path, d.code) for d in result.diagnostics] == [("outer.inner", "deprecated")]


def test_deprecated_is_advisory_and_cannot_be_allowed():
    assert "deprecated" in ADVISORY and "deprecated" not in allowable()

    class Allowing(Part):
        def build(self):
            self.a = Plate()
            self.allow("deprecated", reason="migrating later")

    err = _record_error(Allowing())
    assert err.code == "cannot-allow"
    assert "'deprecated': it is advice that never fails the build; act on it instead" in err.message


def test_deprecated_is_reported_on_a_failed_build_too():
    class Top(Assembly):
        def build(self):
            self.ok = Enclosure()
            self.bad = Bad()

    class Bad(Part):
        def build(self):
            self.plate = Box(1 * mm, 1 * mm, 1 * mm)
            self.hole = Box(1 * mm, 1 * mm, 1 * mm).on(self.nope)  # unknown-role while recording

    result = aicad.build(Top())
    assert not result.ok
    assert [d.code for d in result.diagnostics] == ["unknown-role", "deprecated"]
    assert result.diagnostics[1].path == "top.ok"


# --- placing children (recording) ----------------------------------------------------------------------


def test_at_records_a_placement_and_returns_the_child():
    kit = Kit().record()
    assert kit.a._placement is None
    p = kit.b._placement
    assert (p.ref, p.offset, p.lift, p.turn) == (None, (30.0, 0.0), 0.0, 0.0)
    assert p.source.endswith(f"test_assembly.py:{Kit.build.__code__.co_firstlineno + 2}")


def test_a_port_a_child_is_placed_on_is_used():
    class Shelf(Assembly):
        def build(self):
            self.a = Plate()
            self.b = Leaf().on(self.a.top)

    assert aicad.build(Shelf()).diagnostics == []


def test_a_second_at_is_bad_joint():
    class Shelf(Assembly):
        def build(self):
            self.back = Plate().at(1 * mm, 0 * mm)
            self.back.at(2 * mm, 0 * mm)

    err = _record_error(Shelf())
    first = Shelf.build.__code__.co_firstlineno + 1
    assert err.code == "bad-joint" and "bad-joint" in STOPPING
    assert err.message.startswith("shelf.back is already placed (by .at() at ")
    assert err.message.endswith(f"test_assembly.py:{first})")


def test_on_after_at_is_bad_joint():
    class Shelf(Assembly):
        def build(self):
            self.back = Plate().at(1 * mm, 0 * mm).on(self.origin)

    err = _record_error(Shelf())
    assert err.code == "bad-joint" and "is already placed (by .at() at " in err.message


def test_placing_a_mated_child_is_bad_joint():
    class Shelf(Part):
        def build(self):
            self.a = Plate()
            self.b = Plate()
            aicad.mate(self.a.top, self.b.top)
            self.b.at(1 * mm, 0 * mm)

    err = _record_error(Shelf())
    assert err.code == "bad-joint" and err.message.startswith("shelf.b is already placed (by mate() at ")


def test_mating_a_placed_child_is_bad_joint():
    class Shelf(Part):
        def build(self):
            self.a = Plate()
            self.b = Plate().at(1 * mm, 0 * mm)
            aicad.mate(self.a.top, self.b.top)

    err = _record_error(Shelf())
    assert err.code == "bad-joint" and err.message.startswith("shelf.b is already placed (by .at() at ")


def test_on_a_childs_face_is_encapsulation():
    class Shelf(Assembly):
        def build(self):
            self.a = Plate()
            self.b = Plate().on(self.a.plate.top)

    err = _record_error(Shelf())
    assert isinstance(err, EncapsulationError)
    assert "shelf.a.plate.top" in err.message and "internal to shelf.a" in err.message


def test_on_a_childs_origin_is_encapsulation():
    class Shelf(Assembly):
        def build(self):
            self.a = Plate()
            self.b = Plate().on(self.a.origin)

    err = _record_error(Shelf())
    assert isinstance(err, EncapsulationError)
    assert "shelf.a.origin" in err.message and "port" in err.message


def test_on_a_grandchilds_port_is_encapsulation():
    class Mid(Assembly):
        def build(self):
            self.p = Plate()

    class Shelf(Assembly):
        def build(self):
            self.m = Mid()
            self.b = Plate().on(self.m.p.top)

    err = _record_error(Shelf())
    assert isinstance(err, EncapsulationError) and "shelf.m.p.top" in err.message


def test_on_its_own_port_is_bad_joint():
    class Shelf(Assembly):
        def build(self):
            self.a = Plate()
            self.a.on(self.a.top)

    err = _record_error(Shelf())
    assert err.code == "bad-joint" and "shelf.a" in err.message


def test_on_something_that_is_not_a_frame_is_bad_feature_args():
    class Shelf(Assembly):
        def build(self):
            self.a = Plate().on(3 * mm)

    assert _record_error(Shelf()).code == "bad-feature-args"


def test_on_checks_its_arguments():
    with pytest.raises(ModelError) as info:
        Plate().on(None, offset=(1 * mm,))
    assert info.value.code == "bad-feature-args"
    with pytest.raises(aicad.core.graph.AicadError) as info:
        Plate().at(1 * mm, 0 * mm, turn=3 * mm)
    assert info.value.code == "unit-mismatch"


@pytest.mark.parametrize("name", ["at", "on", "at_each", "kind", "origin"])
def test_placement_names_are_reserved_for_features_and_children(name):
    class Bad(Assembly):
        def build(self):
            setattr(self, name, Plate())

    err = _record_error(Bad())
    assert err.code == "reserved-name"


def test_at_is_reserved_with_a_reason():
    class Bad(Part):
        def build(self):
            self.at = Box(1 * mm, 1 * mm, 1 * mm)

    err = _record_error(Bad())
    assert err.message == ("'at' is reserved by aicad (it places a part: .at(x, y, z)); use a different attribute, "
                           "e.g. 'at_pos'")


@pytest.mark.parametrize("name", ["at", "on", "at_each", "kind"])
def test_placement_names_are_reserved_for_ports_and_params(name):
    class BadPort(Part):
        def build(self):
            self.plate = Box(1 * mm, 1 * mm, 1 * mm)
            self.port(name, self.plate.top)

    assert _record_error(BadPort()).code == "reserved-name"
    with pytest.raises(ReservedNameError):
        type("BadParam", (Part,), {"__annotations__": {name: aicad.Length}, name: 1 * mm,
                                   "build": lambda self: None})


# --- checks and loading --------------------------------------------------------------------------------


def test_fits_inside_an_assembly_is_needs_body():
    class Box2(Assembly):
        def build(self):
            self.lid = Plate()

        def checks(self):
            yield fits(self.lid, inside=self)

    result = aicad.build(Box2())
    (check,) = result.checks
    assert not check.passed and check.code == "needs-body"
    assert check.message.endswith("an Assembly has no body; name the part to fit inside")


def test_a_file_defining_one_assembly_loads_it(tmp_path):
    (tmp_path / "project.toml").write_text("[project]\n")
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "kit.py").write_text(
        "from aicad import Assembly, Box, Part, mm\n\n\n"
        "class Kit(Assembly):\n"
        "    def build(self):\n"
        "        self.a = Plate()\n\n\n"
        "class Plate(Part):\n"
        "    def build(self):\n"
        "        self.plate = Box(1 * mm, 1 * mm, 1 * mm)\n\n\n"
        "__main_part__ = Kit\n"
    )
    (tmp_path / "parts" / "only.py").write_text(
        "from aicad import Assembly\n"
        "from parts.kit import Plate\n\n\n"
        "class Only(Assembly):\n"
        "    def build(self):\n"
        "        self.a = Plate()\n"
    )
    assert load_part_class("parts/kit.py", root=tmp_path).__name__ == "Kit"
    assert load_part_class("parts/only.py", root=tmp_path).__name__ == "Only"


# --- fix round 1 ---------------------------------------------------------------------------------------


class SelfPlacing(Part):
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 4 * mm)
        self.at(50 * mm, 0 * mm)  # marker: self-at


def test_a_root_part_placing_itself_is_bad_joint():
    result = aicad.build(SelfPlacing())
    (d,) = result.diagnostics
    assert not result.ok and d.code == "bad-joint" and d.path == "self_placing"
    assert d.message == "self_placing cannot place itself: its parent places it (.at()/.on() in the parent's build())"
    assert d.source.endswith(f"test_assembly.py:{SelfPlacing.build.__code__.co_firstlineno + 2}")


def test_a_child_part_placing_itself_is_bad_joint():
    class Holder(Assembly):
        def build(self):
            self.k = SelfPlacing()

    (d,) = aicad.build(Holder()).diagnostics
    assert d.code == "bad-joint" and d.path == "holder.k"
    assert d.message == "holder.k cannot place itself: its parent places it (.at()/.on() in the parent's build())"


def test_a_root_placed_from_outside_is_bad_joint():
    result = aicad.build(Leaf().at(5 * mm, 0 * mm))
    (d,) = result.diagnostics
    assert not result.ok and d.code == "bad-joint" and d.path == "leaf"
    assert d.message.startswith("leaf is the root part, so nothing places it")


def test_placing_on_a_port_of_an_unassigned_part_is_unassigned_feature():
    class Shelf(Assembly):
        def build(self):
            b = Plate()
            self.a = Leaf().on(b.top)
            self.b = b

    err = _record_error(Shelf())
    assert err.code == "unassigned-feature"
    assert err.message == ("shelf.a is placed on plate.top: plate is not assigned yet; assign it to self.<name> "
                           "before placing on its ports")


def test_placing_an_unassigned_child_twice_names_its_path():
    class Shelf(Assembly):
        def build(self):
            self.back = Leaf().at(1 * mm, 0 * mm).at(2 * mm, 0 * mm)

    err = _record_error(Shelf())
    assert err.code == "bad-joint" and err.path == "shelf.back"
    assert err.message.startswith("shelf.back is already placed (by .at() at ")
