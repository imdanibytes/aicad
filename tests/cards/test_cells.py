"""The `cells` card (M2e Task 8): AA, AAA, C and D cells and the bay between two Keystone contacts. A bay made with the
card's helpers passes every rule; a bay that breaks one rule fails that rule alone, citing its source; the helpers give
the research note's values (docs/superpowers/research/cards/cells.md); `aicad card cells` shows them."""
import json

import pytest

from aicad import Assembly, Box, Datum, Extrude, Fillet, Part, Sketch, build, deg, mm
from aicad.cards import CardError, cells, find_cards, get_card, spec_call
from aicad.catalog import (KEYSTONE_204, KEYSTONE_209, KEYSTONE_228, KEYSTONE_238, KEYSTONE_290, KEYSTONE_5240,
                           KEYSTONE_5241, KEYSTONE_5250, KEYSTONE_5251, M3, Contact)
from aicad.cli import main
from aicad.core.units import Quantity
from aicad.profile import Profile
from tests.cards._helpers import assert_fails_alone, failed, rules_of

AA = cells.holder("AA")
HOLDERS = [s for s in cells.EXAMPLES if isinstance(s, cells.Holder)]
CELLS = [s for s in cells.EXAMPLES if isinstance(s, cells.Cell)]
RULES = ["bay-diameter", "bay-length", "panel"]
WALL = 3 * mm  # each end wall behind a seat


class Holder(Part):
    """A block with one open bay along +y, its axis on the top face (z = 20mm): a round cut `diameter` across and
    `length` long (default the card's), its two end walls the contacts' seats; with a snap-on pair, a rib `rib_t`
    thick and `rib_l` long stands on the top beside the bay, its top the panel's edge."""

    spec = AA
    length = None  # spec.bay_length()
    diameter = None  # spec.bay_diameter()
    rib_t = 1.6 * mm
    rib_l = 12 * mm
    follow = True  # a rig's holder leaves following to the rig

    def build(self):
        spec = self.spec
        g = self.length if self.length is not None else spec.bay_length()
        d = self.diameter if self.diameter is not None else spec.bay_diameter()
        self.body = Box(d + 10 * mm, g + 2 * WALL, 20 * mm)
        self.axis = Datum.frame(at=(0 * mm, -g / 2, 20 * mm), normal="-y")
        self.bay = Extrude(Sketch.circle(d / 2).on(self.axis), g, cut=True)
        self.port("seat_neg", self.bay.start)
        self.port("seat_pos", self.bay.end)
        self.port("cradle", self.bay.side)
        roles = self.roles()
        if spec.panel_min is not None:
            self.rib = Extrude(Sketch.rect(self.rib_t, self.rib_l).on(self.body.top, offset=(d / 2 + 2.5 * mm,
                                                                                            0 * mm)), 5 * mm)
            roles["panel"] = self.rib.end
        if self.follow:
            self.follows(spec, **roles)

    def roles(self) -> dict:
        return dict(bay=self.bay.side, negative_contact=self.bay.start, positive_contact=self.bay.end)


def holder(**attrs) -> Holder:
    return type("Holder", (Holder,), attrs)()


# --- holders that follow the card ---------------------------------------------------------------------------------


@pytest.mark.parametrize("spec", HOLDERS, ids=str)
def test_a_bay_made_with_the_helpers_passes_every_rule(spec):
    result = build(holder(spec=spec))
    checks = rules_of(result)
    assert list(checks) == (RULES if spec.panel_min is not None else RULES[:2])
    assert all(c.passed for c in checks.values()), {k: c.message for k, c in checks.items()}
    assert result.ok
    assert checks["bay-length"].measured == f"{round(spec.bay_length().value, 2):g}mm between the seats"


@pytest.mark.parametrize("spec", HOLDERS, ids=str)
def test_keystones_own_layout_is_the_bays_least(spec):
    """The maker's layout 'L' (its seat-to-seat length) passes: it is the band's lower end, its springs pressed
    to their working reach by the longest cell."""
    lo, hi = spec.bay_range()
    assert lo.value == pytest.approx(spec.layout.value, abs=0.06)  # AA: the 228's 0.025in button, not the dual's
    assert failed(build(holder(spec=spec, length=spec.layout))) == []


def test_the_modules_example_passes():
    class Example(Part):  # the module docstring's example, as written there
        def build(self):
            spec = cells.holder("AA")
            g = spec.bay_length()                                                  # between the contacts' seats
            self.body = Box(24 * mm, g + 6 * mm, 20 * mm)
            self.axis = Datum.frame(at=(0 * mm, -g / 2, 20 * mm), normal="-y")      # the cut runs along +y
            self.bay = Extrude(Sketch.circle(spec.bay_diameter() / 2).on(self.axis), g, cut=True)
            self.follows(spec, bay=self.bay.side, negative_contact=self.bay.start, positive_contact=self.bay.end)

    assert ("self.follows(spec, bay=self.bay.side, negative_contact=self.bay.start, positive_contact=self.bay.end)"
            in cells.__doc__)
    result = build(Example())
    assert list(rules_of(result)) == RULES[:2] and failed(result) == [] and result.ok


class Rig(Assembly):
    """The holder with its two contacts modelled (`contact_envelope()`, at rest on their seats), the assembly
    following the spec: the bay through the holder's port, the contacts as parts (or one of them as its seat)."""

    spec = AA
    length = None
    as_parts = ("negative", "positive")
    offsets = ((0 * mm, 0 * mm), (0 * mm, 0 * mm))  # each contact moved across the bay, on its seat

    def build(self):
        spec = self.spec
        g = self.length if self.length is not None else spec.bay_length()
        self.holder = holder(spec=spec, length=g, follow=False)
        self.neg_seat = Datum.frame(at=(0 * mm, -g / 2, 20 * mm), normal="+y")
        self.pos_seat = Datum.frame(at=(0 * mm, g / 2, 20 * mm), normal="-y")
        self.neg = spec.contact_envelope("negative").on(self.neg_seat, offset=self.offsets[0])
        self.pos = spec.contact_envelope("positive").on(self.pos_seat, offset=self.offsets[1])
        neg = self.neg if "negative" in self.as_parts else self.holder.ports["seat_neg"]
        pos = self.pos if "positive" in self.as_parts else self.holder.ports["seat_pos"]
        self.follows(spec, bay=self.holder.ports["cradle"], negative_contact=neg, positive_contact=pos)


def rig(**attrs) -> Rig:
    return type("Rig", (Rig,), attrs)()


@pytest.mark.parametrize("as_parts", [("negative", "positive"), ("negative",), ("positive",)])
def test_modelled_contacts_bind_as_parts(as_parts):
    result = build(rig(as_parts=as_parts))
    checks = rules_of(result)
    assert list(checks) == RULES[:2] and failed(result) == [], {k: c.message for k, c in checks.items()}
    assert checks["bay-length"].measured == f"{round(AA.bay_length().value, 2):g}mm between the seats"


@pytest.mark.parametrize("offsets", [((4 * mm, 0 * mm), (0 * mm, 0 * mm)), ((-3 * mm, 2 * mm), (5 * mm, -4 * mm))])
def test_modelled_contacts_off_the_axis_measure_along_the_bays_axis(offsets):
    # the axis is the bay's, not the line between the two contacts, which leans when one is set off it
    for spec in (AA, cells.holder("AAA")):
        checks = rules_of(build(rig(spec=spec, offsets=offsets)))
        assert checks["bay-length"].passed, checks["bay-length"].message
        assert checks["bay-length"].measured == f"{round(spec.bay_length().value, 2):g}mm between the seats"


def test_modelled_contacts_need_a_round_bay_for_their_axis():
    class NoBay(Rig):
        def build(self):
            spec, g = self.spec, self.spec.bay_length()
            self.holder = holder(spec=spec, length=g, follow=False)
            self.neg_seat = Datum.frame(at=(0 * mm, -g / 2, 20 * mm), normal="+y")
            self.pos_seat = Datum.frame(at=(0 * mm, g / 2, 20 * mm), normal="-y")
            self.neg = spec.contact_envelope("negative").on(self.neg_seat)
            self.pos = spec.contact_envelope("positive").on(self.pos_seat)
            self.follows(spec, bay=self.holder.ports["seat_neg"], negative_contact=self.neg, positive_contact=self.pos)

    checks = rules_of(build(NoBay()))
    assert not checks["bay-diameter"].passed and not checks["bay-length"].passed  # both read the bay
    assert checks["bay-length"].measured.startswith("both contacts are modelled parts, so the axis is the bay's, "
                                                    "and it has none: ")


def test_modelled_contacts_and_round_faces_on_two_axes_have_no_axis():
    # both contacts modelled, so the axis is the bay's own (`Measure.axis`): a bay bound to round faces on two axes (a
    # block's top edges rounded, along x and along y) has none, and the rule says so rather than guessing (M2e final
    # review: `Measure.axis` refusing non-parallel faces, which this path depends on)
    class Block(Part):
        def build(self):
            self.base = Box(30 * mm, 30 * mm, 10 * mm)
            self.round = Fillet(2 * mm, edges_between=(self.base.top, self.base.side))

    class TwoAxes(Rig):
        def build(self):
            spec, g = self.spec, self.spec.bay_length()
            self.block = Block().at(0 * mm, 0 * mm, -40 * mm)
            self.neg_seat = Datum.frame(at=(0 * mm, -g / 2, 20 * mm), normal="+y")
            self.pos_seat = Datum.frame(at=(0 * mm, g / 2, 20 * mm), normal="-y")
            self.neg = spec.contact_envelope("negative").on(self.neg_seat)
            self.pos = spec.contact_envelope("positive").on(self.pos_seat)
            self.follows(spec, bay=self.block.round.faces, negative_contact=self.neg, positive_contact=self.pos)

    check = rules_of(build(TwoAxes()))["bay-length"]
    assert not check.passed and check.code == "follows-rule"
    assert check.measured.startswith("both contacts are modelled parts, so the axis is the bay's, and it has none: ")
    assert "has round faces on different axes" in check.measured


def test_modelled_contacts_too_far_apart_fail_the_bay_length():
    lo, hi = AA.bay_range()
    check = assert_fails_alone(build(rig(length=hi + 0.3 * mm)), "bay-length")
    assert check.measured.startswith(f"{round(hi.value + 0.3, 2):g}mm between the seats: the shortest cell presses")


def test_a_holder_turned_in_an_assembly_passes():
    class Bench(Assembly):
        def build(self):
            self.a = holder().at(30 * mm, -20 * mm, 5 * mm, turn=40 * deg)
            self.b = rig().at(-90 * mm, 10 * mm, 0 * mm, turn=-75 * deg)

    result = build(Bench())
    checks = [c for c in result.checks if c.name.startswith("cells ")]
    assert len(checks) == 3 + 2 and all(c.passed for c in checks), [c.message for c in checks]


def test_a_holder_turned_in_an_assembly_fails_alone_too():
    class Bench(Assembly):
        def build(self):
            self.a = holder(length=AA.bay_range()[0] - 0.3 * mm).at(30 * mm, -20 * mm, 5 * mm, turn=40 * deg)

    result = build(Bench())
    checks = {c.name.partition(": ")[2]: c for c in result.checks if c.name.startswith(f"{AA}: ")}
    failing = [text for text, c in checks.items() if not c.passed]
    assert len(checks) == 3 and failing == [cells.bay_length.text] and not result.ok
    assert "the longest cell presses the spring to 2.62mm" in checks[cells.bay_length.text].measured


# --- each rule broken alone ------------------------------------------------------------------------------------------


def test_a_bay_narrower_than_the_cell_fails_the_bay_diameter():
    check = assert_fails_alone(build(holder(diameter=14.5 * mm)), "bay-diameter")
    assert check.measured == 14.5 * mm
    assert check.expected == ("14.8mm to 15.3mm (the AA's largest, 14.5mm, plus the 0.3mm allowance, up to 0.5mm "
                              "more)")


def test_the_bay_diameter_band():
    assert failed(build(holder(diameter=AA.bay_diameter(0.6 * mm)))) == []  # a printer's larger allowance passes
    assert failed(build(holder(diameter=15.3 * mm))) == []
    assert_fails_alone(build(holder(diameter=15.4 * mm)), "bay-diameter")  # a rattling bay


def test_the_bay_diameter_reads_the_builds_allowance():
    profile = Profile(fits={"clearance": 0.5 * mm, "close": 0.15 * mm, "press": -0.1 * mm})
    assert failed(build(holder(), profile)) == []  # the helper drew 15mm under this profile
    check = assert_fails_alone(build(holder(diameter=14.8 * mm), profile), "bay-diameter")
    assert check.expected.startswith("15mm to 15.5mm")


def test_a_bay_bound_to_a_plain_cut_is_refused():
    class Cut(Holder):
        def roles(self):
            return {**super().roles(), "bay": self.bay}

    errors = [d for d in build(Cut()).diagnostics if d.level == "error"]
    assert [d.code for d in errors] == ["bad-follows"] and "is a face or pattern role" in errors[0].message


def test_a_bay_with_no_round_face_fails_the_bay_diameter():
    class Flat(Holder):
        def roles(self):
            return {**super().roles(), "bay": self.body.bottom}

    check = assert_fails_alone(build(Flat()), "bay-diameter")
    assert check.measured.startswith("no one diameter: ")


@pytest.mark.parametrize("spec", HOLDERS, ids=str)
def test_a_bay_too_short_or_too_long_fails_the_bay_length(spec):
    lo, hi = spec.bay_range()
    short = assert_fails_alone(build(holder(spec=spec, length=lo - 0.2 * mm)), "bay-length")
    assert "the longest cell presses the spring to" in short.measured
    assert short.measured.endswith(f"past the {round(spec.spring_working.value, 2):g}mm the maker's layout "
                                   "presses it to")
    long = assert_fails_alone(build(holder(spec=spec, length=hi + 0.2 * mm)), "bay-length")
    assert "the shortest cell presses the spring" in long.measured
    assert failed(build(holder(spec=spec, length=hi))) == [] and failed(build(holder(spec=spec, length=lo))) == []


def test_a_bay_so_long_the_spring_never_touches_says_so():
    check = assert_fails_alone(build(holder(length=AA.bay_range()[1] + 3 * mm)), "bay-length")
    assert check.measured.endswith("presses the spring 0mm, not at all: it rattles")


def test_seats_that_do_not_face_each_other_fail_the_bay_length():
    class Askew(Holder):
        def roles(self):
            return {**super().roles(), "positive_contact": self.body.top}

    check = assert_fails_alone(build(Askew()), "bay-length")
    assert check.measured == "the two seats do not face each other: their faces are not parallel and opposite"


def test_seats_on_the_outer_faces_fail_the_bay_length():
    class Outside(Holder):
        def roles(self):
            return {**super().roles(), "negative_contact": self.body.front, "positive_contact": self.body.back}

    check = assert_fails_alone(build(Outside()), "bay-length")
    assert "the positive contact's seat is not in front of the negative's" in check.measured


@pytest.mark.parametrize("attrs, measured", [
    (dict(rib_t=1.2 * mm), "1.2mm thick, 12mm long"),
    (dict(rib_t=2 * mm), "2mm thick, 12mm long"),
    (dict(rib_l=6 * mm), "1.6mm thick, 6mm long"),
])
def test_a_panel_of_the_wrong_size_fails_the_panel(attrs, measured):
    check = assert_fails_alone(build(holder(**attrs)), "panel")
    assert check.measured == measured
    assert check.expected == "1.524 to 1.778mm thick, at least 7.92mm long (the KEYSTONE_209 and KEYSTONE_228)"


def test_a_panel_bound_for_plate_contacts_fails_the_panel():
    class Plates(Holder):
        spec = cells.holder("C")

        def roles(self):
            return {**super().roles(), "panel": self.body.top}

    check = assert_fails_alone(build(Plates()), "panel")
    assert check.measured.startswith("KEYSTONE_5241 and KEYSTONE_5240 are plate contacts, mounted on a wall")


# --- the cell and its envelope ------------------------------------------------------------------------------------


@pytest.mark.parametrize("spec", CELLS, ids=str)
def test_the_envelope_passes_its_cells_rules(spec):
    class Rig(Assembly):
        def build(self):
            self.frame = Datum.frame(at=(5 * mm, 0 * mm, 3 * mm), normal="+x")
            self.cell = spec.envelope().on(self.frame, turn=30 * deg)
            self.follows(spec, body=self.cell, base=self.cell.ports["negative"])

    result = build(Rig())
    checks = rules_of(result)
    assert list(checks) == ["length", "diameter"] and failed(result) == [], [c.message for c in checks.values()]
    assert checks["length"].measured == f"{spec.l_max} long"
    assert checks["diameter"].measured == f"{spec.d_max} across"
    assert result.ok


def test_a_placed_envelope_is_context_only():
    class Box4(Assembly):
        def build(self):
            for i in range(2):
                setattr(self, f"cell{i}", cells.cell("AA").envelope().at(i * 15 * mm, 0 * mm, 0 * mm))

    result = build(Box4())
    assert [c for c in result.checks if c.code == "follows-rule"] == []
    assert '"follows"' not in json.dumps(result.tree) and result.ok


class OddCell(Part):
    """A cell of `d` x `length` (a can and an AA button), following cells.cell("AA")."""

    process = "none"
    d = 14.5 * mm
    length = 50.5 * mm

    def build(self):
        self.can = Extrude(Sketch.circle(self.d / 2), self.length - 1 * mm)
        self.button = Extrude(Sketch.circle(2.5 * mm).on(self.can.end), 1 * mm)
        self.follows(cells.cell("AA"), body=self, base=self.can.start)


def test_a_cell_drawn_short_or_thin_fails_that_rule():
    check = assert_fails_alone(build(type("OddCell", (OddCell,), {"length": 50 * mm})()), "length")
    assert check.measured == "50mm long" and check.expected == "50.5mm long (the AA's longest)"
    check = assert_fails_alone(build(type("OddCell", (OddCell,), {"d": 14 * mm})()), "diameter")
    assert check.measured == "14mm across" and check.expected == "14.5mm across every way (the AA's widest, round)"


@pytest.mark.parametrize("section, measured", [
    (Sketch.rect(14.5 * mm, 14.5 * mm), "14.5mm to 20.43mm across, not round"),  # a square prism
    (Sketch.polygon(6, across_flats=14.5 * mm), "14.5mm to 16.74mm across, not round"),  # a hexagonal one
])
def test_a_prism_cell_fails_the_diameter(section, measured):
    class Prism(OddCell):
        def build(self):
            self.can = Extrude(section, self.length)
            self.follows(cells.cell("AA"), body=self, base=self.can.start)

    check = assert_fails_alone(build(Prism()), "diameter")
    assert check.measured == measured


# --- the helpers give the research note's values ------------------------------------------------------------------


def test_the_cells_values():
    sizes = {s.size: s for s in CELLS}
    for size, (d_min, d_max, l_min, l_max, pip_d, pip_h, neg_d, iec) in {
        "AA": (13.5, 14.5, 49.5, 50.5, 5.5, 1.0, 7.0, "R6/LR6"),
        "AAA": (9.5, 10.5, 43.5, 44.5, 3.8, 0.8, 4.3, "R03/LR03"),
        "C": (24.9, 26.2, 48.5, 50.0, 7.5, 1.5, 13.0, "R14/LR14"),
        "D": (32.3, 34.2, 59.5, 61.5, 9.5, 1.5, 18.0, "R20/LR20"),
    }.items():
        s = sizes[size]
        assert (s.d_min, s.d_max, s.l_min, s.l_max) == (d_min * mm, d_max * mm, l_min * mm, l_max * mm), size
        assert (s.pip_d, s.pip_h, s.neg_d, s.iec) == (pip_d * mm, pip_h * mm, neg_d * mm, iec), size
    assert str(sizes["AA"]) == "cells AA" and cells.cell("AAA").l_min.source.kind == "maker"


@pytest.mark.parametrize("size, contacts, lo, hi", [
    ("AA", (KEYSTONE_209, KEYSTONE_228), 54.0512, 56.0866),
    ("AAA", (KEYSTONE_204, KEYSTONE_238), 47.498, 48.2324),
    ("C", (KEYSTONE_5241, KEYSTONE_5240), 57.15, 65.9832),
    ("D", (KEYSTONE_5251, KEYSTONE_5250), 69.85, 82.0124),
])
def test_the_holder_values_and_bay_range(size, contacts, lo, hi):
    spec = cells.holder(size)
    spring, button = contacts
    assert (spec.spring, spec.button) == (spring.name, button.name)
    assert (spec.spring_free, spec.spring_working, spec.button_reach) == (
        spring.spring_free, spring.spring_working, button.button_reach)
    assert [q.value for q in spec.bay_range()] == pytest.approx([lo, hi], abs=1e-4)
    assert spec.bay_length().value == pytest.approx((lo + hi) / 2, abs=1e-4)
    assert spec.bay_diameter(0 * mm) == spec.d_max and spec.bay_diameter() == spec.d_max + Profile().fits["clearance"]
    assert spec.rib_opening() == (spec.pip_d, spec.neg_d)
    assert (spec.preload, spec.bay_margin) == (0.5 * mm, 0.5 * mm)
    assert spec.spring_free.source.kind == "maker" and "Keystone" in str(spec.spring_free.source)


def test_the_holder_helpers():
    assert AA.rib_opening() == (5.5 * mm, 7 * mm)  # the 1e reference's 5.5 to 7mm
    assert (AA.panel_min, AA.panel_max) == (KEYSTONE_209.panel_min, KEYSTONE_209.panel_max)
    assert cells.holder("C").panel_min is None and cells.holder("D").pitch is None
    assert cells.holder("AA", 4).pitch == KEYSTONE_290.pitch and cells.holder("AA", 4).link == \
        "KEYSTONE_290 or KEYSTONE_291"
    assert AA.link is None and AA.pitch is None  # one cell: no link
    envelope = AA.contact_envelope("negative")
    assert (envelope.width, envelope.height, envelope.reach) == (
        KEYSTONE_209.width, KEYSTONE_209.height, KEYSTONE_209.spring_free)
    assert AA.contact_envelope("positive").reach == KEYSTONE_228.button_reach
    with pytest.raises(CardError) as info:
        AA.contact_envelope("plus")
    assert info.value.code == "unknown-spec"
    assert (AA.force_min, AA.force_max) == (Quantity(2.22, "force"), Quantity(8.9, "force"))  # half a lbf to two


def test_the_catalogs_own_pair_hint_works_end_to_end(capsys):
    """The `your own:` lines `aicad catalog contact` prints, run as written: a pair of Contacts of your own that
    holder() takes, and a bay drawn from it that passes."""
    from aicad.replies import CUSTOM_CONTACT

    names = {"Contact": Contact, "mm": mm}
    for line in CUSTOM_CONTACT[:2]:
        exec(line.removeprefix("your own: "), names)
    call = CUSTOM_CONTACT[2].rpartition("pair: ")[2][:-1]
    assert call == 'cells.holder("AA", 1, (spring, button))'
    spec = eval(call, {**names, "cells": cells})
    assert (spec.spring, spec.button) == ("MY_SPRING", "MY_BUTTON")
    assert spec.spring_free.source.kind == "typical" and "MY_SPRING" in str(spec.spring_free.source)
    assert [q.value for q in spec.bay_range()] == pytest.approx([50.5 + 3 + 0.6, 49.5 + 6 + 0.6 - 0.5])
    result = build(holder(spec=spec))
    assert list(rules_of(result)) == RULES[:2] and failed(result) == [] and result.ok
    assert main(["catalog", "contact"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert all(line in out for line in CUSTOM_CONTACT)


def test_a_holder_takes_a_contact_and_finds_its_mate():
    assert cells.holder("AA", 2, KEYSTONE_228) == cells.holder("AA", 2, KEYSTONE_209) == cells.holder("AA", 2.0)
    assert str(cells.holder("AA", 2)) == "cells 2 x AA (KEYSTONE_209, KEYSTONE_228)"
    mine = Contact(name="MY_SPRING", maker="mine", style="spring", cell="AA", spring_free=8 * mm,
                   spring_working=2 * mm, width=8 * mm, height=12 * mm, source="my drawing")
    with pytest.raises(CardError, match=r"MY_SPRING names no mate in the catalog \(its button\); give the pair"):
        cells.holder("AA", 1, mine)
    assert cells.holder("AA", 1, (KEYSTONE_209, KEYSTONE_228)) == AA


@pytest.mark.parametrize("args, message", [
    (("A",), "no cell 'A'"),
    (("AA", 0), "count is how many cells"),
    (("AA", 1.5), "count is how many cells"),
    (("AA", True), "count is how many cells"),
    (("AAA", 1, KEYSTONE_209), "KEYSTONE_209 is for AA cells"),
    (("AA", 2, KEYSTONE_290), "KEYSTONE_290 is a dual"),
    (("AA", 1, M3), "contact is a catalog Contact"),
    (("AA", 1, (KEYSTONE_228, KEYSTONE_209)), "the pair is (spring, button): KEYSTONE_228 is a button contact"),
    (("AA", 1, (KEYSTONE_204, KEYSTONE_238)), "KEYSTONE_204 is for AAA cells"),
    (("AA", 1, (KEYSTONE_209,)), "a pair of contacts is (spring, button)"),
])
def test_a_holder_the_card_lacks_is_refused(args, message):
    with pytest.raises(CardError) as info:
        cells.holder(*args)
    assert info.value.code == "unknown-spec" and message in info.value.message


def test_the_rule_and_convention_text_is_the_specs_values():
    text = {r.id: r.text for r in cells.Holder.rules}
    assert f"at most that and {AA.bay_margin}" in text["bay-diameter"]
    assert f"still presses the spring at least {AA.preload}" in text["bay-length"]
    assert f"is {AA.panel_min.value:g} to {AA.panel_max} thick" in text["panel"]
    conventions = {c.id: c.text for c in cells.Holder.conventions}
    for spec in CELLS:
        assert f"{spec.size} {spec.pip_d.value:g} to {spec.neg_d}" in conventions["reversal-ribs"]
    assert f"{cells.holder('AA', 2).pitch} apart" in conventions["links"]
    assert f"{AA.force_min.value:g} to {AA.force_max} (half a pound-force" in conventions["force"]


# --- discovery -----------------------------------------------------------------------------------------------------


def test_aicad_card_cells_shows_the_specs_values_rules_and_conventions(capsys):
    assert main(["card", "cells"]) == 0
    out = capsys.readouterr().out
    for line in ("spec cell(size: str = 'AA') -> Cell",
                 "  follow: self.follows(cells.cell(...), body=<part>, base=<face>)",
                 "  follow: self.follows(cells.holder(...), bay=<face or pattern>, negative_contact=<face or part>, "
                 "positive_contact=<face or part>, panel=<face, optional>)",
                 "  example cells AA", "  example cells 4 x AA (KEYSTONE_209, KEYSTONE_228)"):
        assert line in out.splitlines(), line
    assert "    l_max = 50.5mm  (Energizer E91 product datasheet (form E91NA1018)" in out
    for item in ["length", "diameter", "standard"] + RULES + [c.id for c in cells.Holder.conventions]:
        assert f"    {item}: " in out, item
    assert main(["card", "cells", "--json"]) == 0
    card = json.loads(capsys.readouterr().out)["card"]
    assert [s["name"] for s in card["specs"]] == ["cell", "holder"]
    assert [r["id"] for r in card["specs"][1]["rules"]] == RULES
    assert card["specs"][1]["roles"][1]["kind"] == "face or part"
    assert card["specs"][1]["roles"][1]["kinds"] == ["face", "part"]


def test_the_card_is_found_by_its_keywords(capsys):
    for query in ("AA battery", "battery holder", "IEC 60086", "LR6", "battery contact"):
        assert get_card("cells") in find_cards(query), query
    assert main(["catalog", "battery holder"]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == "cards: cells (aicad card cells)"
    assert main(["catalog", "battery contact"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("contact KEYSTONE_209") and out[-1] == "cards: cells (aicad card cells)"
    assert spec_call(get_card("cells")) == "cells.cell(...)"
    assert "R6" in cells.WEAK_KEYWORDS


PART = '''"""A box for four AA batteries in series."""
from aicad import Box, Part, mm


class Box4(Part):
    def build(self):
        self.box = Box(64 * mm, 60 * mm, 20 * mm)
'''


def test_a_part_naming_aa_batteries_gets_the_hint_and_a_bare_r6_does_not(tmp_path, capsys):
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "box.py").write_text(PART)
    assert main(["build", str(root / "parts" / "box.py"), "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    [hint] = [d for d in reply["diagnostics"] if d["code"] == "card-available"]
    assert hint["message"].startswith("parts/box.py:1 names AA batteries: aicad has the card 'cells'")
    (root / "parts" / "box.py").write_text(PART.replace("four AA batteries in series", "an R6 screw"))
    assert main(["build", str(root / "parts" / "box.py"), "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    assert [d for d in reply["diagnostics"] if d["code"] == "card-available"] == []
