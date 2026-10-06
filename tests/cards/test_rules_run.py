"""Card rules run in the build (M2e Task 3): after the checks, every `follows()` record's rules are measured on the
evaluated tree (`aicad.kernel.cards.run_follows`, through `KernelMeasure`) and each becomes a `follows-rule` check
citing the `follows()` line and the rule's source."""
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

import pytest

from aicad import Assembly, Box, Chamfer, Fillet, Holes, Length, Part, build, check, deg, mm
from aicad.cards import CardError, Outcome, Role, Source, Sourced, Spec, at_most, equal, rule
from aicad.cli import main
from aicad.core.units import Quantity
from aicad.diagnostics import format_result
from aicad.kernel.cards import KernelMeasure, run_follows

HERE = str(Path(__file__).resolve())
REPO = Path(__file__).resolve().parents[2]
S_PAD = Source("Toy standard", "table 1, the pad", "standard")
S_PATTERN = Source("Toy standard", "figure 2, the pattern", "standard")
S_BODY = Source("Toy standard", "table 3, the body", "standard")


def line_of(marker: str) -> int:
    for i, line in enumerate(Path(HERE).read_text().splitlines(), start=1):
        if marker in line and "line_of(" not in line:
            return i
    raise AssertionError(marker)


def _length(value: float) -> Quantity:
    return Quantity(value, "length")


@rule("pad-size", "the pad is at most 60mm wide", source=S_PAD, needs=("pad",))
def pad_size(m, spec):
    w, _ = m.extent("pad")
    return at_most(w, spec.pad_max)


@rule("pattern", "four holes on a 40mm square, centred on the pad", source=S_PATTERN, needs=("pad", "holes"))
def pattern(m, spec):
    points = m.points("holes")
    if len(points) != 4:
        return Outcome(False, f"{len(points)} holes", "4 holes")
    xyz = [[q.value for q in p] for p in points]
    gaps = sorted(math.dist(a, b) for i, a in enumerate(xyz) for b in xyz[i + 1:])
    side = equal(_length(gaps[0]), spec.pitch, 0.01 * mm)
    if not side.ok or abs(gaps[-1] - spec.pitch.value * math.sqrt(2)) > 0.01:
        return Outcome(False, _length(gaps[0]), f"a {spec.pitch} square")
    centroid = [sum(p[i] for p in xyz) / 4 for i in range(3)]
    centre = [q.value for q in m.center("pad")]
    return at_most(_length(math.dist(centroid, centre)), spec.centring)


@rule("body-height", "the part is at most 30mm tall", source=S_BODY, needs=("body",))
def body_height(m, spec):
    return at_most(m.bbox("body")["size"][2], spec.body_max)


@dataclass(frozen=True)
class Toy(Spec):
    card: ClassVar[str] = "toycard"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("pad", "face", "the face the pattern sits on"),
        Role("holes", "pattern", "the four mounting holes"),
        Role("body", "part", "the part as a whole", optional=True),
    )
    rules: ClassVar[tuple] = (pad_size, pattern, body_height)

    pad_max: Sourced = Sourced(60, "length", source=S_PAD)
    pitch: Sourced = Sourced(40, "length", source=S_PATTERN)
    centring: Sourced = Sourced(0.1, "length", source=S_PATTERN)
    body_max: Sourced = Sourced(30, "length", source=S_BODY)


TOY = Toy("T 60")
PAD_NAME = "toycard T 60: the pad is at most 60mm wide"
PATTERN_NAME = "toycard T 60: four holes on a 40mm square, centred on the pad"
BODY_NAME = "toycard T 60: the part is at most 30mm tall"


class Plate(Part):
    """A `width` x 50 x 5mm plate (z 0..5) with four 3mm holes on a 40mm square, its centre `shift` along x."""

    width: Length = 50 * mm
    shift: Length = 0 * mm

    def build(self):
        self.base = Box(self.width, 50 * mm, 5 * mm)
        s = self.shift
        self.holes = Holes(3 * mm, at=[(s - 20 * mm, -20 * mm), (s + 20 * mm, -20 * mm), (s + 20 * mm, 20 * mm),
                                       (s - 20 * mm, 20 * mm)]).through(self.base.top)
        self.bind()

    def bind(self):
        self.follows(TOY, pad=self.base.top, holes=self.holes, body=self)  # marker: plate follows


def plate(bind=None, **params) -> Part:
    cls = type("Plate", (Plate,), {"bind": bind}) if bind else Plate
    return cls(**params)


def rules_of(result) -> list:
    return [c for c in result.checks if c.name.startswith("toycard")]


def by_name(result) -> dict:
    return {c.name: c for c in rules_of(result)}


# --- the three plates ----------------------------------------------------------------------------------------------


def test_a_plate_that_follows_every_rule_passes_three_follows_rule_checks():
    result = build(plate())
    checks = rules_of(result)
    assert [c.name for c in checks] == [PAD_NAME, PATTERN_NAME, BODY_NAME]
    assert all(c.passed and c.code == "follows-rule" for c in checks), [c.message for c in checks]
    assert all(c.path == "plate" for c in checks)
    assert all(c.source == f"{HERE}:{line_of('marker: plate follows')}" for c in checks)
    assert [c.message for c in checks] == ["the pad is at most 60mm wide",
                                           "four holes on a 40mm square, centred on the pad",
                                           "the part is at most 30mm tall"]
    assert result.ok


def test_a_70mm_pad_fails_the_pad_rule_only():
    result = build(plate(width=70 * mm))
    checks = by_name(result)
    failed = [c for c in checks.values() if not c.passed]
    assert [c.name for c in failed] == [PAD_NAME]
    pad = checks[PAD_NAME]
    assert pad.code == "follows-rule"
    assert pad.measured == 70 * mm and pad.expected == "<= 60mm"
    assert pad.message == ("the pad is at most 60mm wide: measured 70mm, expected <= 60mm "
                           "(Toy standard, table 1, the pad)")
    assert pad.source == f"{HERE}:{line_of('marker: plate follows')}"
    assert not result.ok


def test_an_off_centre_pattern_fails_the_centring_rule_only():
    result = build(plate(shift=2 * mm))
    failed = [c for c in rules_of(result) if not c.passed]
    assert [c.name for c in failed] == [PATTERN_NAME]
    assert failed[0].measured.value == pytest.approx(2, abs=0.05)  # the face's own centroid moves a little too
    assert failed[0].expected == "<= 0.1mm"
    assert failed[0].message.endswith("(Toy standard, figure 2, the pattern)")
    assert not result.ok


def test_an_optional_role_left_unbound_skips_its_rule():
    def bind(self):
        self.follows(TOY, pad=self.base.top, holes=self.holes)

    result = build(plate(bind))
    assert [c.name for c in rules_of(result)] == [PAD_NAME, PATTERN_NAME]
    assert result.ok


# --- a rule that raises ----------------------------------------------------------------------------------------------


@rule("round", "the pad is round", source=S_PAD, needs=("pad",))
def pad_round(m, spec):
    return at_most(m.diameter("pad"), spec.pad_max)


@rule("refused", "the card refuses", source=S_PAD, needs=("pad",))
def refused(m, spec):
    raise CardError("this card cannot read the pad", code="not-measurable")


@dataclass(frozen=True)
class Broken(Toy):
    card: ClassVar[str] = "brokencard"
    rules: ClassVar[tuple] = (pad_round, refused, pad_size)


def test_a_rule_that_raises_fails_with_its_code_and_the_others_still_run():
    def bind(self):
        self.follows(Broken("B 1"), pad=self.base.top, holes=self.holes)  # marker: broken follows

    result = build(plate(bind))
    checks = [c for c in result.checks if c.name.startswith("brokencard")]
    assert [c.name for c in checks] == ["brokencard B 1: the pad is round", "brokencard B 1: the card refuses",
                                        "brokencard B 1: the pad is at most 60mm wide"]
    roundness, refusal, size = checks
    assert not roundness.passed and roundness.code == "not-measurable"
    assert "no diameter" in roundness.message and "plate.base.top" in roundness.message
    assert not refusal.passed and refusal.code == "not-measurable"
    assert refusal.message == "this card cannot read the pad"
    assert all(c.source == f"{HERE}:{line_of('marker: broken follows')}" for c in checks)
    assert size.passed and size.code == "follows-rule"


@rule("buggy", "the card has a bug", source=S_PAD, needs=("pad",))
def buggy(m, spec):
    return at_most(m.extent("pad")[0] * int("sixty"), spec.pad_max)


@dataclass(frozen=True)
class Buggy(Toy):
    card: ClassVar[str] = "buggycard"
    rules: ClassVar[tuple] = (buggy, pad_size)


def test_a_card_rule_that_raises_a_python_error_fails_that_rule_only_as_bad_card():
    class Checked(Plate):
        def bind(self):
            self.follows(Buggy("B 2"), pad=self.base.top, holes=self.holes)  # marker: buggy follows

        def checks(self):
            yield check("always", True)

    result = build(Checked())
    bug, size = [c for c in result.checks if c.name.startswith("buggycard")]
    assert not bug.passed and bug.code == "bad-card" and bug.name == "buggycard B 2: the card has a bug"
    assert bug.message == ("the card has a bug: the card's rule raised ValueError: invalid literal for int() "
                           "with base 10: 'sixty' (Toy standard, table 1, the pad)")
    assert bug.source == f"{HERE}:{line_of('marker: buggy follows')}"
    assert size.passed and size.code == "follows-rule"
    assert [c.name for c in result.checks if c.name == "always"] == ["always"]
    assert not [d for d in result.diagnostics if d.level == "error"], result.diagnostics


def test_an_exception_raised_while_measuring_is_not_blamed_on_the_card(monkeypatch):
    import aicad.kernel.cards

    def broken(*_):
        raise RuntimeError("measuring bug")

    result = build(plate())
    monkeypatch.setattr(aicad.kernel.cards, "_in_plane_extent", broken)  # called from KernelMeasure.extent
    with pytest.raises(RuntimeError, match="measuring bug"):
        run_follows(result.built, result.profile)


def test_a_fault_in_running_the_rules_keeps_the_other_checks(monkeypatch):
    import aicad._build

    class Checked(Plate):
        def checks(self):
            yield check("always", True)

    def boom(built, profile, **_):
        raise RuntimeError("card machinery bug")

    monkeypatch.setattr(aicad._build, "run_follows", boom)
    result = build(Checked())
    assert [c.name for c in result.checks] == ["always"]
    assert any(d.level == "error" and "card machinery bug" in d.message for d in result.diagnostics)


# --- across an assembly --------------------------------------------------------------------------------------------


@rule("apart", "the two pads are 30mm apart", source=S_PAD, needs=("a", "b"))
def apart(m, spec):
    return equal(m.distance("a", "b"), spec.gap, 0.01 * mm)


@dataclass(frozen=True)
class Pair(Spec):
    card: ClassVar[str] = "paircard"
    roles: ClassVar[tuple[Role, ...]] = (Role("a", "face", "one pad"), Role("b", "face", "the other pad"))
    rules: ClassVar[tuple] = (apart,)

    gap: Sourced = Sourced(30, "length", source=S_PAD)


class Pad(Part):
    def build(self):
        self.base = Box(50 * mm, 50 * mm, 5 * mm)
        self.port("top", self.base.top)


class Bench(Assembly):
    spacing: Length = 80 * mm

    def build(self):
        self.left = Pad()
        self.right = Pad().at(self.spacing, 0 * mm)
        self.follows(Pair("P"), a=self.left.ports["top"], b=self.right.ports["top"])  # marker: bench follows


def test_an_assembly_follows_measures_across_two_childrens_ports():
    result = build(Bench())
    [ok] = [c for c in result.checks if c.name.startswith("paircard")]
    assert ok.passed and ok.path == "bench" and ok.measured == 30 * mm
    assert ok.source == f"{HERE}:{line_of('marker: bench follows')}"
    result = build(Bench(spacing=90 * mm))
    [far] = [c for c in result.checks if c.name.startswith("paircard")]
    assert not far.passed and far.measured == 40 * mm and far.expected == "30mm +/- 0.01mm"


# --- the text and JSON forms ---------------------------------------------------------------------------------------


def test_the_text_form_prints_the_failure_line():
    text = format_result(build(plate(width=70 * mm)), root=REPO)
    [line] = [line for line in text.splitlines() if "FAIL" in line and "toycard" in line]
    assert re.split(r"\s{2,}", line) == [
        f"tests/cards/test_rules_run.py:{line_of('marker: plate follows')}", "plate", "FAIL", PAD_NAME,
        "measured 70mm, expected <= 60mm (Toy standard, table 1, the pad)",
    ]
    assert text.splitlines()[-1].startswith("FAILED — 1 failed check, 2 checks passed")


def test_the_json_reply_carries_the_follows_rule_checks():
    reply = json.loads(json.dumps(build(plate(width=70 * mm)).to_dict()))
    checks = [c for c in reply["checks"] if c["name"].startswith("toycard")]
    assert [c["code"] for c in checks] == ["follows-rule"] * 3
    [failed] = [c for c in checks if c["status"] == "fail"]
    assert failed["measured"] == {"value": 70.0, "unit": "mm"} and failed["expected"] == "<= 60mm"
    assert failed["source"] == f"{HERE}:{line_of('marker: plate follows')}"
    assert reply["ok"] is False


PROJECT_PART = '''from dataclasses import dataclass
from typing import ClassVar

from aicad import Box, Part, mm
from aicad.cards import Role, Source, Sourced, Spec, at_most, rule

S = Source("Toy standard", "table 1", "standard")


@rule("pad-size", "the pad is at most 60mm wide", source=S, needs=("pad",))
def pad_size(m, spec):
    return at_most(m.extent("pad")[0], spec.pad_max)


@dataclass(frozen=True)
class Toy(Spec):
    card: ClassVar[str] = "toycard"
    roles: ClassVar[tuple] = (Role("pad", "face", "the pad"),)
    rules: ClassVar[tuple] = (pad_size,)
    pad_max: Sourced = Sourced(60, "length", source=S)


class Plate(Part):
    def build(self):
        self.base = Box(70 * mm, 50 * mm, 5 * mm)
        self.follows(Toy("T 60"), pad=self.base.top)
'''


def test_aicad_test_exits_1_on_a_failed_rule(tmp_path, monkeypatch, capsys):
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "plate.py").write_text(PROJECT_PART)
    monkeypatch.chdir(root)
    code = main(["test", str(root)])
    out = capsys.readouterr().out
    assert code == 1
    assert "toycard T 60: the pad is at most 60mm wide" in out and "measured 70mm, expected <= 60mm" in out


# --- KernelMeasure ----------------------------------------------------------------------------------------------------


def measure_of(part: Part, index: int = 0) -> KernelMeasure:
    result = build(part)
    assert result.built is not None, result.diagnostics
    return KernelMeasure(result.built, result.profile, result.built.part.follows_records[index])


def close(a, b, tol=1e-6) -> bool:
    return all(abs(x - y) <= tol for x, y in zip(a, b))


SQUARE = [(-20, -20, 5), (20, -20, 5), (20, 20, 5), (-20, 20, 5)]


def test_points_are_the_four_hole_centres_on_the_pad():
    points = measure_of(plate()).points("holes")
    assert len(points) == 4 and all(q.dim == "length" for p in points for q in p)
    got = sorted(tuple(q.value for q in p) for p in points)
    for g, want in zip(got, sorted(SQUARE)):
        assert close(g, want), (g, want)


def test_points_of_a_pattern_port():
    class Ported(Plate):
        def bind(self):
            self.port("mount", self.holes)
            self.follows(TOY, pad=self.base.top, holes=self.ports["mount"])

    got = sorted(tuple(q.value for q in p) for p in measure_of(Ported()).points("holes"))
    for g, want in zip(got, sorted(SQUARE)):
        assert close(g, want)


class PortedPlate(Plate):
    def bind(self):
        self.port("mount", self.holes)
        self.port("top", self.base.top)


class Holder(Assembly):
    def build(self):
        self.plate = PortedPlate().at(100 * mm, 0 * mm, 10 * mm)
        self.follows(TOY, pad=self.plate.ports["top"], holes=self.plate.ports["mount"])


def test_points_of_a_childs_pattern_port_are_placed():
    got = sorted(tuple(q.value for q in p) for p in measure_of(Holder()).points("holes"))
    want = sorted((x + 100, y, z + 10) for x, y, z in SQUARE)
    for g, w in zip(got, want):
        assert close(g, w), (g, w)
    checks = [c for c in build(Holder()).checks if c.name.startswith("toycard")]
    assert len(checks) == 2 and all(c.passed and c.path == "holder" for c in checks), [c.message for c in checks]


def test_points_of_one_instance_of_a_holes_pattern():
    class Posts(Part):
        def build(self):
            self.base = Box(100 * mm, 50 * mm, 5 * mm)
            self.left = Box(40 * mm, 40 * mm, 5 * mm).on(self.base.top, offset=(-25 * mm, 0 * mm))
            self.right = Box(40 * mm, 40 * mm, 5 * mm).on(self.base.top, offset=(25 * mm, 0 * mm))
            self.holes = Holes(3 * mm, at=[(-10 * mm, 0 * mm), (10 * mm, 0 * mm)]).through(
                [self.left.top, self.right.top])
            self.follows(TOY, pad=self.left.top, holes=self.holes[1])
            self.follows(TOY, pad=self.left.top, holes=self.holes)

    one = sorted(tuple(q.value for q in p) for p in measure_of(Posts(), 0).points("holes"))
    assert len(one) == 2 and close(one[0], (15, 0, 10)) and close(one[1], (35, 0, 10))
    every = sorted(tuple(q.value for q in p) for p in measure_of(Posts(), 1).points("holes"))
    assert [tuple(round(c, 6) for c in p) for p in every] == [(-35, 0, 10), (-15, 0, 10), (15, 0, 10), (35, 0, 10)]


def test_diameter_of_a_hole_pattern_is_its_holes_walls():
    # M2e Task 5: a hole-pattern role's diameter is its holes', whole pattern, one instance or a port alike
    assert measure_of(plate()).diameter("holes") == 3 * mm

    class Ported(Plate):
        def bind(self):
            self.port("mount", self.holes)
            self.follows(TOY, pad=self.base.top, holes=self.ports["mount"])

    assert measure_of(Ported()).diameter("holes") == 3 * mm

    class Counterbored(Plate):  # a wider counterbore at the same at= is another feature: the clearance holes stay 3mm
        def bind(self):
            square = [(x * mm, y * mm) for x, y, _ in SQUARE]
            self.heads = Holes(6 * mm, 2 * mm, at=square).through(self.base.top)
            self.follows(TOY, pad=self.base.top, holes=self.holes)

    assert measure_of(Counterbored()).diameter("holes") == 3 * mm


def test_diameter_of_holes_of_two_sizes_is_not_measurable(monkeypatch):
    import aicad.kernel.cards

    real = aicad.kernel.cards._radii
    calls = iter(range(100))
    # every other hole's wall reads 0.5mm wider: the pattern has no one diameter
    monkeypatch.setattr(aicad.kernel.cards, "_radii", lambda faces: [r + 0.5 * (next(calls) % 2) for r in real(faces)])
    with pytest.raises(CardError) as info:
        measure_of(plate()).diameter("holes")
    assert info.value.code == "not-measurable"
    assert info.value.message == "plate.holes has holes of different diameters (3mm, 4mm)"


def test_extent_normal_center_bbox_and_area():
    m = measure_of(plate(width=70 * mm))
    assert m.extent("pad") == (70 * mm, 50 * mm)
    assert close(m.normal("pad"), (0, 0, 1))
    assert close([q.value for q in m.center("pad")], (0, 0, 5))
    box = m.bbox("body")
    assert [q.value for q in box["size"]] == pytest.approx([70, 50, 5])
    assert m.area("pad").dim == "area"
    assert m.area("pad").value == pytest.approx(70 * 50 - 4 * math.pi * 1.5 ** 2)
    assert m.bound("body") and m.path("pad") == "plate.base.top"


class Long(Part):
    def build(self):
        self.base = Box(100 * mm, 10 * mm, 5 * mm)
        self.port("top", self.base.top)


class Square(Part):
    def build(self):
        self.base = Box(50 * mm, 50 * mm, 5 * mm)
        self.port("top", self.base.top)


class RoundedPlate(Part):
    """A 60 x 40 x 5mm plate whose four upright corners are rounded r=5mm: its top's outline has arcs."""

    def build(self):
        b = self.base = Box(60 * mm, 40 * mm, 5 * mm)
        self.r1 = Fillet(5 * mm, edges_between=(b.front, b.right))
        self.r2 = Fillet(5 * mm, edges_between=(b.right, b.back))
        self.r3 = Fillet(5 * mm, edges_between=(b.back, b.left))
        self.r4 = Fillet(5 * mm, edges_between=(b.left, b.front))
        self.port("top", self.base.top)


class Turned(Assembly):
    def build(self):
        self.long = Long().at(0 * mm, 0 * mm, turn=30 * deg)
        self.square = Square().at(200 * mm, 0 * mm, turn=45 * deg)
        self.rounded = RoundedPlate().at(0 * mm, 200 * mm, turn=30 * deg)
        self.follows(Pair("P"), a=self.long.ports["top"], b=self.square.ports["top"])
        self.follows(Pair("P"), a=self.rounded.ports["top"], b=self.square.ports["top"])


def lengths(sizes) -> list[float]:
    assert all(q.dim == "length" for q in sizes)
    return [q.value for q in sizes]


def test_extent_is_in_the_faces_own_plane_on_a_part_turned_in_an_assembly():
    m = measure_of(Turned())
    assert lengths(m.extent("a")) == pytest.approx([100, 10], abs=1e-9)  # an axis-aligned box reads (91.6, 58.7)
    assert lengths(m.extent("b")) == pytest.approx([50, 50], abs=1e-9)  # and (70.7, 70.7)
    rounded = measure_of(Turned(), 1)
    assert lengths(rounded.extent("a")) == pytest.approx([60, 40], abs=1e-9)  # arcs in the outline


def test_extent_of_a_sloped_face_is_in_its_plane():
    class Sloped(Part):
        def build(self):
            self.base = Box(100 * mm, 50 * mm, 20 * mm)
            self.bevel = Chamfer(10 * mm, edges_between=(self.base.top, self.base.front))
            self.follows(Pair("P"), a=self.bevel.faces, b=self.base.top)

    m = measure_of(Sloped())
    assert lengths(m.extent("a")) == pytest.approx([100, 10 * math.sqrt(2)], abs=1e-9)
    assert lengths(m.bbox("a")["size"]) == pytest.approx([100, 10, 10])  # the box, by contrast


def test_extent_of_faces_not_in_one_plane_is_not_measurable():
    class Sides(Part):
        def build(self):
            self.base = Box(50 * mm, 50 * mm, 5 * mm)
            self.follows(Pair("P"), a=self.base.side, b=self.base.top)

    with pytest.raises(CardError) as info:
        measure_of(Sides()).extent("a")
    assert info.value.code == "not-measurable"
    assert "sides.base.side has faces with different normals" in info.value.message
    assert info.value.message.endswith("so it is not one plane and has no extent in its plane")


def test_parallel_faces_in_different_planes_are_not_one_plane():
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
    from OCP.gp import gp_Dir, gp_Pln, gp_Pnt

    from aicad.kernel.cards import _one_plane

    def square_at(x, z):
        return BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(x, 0, z), gp_Dir(0, 0, 1)), -10, 10, -10, 10).Face()

    assert _one_plane([square_at(0, 5), square_at(50, 5)], "pads") == pytest.approx((0, 0, 1))
    with pytest.raises(CardError) as info:
        _one_plane([square_at(0, 5), square_at(50, 8)], "pads")
    assert info.value.code == "not-measurable"
    assert info.value.message == ("pads has parallel faces in different planes (5mm, 8mm along (0, 0, 1)), so it "
                                  "has no extent in one plane")


def test_extent_of_a_face_that_is_not_planar_is_not_measurable():
    def bind(self):
        self.follows(TOY, pad=self.holes.wall, holes=self.holes)

    m = measure_of(plate(bind))
    with pytest.raises(CardError) as info:
        m.extent("pad")
    assert info.value.code == "not-measurable" and "plate.holes.wall" in info.value.message


def test_an_evaluator_error_becomes_not_measurable_and_an_unbound_role_too():
    def bind(self):
        self.follows(TOY, pad=self.base.top, holes=self.holes)

    m = measure_of(plate(bind))
    with pytest.raises(CardError) as info:
        m.diameter("pad")
    assert info.value.code == "not-measurable"
    assert not m.bound("body")
    with pytest.raises(CardError) as info:
        m.bbox("body")
    assert info.value.code == "not-measurable" and "body" in info.value.message


def test_inside_is_on_the_face():
    m = measure_of(plate())
    assert m.inside("pad", (0 * mm, 0 * mm, 5 * mm))
    assert m.inside("pad", (25 * mm, 25 * mm, 5 * mm))  # its corner
    assert not m.inside("pad", (20 * mm, 20 * mm, 5 * mm))  # in a hole
    assert not m.inside("pad", (0 * mm, 0 * mm, 5.001 * mm))
    assert not m.inside("pad", (30 * mm, 0 * mm, 5 * mm))


def test_distance_and_angle():
    class Corner(Part):
        def build(self):
            self.base = Box(50 * mm, 50 * mm, 5 * mm)
            self.follows(Pair("P"), a=self.base.top, b=self.base.front)

    m = measure_of(Corner())
    assert m.distance("a", "b") == 0 * mm
    assert m.angle("a", "b").value == pytest.approx(90) and m.angle("a", "b").dim == "angle"


def test_run_follows_directly():
    result = build(plate())
    got = run_follows(result.built, result.profile)
    assert [c.name for c in got] == [PAD_NAME, PATTERN_NAME, BODY_NAME]
