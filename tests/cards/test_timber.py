"""The `timber` card (M2e Task 9): US dimensional lumber (PS 20), EN 336 sections, plywood and OSB/3. A board drawn from the
card's sketch passes its rule, turned or with its ends cut at a slant; one drawn at another size, or at its nominal
size, fails it, citing its source; the specs give the research note's values (docs/superpowers/research/cards/
timber.md); `aicad card timber` shows them."""
import json

import pytest

from aicad import Assembly, Extrude, Part, Sketch, build, deg, inch, mm
from aicad.cards import CardError, find_cards, get_card, spec_call, timber
from aicad.cli import main
from aicad.core.units import Quantity
from tests.cards._helpers import assert_fails_alone, failed, rules_of

TWO_BY_FOUR = timber.dimensional("2x4")


class Board(Part):
    """A board extruded `length` from `section()` (default the spec's sketch), following the spec as itself."""

    spec = TWO_BY_FOUR
    length = 900 * mm

    def section(self):
        return self.spec.sketch()

    def build(self):
        self.body = Extrude(self.section(), self.length)
        self.follows(self.spec, board=self)


def board(**attrs) -> Board:
    return type("Board", (Board,), attrs)()


class Leg(Part):
    """A sawhorse leg from a 2x4: 700mm along v, both ends cut on one slant (24mm across its width)."""

    spec = TWO_BY_FOUR

    def build(self):
        w, t = self.spec.width, self.spec.thickness
        outline = (Sketch.path(start=(0 * mm, 0 * mm)).line_to((w, 24 * mm)).line_to((w, 724 * mm))
                   .line_to((0 * mm, 700 * mm)).close())
        self.body = Extrude(outline, t)
        self.follows(self.spec, board=self)


class Horse(Assembly):
    """A leg and a rail, turned in an assembly, the assembly following the spec for each."""

    def build(self):
        self.leg = Leg().at(100 * mm, 0 * mm, 0 * mm, turn=25 * deg)
        self.rail = board().at(0 * mm, 300 * mm, 0 * mm, turn=60 * deg)
        self.follows(TWO_BY_FOUR, board=self.leg)


def passes(result, rule="section"):
    checks = rules_of(result)
    assert list(checks) == [rule] and failed(result) == [], {k: c.message for k, c in checks.items()}
    return checks[rule]


# --- boards that follow the card ----------------------------------------------------------------------------------


@pytest.mark.parametrize("spec", timber.EXAMPLES, ids=str)
def test_a_board_from_the_cards_sketch_passes(spec):
    if isinstance(spec, timber.Plywood):
        result = build(board(spec=spec, section=lambda self: Sketch.rect(600 * mm, 400 * mm),
                             length=spec.thickness))
        assert passes(result).measured == f"{round(spec.thickness.value, 2):g}mm thick"
    else:
        check = passes(build(board(spec=spec)))
        assert check.measured == (f"{round(spec.width.value, 2):g}mm x {round(spec.thickness.value, 2):g}mm, "
                                  "900mm long")


def test_a_leg_with_slanted_ends_and_boards_turned_in_an_assembly_pass():
    assert passes(build(Leg())).measured == "88.9mm x 38.1mm, 724mm long"
    result = build(Horse())
    checks = [c for c in result.checks if c.name.startswith("timber ")]  # the horse's, the leg's and the rail's
    assert len(checks) == 3 and all(c.passed for c in checks), [c.message for c in checks]


class Brace(Part):
    """A knee brace from a 2x4, laid flat: `length` along its long edge, both ends cut at 45deg toward each other (a
    trapezoid, its short edge the width twice shorter), or parallel (`parallel`)."""

    spec = TWO_BY_FOUR
    drawn = None  # the stock it is cut from, by default the spec's
    length = 400 * mm
    parallel = False

    def build(self):
        stock = self.drawn or self.spec
        w, t, n = stock.width, stock.thickness, self.length
        far = (n + w, w) if self.parallel else (n - w, w)
        outline = Sketch.path(start=(0 * mm, 0 * mm)).line_to((n, 0 * mm)).line_to(far).line_to((w, w)).close()
        self.body = Extrude(outline, t)
        self.follows(self.spec, board=self)


@pytest.mark.parametrize("length, parallel", [(400 * mm, False), (400 * mm, True), (200 * mm, False),
                                              (200 * mm, True)])
def test_an_angled_brace_is_its_stock_and_passes(length, parallel):
    # the pilot's knee brace passed, and should: a 2x4 cut at 45deg is still a 2x4 section, its length along its
    # edges; even a short one, whose two angled ends outweigh its edges, reads its axes from its broad faces and edges
    check = passes(build(type("B", (Brace,), {"length": length, "parallel": parallel})()))
    long = length.value + (88.9 if parallel else 0)
    assert check.measured == f"88.9mm x 38.1mm, {long:g}mm long"


def test_an_angled_brace_of_another_stock_fails():
    # a brace cut from a 2x6 is no 2x4, however it lies
    check = assert_fails_alone(build(type("B", (Brace,), {"drawn": timber.dimensional("2x6")})()), "section")
    assert check.measured == "400mm x 139.7mm x 38.1mm"


def test_the_section_rule_says_what_it_measures(capsys):
    # the pilot's agent could not tell what `section` measures: the rule and the role say it
    explain = ("the board's three sizes along its own axes (square to its largest flat faces, square to the next "
               "largest set, and along both)")
    for cls in (timber.Dimensional, timber.Metric):
        [section] = cls.rules
        assert section.text.startswith(explain), section.text
        assert "the third is its length, so a board laid flat or on edge, turned, or with angled ends (a brace) " \
               "passes" in section.text
        [role] = cls.roles
        assert "its thickness square to its largest flat faces, its width square to the next largest set" in role.doc
    assert main(["card", "timber"]) == 0
    out = capsys.readouterr().out
    assert f"    section: {timber.Dimensional.rules[0].text}  (" in out
    assert "its thickness square to its largest flat faces" in out


def test_the_modules_example_passes():
    class Example(Part):  # the module docstring's example, as written there
        def build(self):
            spec = timber.dimensional("2x4")
            self.rail = Extrude(spec.sketch(), 900 * mm)         # the section, width along u, thickness along v
            self.follows(spec, board=self)

    assert "self.follows(spec, board=self)" in timber.__doc__
    assert passes(build(Example())).measured == "88.9mm x 38.1mm, 900mm long"


# --- the rule broken -------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("spec, w, t, length", [
    (timber.dimensional("1x12"), 11.25 * inch, 0.75 * inch, 250 * mm),   # a shelf shorter than it is wide
    (timber.dimensional("2x12"), 11.25 * inch, 1.5 * inch, 200 * mm),    # a cleat
    (TWO_BY_FOUR, 3.5 * inch, 1.5 * inch, 80 * mm),                       # a block
    (TWO_BY_FOUR, 3.5 * inch, 1.5 * inch, 30 * mm),                       # an offcut thinner than it is thick
    (timber.metric(47, 225), 225 * mm, 47 * mm, 100 * mm),
])
def test_short_blocks_and_wide_offcuts_of_the_stock_pass(spec, w, t, length):
    check = passes(build(board(spec=spec, section=lambda self: Sketch.rect(w, t), length=length)))
    assert check.measured == f"{mm_of(w)} x {mm_of(t)}, {mm_of(length)} long"


def test_a_short_block_turned_in_an_assembly_passes():
    class Bench(Assembly):
        def build(self):
            self.block = board(length=60 * mm).at(40 * mm, -10 * mm, 5 * mm, turn=33 * deg)
            self.follows(TWO_BY_FOUR, board=self.block)

    result = build(Bench())
    checks = [c for c in result.checks if c.name.startswith("timber ")]
    assert len(checks) == 2 and all(c.passed for c in checks), [c.message for c in checks]


def mm_of(q) -> str:
    return f"{round(q.value, 2):g}mm"


def test_a_2x4_drawn_at_its_nominal_size_fails_and_says_so():
    check = assert_fails_alone(build(board(section=lambda self: Sketch.rect(4 * inch, 2 * inch))), "section")
    assert check.measured == ("900mm x 101.6mm x 50.8mm: the nominal 2x4, not its actual size (PS 20 dresses it to "
                              "88.9 x 38.1mm)")
    assert check.expected == "88.9 x 38.1mm +/- 0.5mm (the 2x4's actual section)"


@pytest.mark.parametrize("w, t, ok", [(89.4, 38.1, True), (88.9, 37.6, True), (89.5, 38.1, False),
                                      (88.9, 37.5, False), (89, 38, True)])
def test_the_section_tolerance(w, t, ok):
    result = build(board(section=lambda self: Sketch.rect(w * mm, t * mm)))
    if ok:
        passes(result)
    else:
        assert assert_fails_alone(result, "section").measured == f"900mm x {w:g}mm x {t:g}mm"


def test_a_metric_board_of_another_size_fails():
    check = assert_fails_alone(build(board(spec=timber.metric(47, 150), section=lambda self: Sketch.rect(
        145 * mm, 45 * mm))), "section")
    assert check.measured == "900mm x 145mm x 45mm"
    assert check.expected == "150 x 47mm +/- 0.5mm (the 47 x 150mm C16's actual section)"


def test_a_us_panel_drawn_at_its_nominal_thickness_fails_and_says_so():
    spec = timber.plywood("3/4")
    check = assert_fails_alone(build(board(spec=spec, section=lambda self: Sketch.rect(600 * mm, 400 * mm),
                                           length=0.75 * inch)), "section")
    assert check.measured == "19.05mm thick: the nominal 3/4in, not the panel's actual 18.26mm"


def test_a_round_dowel_has_no_width():
    check = assert_fails_alone(build(board(section=lambda self: Sketch.circle(15 * mm))), "section")
    assert check.measured == "900mm thick, but one set of flat faces only (a disc or a dowel): no width to measure"


@pytest.mark.parametrize("outline", [Sketch.circle(150 * mm), Sketch.rect(60 * mm, 20 * mm)], ids=["disc", "strip"])
def test_a_plywood_disc_and_a_narrow_strip_pass(outline):
    spec = timber.plywood(18)
    assert passes(build(board(spec=spec, section=lambda self: outline, length=18 * mm))).measured == "18mm thick"


def test_a_plywood_disc_at_another_thickness_fails():
    spec = timber.plywood("3/4 CAT")
    check = assert_fails_alone(build(board(spec=spec, section=lambda self: Sketch.circle(100 * mm),
                                           length=18.26 * mm)), "section")
    assert check.measured == "18.26mm thick" and check.expected.startswith("19.05mm +/- 0.5mm thick")


# --- the specs give the research note's values --------------------------------------------------------------------


@pytest.mark.parametrize("size, t, w", [("2x4", 1.5, 3.5), ("2x6", 1.5, 5.5), ("2x8", 1.5, 7.25), ("2x10", 1.5, 9.25),
                                        ("2x12", 1.5, 11.25), ("1x6", 0.75, 5.5), ("4x4", 3.5, 3.5), ("3x8", 2.5, 7.25),
                                        ("2x2", 1.5, 1.5), ("1x3", 0.75, 2.5)])
def test_the_dimensional_sizes(size, t, w):
    spec = timber.dimensional(size)
    assert (spec.thickness, spec.width) == (t * inch, w * inch)


def test_the_dimensional_design_values_and_lengths():
    psi = 0.006894757293168
    for size, cf in (("2x4", 1.5), ("2x6", 1.3), ("2x8", 1.2), ("2x10", 1.1), ("2x12", 1.0), ("2x3", 1.5),
                     ("3x8", 1.2), ("4x4", 1.5), ("4x6", 1.3), ("4x8", 1.3), ("4x10", 1.2), ("4x12", 1.1)):
        spec = timber.dimensional(size)
        assert spec.fb.value == pytest.approx(875 * cf * psi, abs=1e-3) and spec.fb.dim == "stress"
        assert spec.fb_ref.value == pytest.approx(875 * psi, abs=1e-4) and spec.grade == "SPF No.2"
        assert spec.e.value == pytest.approx(1_400_000 * psi, abs=0.1)
    for size in ("1x6", "1x12"):
        assert timber.dimensional(size).fb is None and timber.dimensional(size).grade is None
    assert [q.value / 304.8 for q in TWO_BY_FOUR.stock_lengths] == pytest.approx([8, 10, 12, 14, 16, 18, 20])
    assert str(TWO_BY_FOUR) == "timber 2x4" and TWO_BY_FOUR.nominal_size == (4 * inch, 2 * inch)


def test_the_metric_sizes_and_design_values():
    spec = timber.metric(38, 89)
    assert (spec.thickness, spec.width, spec.grade, spec.fm_k) == (38 * mm, 89 * mm, "C16", Quantity(16, "stress"))
    kh = (150 / 89) ** 0.2
    assert spec.fm_d.value == pytest.approx(0.8 * kh * 16 / 1.3, abs=1e-3) and spec.e == Quantity(8000, "stress")
    assert timber.metric(47, 200).fm_d.value == pytest.approx(0.8 * 16 / 1.3, abs=1e-3)  # kh 1 at 150mm and deeper
    assert not hasattr(spec, "fb") and spec.kh_depth == 150 * mm
    assert timber.metric(38, 184).width.source.kind == "standard"  # PS 20's 2x8 width
    assert timber.metric(38.0, 89.0) == spec
    assert [q.value for q in spec.stock_lengths] == pytest.approx([1800, 2400, 3000, 3600, 4200, 4800, 5400, 6000,
                                                                   6600, 7200])
    for t, w in ((38, 63), (38, 140), (47, 100), (75, 225), (45, 95)):
        assert timber.metric(t, w).width == w * mm


def test_the_plywood_thicknesses():
    for name, t in (("1/4", 1 / 4), ("3/8", 11 / 32), ("1/2", 15 / 32), ("5/8", 19 / 32), ("3/4", 23 / 32)):
        spec = timber.plywood(name)
        assert spec.thickness.value == pytest.approx(t * 25.4, abs=1e-6)
        assert spec.sheet == (48 * inch, 96 * inch)
    assert str(timber.plywood("3/4")) == "timber 3/4in (23/32 CAT)" and timber.plywood("3/4in") == timber.plywood("3/4")
    for name, label, t in (("23/32", "23/32 CAT", 23 / 32), ("3/4 CAT", "3/4 CAT", 3 / 4),
                           ("1-1/8 PERF CAT", "1-1/8 CAT", 1.125), ("11/32 Category", "11/32 CAT", 11 / 32)):
        spec = timber.plywood(name)
        assert str(spec) == f"timber {label}" and spec.thickness.value == pytest.approx(t * 25.4, abs=1e-6)
        assert spec.thickness.source.kind == "standard" and spec.nominal_size is None
    for t in (4, 6.5, 9, 12, 15, 18, 21, 24, 27, 30):
        assert timber.plywood(t).thickness == t * mm and timber.plywood(t).sheet == (1220 * mm, 2440 * mm)
    assert timber.plywood(18.0) == timber.plywood(18)


def test_the_osb_thicknesses():
    """OSB/3 (plan rev 2 item 10, the shed's deck and roof sheathing): a merchant's thicknesses, nominal = actual,
    sold as 2440 x 1220mm sheets; read as a plywood sheet is, so the same disc passes at its thickness."""
    for t in (6, 8, 9, 11, 12, 15, 18, 22, 25):
        spec = timber.osb(t)
        assert spec.thickness == t * mm and spec.sheet == (1220 * mm, 2440 * mm)
        assert str(spec) == f"timber {t}mm OSB/3" and spec.thickness.source.kind == "typical"
    assert timber.osb(18.0) == timber.osb(18) and timber.osb() == timber.osb(18)
    assert isinstance(timber.osb(11), timber.Plywood) and timber.osb(18) != timber.plywood(18)


@pytest.mark.parametrize("call", [
    lambda: timber.dimensional("2x5"), lambda: timber.dimensional("4x2"), lambda: timber.dimensional(24),
    lambda: timber.dimensional("2x4", standard="CSA O141"), lambda: timber.metric(38, 90),
    lambda: timber.metric(89, 38), lambda: timber.metric(38.5, 89), lambda: timber.plywood(19),
    lambda: timber.plywood("3/5"), lambda: timber.plywood("3/5 CAT"), lambda: timber.plywood(True),
    lambda: timber.plywood(18 * mm), lambda: timber.osb(10), lambda: timber.osb("18"), lambda: timber.osb(True),
])
def test_a_size_the_card_lacks_is_refused(call):
    with pytest.raises(CardError) as info:
        call()
    assert info.value.code == "unknown-spec"


def test_the_rule_and_convention_text_is_the_specs_values():
    for cls in (timber.Dimensional, timber.Metric, timber.Plywood):
        [section] = cls.rules
        assert f"within {TWO_BY_FOUR.tolerance}" in section.text
    conventions = {c.id: c.text for c in timber.Dimensional.conventions}
    assert "8ft to 20ft in 2ft steps" in conventions["cut-list"]
    assert f"SPF No.2's {TWO_BY_FOUR.fb_ref} times the size factor (a 2x4's {TWO_BY_FOUR.fb})" in conventions["bending"]
    assert "unfactored load" in conventions["bending"]
    metric_bending = {c.id: c.text for c in timber.Metric.conventions}["bending"]
    assert f"C16's {timber.metric().fm_k}" in metric_bending and "factored load" in metric_bending
    assert f"{timber.GAMMA_G:g} x permanent plus {timber.GAMMA_Q:g} x imposed" in metric_bending
    assert {c.id: c.source for c in timber.Metric.conventions}["bending"] is timber.STRUCTVILLE
    assert "1.8 to 7.2m in 0.6m steps" in {c.id: c.text for c in timber.Metric.conventions}["cut-list"]
    assert "48 x 96mm" not in {c.id: c.text for c in timber.Plywood.conventions}["cut-list"]


# --- discovery -----------------------------------------------------------------------------------------------------


def test_aicad_card_timber_shows_the_specs_values_rules_and_conventions(capsys):
    assert main(["card", "timber"]) == 0
    out = capsys.readouterr().out
    for line in ("  follow: self.follows(timber.dimensional(...), board=<part>)", "  example timber 2x4",
                 "  example timber 38 x 89mm C16", "  example timber 3/4in (23/32 CAT)"):
        assert line in out.splitlines(), line
    assert ("    width = 88.9mm  (NIST, Voluntary Product Standard PS 20-25, American Softwood Lumber Standard, "
            "table 3") in out
    assert "    fb = 9.0494MPa" in out
    for item in ("section", "cut-list", "bearing", "bracing", "bending", "handle", "tipping"):
        assert f"    {item}: " in out, item
    assert main(["card", "timber", "--json"]) == 0
    card = json.loads(capsys.readouterr().out)["card"]
    assert [s["name"] for s in card["specs"]] == ["dimensional", "metric", "plywood", "osb"]
    fb = next(v for v in card["specs"][0]["examples"][0]["values"] if v["name"] == "fb")
    assert fb["value"] == {"value": 9.0494, "unit": "MPa"} and fb["kind"] == "standard"
    fm_d = next(v for v in card["specs"][1]["examples"][0]["values"] if v["name"] == "fm_d")
    assert fm_d["value"]["unit"] == "MPa"


def test_the_card_is_found_by_its_keywords(capsys):
    for query in ("2x4", "dimensional lumber", "PS 20", "EN 336", "plywood", "C16"):
        assert get_card("timber") in find_cards(query), query
    assert main(["catalog", "2x4"]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "cards: timber (aicad card timber)"
    assert spec_call(get_card("timber")) == "timber.dimensional(...)"
    assert "plywood" in timber.WEAK_KEYWORDS and "2x4" in timber.WEAK_KEYWORDS


PART = '''"""A bench from 2x4 lumber."""
from aicad import Box, Part, mm


class Bench(Part):
    def build(self):
        self.top = Box(900 * mm, 300 * mm, 38 * mm)
'''


def test_a_part_naming_2x4_lumber_gets_the_hint_and_bare_plywood_does_not(tmp_path, capsys):
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "bench.py").write_text(PART)
    assert main(["build", str(root / "parts" / "bench.py"), "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    [hint] = [d for d in reply["diagnostics"] if d["code"] == "card-available"]
    # a bare stock size is weak (a Gridfinity bin is 2x3 too): beside a wood word it carries the card
    assert hint["message"].startswith("parts/bench.py:1 names 2x4 lumber: aicad has the card 'timber'")
    assert "2x4 studs" in timber.HINT_KEYWORDS and "2x4s" in timber.HINT_KEYWORDS
    for words in ("plywood", "a 2x4"):
        (root / "parts" / "bench.py").write_text(PART.replace("2x4 lumber", words))
        assert main(["build", str(root / "parts" / "bench.py"), "--json"]) == 0
        reply = json.loads(capsys.readouterr().out)
        assert [d for d in reply["diagnostics"] if d["code"] == "card-available"] == [], words
