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

from aicad import Assembly, Box, Chamfer, Extrude, Fillet, Holes, Length, Part, Sketch, build, check, deg, mm
from aicad.cards import CardError, Outcome, Role, Source, Sourced, Spec, at_most, equal, rule
from aicad.cli import main
from aicad.core.units import Quantity
from aicad.diagnostics import format_result
from aicad.kernel.cards import KernelMeasure, run_follows
from aicad.profile import Profile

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
    # the card's own error carries the rule's sentence and source, as `bad-card` does; one raised in measuring (the
    # roundness) carries the sentence alone
    assert refusal.message == "the card refuses: this card cannot read the pad (Toy standard, table 1, the pad)"
    assert roundness.message.startswith("the pad is round: ") and not roundness.message.endswith("the pad)")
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


@rule("mixed", "the pad's area is at most its width", source=S_PAD, needs=("pad",))
def mixed(m, spec):
    return at_most(m.area("pad"), spec.pad_max)  # a card bug: an area against a length


@rule("listed", "the pad is read by a list", source=S_PAD, needs=("pad",))
def listed(m, spec):
    return at_most(m.extent(["pad"])[0], spec.pad_max)


@rule("misspelt", "the pad is read by a misspelt role", source=S_PAD, needs=("pad",))
def misspelt(m, spec):
    return at_most(m.extent("pda")[0], spec.pad_max)


@rule("unknown-bound", "an optional role is asked for by a misspelt name", source=S_PAD, needs=("pad",))
def unknown_bound(m, spec):
    if m.bound("bdoy"):
        return at_most(m.bbox("body")["size"][2], spec.body_max)
    return at_most(m.extent("pad")[0], spec.pad_max)


@rule("unknown-kind", "a role's kind is asked for by a misspelt name", source=S_PAD, needs=("pad",))
def unknown_kind(m, spec):
    m.kind("hoels")
    return at_most(m.extent("pad")[0], spec.pad_max)


@rule("needs-typo", "a rule whose needs name no role", source=S_PAD, needs=("pad", "hoels"))
def needs_typo(m, spec):
    return at_most(m.extent("pad")[0], spec.pad_max)


@dataclass(frozen=True)
class Misread(Toy):
    card: ClassVar[str] = "misreadcard"
    rules: ClassVar[tuple] = (mixed, listed, misspelt, unknown_bound, unknown_kind, needs_typo, pad_size)


def misread() -> dict:
    def bind(self):
        self.follows(Misread("M 1"), pad=self.base.top, holes=self.holes, body=self)

    result = build(plate(bind))
    assert not [d for d in result.diagnostics if d.level == "error"], result.diagnostics
    return {c.name.removeprefix("misreadcard M 1: "): c for c in result.checks if c.name.startswith("misreadcard")}


def test_a_cards_own_aicad_error_carries_the_rules_sentence_and_source():
    check = misread()["the pad's area is at most its width"]
    assert not check.passed and check.code == "unit-mismatch"
    assert check.message.startswith("the pad's area is at most its width: ")
    assert check.message.endswith(" (Toy standard, table 1, the pad)")


def test_a_role_that_is_not_a_string_fails_its_rule_as_bad_card():
    checks = misread()
    check = checks["the pad is read by a list"]
    assert not check.passed and check.code == "bad-card"
    assert "the card's rule asks for role ['pad'], which the spec does not have (roles: pad, holes, body)" in \
        check.message
    assert check.message.endswith("(Toy standard, table 1, the pad)")
    assert checks["the pad is at most 60mm wide"].passed  # the other rules still run


@pytest.mark.parametrize("sentence, role", [
    ("the pad is read by a misspelt role", "'pda'"),
    ("an optional role is asked for by a misspelt name", "'bdoy'"),  # bound(): never a silent False
    ("a role's kind is asked for by a misspelt name", "'hoels'"),
])
def test_a_role_the_spec_does_not_have_fails_its_rule_as_bad_card(sentence, role):
    check = misread()[sentence]
    assert not check.passed and check.code == "bad-card", check.message
    assert f"the card's rule asks for role {role}, which the spec does not have (roles: pad, holes, body)" in \
        check.message
    assert "not bound" not in check.message


def test_a_rule_whose_needs_name_a_role_the_spec_does_not_have_fails_as_bad_card():
    check = misread()["a rule whose needs name no role"]
    assert not check.passed and check.code == "bad-card"
    assert check.message == ("a rule whose needs name no role: the rule needs role 'hoels', which the spec does not "
                             "have (roles: pad, holes, body) (Toy standard, table 1, the pad)")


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
    assert text.splitlines()[0].startswith("FAILED — 2 checks passed at fast, 1 failed")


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


def axis_close(got, want, tol=1e-9) -> bool:
    """`got` is the unit axis `want`, up to its sign."""
    return close(got, want, tol) or close(got, [-c for c in want], tol)


def test_extent_axes_are_the_extents_directions():
    # M2e Task 6 fix 2: the smallest rectangle's sides as world unit vectors, the larger extent's first
    m = measure_of(plate(width=70 * mm))
    long, short = m.extent_axes("pad")
    assert axis_close(long, (1, 0, 0)) and axis_close(short, (0, 1, 0))
    m = measure_of(Turned())
    t = math.radians(30)
    long, short = m.extent_axes("a")  # the 100 x 10mm top, turned 30deg in the assembly
    assert axis_close(long, (math.cos(t), math.sin(t), 0)) and axis_close(short, (-math.sin(t), math.cos(t), 0))
    long, short = measure_of(Turned(), 1).extent_axes("a")  # the rounded plate: arcs in its outline
    assert axis_close(long, (math.cos(t), math.sin(t), 0)) and axis_close(short, (-math.sin(t), math.cos(t), 0))


def test_extent_of_a_sloped_face_is_in_its_plane():
    class Sloped(Part):
        def build(self):
            self.base = Box(100 * mm, 50 * mm, 20 * mm)
            self.bevel = Chamfer(10 * mm, edges_between=(self.base.top, self.base.front))
            self.follows(Pair("P"), a=self.bevel.faces, b=self.base.top)

    m = measure_of(Sloped())
    assert lengths(m.extent("a")) == pytest.approx([100, 10 * math.sqrt(2)], abs=1e-9)
    long, short = m.extent_axes("a")  # along the edge, and up the slope (M2e Task 6 fix 2)
    assert axis_close(long, (1, 0, 0)) and axis_close(short, (0, math.sqrt(0.5), math.sqrt(0.5)))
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


# --- M2e Task 6: extent seen from a face, a part's silhouette, the countersinks of a hole pattern ---------------------


@dataclass(frozen=True)
class Seen(Spec):
    card: ClassVar[str] = "seencard"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("front", "face", "the face things are seen from"),
        Role("cut", "feature", "a cut through it", optional=True),
        Role("walls", "face", "a face set of any kind", optional=True),
        Role("holes", "pattern", "screw holes", optional=True),
    )


class Slotted(Part):
    """A 60 x 40 x 10mm block (z 0..10), its top edges bevelled 2mm, a 20 x 8mm slot cut through from the top, and
    two 4mm holes 30mm apart along x, each seated as `seat` says: `"cone"` an 82deg tapered cut 8mm across, `"chamfer"`
    a 1mm Chamfer (90deg), `"counterbore"` a flat 8mm counterbore, `"back"` the 82deg cone cut from the bottom, or
    None (plain)."""

    seat: str | None = "cone"

    def build(self):
        self.base = Box(60 * mm, 40 * mm, 10 * mm)
        self.slot = Extrude(Sketch.rect(20 * mm, 8 * mm).on(self.base.top), cut=True)
        at = [(-15 * mm, 0 * mm), (15 * mm, 0 * mm)]
        self.holes = Holes(4 * mm, at=at).through(self.base.top)
        depth = (8 - 3.5) / 2 / math.tan(math.radians(41)) * mm
        if self.seat == "cone":
            self.csk = Extrude(Sketch.circle(4 * mm).on(self.base.top).at_each(at), depth, taper=41 * deg, cut=True)
        elif self.seat == "both":  # 82deg 8mm on the top, a wider 10mm one on the bottom
            self.csk = Extrude(Sketch.circle(4 * mm).on(self.base.top).at_each(at), depth, taper=41 * deg, cut=True)
            self.under = Extrude(Sketch.circle(5 * mm).on(self.base.bottom).at_each(at), depth, taper=41 * deg,
                                 cut=True)
        elif self.seat == "back":
            self.csk = Extrude(Sketch.circle(4 * mm).on(self.base.bottom).at_each(at), depth, taper=41 * deg,
                               cut=True)
        elif self.seat == "chamfer":
            self.csk = Chamfer(1 * mm, edges_between=(self.base.top, self.holes.wall))
        elif self.seat == "counterbore":
            self.csk = Holes(8 * mm, 2 * mm, at=at).through(self.base.top)
        self.bevel = Chamfer(2 * mm, edges_between=(self.base.top, self.base.side))
        self.follows(Seen("S"), front=self.base.top, cut=self.slot, walls=self.slot.side, holes=self.holes)


def seated(seat: str | None) -> Slotted:
    return type("Slotted", (Slotted,), {"seat": seat})()


def test_extent_seen_from_a_face_is_the_projection_of_any_faces_or_a_feature_onto_it():
    m = measure_of(Slotted())
    assert lengths(m.extent("cut", seen_from="front")) == pytest.approx([20, 8], abs=1e-9)  # the slot's walls
    assert lengths(m.extent("walls", seen_from="front")) == pytest.approx([20, 8], abs=1e-9)
    long, short = m.extent_axes("cut", seen_from="front")
    assert axis_close(long, (1, 0, 0)) and axis_close(short, (0, 1, 0))
    with pytest.raises(CardError) as info:
        m.extent("walls")  # on its own, a face set not in one plane has no extent
    assert info.value.code == "not-measurable"
    with pytest.raises(CardError) as info:
        m.extent("cut", seen_from="walls")  # seen from walls that are no one plane
    assert info.value.code == "not-measurable" and "so it is not one plane" in info.value.message


def test_the_silhouette_is_the_whole_body_seen_square_to_the_face():
    m = measure_of(Slotted())
    assert lengths(m.extent("front")) == pytest.approx([56, 36], abs=1e-9)  # the bevels shrink the top face...
    assert lengths(m.silhouette("front")) == pytest.approx([60, 40], abs=1e-9)  # ...not the block seen from it


def test_extent_seen_from_and_silhouette_hold_on_a_part_turned_in_an_assembly():
    class Turned(Slotted):
        def build(self):
            super().build()
            self.port("top", self.base.top)

    class Arm(Assembly):
        def build(self):
            self.block = Turned().at(40 * mm, -10 * mm, 5 * mm, turn=30 * deg)
            self.follows(Seen("S"), front=self.block.ports["top"])

    m = measure_of(Arm())
    assert lengths(m.silhouette("front")) == pytest.approx([60, 40], abs=1e-9)  # an axis-aligned box reads more


def test_silhouette_of_a_face_that_is_not_planar_is_not_measurable():
    class Round(Slotted):
        def build(self):
            super().build()
            self.follows(Seen("S"), front=self.holes.wall)

    with pytest.raises(CardError) as info:
        measure_of(Round(), 1).silhouette("front")
    assert info.value.message == ("round.holes.wall is cylindrical, not a planar face set, so nothing can be seen "
                                  "square to it")


@pytest.mark.parametrize("seat, angle, across", [("cone", 82, 8), ("back", 82, 8), ("chamfer", 90, 6), ("both", 82, 8)])
def test_countersinks_are_the_cones_the_holes_open_into(seat, angle, across):
    m = measure_of(seated(seat))
    seats = m.countersinks("holes")
    assert len(seats) == 2
    for s, x in zip(seats, (-15, 15)):
        assert s["angle"].dim == "angle" and s["angle"].value == pytest.approx(angle)
        assert s["diameter"].dim == "length" and s["diameter"].value == pytest.approx(across)
        mouth = [q.value for q in s["mouth"]]
        assert close(mouth, (x, 0, 0 if seat == "back" else 10)), mouth


@pytest.mark.parametrize("seat", [None, "counterbore"])
def test_a_plain_or_counterbored_hole_has_no_countersink(seat):
    assert measure_of(seated(seat)).countersinks("holes") == [None, None]


def test_countersinks_of_a_role_that_is_no_hole_pattern_is_not_measurable():
    class Faced(Slotted):
        def build(self):
            super().build()
            self.follows(TOY, pad=self.base.top, holes=self.holes)

    with pytest.raises(CardError) as info:
        measure_of(Faced(), 1).countersinks("pad")
    assert info.value.code == "not-measurable" and "is not a hole pattern" in info.value.message


# --- M2e Task 7: the span of a role's faces or a part's body along a direction ----------------------------------------


@dataclass(frozen=True)
class Spanned(Spec):
    card: ClassVar[str] = "spancard"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("front", "face", "a face"),
        Role("body", "part", "a part", optional=True),
        Role("cut", "feature", "a cut", optional=True),
    )


def test_span_is_a_faces_or_a_features_extent_along_a_direction():
    class Spans(Slotted):
        def build(self):
            super().build()
            self.follows(Spanned("S"), front=self.base.top, body=self, cut=self.slot)

    m = measure_of(Spans(), 1)
    assert lengths(m.span("front", (0, 0, 1))) == pytest.approx([10, 10], abs=1e-9)  # a plane: one position
    assert lengths(m.span("front", (0, 0, -3))) == pytest.approx([-10, -10], abs=1e-9)  # any length, made a unit
    assert lengths(m.span("front", (1, 0, 0))) == pytest.approx([-28, 28], abs=1e-9)  # the bevels shrink the top
    assert lengths(m.span("body", (1, 0, 0))) == pytest.approx([-30, 30], abs=1e-9)  # ...not the body
    assert lengths(m.span("cut", (0, 1, 0))) == pytest.approx([-4, 4], abs=1e-9)  # the slot's contribution
    d = (1 / math.sqrt(2), 0, 1 / math.sqrt(2))  # tilted: exactly, the top's far corner bevelled 2mm off
    assert lengths(m.span("body", d)) == pytest.approx([-30 / math.sqrt(2), 38 / math.sqrt(2)], abs=1e-9)


def test_span_of_a_part_turned_in_an_assembly_is_as_placed():
    class Turned(Slotted):
        def build(self):
            super().build()
            self.port("top", self.base.top)

    class Arm(Assembly):
        def build(self):
            self.block = Turned().at(40 * mm, -10 * mm, 5 * mm, turn=30 * deg)
            self.follows(Spanned("S"), front=self.block.ports["top"], body=self.block)

    m = measure_of(Arm())
    t = math.radians(30)
    along = (math.cos(t), math.sin(t), 0)
    middle = 40 * math.cos(t) - 10 * math.sin(t)
    assert lengths(m.span("body", along)) == pytest.approx([middle - 30, middle + 30], abs=1e-9)
    assert lengths(m.span("front", (0, 0, 1))) == pytest.approx([15, 15], abs=1e-9)


@pytest.mark.parametrize("axis", [(0, 0), (0, 0, 0), ("x", 0, 0), (True, 0, 0)])
def test_span_takes_a_direction_of_three_numbers(axis):
    with pytest.raises(CardError) as info:
        measure_of(Slotted()).span("front", axis)
    assert info.value.code == "bad-card" and "span() takes" in info.value.message


@dataclass(frozen=True)
class Kinded(Spec):
    card: ClassVar[str] = "kindcard"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("seat", "face or part", "a face or a part"),
        Role("holes", "pattern", "holes", optional=True),
        Role("cut", "face or feature", "a cut", optional=True),
    )


def test_kind_says_what_a_role_was_bound_to():
    # M2e Task 8: a role that takes several kinds tells the rule which it got
    class Kinds(Slotted):
        def build(self):
            super().build()
            self.port("top", self.base.top)
            self.port("mount", self.holes)
            self.follows(Kinded("K"), seat=self.base.top, holes=self.holes, cut=self.slot)
            self.follows(Kinded("K"), seat=self, holes=self.ports["mount"], cut=self.slot.side)
            self.follows(Kinded("K"), seat=self.ports["top"])

    # Slotted's own follows() is record 0
    assert [measure_of(Kinds(), 1).kind(r) for r in ("seat", "holes", "cut")] == ["face", "pattern", "feature"]
    assert [measure_of(Kinds(), 2).kind(r) for r in ("seat", "holes", "cut")] == ["part", "pattern", "face"]
    m = measure_of(Kinds(), 3)
    assert m.kind("seat") == "face"
    with pytest.raises(CardError) as info:
        m.kind("cut")
    assert info.value.code == "not-measurable"


def test_axis_is_a_round_face_sets_or_a_hole_patterns():
    # M2e Task 8 fix 1: the bay's axis, as placed and turned
    class Bores(Slotted):
        def build(self):
            super().build()
            self.bore = Extrude(Sketch.circle(5 * mm).on(self.base.side["+u"], offset=(0 * mm, 5 * mm)), 10 * mm,
                                cut=True)
            self.follows(Kinded("K"), seat=self.bore.side, holes=self.holes, cut=self.base.top)

    class Turned(Assembly):
        def build(self):
            self.block = Bores().at(0 * mm, 0 * mm, 0 * mm, turn=30 * deg)

    m = measure_of(Bores(), 1)
    assert [abs(c) for c in m.axis("seat")] == pytest.approx([1, 0, 0], abs=1e-9)
    assert [abs(c) for c in m.axis("holes")] == pytest.approx([0, 0, 1], abs=1e-9)
    with pytest.raises(CardError) as info:
        m.axis("cut")
    assert info.value.code == "not-measurable" and "has no round face" in info.value.message
    built = build(Turned()).built
    turned = KernelMeasure(built, Profile(), built.children["block"].part.follows_records[1])
    t = math.radians(30)
    assert [abs(c) for c in turned.axis("seat")] == pytest.approx([math.cos(t), math.sin(t), 0], abs=1e-9)


# --- M2e Task 9: a part's flat axes, and its sizes along them ------------------------------------------------------


@dataclass(frozen=True)
class Boarded(Spec):
    card: ClassVar[str] = "boardcard"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("board", "part", "a board"),
        Role("face", "face", "a face", optional=True),
    )


class Leg(Part):
    """A 38mm board 89mm wide and 700mm long along y, both ends cut on the same slant (24mm over its width), as a
    sawhorse leg's are."""

    def build(self):
        outline = (Sketch.path(start=(0 * mm, 0 * mm)).line_to((89 * mm, 24 * mm)).line_to((89 * mm, 724 * mm))
                   .line_to((0 * mm, 700 * mm)).close())
        self.body = Extrude(outline, 38 * mm)
        self.port("top", self.body.end)
        self.follows(Boarded("B"), board=self, face=self.body.end)


def sizes(m, role) -> list[float]:
    """The body's extent along each of its flat axes."""
    return [round(hi.value - lo.value, 9) for lo, hi in (m.span(role, a) for a in m.flat_axes(role))]


def test_the_flat_axes_of_a_board_with_slanted_ends():
    m = measure_of(Leg())
    n1, n2, n3 = m.flat_axes("board")
    assert [abs(c) for c in n1] == pytest.approx([0, 0, 1], abs=1e-12)  # the broad faces: its thickness
    assert [abs(c) for c in n2] == pytest.approx([1, 0, 0], abs=1e-12)  # the edges: its width
    assert [abs(c) for c in n3] == pytest.approx([0, 1, 0], abs=1e-12)
    assert sizes(m, "board") == pytest.approx([38, 89, 724], abs=1e-9)


def test_the_flat_axes_of_boards_turned_in_an_assembly():
    class Post(Part):
        def build(self):
            self.body = Box(89 * mm, 89 * mm, 900 * mm)

    class Block(Part):  # a 2x4 offcut shorter than it is thick: its end faces are its largest
        def build(self):
            self.body = Box(89 * mm, 38 * mm, 30 * mm)

    class Rig(Assembly):
        def build(self):
            self.leg = Leg().at(10 * mm, 20 * mm, 30 * mm, turn=35 * deg)
            self.post = Post().at(300 * mm, 0 * mm, 0 * mm)
            self.block = Block().at(0 * mm, 300 * mm, 0 * mm, turn=20 * deg)
            self.follows(Boarded("B"), board=self.leg, face=self.leg.ports["top"])
            self.follows(Boarded("B"), board=self.post)
            self.follows(Boarded("B"), board=self.block)

    m = measure_of(Rig())
    t = math.radians(35)
    assert [abs(c) for c in m.flat_axes("board")[1]] == pytest.approx([math.cos(t), math.sin(t), 0], abs=1e-9)
    assert sizes(m, "board") == pytest.approx([38, 89, 724], abs=1e-9)
    assert sorted(sizes(measure_of(Rig(), 1), "board")) == pytest.approx([89, 89, 900], abs=1e-9)
    assert sizes(measure_of(Rig(), 2), "board") == pytest.approx([30, 38, 89], abs=1e-9)


def test_a_disc_has_one_flat_axis_and_a_face_none():
    class Disc(Part):
        def build(self):
            self.body = Extrude(Sketch.circle(150 * mm), 18 * mm)
            self.follows(Boarded("B"), board=self, face=self.body.end)

    m = measure_of(Disc())
    [n1] = m.flat_axes("board")
    assert [abs(c) for c in n1] == pytest.approx([0, 0, 1], abs=1e-12) and sizes(m, "board") == [18]
    with pytest.raises(CardError) as info:
        m.flat_axes("face")
    assert info.value.code == "not-measurable" and "is not a part" in info.value.message


def test_span_of_a_hole_pattern_is_its_holes_walls():
    # M2e Task 9: a hole-pattern port has no faces of its own: its holes' walls span (below the cones cut over them)
    class Ported(Slotted):
        seat = None

        def build(self):
            super().build()
            self.port("mount", self.holes)
            self.follows(Kinded("K"), seat=self.base.top, holes=self.ports["mount"])
            self.follows(Kinded("K"), seat=self.base.top, holes=self.holes)

    for index in (1, 2):  # Slotted's own follows() is record 0
        m = measure_of(Ported(), index)
        assert lengths(m.span("holes", (0, 0, 1))) == pytest.approx([0, 10], abs=1e-9)
        assert lengths(m.span("holes", (1, 0, 0))) == pytest.approx([-17, 17], abs=1e-9)


# --- M2e Task 10: the span of a face's whole body, and whether a point lies in it -----------------------------------


def test_body_span_is_the_whole_body_of_a_face_or_a_parts_body():
    class Spans(Slotted):
        def build(self):
            super().build()
            self.follows(Spanned("S"), front=self.base.top, body=self, cut=self.slot)

    m = measure_of(Spans(), 1)
    assert lengths(m.body_span("front", (0, 0, 1))) == pytest.approx([0, 10], abs=1e-9)  # the top's whole block
    assert lengths(m.body_span("front", (1, 0, 0))) == pytest.approx([-30, 30], abs=1e-9)  # not the bevelled top
    assert lengths(m.body_span("body", (0, -2, 0))) == pytest.approx([-20, 20], abs=1e-9)  # a part role's body
    with pytest.raises(CardError) as info:
        m.body_span("front", (0, 0))
    assert info.value.code == "bad-card" and "body_span() takes" in info.value.message


def test_body_span_and_in_body_hold_on_a_part_turned_in_an_assembly():
    class Turned(Slotted):
        def build(self):
            super().build()
            self.port("top", self.base.top)

    class Arm(Assembly):
        def build(self):
            self.block = Turned().at(40 * mm, -10 * mm, 5 * mm, turn=30 * deg)
            self.follows(Spanned("S"), front=self.block.ports["top"])

    m = measure_of(Arm())
    t = math.radians(30)
    along = (math.cos(t), math.sin(t), 0)
    middle = 40 * math.cos(t) - 10 * math.sin(t)
    assert lengths(m.body_span("front", along)) == pytest.approx([middle - 30, middle + 30], abs=1e-9)
    assert lengths(m.body_span("front", (0, 0, 1))) == pytest.approx([5, 15], abs=1e-9)

    def at(u, v, z):  # the block's own (u, v, z) as placed: turned 30deg about z, moved (40, -10, 5)
        x, y = 40 + u * math.cos(t) - v * math.sin(t), -10 + u * math.sin(t) + v * math.cos(t)
        return tuple(_length(c) for c in (x, y, z + 5))

    assert m.in_body("front", at(-25, 15, 2))  # solid
    assert m.in_body("front", at(-25, 15, 10))  # on the top face: its surface counts
    assert not m.in_body("front", at(0, 0, 5))  # in the slot, cut through
    assert not m.in_body("front", at(-15, 0, 5))  # in a hole
    assert not m.in_body("front", at(29.5, 19.5, 9.5))  # under the bevel at a top corner
    assert not m.in_body("front", at(31, 0, 5))  # beside the block


def test_in_body_takes_a_point_of_three_lengths():
    m = measure_of(Slotted())
    with pytest.raises(CardError) as info:
        m.in_body("front", (1, 2, 3))
    assert info.value.code == "bad-card" and "in_body() takes a point of three lengths" in info.value.message
