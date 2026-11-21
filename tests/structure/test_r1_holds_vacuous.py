"""R1 batch 9 (the router after-probes, COMPARISON.md §4 "holds passes vacuously"): a holds whose loads never reach
its path, or whose members share no joint it can read, fails naming why and the call that works, the same way for a
frame whose members touch and one whose members are apart. a: `holds_ok(x.bed, loads=Load(cutter.tip, 30N))` passed
"no load reaches the path: nothing to hold"; b and c: an extrusion frame passed "4 parts, 0 joints" while a's like
frame was refused "the path is not connected"."""
import pytest

from aicad import M3, M5, Assembly, Box, Datum, Holes, N, Part, build, deg, hole, joint, mm, xyz
from aicad.kits.cnc import Extrusion, TNut
from aicad.profile import Profile
from aicad.structure import Load, Support, holds_ok
from aicad.parts import Foot
from tests.structure.test_holds import Bar, Over, Under

PETG = Profile(process="fdm", material="petg")
SPOTS = [(x, y) for x in (-60, 60) for y in (-50, 50)]


class Bed(Part):
    """A 200 x 140 x 6 aluminium bed, an M5 clearance hole over each rail's slot (one Holes, one port each)."""

    process = "none"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(200 * mm, 140 * mm, 6 * mm)
        for i, (x, y) in enumerate(SPOTS):
            setattr(self, f"h{i}", Holes(hole.clearance(M5), at=[xyz(x=x * mm, y=y * mm)]).through(self.body.top))
            self.port(f"s{i}", getattr(self, f"h{i}"))
        self.top_frame = Datum.frame(at=(0 * mm, 0 * mm, 6 * mm), normal="+z")
        self.port("top", self.top_frame)


class Table(Assembly):
    """The bed lying on two 2020 rails 100mm apart, screwed into a T-nut in each rail's top slot under each hole
    (probe c's Y bed on its cross members)."""

    nuts = True

    def build(self):
        self.left = Extrusion("HFS5-2020", length=200 * mm).at(-100 * mm, -50 * mm, -10 * mm, axis="+x")
        self.right = Extrusion("HFS5-2020", length=200 * mm).at(-100 * mm, 50 * mm, -10 * mm, axis="+x")
        self.bed = Bed()
        if self.nuts:
            for i in range(4):
                nut = TNut("HNTT5-5")
                setattr(self, f"nut{i}", nut)
                joint(getattr(self.bed, f"s{i}"), nut.screws, offset=(0 * mm, 0 * mm, -6 * mm), turn=90 * deg,
                      flip=True)
                self.allow("load-unstated", on=nut, reason="a T-nut hangs on its screw")

    def supports(self):
        return [Support(rail.bottom, "fixed") for rail in (self.left, self.right)] + \
               [Support(rail.top, "fixed") for rail in (self.left, self.right)]

    def load(self):
        return Load(self.bed.top, (0 * N, 0 * N, -50 * N), kind="short")


class Touching(Table):
    def checks(self):
        yield holds_ok(self.bed, self.left, self.right, loads=self.load(), supports=self.supports())


class Apart(Table):
    def checks(self):
        yield holds_ok(self.left, self.right, loads=self.load(), supports=self.supports())


class WithNuts(Table):
    """The fix both messages name: the T-nuts on the path."""

    def checks(self):
        yield holds_ok(self.bed, self.left, self.right, self.nut0, self.nut1, self.nut2, self.nut3, loads=self.load(),
                    supports=self.supports())


class Resting(Table):
    """No T-nuts: the bed only rests on the rails, pressed onto them (contacts carry it, as a printed stack's do)."""

    nuts = False

    def checks(self):
        yield holds_ok(self.bed, self.left, self.right, loads=self.load(), supports=self.supports())


def _holds(assembly, profile=PETG):
    [c] = [c for c in build(assembly, profile).checks if c.name.startswith("holds")]
    return c


FIX = "holds_ok(self.bed, self.left, self.right, self.nut0, self.nut1, self.nut2, self.nut3)"


def test_members_joined_only_by_t_nuts_off_the_path_fail_naming_the_fix():
    """b and c: "4 parts, 0 joints" passed while the T-nuts that hold the frame together were off the path."""
    c = _holds(Touching())
    assert not c.passed and c.code == "bad-load", c.message
    assert "bed–left and bed–right share no joint on the path" in c.message, c.message
    assert "T-slot joints (a T-nut in its slot, a bracket) are read only on the path" in c.message, c.message
    assert "a bracket's stiffness is tip_ok's" in c.message and FIX in c.message, c.message  # R2: no joint_ok


def test_members_apart_fail_the_same_way_naming_the_parts_between():
    """a: the same kind of frame, its members apart, was refused "the path is not connected" (a different verdict
    for the same gap): both say it alike, and the fix lists the bed between them and the T-nuts."""
    c = _holds(Apart())
    assert not c.passed and c.code == "bad-load", c.message
    assert c.message.startswith("right joins left only through bed, off the path; left–bed and right–bed share no "
                                "joint on the path: they only touch"), c.message
    assert "T-slot joints (a T-nut in its slot, a bracket) are read only on the path" in c.message, c.message
    assert "holds_ok(self.left, self.right, self.bed, self.nut0, self.nut1, self.nut2, self.nut3)" in c.message, \
        c.message


def test_the_named_fix_passes():
    c = _holds(WithNuts())
    assert c.passed, c.message
    assert "share no joint" not in c.message and "capacity unknown" in c.message, c.message


def test_a_bed_resting_on_its_rails_with_no_t_nuts_still_holds():
    c = _holds(Resting())
    assert c.passed and "3 parts, 0 joints" in c.message, c.message


class Lap(Assembly):
    """test_holds' lap (bar b on bar a's end, one M3 into an insert), bar a on two feet."""

    def build(self):
        self.a = Under()
        self.b = Over().at(80 * mm, 0 * mm, 10 * mm)
        self.feet = Foot("SJ5003").at_each([(x * mm, 0 * mm, 0 * mm) for x in (-40, 0)])


class OffPath(Lap):
    """a's tip load: the load on a part off the path (bar a, standing on feet), nothing on the path loaded."""

    def checks(self):
        yield holds_ok(self.b, loads=Load(self.a.root, (0 * N, 0 * N, -5 * N), kind="short"))


class OnPath(Lap):
    def checks(self):
        yield holds_ok(self.b, self.a, loads=Load(self.a.root, (0 * N, 0 * N, -5 * N), kind="short"))


def test_a_load_that_never_reaches_the_path_fails_naming_why():
    """a: `holds_ok(x.bed, loads=Load(cutter.tip, 30N))` passed "no load reaches the path: nothing to hold"."""
    c = _holds(OffPath())
    assert not c.passed and c.code == "bad-load", c.message
    assert c.message.startswith("no load reaches the path: 5N (the Load on off_path.a.root, on a: it stands on feet "
                                "off the path)"), c.message
    assert "put a on the path, holds_ok(self.b, self.a)" in c.message, c.message
    assert "nothing to hold" not in c.message


def test_its_named_fix_holds():
    c = _holds(OnPath())
    assert c.passed and "2 parts, 1 joints" in c.message, c.message


# --- holds' wording on metal (probe c: "(effective: walls round an infill core)" on 6061, "infkN (... t ?)") -------


class MetalUnder(Under):
    process = "none"
    material = "aluminium_6061"

    def build(self):
        Bar.build(self)
        self.ins = Holes(hole.tapped(M3), 8 * mm, at=[xyz(x=40 * mm, y=0 * mm)]).through(self.body.top)


class MetalOver(Over):
    process = "none"
    material = "aluminium_6061"


class MetalLap(Assembly):
    """test_holds' lap in 6061: bar b on bar a's end, one M3 into a tapped hole."""

    def build(self):
        self.a = MetalUnder()
        self.b = MetalOver().at(80 * mm, 0 * mm, 10 * mm)

    def checks(self):
        yield holds_ok(self.a, self.b, loads=Load(self.b.tip, (0 * N, 30 * N, -30 * N), kind="short"),
                    supports=Support(self.a.root, "fixed"))


def test_a_metal_sections_record_says_solid_and_its_joint_prints_no_inf():
    c = _holds(MetalLap())
    record = " ".join([c.message, *(f"{i.value} {i.source or ''}" for i in c.inputs)])
    assert "infill core" not in record and "(the solid section)" in record, record
    assert "inf" not in record.replace("infill", "") and "t ?" not in record, record
    assert "metal on metal: capacity unknown" in c.message, c.message


# --- probe FINDINGS quick fix 11: a pass that carries nothing warns holds-vacuous --------------------------------------


class AtItsRoot(Assembly):
    """The bar loaded where it is held: the load goes straight into the support, the bar carries nothing (the CoreXY's
    "worst member x1e-17" pass)."""

    def build(self):
        self.bar = Bar()

    def checks(self):
        yield holds_ok(self.bar, loads=Load(self.bar.root, (0 * N, 0 * N, -20 * N), kind="short"),
                    supports=Support(self.bar.root, "fixed"))


class Pulled(Assembly):
    """The bar pulled at both ends by the user's loads, which net to zero, with no supports: nothing holds against
    them (the router baseline's x case that "returned 0 mm")."""

    def build(self):
        self.bar = Bar()

    def checks(self):
        yield holds_ok(self.bar, loads=[Load(self.bar.tip, (5 * N, 0 * N, 0 * N), kind="short"),
                                     Load(self.bar.root, (-5 * N, 0 * N, 0 * N), kind="short")])


def test_a_load_at_its_support_passes_vacuously_and_warns():
    c = _holds(AtItsRoot())
    assert c.passed and c.warns == "holds-vacuous", c.message
    assert c.message.startswith("passes vacuously: the worst member is at x"), c.message
    assert "supports=" in c.message[:200], c.message


def test_loads_that_net_to_zero_with_no_support_warn():
    c = _holds(Pulled())
    assert c.passed and c.warns == "holds-vacuous", c.message
    assert c.message.startswith("passes vacuously: the short loads net to zero"), c.message
    assert "supports=" in c.message[:200], c.message


def test_the_vacuous_warning_can_be_allowed():
    class Allowed(AtItsRoot):
        def build(self):
            super().build()
            self.allow("holds-vacuous", reason="the load is the support's own, on purpose")

    result = build(Allowed(), PETG)
    [d] = [d for d in result.diagnostics if d.code == "holds-vacuous"]
    assert d.suppressed_reason == "the load is the support's own, on purpose" and result.ok


def test_a_loaded_cantilever_does_not_warn():
    from tests.structure.test_holds import Cantilever

    c = _holds(Cantilever())
    assert c.passed and c.warns is None, c.message


def _unused():
    c = _holds(MetalLap())
    record = " ".join([c.message, *(f"{i.value} {i.source or ''}" for i in c.inputs)])
    assert "infill core" not in record and "(the solid section)" in record, record
    assert "inf" not in record.replace("infill", "") and "t ?" not in record, record
    assert "metal on metal: capacity unknown" in c.message, c.message
