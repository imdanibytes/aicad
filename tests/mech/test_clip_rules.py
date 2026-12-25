"""cables_ok's clip rules (W2 spec §7): fits, tie, mount, adhesive and hold, each naming its source and its fix.
Geometry with maker thresholds fails; strength advises.

- fits: the bundle's D against the clip's window (the row's, or its tie's): 16.9mm overflows HT_RB14 and HT_4D15 and
  names HT_RB20; over 95% of the window warns clip-fit; a P-clip under 85% of its opening warns "wrap tape".
- tie: within G, and the bundle within the tie's range; an unpublished range is "not checked".
- mount: a screw short of 2·d in aluminium warns short-engagement (an M3 base on 4mm 6061); an adhesive footprint off
  its face fails; a printed adhesive face off the bed warns clip-face; a push mount's hole across the print warns
  clip-printed.
- adhesive: 3M's area rule (63, 138, 249g), its adhesive's own window (MB5A's -18 to +66°C), a surface no source tests.
- hold: the steady load against the tie's loop strength, the anchor's grip refused."""

import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, mm, xyz
from aicad.kits.wiring import FERRULE_15, JST_XH, Cable, Clip, cables_ok
from aicad.kits.wiring import clip_rules as clr

CABLES = {"9": "CF10_4G15C", "7": "CF10_4X05C", "5.5": "CF9_4X05"}


class Plate(Part):
    """`t` thick, its top at z 0, of `material` made by `process`; three junctions on a post at its +x end and three
    terminals at its -x end, each 10mm apart across."""

    process = "cnc"
    material = "aluminium_6061"
    t: Length = 12 * mm

    def build(self):
        self.body = Box(400 * mm, 120 * mm, self.t).at(0 * mm, 0 * mm, -self.t)
        for i, y in enumerate((-10, 0, 10)):
            setattr(self, f"t{i}_frame", Datum.frame(at=(-190 * mm, y * mm, 20 * mm), normal="+x"))
            self.port(f"t{i}", getattr(self, f"t{i}_frame"), hardware=FERRULE_15)
            setattr(self, f"j{i}_frame", Datum.frame(at=(190 * mm, y * mm, 20 * mm), normal="-x"))
            self.port(f"j{i}", getattr(self, f"j{i}_frame"), hardware=JST_XH)


class Bench(Assembly):
    """A clip `row` on the plate's top at x 0 (`fix`), the cables `ods` from the junctions through it to the
    terminals."""

    row = "HT_MB4A"
    fix = "screw"
    ods = ("5.5",)
    plate = Plate
    face = "+z"

    def build(self):
        self.base = self.plate()
        self.c = Clip(self.row, on=self.base, face=self.face, at=xyz(x=0 * mm, y=0 * mm), along="x", fix=self.fix)
        for i, od in enumerate(self.ods):
            setattr(self, f"cable{i}", Cable(CABLES[od], ends=(getattr(self.base, f"j{i}"), getattr(self.base, f"t{i}")),
                                             via=[self.c]))

    def checks(self):
        yield from cables_ok(self, by=[])


def _rules(**attrs) -> dict:
    result = build(type("Bench", (Bench,), attrs)())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return {c.name.removeprefix("cables_ok(c): "): c for c in result.checks if c.name.startswith("cables_ok(c):")}


def test_a_bundle_over_a_clips_window_fails_naming_the_row_that_fits():
    """W2 spec §13: the research's bundle, 9.0 + 7.0 + 7.0mm (16.9mm, Glenair), overflows HT_RB14 and HT_4D15 and
    names HT_RB20; then (sheaths spec §4) the split that passes: the 9mm cable stays, the two 7mm (14mm) move to a
    clip of their own."""
    for row, fix in (("HT_RB14", "adhesive"), ("HT_4D15", "screw")):
        fits = _rules(row=row, fix=fix, ods=("9", "7", "7"))["fits"]
        assert not fits.passed and "the 3 cables' 16.87mm bundle (9 + 7 + 7mm, Glenair" in fits.message and \
            f"overflows {row}'s" in fits.message and ": HT_RB20 (20mm); or split the bundle in two: cable0 (9mm) " \
            "stay, cable1, cable2 (14mm) move to a clip of their own beside c" in fits.message, fits.message


def test_a_bundle_near_its_clips_limit_or_loose_in_a_p_clip_warns():
    near = _rules(row="HT_RB14", fix="adhesive", ods=("9", "5.5"))["fits"]  # 14.5mm? no: 2 x 7.25 = 14.5 > 14
    assert not near.passed  # over its 14mm
    near = _rules(row="HT_RB20", fix="adhesive", ods=("9", "9", "5.5"))["fits"]  # 2.2 x 7.83 = 17.2: 86%
    assert near.passed and near.warns is None, near.message
    loose = _rules(row="RICHCO_N8B", fix="screw", ods=("5.5",))["fits"]  # 5.5 of a 12.7mm opening: 43%
    assert loose.passed and loose.warns == "clip-fit" and "wrap tape to make it snug" in loose.message, loose.message


def test_the_tie_holds_the_bundle_or_says_it_is_not_checked():
    tie = _rules(row="HT_MB4A", ods=("9", "7"))["tie"]
    assert tie.passed and "HT_T50R 4.6mm within HT_MB4A's G 5.4mm" in tie.message and "the 16mm bundle within its " \
        "1.5mm to 50mm" in tie.message, tie.message
    t18 = _rules(row="HT_MB3A", fix="adhesive", ods=("5.5",))["tie"]  # MB3A takes the T18R (G 4.1)
    assert t18.passed and "HT_T18R 2.5mm within HT_MB3A's G 4.1mm" in t18.message and "its bundle range is " \
        "unpublished" in t18.message, t18.message


class Thin(Plate):
    t: Length = 4 * mm


def test_an_m3_tapped_into_4mm_aluminium_warns_short_engagement():
    """W2 spec §13: an M3 screw base on a 4mm 6061 wall is tapped and warns short-engagement (4mm under 2·d)."""
    mount = _rules(plate=Thin)["mount"]
    assert mount.passed and mount.warns == "short-engagement" and "tapped M3 (a 2.5mm drill, d - P), 4mm of " \
        "thread" in mount.message and "under 2·d (6mm) in aluminium (Nord-Lock" in mount.message, mount.message
    assert _rules()["mount"].warns is None  # 6mm of thread in 12mm: 2·d


class Narrow(Plate):
    def build(self):
        self.body = Box(400 * mm, 20 * mm, self.t).at(0 * mm, 0 * mm, -self.t)
        super_ports(self)


def super_ports(plate):
    for i, y in enumerate((-10, 0, 10)):
        setattr(plate, f"t{i}_frame", Datum.frame(at=(-190 * mm, y * mm, 20 * mm), normal="+x"))
        plate.port(f"t{i}", getattr(plate, f"t{i}_frame"), hardware=FERRULE_15)
        setattr(plate, f"j{i}_frame", Datum.frame(at=(190 * mm, y * mm, 20 * mm), normal="-x"))
        plate.port(f"j{i}", getattr(plate, f"j{i}_frame"), hardware=JST_XH)


def test_an_adhesive_footprint_off_its_face_fails():
    """HT_MB4A's 28 x 28mm on a 20mm-wide plate: the tape 'will not flow to fill gaps' (3M)."""
    mount = _rules(plate=Narrow, fix="adhesive")["mount"]
    assert not mount.passed and "HT_MB4A's 28mm x 28mm footprint runs off base's face" in mount.message and \
        "a smaller base" in mount.message, mount.message


class Printed(Plate):
    process = "fdm"
    material = "petg"
    t: Length = 6 * mm


class PrintedPla(Printed):
    material = "pla"


def test_a_printed_hosts_adhesive_face_and_surface():
    """The plate's top prints up, not on the bed: clip-face; on PETG the adhesive is inferred (3M's PET), on PLA no
    source tests it: clip-adhesive."""
    rules = _rules(plate=Printed, fix="adhesive", row="HT_MB4A")
    assert rules["mount"].warns == "clip-face" and "not printed on the bed" in rules["mount"].message
    assert rules["adhesive"].warns is None and "on petg: inferred (3M IATD brochure" in rules["adhesive"].message
    pla = _rules(plate=PrintedPla, fix="adhesive", row="HT_MB4A")["adhesive"]
    assert pla.warns == "clip-adhesive" and "no source tests its adhesive on pla" in pla.message, pla.message


def test_a_push_mounts_hole_across_the_print_warns():
    """A fir tree on the printed plate's side (its hole along x, across the print's z): clip-printed."""
    class Block(Printed):
        def build(self):
            self.body = Box(30 * mm, 30 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
            super_ports(self)

    class Side(Bench):
        plate = Block
        row = "HT_157_04130"
        fix = None
        ods = ("5.5",)

        def build(self):
            self.base = self.plate()
            self.c = Clip(self.row, on=self.base, face="+x", at=xyz(y=0 * mm, z=-10 * mm), along="y")
            self.cable0 = Cable(CABLES["5.5"], ends=(self.base.j0, self.base.t0), via=[self.c])

    rules = {c.name: c for c in build(Side()).checks}
    mount = rules["cables_ok(c): mount"]
    assert mount.warns == "clip-printed" and "its hole runs across the print" in mount.message, mount.message
    # 30mm of block behind it, past its 3.5mm panel and 15mm behind: a blind hole, as a fir tree takes (HT)
    assert "a 6.7mm hole (6.5, its window's middle, + 0.2mm [fits] hole), blind, 18.5mm deep" in mount.message


def test_adhesive_load_by_3ms_area_rule():
    """W2 spec §13: 63, 138 and 249g for the 19, 28 and 37.7mm bases; a 280 g/m bundle over 250mm (70g) is over the
    19mm's and within the 28mm's; the spindle cable alone over 250mm (36g) within the 19mm's."""
    assert [round(clr.adhesive_capacity(a * a)) for a in (19, 28, 37.7)] == [63, 138, 249]
    assert 280 * 0.25 > clr.adhesive_capacity(19 * 19) and 280 * 0.25 < clr.adhesive_capacity(28 * 28)
    assert 144 * 0.25 < clr.adhesive_capacity(19 * 19)


def test_the_steady_load_is_read_from_the_spans_either_side():
    """The 9mm spindle cable (144 g/m) through an HT_MB4A: its width and half of each span either side; hold says it
    against the T50R's 225N and refuses the anchor's grip."""
    rules = _rules(row="HT_MB4A", ods=("9",))
    hold = rules["hold"]
    assert "against the 225N loop strength of HT_T50R" in hold.message and "the anchor's grip on base: not published, " \
        "assumed no stronger than the tie" in hold.message, hold.message
    load = {i.name: i.value for i in hold.inputs}["load"].value
    from aicad.kits.wiring.kernel.solve import solve_cable

    result = build(type("Bench", (Bench,), {"ods": ("9",)})())
    solved = solve_cable(result.built, result.built.part.cable0)
    run = 28 + sum(f.length for f in solved.free) / 2
    assert load == pytest.approx(144 * run / 1000 / 1000 * 9.80665, rel=1e-6)


class Warm(Plate):
    service_temp = 70.0


def test_an_adhesive_outside_its_own_window_warns():
    """W2 spec §13: MB5A read against its adhesive's -18 to +66°C (not the product's -40 to +85)."""
    adhesive = _rules(plate=Warm, row="HT_MB5A", fix="adhesive")["adhesive"]
    assert adhesive.warns == "clip-adhesive" and "base at 70°C (its service_temp) is outside its adhesive's -18 to " \
        "66°C (HellermannTyton UK, MB5A" in adhesive.message, adhesive.message


def test_a_rows_provenance_in_the_mount_record():
    """T7 m1: a catalogue row is its maker's datasheet; aicad's own printed TIE_SLOT is derived (from Nelco's margin
    and the printed-hole allowance), naming its own source, never "datasheet"; a row of your own is given (typical)."""
    from aicad.kits.wiring.kernel.clip_measured import _row_source
    from aicad.kits.wiring import CLIPS, ClipSpec
    from aicad.kits.wiring import clip_catalogue as cd

    assert _row_source(CLIPS["HT_MB4A"]) == ("datasheet", "HellermannTyton MB series catalogue page")
    assert _row_source(CLIPS["TIE_SLOT"]) == ("derived", cd.AICAD_TIE_SLOT.title)
    mine = ClipSpec(name="MINE", family="adhesive_base", footprint=(20 * mm, 20 * mm), height=4 * mm, tie_max=4 * mm,
                    source="my sheet")
    assert _row_source(mine) == ("typical", "my sheet")


# --- W2 fix batch A: the rows a failure offers pass the case, never the failing row (T6 I2) --------------------------

def _offered(message: str) -> list:
    import re

    from aicad.kits.wiring import CLIPS

    return [n for n in CLIPS if re.search(rf"(?<![A-Z0-9_]){n}(?![A-Z0-9_])", message)]


def test_an_adhesive_warnings_rows_hold_the_load_and_the_temperature():
    """Three 9mm cables (about 86g) over an HT_MB3A's 63g: a larger base that holds it (HT_MB4A); MB5A at 70°C: an
    adhesive whose window takes 70°C (HT_MB3APT_A), and, MB5A having no fixing hole, a screw base, never
    fix="screw"."""
    load = _rules(row="HT_MB3A", fix="adhesive", ods=("9", "9", "9"))["adhesive"]
    assert load.warns == "clip-adhesive" and "a larger base (HT_MB4A)" in load.message, load.message
    warm = _rules(plate=Warm, row="HT_MB5A", fix="adhesive")["adhesive"]
    assert 'fix="screw"' not in warm.message and "HT_MB3APT_A" in warm.message and "a screw base (" in warm.message, \
        warm.message
    assert "HT_MB5A" not in _offered(warm.message.partition("°C (HellermannTyton UK, MB5A")[2].partition(";")[2])
    assert 'fix="screw"' in _rules(plate=Warm, row="HT_MB3A", fix="adhesive")["adhesive"].message  # it has a hole


class Sheetish(Plate):
    t: Length = 3.5 * mm


def test_a_short_screws_fix_works_for_its_row():
    """HT_MB4's M4 tapped into 3.5mm of 6061 engages under 1·d: a screw base has no adhesive, so the fix is a thicker
    wall or an adhesive base that passes, not fix="adhesive" (which Clip refuses on a screw base)."""
    mount = _rules(plate=Sheetish, row="HT_MB4", fix=None)["mount"]
    assert not mount.passed and 'fix="adhesive"' not in mount.message and "a thicker wall there" in mount.message
    assert [n for n in _offered(mount.message.rpartition(": ")[2]) if n != "HT_MB4"], mount.message


def test_an_adhesive_footprint_off_its_face_offers_a_base_that_fits_it():
    mount = _rules(plate=Narrow, fix="adhesive")["mount"]
    assert "a smaller base that fits the face (HT_MB3A)" in mount.message, mount.message


def _fin(t: float):
    class Fin(Plate):
        def build(self):
            self.body = Box(400 * mm, t * mm, 60 * mm).at(0 * mm, 0 * mm, -60 * mm)
            super_ports(self)

    return Fin


def test_an_edge_outside_its_clips_window_offers_one_that_takes_it():
    """HT_EC1640 (1.6 to 4mm) on a 0.8mm fin: HT_156_01546 (0.5 to 2.5mm) takes it; on a 5mm fin no catalogue edge clip
    does: a ClipSpec of your own (never HT_EC1640 itself, whose window fails the same way)."""
    thin = _rules(plate=_fin(0.8), row="HT_EC1640", fix=None)["mount"]
    assert not thin.passed and "another edge clip (HT_156_01546: 0.5mm to 2.5mm)" in thin.message, thin.message
    thick = _rules(plate=_fin(5.0), row="HT_EC1640", fix=None)["mount"]
    assert not thick.passed and "HT_EC1640: 1.6 to 4mm" not in thick.message and "of your own" in thick.message, \
        thick.message


def test_a_t_slot_clip_off_an_extrusion_offers_what_the_host_takes():
    mount = _rules(row="MISUMI_HFCN5", fix=None)["mount"]
    offered = _offered(mount.message.rpartition(": ")[2])
    assert not mount.passed and offered and not any(n.startswith("MISUMI") for n in offered), mount.message


def test_the_ties_a_tie_failure_offers_hold_the_bundle():
    """A tie whose range misses the bundle: another tie whose published range holds it and fits the G, never itself;
    none: a row that holds it."""
    assert [t.name for t in clr.ties_holding(9.0, 5.4)] == ["HT_T50R"]
    assert clr.ties_holding(9.0, 5.4, not_=("HT_T50R",)) == [] and clr.ties_holding(60.0, None) == []
    assert clr.ties_holding(9.0, 4.1) == []  # the T18R's range is unpublished: never offered as holding it


def test_a_clip_with_its_own_tie_names_a_mount_that_takes_the_one_given():
    """A fir tree comes with its tie: given a 4.9mm tie of your own, the push mount named takes 4.9mm (HT_151_00229's
    5.0mm G), not Panduit's 4.8mm."""
    from aicad.kits.wiring import TieSpec

    wide = TieSpec("WIDE", 4.9 * mm, 1.2 * mm, source="my sheet")

    def own(self):
        self.plate = Printed()
        self.c = Clip("HT_157_04130", on=self.plate, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", tie=wide)

    [error] = [d for d in build(type("R", (Assembly,), {"build": own})()).diagnostics if d.level == "error"]
    named = _offered(error.message.rpartition("leave tie= out")[2])
    from aicad.kits.wiring import CLIPS

    assert named and "HT_157_04130" not in named and all(
        CLIPS[n].family == "push" and CLIPS[n].loop is None and CLIPS[n].tie_max.value >= 4.9 for n in named), \
        error.message


# --- W2 fix batch D: one verdict for the rules and the rows they offer (fix-A re-review Important, T6 I1) ------------

OFFER = r'\(([A-Z][A-Z0-9_]+)(?:, fix="(\w+)")?\)'  # "(HT_MB4A)", "(HT_MB3A, fix="screw")": a row and its fixing


def _offers(message: str) -> list:
    """`(row, fix)` for each catalogue row a message offers in parentheses, its `fix=` as printed (None: its family's
    default)."""
    import re

    from aicad.kits.wiring import CLIPS

    return [(m[1], m[2] or None) for m in re.finditer(OFFER, message) if m[1] in CLIPS]


def _mounts_independently(row: str, fix, process: str, wall: float, *, slot=None, bundle=0.0) -> None:
    """A row's mount where it is offered, read without `passes` or `mount_fault`: not refused, a tapped or inserted
    screw engaging at least 1·d (aicad's screw_fits), an insert no deeper than the wall, a T-slot clip in its slot."""
    from aicad import catalog
    from aicad.kits.wiring import CLIPS, TIES

    spec = CLIPS[row]
    fix = fix or clr.FIXED.get(spec.family)
    tie = TIES["HT_T50R"] if spec.family == "tie_slot" else None
    plan = clr.mount_plan(spec, fix, tie, process, wall, slot=slot, allowance=0.2, bundle=bundle, suggest=False)
    assert plan.refused is None, (row, fix, plan.refused)
    if plan.engagement is not None:
        assert plan.engagement >= getattr(catalog, plan.screw).d.value - 1e-9, (row, fix, plan.words)
    if "insert" in plan.extra:
        assert plan.extra["insert_depth"] <= wall + 1e-9, (row, fix, plan.words)
    if spec.family == "t_slot":
        assert slot is not None and spec.slot.value == slot, (row, slot)


@pytest.mark.parametrize("row, fix, process, wall, slot", [
    ("TIE_SLOT", None, "cnc", 3.5, None),  # offered HT_MB2, whose M4 is tapped 3.5mm, under 1·d
    ("TIE_SLOT", None, "cnc", 3.9, None),
    ("HT_6D15", None, "fdm", 4.0, None),  # offered RICHCO_N4, whose M4 insert needs 9.1mm of a 4mm wall
    ("HT_157_04130", None, "cnc", 3.5, 6.0),  # a push mount on a slot
    ("HT_MB5A", "screw", "cnc", 3.5, None),  # no fixing hole
])
def test_a_refusals_screwed_rows_engage_and_fit_their_wall(row, fix, process, wall, slot):
    """Fix A's re-review (Important): a refused mount named rows that fail the very mount rule they are offered for.
    Each row now named, with the fix= printed beside it, mounts there: read independently of the helper."""
    from aicad.kits.wiring import CLIPS, TIES

    spec = CLIPS[row]
    plan = clr.mount_plan(spec, fix, TIES["HT_T50R"] if spec.family == "tie_slot" else None, process, wall, slot=slot,
                          allowance=0.2)
    assert plan.refused is not None
    fixes = plan.refused.rpartition(": ")[2]
    offered = _offers(fixes)
    assert fixes and row not in [r for r, _ in offered], plan.refused
    for name, printed in offered:
        _mounts_independently(name, printed, process, wall, slot=slot)


class Sheet35(Plate):
    t: Length = 3.5 * mm


def test_a_fits_failure_offers_a_row_whose_mount_passes_where_it_sits():
    """Fix A's re-review: a 9mm cable overflowing RICHCO_N4 on a 3.5mm aluminium plate was offered RICHCO_N6, whose M4
    is tapped 3.5mm there, under 1·d. The row offered now passes its fits and its mount rules when built there."""
    import re

    fits = _rules(plate=Sheet35, row="RICHCO_N4", fix=None, ods=("9",))["fits"]
    assert not fits.passed, fits.message
    named = re.fullmatch(r"([A-Z][A-Z0-9_]+)(?: with [A-Z0-9_]+)? \([\d.]+mm\)", fits.message.rpartition(": ")[2])
    assert named and named[1] != "RICHCO_N6", fits.message
    rules = _rules(plate=Sheet35, row=named[1], fix=None, ods=("9",))
    assert rules["fits"].passed and rules["mount"].passed, (rules["fits"].message, rules["mount"].message)


def test_the_next_fit_prefers_a_row_that_warns_nothing():
    """The final review's Minor 4: the row a fits or tie failure names passes there, and one its rules warn nothing
    for is preferred, as a span's proposal prefers one: for a 16mm bundle in an HT_MB4A on 4mm 6061 the screw bases'
    first, HT_MB2's M3, is tapped short (short-engagement), so a row that warns nothing there is named instead."""
    from types import SimpleNamespace

    from aicad.kits.wiring.kernel.clip_measured import _next_fit
    from aicad.kits.wiring.clip_catalogue import CLIPS

    case = clr.ClipCase(process="cnc", wall=4.0, bundle=16.0, material="aluminium_6061")
    rows = clr.rows_for(case, not_=("HT_MB4",), prefer="screw_base", holding=True)
    assert rows[0].name == "HT_MB2" and clr.warnings_of(rows[0], None, case) == ("short-engagement",)
    named = _next_fit(case, SimpleNamespace(spec=CLIPS["HT_MB4"]))
    row = CLIPS[named.split()[0]]
    assert row in rows and clr.warnings_of(row, None, case) == (), named


def test_an_offer_never_rests_on_an_unpublished_window():
    """Fix A's re-review m1: a rule says "not checked" of an unpublished window and passes, but an offer for that very
    quantity never rests on one: a bundle (60mm, or 9mm) is offered no HT_MB3A (its HT_T18R's range is unpublished),
    nor a row it nearly fills; a 0.5mm wall no PANDUIT_PBMS_H25 (its panel minimum is unpublished)."""
    from aicad.kits.wiring import CLIPS

    for D in (60.0, 9.0):
        holding = [c.name for c in clr.rows_for(clr.ClipCase(process="cnc", wall=10.0, bundle=D), holding=True)]
        assert "HT_MB3A" not in holding, holding
    assert "HT_MB3A" in [c.name for c in clr.rows_for(clr.ClipCase(process="cnc", wall=10.0, bundle=9.0))]  # the rule's
    near = clr.rows_for(clr.ClipCase(process="cnc", wall=10.0, bundle=19.5), holding=True)
    assert "HT_RB20" not in [c.name for c in near]  # 19.5 of its 20mm warns clip-fit
    thin = clr.mount_plan(CLIPS["HT_157_04130"], None, None, "cnc", 0.5)
    assert "PANDUIT_PBMS_H25" not in thin.refused, thin.refused
    pbm = clr.mount_plan(CLIPS["HT_151_00229"], None, None, "cnc", 2.0).refused  # under its 3.0mm minimum
    assert pbm and "PANDUIT_PBMS_H25" not in pbm and "HT_157_04130" in pbm, pbm


def test_fix_both_lets_its_screw_carry_the_load():
    """T6 I1: three 9mm cables (about 86g) over HT_MB3A's 63g: stuck on alone it warns and offers fix="both"; with
    fix="both" its screw carries the load (HT advises screws as well where a higher load is expected): no warning."""
    alone = _rules(row="HT_MB3A", fix="adhesive", ods=("9", "9", "9"))["adhesive"]
    assert alone.warns == "clip-adhesive" and 'fix="both"' in alone.message, alone.message
    both = _rules(row="HT_MB3A", fix="both", ods=("9", "9", "9"))
    adhesive = both["adhesive"]
    assert adhesive.warns is None and "its screw carries it where the mount rule passes" in adhesive.message and \
        "HellermannTyton UK, self-adhesive cable tie mounts" in adhesive.message, adhesive.message
    assert both["mount"].passed, both["mount"].message


class PrintedThin(Printed):
    t: Length = 2 * mm


def test_fix_both_is_offered_only_where_its_screw_mounts():
    """On a 2mm printed plate HT_MB3A's M3 heat-set insert needs more wall than there is (the mount rule fails it), so
    the load warning never offers fix="both" there: the same verdict reads both."""
    alone = _rules(plate=PrintedThin, row="HT_MB3A", fix="adhesive", ods=("9", "9", "9"))["adhesive"]
    assert alone.warns == "clip-adhesive" and 'fix="both"' not in alone.message, alone.message
    assert not _rules(plate=PrintedThin, row="HT_MB3A", fix="both", ods=("9", "9", "9"))["mount"].passed


def test_a_blind_holes_mount_line_says_no_web():
    """T6 m4: a fir tree in a blind hole has no web: its mount line says so, never "the web 3.5mm within ..."."""
    class Block(Plate):
        process = "cnc"
        t: Length = 30 * mm

    mount = _rules(plate=Block, row="HT_157_04130", fix=None)["mount"]
    assert mount.passed and "blind, no web" in mount.message and "the web" not in mount.message, mount.message


def test_one_service_temperature_rule_for_holds_and_a_clips_adhesive(monkeypatch):
    """T6 m1 (Decision 20): E1's holds and a clip's adhesive read one rule (`kernel.connections.service_temp`), each
    wording its why: a change to it reaches both."""
    from aicad.kernel import connections
    from aicad.kits.structure.kernel import structure_measured as structure

    monkeypatch.setattr(connections, "service_temp", lambda g, name, part, profile: (99.0, "stepper"))
    adhesive = _rules(row="HT_MB4A", fix="adhesive")["adhesive"]
    assert "base at 99°C (it touches a stepper (E1: 40-60°C, assumed 50))" in adhesive.message, adhesive.message
    assert structure._service_temp(None, None, "base", None) == (99.0, "touches a stepper (40-60°C, assumed 50)")


def test_cables_ok_says_its_clip_rules_and_down():
    """T6 m8: cables_ok's docstring (its `aicad help`) names the clip rules it adds and what down= is."""
    doc = " ".join(cables_ok.__doc__.split())
    assert all(rule in doc for rule in ("fits", "tie", "mount", "adhesive", "hold")), doc
    assert "down" in doc and "gravity" in doc and "each catalogue clip" in doc, doc


# --- W2 fix batch D: the requirements T6 I3 found untested -----------------------------------------------------------

def test_a_bundle_over_95_percent_of_its_window_warns_and_names_a_row_that_holds_it_well():
    """T6 I3: three 9mm cables (2.2 x 9 = 19.8mm, Glenair) in HT_RB20's 20mm: 99%, clip-fit, naming the next row;
    built, that row's fits rule passes without the warning."""
    import re

    near = _rules(row="HT_RB20", fix="adhesive", ods=("9", "9", "9"))["fits"]
    assert near.passed and near.warns == "clip-fit" and "over 95% of it" in near.message, near.message
    named = re.search(r"limit\): ([A-Z][A-Z0-9_]+)", near.message)
    assert named and named[1] != "HT_RB20", near.message
    fits = _rules(row=named[1], fix=None, ods=("9", "9", "9"))["fits"]
    assert fits.passed and fits.warns is None, fits.message


class Low(Plate):
    """The junctions 300mm under the plate's top: the span from the clip to each falls about 60deg."""

    def build(self):
        self.body = Box(400 * mm, 120 * mm, self.t).at(0 * mm, 0 * mm, -self.t)
        for i, y in enumerate((-10, 0, 10)):
            setattr(self, f"t{i}_frame", Datum.frame(at=(-190 * mm, y * mm, 20 * mm), normal="+x"))
            self.port(f"t{i}", getattr(self, f"t{i}_frame"), hardware=FERRULE_15)
            setattr(self, f"j{i}_frame", Datum.frame(at=(190 * mm, y * mm, -300 * mm), normal="-x"))
            self.port(f"j{i}", getattr(self, f"j{i}_frame"), hardware=JST_XH)


class Down(Bench):
    down = "-z"

    def checks(self):
        yield from cables_ok(self, by=[], down=self.down)


def _down(**attrs) -> dict:
    result = build(type("D", (Down,), attrs)())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return {c.name.removeprefix("cables_ok(c): "): c for c in result.checks if c.name.startswith("cables_ok(c):")}


def test_a_span_hanging_from_an_adhesive_clip_warns():
    """T6 I3 (W2 spec §7, FAA 11-146): a span falling steeper than 45deg from an adhesive clip warns clip-adhesive,
    offering fix="both" or a screwed base (each built: no warning); a level one does not; down= says which way is
    down (along x, the level spans are the ones that fall)."""
    hang = _down(plate=Low, row="HT_MB3A", fix="adhesive")["adhesive"]
    assert hang.warns == "clip-adhesive" and "falling 59deg, hangs from it" in hang.message and \
        'fix="both"' in hang.message and "a screw base (" in hang.message, hang.message
    both = _down(plate=Low, row="HT_MB3A", fix="both")["adhesive"]
    assert both.warns is None and "its screw holds it" in both.message, both.message
    assert _down(row="HT_MB3A", fix="adhesive")["adhesive"].warns is None  # level spans
    sideways = _down(row="HT_MB3A", fix="adhesive", down="+x")["adhesive"]
    assert sideways.warns == "clip-adhesive" and "hangs from it" in sideways.message, sideways.message


def test_cables_ok_refuses_a_down_that_is_no_direction():
    """T6 I3: down= that names no direction fails cables_ok at its call, bad-check-args, saying what it takes."""
    [check] = build(type("D", (Down,), {"down": "sideways"})()).checks
    assert not check.passed and check.code == "bad-check-args" and "cables_ok down is gravity in this assembly's " \
        "axes (\"-z\", or a vector)" in check.message, check.message


def test_a_tie_whose_range_misses_the_bundle_fails_naming_a_tie_that_holds_it():
    """T6 I3, fix A's re-review m5 (`_tie`'s offer end to end): a tie of your own closing round 1 to 6mm on a 9mm
    cable fails naming tie="HT_T50R" (its range 1.5 to 50mm, within HT_MB4A's 5.4mm G), never itself; with it, the
    tie rule passes."""
    from aicad.kits.wiring import TieSpec

    small = TieSpec("SMALL_TIE", 2.4 * mm, 1.0 * mm, bundle=(1.0 * mm, 6.0 * mm), source="my sheet")

    class Tied(Bench):
        tie = small

        def build(self):
            self.base = self.plate()
            self.c = Clip(self.row, on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix=self.fix,
                          tie=self.tie)
            self.cable0 = Cable(CABLES["9"], ends=(self.base.j0, self.base.t0), via=[self.c])

    tie = {c.name: c for c in build(Tied()).checks}["cables_ok(c): tie"]
    assert not tie.passed and "a 9mm bundle is beyond SMALL_TIE's 1mm to 6mm" in tie.message and \
        tie.message.endswith(': tie="HT_T50R"'), tie.message
    fixed = {c.name: c for c in build(type("T", (Tied,), {"tie": "HT_T50R"})()).checks}["cables_ok(c): tie"]
    assert fixed.passed, fixed.message


def test_a_second_warning_code_is_marked_also_and_the_first_codes_allow_covers_it():
    """Fix D re-review m5 (batch F): `_warned` warns with the first code and marks each other code's line, so one
    allow() covering both is said and no cause is dropped unsaid."""
    from aicad.kits.wiring.kernel.clip_measured import _warned

    code, text = _warned(["fine"], [("clip-fit", "A"), ("clip-adhesive", "B"), ("clip-fit", "C")])
    assert code == "clip-fit"
    assert text == "fine; A; B (also clip-adhesive: allow('clip-fit', ...) covers it with this check); C", text
    assert _warned(["only"], []) == (None, "only")
