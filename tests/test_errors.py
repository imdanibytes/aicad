"""One error base (`AicadError`) with codes, paths and source locations."""
import ast
import inspect
from pathlib import Path

import pytest

import aicad
from aicad.core.features import Box, Cylinder, Fillet, Holes, Shell
from aicad.core.graph import EncapsulationError, ModelError
from aicad.core.part import DuplicateNameError, ParamError, Part
from aicad.core.part_joints import mate
from aicad.core.units import UnitError, mm
from aicad.errors import AicadError, UnknownRoleError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.tagged import KernelOpError
from aicad.refs.faceset import ReferenceCardinalityError, ReferenceDiagnostic, UnknownReferenceError

HERE = Path(__file__).name


def test_to_dict_has_every_field_and_renders_quantities():
    err = AicadError(
        "wall too thin", path="shelf.wall", code="thin-wall", source="shelf.py:3", measured=1.5 * mm, expected=2 * mm
    )
    assert str(err) == "shelf.wall: wall too thin"
    assert err.to_dict() == {
        "level": "error",
        "code": "thin-wall",
        "path": "shelf.wall",
        "source": "shelf.py:3",
        "message": "wall too thin",
        "measured": {"value": 1.5, "unit": "mm"},
        "expected": {"value": 2.0, "unit": "mm"},
    }


def test_defaults_without_path_or_code():
    err = AicadError("boom")
    assert str(err) == "boom"
    assert err.code == "error"
    assert err.to_dict() == {
        "level": "error", "code": "error", "path": None, "source": None,
        "message": "boom", "measured": None, "expected": None,
    }


@pytest.mark.parametrize(
    "cls",
    [
        ModelError, EncapsulationError, ParamError, DuplicateNameError, UnitError, UnknownRoleError,
        ReferenceDiagnostic, UnknownReferenceError, ReferenceCardinalityError, KernelOpError,
    ],
)
def test_every_error_class_is_an_aicad_error(cls):
    assert issubclass(cls, AicadError)


def test_builtin_bases_are_kept_where_python_needs_them():
    assert issubclass(UnitError, TypeError)
    assert issubclass(UnknownRoleError, AttributeError)


# --- codes and messages -------------------------------------------------------


class Plate(Part):
    def build(self):
        self.base = Box(40 * mm, 20 * mm, 3 * mm)
        self.port("top", self.base.top)
        self.port("bottom", self.base.bottom)


def test_unknown_role():
    plate = Plate().record()
    with pytest.raises(UnknownRoleError) as exc:
        plate.base.tpo
    assert exc.value.code == "unknown-role"
    assert str(exc.value) == ("plate.base: Box has no face 'tpo' (faces: top, bottom, front, back, left, right; "
                              "also start, end, side[±u], side[±v])")
    assert not hasattr(plate.base, "tpo")


def test_unknown_part_attribute_lists_features_parts_and_ports():
    class Shelf(Part):
        def build(self):
            self.base = Box(40 * mm, 20 * mm, 3 * mm)
            self.left, self.right = Plate(), Plate()

    with pytest.raises(UnknownRoleError) as exc:
        Shelf().lft
    assert exc.value.code == "unknown-role"
    assert str(exc.value) == "shelf has no feature, part, or port 'lft' (features: base; parts: left, right; ports: none)"
    assert not hasattr(Shelf(), "lft")


def test_port_passed_to_on():
    class Perched(Part):
        def build(self):
            self.left = Plate()
            self.cap = Box(2 * mm, 2 * mm, 2 * mm).on(self.left.top)

    with pytest.raises(ModelError) as exc:
        Perched().record()
    assert exc.value.code == "encapsulation"
    assert str(exc.value) == (
        "perched.cap: perched.left.top is a port of the child part perched.left; a feature can only use "
        "perched's own faces: place perched.left with joint() instead (aicad help addressing)"
    )


def test_own_port_passed_to_on_suggests_ref():
    class Perched(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 10 * mm)
            self.port("top", self.base.top)
            self.cap = Box(2 * mm, 2 * mm, 2 * mm).on(self.top)

    with pytest.raises(ModelError) as exc:
        Perched().record()
    assert exc.value.code == "bad-feature-args"
    assert str(exc.value) == "perched.cap: perched.top is a port; use perched.top.ref for its face"


def test_a_child_ports_ref_suggests_joint():
    class Perched(Part):
        def build(self):
            self.left = Plate()
            self.cap = Box(2 * mm, 2 * mm, 2 * mm).on(self.left.top.ref)

    with pytest.raises(ModelError) as exc:
        Perched().record()
    assert exc.value.code == "encapsulation"
    assert str(exc.value) == (
        "perched.cap uses perched.left.base.top, the face of port perched.left.top of the child part perched.left; "
        "a feature can only use perched's own faces: place perched.left with joint() instead (aicad help "
        "addressing)"
    )


def test_following_the_port_advice_does_not_loop():
    """The advice for a child's port is joint(), never `.ref`, which would
    only be refused as internal to the child."""

    class Perched(Part):
        def build(self):
            self.left = Plate()
            self.cap = Box(2 * mm, 2 * mm, 2 * mm).on(self.left.top)

    with pytest.raises(ModelError) as exc:
        Perched().record()
    assert ".ref" not in str(exc.value) and "joint()" in str(exc.value)


@pytest.mark.parametrize(
    "make",
    [
        lambda port: Holes(2 * mm).through(port),
        lambda port: Shell(port, 1 * mm),
        lambda port: Fillet(1 * mm, edges_of=port),
        lambda port: Fillet(1 * mm, edges_between=(port, port)),
    ],
    ids=["holes", "shell", "fillet-edges-of", "fillet-edges-between"],
)
def test_port_passed_where_a_face_is_expected(make):
    class Uses(Part):
        def build(self):
            self.left = Plate()
            self.op = make(self.left.top)

    child_port = r"^uses\.op: uses\.left\.top is a port of the child part uses\.left; .* joint\(\)"
    with pytest.raises(ModelError, match=child_port):
        Uses().record()


def test_holes_without_through():
    class Bare(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.hole = Holes(3 * mm)

    with pytest.raises(ModelError) as exc:
        Bare().record()
    assert exc.value.code == "bad-feature-args"
    assert str(exc.value) == "bare.hole: Holes needs .through(face)"


def test_fillet_needs_exactly_one_edge_selection():
    with pytest.raises(ModelError, match=r"^Fillet needs exactly one of edges_of= or edges_between=$"):
        Fillet(1 * mm)


def test_non_positive_size():
    class Cup(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.hollow = Shell(self.body.top, -2 * mm)

    with pytest.raises(UnitError) as exc:
        Cup().record()
    assert exc.value.code == "invalid-size"
    assert str(exc.value) == "Shell thickness: must be > 0, got -2mm"


def test_wrong_dimension_keeps_unit_mismatch():
    with pytest.raises(UnitError) as exc:
        Box(10, 10 * mm, 10 * mm)
    assert exc.value.code == "unit-mismatch"


def test_fuse_that_does_not_touch_the_body():
    class Split(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.peg = Cylinder(3 * mm, 5 * mm).on(self.body.top, offset=(40 * mm, 0 * mm))

    with pytest.raises(KernelOpError) as exc:
        evaluate(Split())
    assert exc.value.code == "invalid-solid"
    assert str(exc.value) == "split.peg: does not touch the body (result would be 2 separate solids); features join the body in the order build() assigns them: if a later feature connects this one (a loft foot below a body still to come), assign that feature first"


def test_cut_that_splits_the_body_in_two():
    class Bar(Part):
        def build(self):
            self.body = Box(40 * mm, 4 * mm, 4 * mm)
            self.slot = Holes(10 * mm).through(self.body.top)

    with pytest.raises(KernelOpError) as exc:
        evaluate(Bar())
    assert exc.value.code == "invalid-solid"
    assert str(exc.value) == "bar.slot: splits the body into 2 pieces"


def test_consumed_opening_expects_at_least_one_face():
    class Cup(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.cap = Box(20 * mm, 20 * mm, 5 * mm).on(self.body.top)
            self.hollow = Shell(self.body.top, 2 * mm)

    with pytest.raises(ReferenceCardinalityError) as exc:
        evaluate(Cup())
    assert exc.value.code == "reference-cardinality"
    assert (exc.value.expected, exc.value.actual) == (">=1", 0)
    assert str(exc.value) == "cup.hollow: cup.body.top: expected at least 1 face, got 0 (consumed by 'cup.cap')"


def test_kernel_messages_show_sizes_with_units():
    class Rounded(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.round = Fillet(15 * mm, edges_of=self.body.top)

    with pytest.raises(KernelOpError, match=r"^rounded\.round: fillet r=15mm failed"):
        evaluate(Rounded())


def test_ref_outside_the_built_tree():
    class Other(Part):
        def build(self):
            self.body = Box(5 * mm, 5 * mm, 5 * mm)

    built = evaluate(Plate())
    other = Other().record()
    with pytest.raises(ModelError, match=r"^other\.body\.top: not part of plate$"):
        built.faces(other.body.top)


# --- reference errors name their consumer --------------------------------------


def test_split_reference_error_names_its_consumer():
    class Ribbed(Part):
        def build(self):
            self.body = Box(30 * mm, 20 * mm, 10 * mm)
            self.rib = Box(30 * mm, 4 * mm, 5 * mm).on(self.body.top)  # splits body.top in two
            self.cap = Box(5 * mm, 5 * mm, 2 * mm).on(self.body.top)

    part = Ribbed().record()
    with pytest.raises(ReferenceCardinalityError) as exc:
        evaluate(part)
    err = exc.value
    assert str(err) == ("ribbed.cap: ribbed.body.top: expected 1 face, got 2 (split by 'ribbed.rib'): the pieces' "
                        "centres are (0, -6, 10); (0, 6, 10), and its frame's origin lies on none of them; anchor it "
                        "on a datum instead (self.seat = Datum.offset(...), and port or place on that); gap(), "
                        "distance() and aicad measure take its 2 pieces as they are"
                        " (aicad help addressing)")
    assert err.path == "ribbed.cap"
    assert err.used_by is part.cap
    assert (err.ref, err.expected, err.actual, err.cause) == (part.body.top.tag, 1, 2, part.rib)
    assert err.to_dict()["measured"] == 2 and err.to_dict()["expected"] == 1


def test_mate_reference_error_names_the_mating_part():
    class Ribbed(Part):
        def build(self):
            self.body = Box(30 * mm, 20 * mm, 10 * mm)
            self.rib = Box(30 * mm, 4 * mm, 5 * mm).on(self.body.top)
            self.port("top", self.body.top); Ribbed.line = inspect.currentframe().f_lineno  # noqa: E702

    class Rack(Part):
        def build(self):
            self.a, self.b = Ribbed(), Plate()
            mate(self.a.top, self.b.bottom)

    rack = Rack().record()
    with pytest.raises(ReferenceCardinalityError) as exc:
        evaluate(rack)
    # Named on the port (and the line declaring it), not the assembly.
    assert str(exc.value) == ("rack.a.top: rack.a.body.top: expected 1 face, got 2 (split by 'rack.a.rib'): the "
                              "pieces' centres are (0, -6, 10); (0, 6, 10), and its frame's origin lies on none of "
                              "them; anchor it on a datum instead (self.seat = Datum.offset(...), and port or place "
                              "on that); gap(), distance() and aicad measure take its 2 pieces as they are"
                              " (aicad help addressing)")
    assert exc.value.used_by is rack.a.top
    assert exc.value.source.endswith(f"{HERE}:{Ribbed.line}")


# --- source locations -------------------------------------------------------------


def test_source_points_at_the_feature_construction_line():
    class Split(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.peg = Cylinder(3 * mm, 5 * mm).on(self.body.top, offset=(40 * mm, 0 * mm)); Split.line = inspect.currentframe().f_lineno  # noqa: E702,E501

    with pytest.raises(KernelOpError) as exc:
        evaluate(Split())
    assert exc.value.source.endswith(f"{HERE}:{Split.line}")
    assert exc.value.to_dict()["source"] == exc.value.source


def test_constructor_errors_carry_the_construction_line():
    with pytest.raises(UnitError) as exc:
        line = inspect.currentframe().f_lineno; Box(10, 10 * mm, 10 * mm)  # noqa: E702
    assert exc.value.source.endswith(f"{HERE}:{line}")


def test_model_errors_carry_the_feature_source():
    class Bare(Part):
        def build(self):
            Bare.line = inspect.currentframe().f_lineno; self.hole = Holes(3 * mm)  # noqa: E702

    with pytest.raises(ModelError) as exc:
        Bare().record()
    assert exc.value.source.endswith(f"{HERE}:{Bare.line}")


def test_ports_mates_and_parts_record_their_source():
    line = inspect.currentframe().f_lineno + 2

    class Pair(Part):
        def build(self):
            self.a, self.b = Plate(), Plate()
            self.base = Box(5 * mm, 5 * mm, 5 * mm)
            self.port("top", self.base.top); Pair.port_line = inspect.currentframe().f_lineno  # noqa: E702
            mate(self.a.top, self.b.bottom); Pair.mate_line = inspect.currentframe().f_lineno  # noqa: E702

    pair = Pair().record()
    assert pair._source.endswith(f"{HERE}:{line}")
    assert pair.ports["top"]._source.endswith(f"{HERE}:{Pair.port_line}")
    assert pair.mates[0]._source.endswith(f"{HERE}:{Pair.mate_line}")


# --- no stray built-in exceptions ---------------------------------------------------

STRAY = {"ValueError", "KeyError", "TypeError", "AttributeError", "NotImplementedError", "AssertionError"}


def stray_builtin_raises(text: str) -> list[int]:
    """Line numbers of every `raise` of a builtin in STRAY, called or bare
    (`raise KeyError`, `raise builtins.KeyError(...)`), unless a line of the
    statement carries `# builtin-ok`. `raise` of an AicadError subclass
    (even one that also inherits a builtin) is fine: only the name raised counts."""
    lines = text.splitlines()
    hits = []
    for node in ast.walk(ast.parse(text)):
        if not isinstance(node, ast.Raise) or node.exc is None:
            continue
        exc = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
        name = exc.id if isinstance(exc, ast.Name) else exc.attr if isinstance(exc, ast.Attribute) else None
        if name in STRAY and not any("# builtin-ok" in line for line in lines[node.lineno - 1:node.end_lineno]):
            hits.append(node.lineno)
    return sorted(hits)


@pytest.mark.parametrize(
    "code, hits",
    [
        ("raise ValueError('x')", [1]),
        ("raise KeyError", [1]),  # bare, not called
        ("raise NotImplementedError", [1]),
        ("raise AssertionError('unreachable')", [1]),
        ("raise builtins.TypeError('x')", [1]),
        ("if x:\n    raise AttributeError(\n        'x'\n    )", [2]),
        ("raise ValueError('x') from err", [1]),
        ("raise ValueError('x')  # builtin-ok: Python needs it", []),
        ("raise AicadError('x')", []),
        ("raise UnknownRoleError('x')", []),  # an AicadError that is also an AttributeError
        ("raise", []),  # a bare re-raise
        ("x = ValueError  # not a raise", []),
    ],
)
def test_stray_builtin_scanner(code, hits):
    assert stray_builtin_raises(code) == hits


def test_no_stray_builtin_exceptions_in_the_library():
    src = Path(aicad.__file__).parent
    hits = [
        f"{path.relative_to(src)}:{n}"
        for path in sorted(src.rglob("*.py"))
        for n in stray_builtin_raises(path.read_text())
    ]
    assert hits == []


# --- parameter errors point at the construction call --------------------------


class Sized(Part):
    width: aicad.Length = 40 * mm

    def build(self):
        self.base = Box(self.width, 20 * mm, 3 * mm)


@pytest.mark.parametrize(
    "overrides, error",
    [({"widht": 60 * mm}, ParamError), ({"width": 60}, UnitError)],
    ids=["unknown-param", "bad-unit"],
)
def test_param_errors_carry_the_construction_line(overrides, error):
    with pytest.raises(error) as exc:
        line = inspect.currentframe().f_lineno; Sized(**overrides)  # noqa: E702
    assert exc.value.source.endswith(f"{HERE}:{line}")


def test_hardware_param_error_carries_the_construction_line():
    from aicad.catalog import M3, M3_HEATSET, Bolt

    class Bracket(Part):
        bolt: Bolt = M3

        def build(self):
            self.base = Box(10 * mm, 10 * mm, 3 * mm)

    with pytest.raises(ParamError) as exc:
        line = inspect.currentframe().f_lineno; Bracket(bolt=M3_HEATSET)  # noqa: E702
    assert exc.value.source.endswith(f"{HERE}:{line}")


def test_errors_inside_build_keep_the_class_source():
    line = inspect.currentframe().f_lineno + 1
    class Empty(Part):  # noqa: E301
        pass

    with pytest.raises(ModelError) as exc:
        Empty().record()
    assert exc.value.source.endswith(f"{HERE}:{line}")


# --- a late .through() -----------------------------------------------------------


def test_holes_through_can_be_set_later_in_build():
    class Late(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            self.h = Holes(3 * mm)
            self.h.through(self.base.top)

    late = Late().record()
    assert late.h.target is not None
    evaluate(late)  # drills the hole


def test_late_through_is_still_checked_against_the_timeline():
    class Backwards(Part):
        def build(self):
            self.h = Holes(3 * mm)
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            self.h.through(self.base.top)

    with pytest.raises(ModelError, match=r"^backwards\.h uses backwards\.base\.top, which is not earlier in the timeline$"):
        Backwards().record()
