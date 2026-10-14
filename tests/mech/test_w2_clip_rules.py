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
import math

import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, mm, xyz
from aicad.parts import FERRULE_05, FERRULE_15, JST_XH, Cable, Clip, cables_ok, clip_rules as clr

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
    names HT_RB20."""
    for row, fix in (("HT_RB14", "adhesive"), ("HT_4D15", "screw")):
        fits = _rules(row=row, fix=fix, ods=("9", "7", "7"))["fits"]
        assert not fits.passed and "the 3 cables' 16.87mm bundle (9 + 7 + 7mm, Glenair" in fits.message and \
            f"overflows {row}'s" in fits.message and fits.message.endswith(": HT_RB20 (20mm)"), fits.message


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
    from aicad.kernel.cables import solve_cable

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
    from aicad.kernel.clip_checks import _row_source
    from aicad.parts import CLIPS, ClipSpec, clip_data as cd

    assert _row_source(CLIPS["HT_MB4A"]) == ("datasheet", "HellermannTyton MB series catalogue page")
    assert _row_source(CLIPS["TIE_SLOT"]) == ("derived", cd.AICAD_TIE_SLOT.title)
    mine = ClipSpec(name="MINE", family="adhesive_base", footprint=(20 * mm, 20 * mm), height=4 * mm, tie_max=4 * mm,
                    source="my sheet")
    assert _row_source(mine) == ("typical", "my sheet")
