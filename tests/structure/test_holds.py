"""holds() on small models (E1 Task 7, spec §3, §9.1, §9.2): a cantilever's tip within 1% of PL³/3EI + PL/κGA, a
stubby block outside the beam model, a tab across its layers failing where the same tab in them passes, a
mechanism named, the deflection limit, the bounds; a changed service_temp measured again, not replayed."""
import pytest

from aicad import M3, M3_HEATSET, M5, Assembly, Box, Datum, Holes, N, Part, build, hole, joint, mm, xyz
from aicad.kits import mech
from aicad.profile import Profile
from aicad.kits.structure import Load, Support, holds_ok

# no infill reduction: the textbook section
SOLID = Profile(process="fdm", material="petg", sections={"fdm": {"infill": 1.0}})
E, G = 1500.0, 1500.0 / 2.6


class Bar(Part):
    """A PETG bar along x (100 x 10 x 10 unless a subclass says), printed flat; ports at its ends."""

    process = "fdm"
    material = "petg"
    length, width, thickness = 100, 10, 10

    def build(self):
        self.body = Box(self.length * mm, self.width * mm, self.thickness * mm)
        mid = self.thickness / 2 * mm
        self.root_frame = Datum.frame(at=(-self.length / 2 * mm, 0 * mm, mid), normal="-x")
        self.tip_frame = Datum.frame(at=(self.length / 2 * mm, 0 * mm, mid), normal="+x")
        self.port("root", self.root_frame)
        self.port("tip", self.tip_frame)


def _check(assembly, profile=SOLID):
    result = build(assembly, profile)
    [found] = [c for c in result.checks if c.name.startswith("holds")]
    return found


class Cantilever(Assembly):
    load = 2.0

    def build(self):
        self.bar = Bar()

    def checks(self):
        yield holds_ok(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -self.load * N), kind="short"),
                    supports=Support(self.bar.root, "fixed"))


def test_a_cantilevers_tip_is_pl3_over_3ei_plus_shear_within_1_percent():
    c = _check(Cantilever())
    I, A = 10 * 10 ** 3 / 12, 100.0
    expected = 2 * 100 ** 3 / (3 * E * I) + 2 * 100 / (5 / 6 * G * A)
    assert c.passed and c.measured.value == pytest.approx(expected, rel=0.01)
    assert "the path's own give" in c.message


class Stubby(Assembly):
    def build(self):
        self.block = type("Block", (Bar,), {"length": 15})()

    def checks(self):
        yield holds_ok(self.block, loads=Load(self.block.tip, (0 * N, 0 * N, -10 * N), kind="short"),
                    supports=Support(self.block.root, "fixed"))


def test_a_stubby_block_is_not_a_beam():
    c = _check(Stubby())
    assert c.passed and c.warns == "needs-fea"
    assert "not a beam" in c.message and "needs FEA" in c.message and "block" in c.message


def _tab(across):
    class Tab(Bar):
        length, width, thickness = 40, 14, 6
        print_direction = across

    class Holder(Assembly):
        def build(self):
            self.tab = type("Tab14", (Tab,), {})()

        def checks(self):
            yield holds_ok(self.tab, loads=Load(self.tab.tip, (0 * N, 0 * N, -30 * N), kind="short"),
                        supports=Support(self.tab.root, "fixed"))

    return Holder()


def test_a_tab_across_its_layers_fails_where_the_same_tab_in_them_passes():
    flat = _check(_tab((0, 0, 1)))  # printed flat: its bending stress runs along the layers
    upright = _check(_tab((1, 0, 0)))  # printed on its end: across them
    assert flat.passed, flat.message
    assert not upright.passed and "across the layers" in upright.message and "tab" in upright.message


class Loose(Assembly):
    """Two bars end to end, only touching: the second held by nothing across."""

    def build(self):
        self.a = Bar()
        self.b = Bar().at(100 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield holds_ok(self.a, self.b, loads=Load(self.b.tip, (0 * N, 5 * N, 0 * N), kind="short"),
                    supports=Support(self.a.root, "fixed"))


def test_a_mechanism_is_named():
    c = _check(Loose())
    assert not c.passed and c.code == "structure-unsolved"
    assert "b is free to move along y" in c.message


def test_the_deflection_limit():
    class Limited(Cantilever):
        def checks(self):
            yield holds_ok(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -2 * N), kind="short"),
                        supports=Support(self.bar.root, "fixed"), deflection=0.1 * mm)

    c = _check(Limited())
    assert not c.passed and "over 0.1mm" in c.message


class Column(Assembly):
    """The bar pushed endwise at its tip, held fixed at its root: a fixed-free strut (K 2.1)."""

    push = 150.0

    def build(self):
        self.bar = Bar()

    def checks(self):
        yield holds_ok(self.bar, loads=Load(self.bar.tip, (-self.push * N, 0 * N, 0 * N), kind="short"),
                    supports=Support(self.bar.root, "fixed"))


def test_a_strut_buckles_by_euler():
    # π²·1500·833/(2.1·100)² = 280N; / 2.5 (short) = 112N
    c = _check(Column())
    assert not c.passed and "bar buckles" in c.message and "K 2.1" in c.message and "MechaniCalc" in c.message
    light = _check(type("Light", (Column,), {"push": 50.0})())
    assert light.passed, light.message


class Stepped(Bar):
    """A bar 10mm thick for 50mm, then 4mm thick for 50mm: a step in its section at the middle."""

    def build(self):
        self.thick = Box(50 * mm, 10 * mm, 10 * mm).at(-25 * mm, 0 * mm, 0 * mm)
        self.thin = Box(50 * mm, 10 * mm, 4 * mm).at(25 * mm, 0 * mm, 0 * mm)
        self.root_frame = Datum.frame(at=(-50 * mm, 0 * mm, 5 * mm), normal="-x")
        self.tip_frame = Datum.frame(at=(50 * mm, 0 * mm, 2 * mm), normal="+x")
        self.port("root", self.root_frame)
        self.port("tip", self.tip_frame)


def test_a_step_is_an_unrecognised_notch():
    class Holder(Assembly):
        def build(self):
            self.bar = Stepped()

        def checks(self):
            yield holds_ok(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -0.2 * N), kind="short"),
                        supports=Support(self.bar.root, "fixed"))

    c = _check(Holder())
    assert c.passed and c.warns == "needs-fea" and "steps x" in c.message and "fillet" in c.message


RIG = '''
from aicad import Assembly, Box, Datum, N, Part, mm
from aicad.kits.structure import Load, Support, holds_ok


class Bar(Part):
    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(100 * mm, 10 * mm, 10 * mm)
        self.root_frame = Datum.frame(at=(-50 * mm, 0 * mm, 5 * mm), normal="-x")
        self.tip_frame = Datum.frame(at=(50 * mm, 0 * mm, 5 * mm), normal="+x")
        self.port("root", self.root_frame)
        self.port("tip", self.tip_frame)


class Rig(Assembly):
    service_temp = TEMP  # the bar inherits it

    def build(self):
        self.bar = Bar()

    def checks(self):
        yield holds_ok(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -2 * N), kind="short"),
                    supports=Support(self.bar.root, "fixed"))
'''


def test_a_changed_service_temp_checks_holds_again(tmp_path, monkeypatch):
    """The cached verdicts (`aicad.verdicts`) are keyed by the root's key, whose class state holds every class's
    `service_temp`: an ancestor's change misses, so holds is measured again at the new temperature (E1 Task 1's
    review: `service_temp` keyed where holds reads it)."""
    import aicad.kits.structure.kernel.structure_measured as structure
    from aicad.cache import BuildCache
    from aicad.project import build_file

    ran, real = [], structure.measure_holds
    monkeypatch.setattr(structure, "measure_holds", lambda *a, **k: ran.append(1) or real(*a, **k))
    (tmp_path / "parts").mkdir()
    (tmp_path / "project.toml").write_text("")
    cache = BuildCache(None)

    def run(temp):
        (tmp_path / "parts" / "rig.py").write_text(RIG.replace("TEMP", temp))
        result = build_file("parts/rig.py:Rig", root=tmp_path, cache=cache)
        [c] = [c for c in result.checks if c.name.startswith("holds")]
        return c

    room = run("None")
    assert room.passed and room.warns is None and len(ran) == 1
    assert run("None").warns is None and len(ran) == 1  # a full hit: its verdicts replayed, holds not measured
    hot = run("55")
    assert len(ran) == 2 and hot.passed and hot.warns == "printed-near-heat" and "55°C" in hot.message


# --- the verdict's branches (E1 Fix B, the Task 7 review's I5)


class Under(Bar):
    def build(self):
        super().build()
        self.ins = Holes(hole.insert(M3_HEATSET), at=[xyz(x=40 * mm, y=0 * mm)]).through(self.body.top)


class Over(Bar):
    thickness = 5

    def build(self):
        super().build()
        self.clear = Holes(hole.clearance(M3), at=[xyz(x=-40 * mm, y=0 * mm)]).through(self.body.top)


class Lapped(Assembly):
    """Bar b lying on bar a's end, one M3 into an insert: rigid it holds; pinned it turns about its one screw."""

    def build(self):
        self.a = Under()
        self.b = Over().at(80 * mm, 0 * mm, 10 * mm)

    def checks(self):
        yield holds_ok(self.a, self.b, loads=Load(self.b.tip, (0 * N, 0 * N, -1 * N), kind="short"),
                    supports=Support(self.a.root, "fixed"))


def test_only_the_pinned_bound_folding_is_fixity_deciding():
    c = _check(Lapped())
    assert c.passed and c.warns == "fixity-decides", c.message
    assert "with its joints pinned the frame folds" in c.message and "their fixity decides it" in c.message


class Apart(Assembly):
    def build(self):
        self.a = Bar()
        self.b = Bar().at(0 * mm, 50 * mm, 0 * mm)

    def checks(self):
        yield holds_ok(self.a, self.b, loads=Load(self.b.tip, (0 * N, 0 * N, -1 * N)), supports=Support(self.a.root))


def test_a_path_that_is_not_connected_is_bad_load():
    c = _check(Apart())
    assert not c.passed and c.code == "bad-load" and "the path is not connected: b joins none of a" in c.message


def _held(support):
    class Held(Assembly):
        def build(self):
            self.bar = Bar()
            self.wall = Bar().at(0 * mm, 0 * mm, 50 * mm)  # off the path, touching nothing

        def checks(self):
            yield holds_ok(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -1 * N)), supports=support(self))

    return Held()


@pytest.mark.parametrize("support, says", [
    (lambda s: Support(s.wall.root), "its part wall is not on the path"),
    (lambda s: Support(s.bar, "feet"), "no Foot touches it"),
    (lambda s: Support(s.bar), "bar is on the path; hold it at a port"),
    (lambda s: Support(s.wall), "wall joins nothing on the path: a support on nothing"),
])
def test_supports_that_cannot_hold_the_path_are_bad_load(support, says):
    c = _check(_held(support))
    assert not c.passed and c.code == "bad-load" and says in c.message, c.message


class Unheld(Assembly):
    def build(self):
        self.bar = Bar()

    def checks(self):
        yield holds_ok(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -1 * N)))


def test_a_path_nothing_holds_is_bad_load():
    c = _check(Unheld())
    assert not c.passed and c.code == "bad-load" and "nothing holds this path" in c.message


class Elsewhere(Assembly):
    def build(self):
        self.bar = Bar()
        self.other = Bar().at(0 * mm, 0 * mm, 50 * mm)

    def checks(self):
        yield holds_ok(self.bar, loads=Load(self.other.tip, (0 * N, 0 * N, -1 * N)), supports=Support(self.bar.root))


def test_no_load_reaching_the_path_fails_naming_why():
    # R1 batch 9: it passed "nothing to hold"; the other bar is joined to nothing, so listing it is no fix
    c = _check(Elsewhere())
    assert not c.passed and c.code == "bad-load" and c.message.startswith("no load reaches the path"), c.message
    assert "on other: off the path, joined to nothing on it" in c.message, c.message
    assert "join other to a part on the path, or load a port of a part on it" in c.message, c.message


class Sheet(Bar):
    """A 100 x 60 x 2 sheet, a port on its top at the middle."""

    length, width, thickness = 100, 60, 2

    def build(self):
        super().build()
        self.mid_frame = Datum.frame(at=(0 * mm, 0 * mm, 2 * mm), normal="+z")
        self.port("mid", self.mid_frame)


class Spanned(Assembly):
    def build(self):
        self.sheet = Sheet()

    def checks(self):
        yield holds_ok(self.sheet, loads=Load(self.sheet.mid, 5 * N, kind="short"),
                    supports=[Support(self.sheet.root, "pinned"), Support(self.sheet.tip, "pinned")])


def test_a_plate_bent_past_half_its_thickness_folds():
    # PL³/48EI = 5·100³/(48·1500·40) = 1.7mm, past the 2mm sheet's 1mm (Roark's plates); 0.05 rad turns it
    c = _check(Spanned())
    assert not c.passed and "folds: sheet, a 2mm plate, bends" in c.message and "past half its thickness" in c.message


class Board(Assembly):
    def build(self):
        self.bar = type("Board", (Bar,), {"material": "fr4"})()

    def checks(self):
        yield holds_ok(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -1 * N)), supports=Support(self.bar.root))


def test_a_material_with_no_strength_data_is_refused():
    c = _check(Board())
    assert not c.passed and "bar is fr4, which has no stiffness or strength data" in c.message
    assert "leave it off the path" in c.message


class Pushed(Loose):
    """Loose's two bars end to end, b pushed hard into a."""

    def checks(self):
        yield holds_ok(self.a, self.b, loads=Load(self.b.tip, (-3000 * N, 0 * N, 0 * N), kind="short"),
                    supports=Support(self.a.root, "fixed"))


def test_a_contact_bearing_past_its_plastics_strength_fails():
    # 3kN on the bars' 10 x 10 ends: over Amza's 65.94MPa x 100mm² / 2.5 = 2.64kN
    c = _check(Pushed())
    assert not c.passed and "the contact a–b bears 3kN on 100mm², over 2.64kN" in c.message, c.message


# --- E1 final fixes (the final review's I3, m1, m2) -----------------------------------------------------------------


def test_a_members_record_gives_its_section_formula_and_sources():
    c = _check(Cantilever())
    [rigid] = [i for i in c.inputs if i.name == "bar (the short loads, rigid)"]
    assert "Prusament PETG technical data sheet" in rigid.source and "design choice" in rigid.source
    for words in ("section: A 100mm²", "I1 833mm⁴", "I2 833mm⁴", "J 1.41e+03mm⁴ (solid)",
                  "von Mises of N/A + M·c/I and 1.5V/A + T·t/J at the section's edge"):
        assert words in rigid.source, (words, rigid.source)


class Rodded(Assembly):
    """A steel rod cantilevered 100mm, pushed across at its top: 199MPa at its root, over 250MPa / 2.5."""

    def build(self):
        from aicad.kits.mech import Rod

        self.rod = Rod(8 * mm, length=100 * mm)

    def checks(self):
        yield holds_ok(self.rod, loads=Load(self.rod.top, (100 * N, 0 * N, 0 * N), kind="short"),
                    supports=Support(self.rod.bottom, "fixed"))


def test_a_metal_member_is_judged_on_its_yield_not_layers():
    c = _check(Rodded())
    assert not c.passed and "over its 100MPa (steel's typical yield 250MPa / SF 2.5" in c.message, c.message
    assert "layers" not in c.message.split("(")[0] + c.message.split("over its 100MPa")[1].split(")")[0]


def test_a_failing_holds_leads_with_its_fix():
    """Probe FINDINGS quick fix 4: agents cut aicad's output at 200 to 300 characters, and holds' multi-clause failures
    put their fix last, if at all. Each failure now leads with "fix: ...", then the detail."""
    c = _check(Rodded())
    assert c.message.startswith("fix: a deeper or wider section for rod, a stronger material, or a support nearer "
                                "the load; rod at "), c.message
    strut = _check(Column())
    assert strut.message.startswith("fix: a stiffer section for bar, or hold it nearer its middle; bar buckles: "), \
        strut.message
    plate = _check(Spanned())
    assert plate.message.startswith("fix: "), plate.message
    assert plate.message.index("fix: ") < plate.message.index("folds"), plate.message


class SteelPushed(Pushed):
    """Pushed's bars, a steel (named first): its contact bears on b's PETG, which the check must judge."""

    def build(self):
        self.a = type("Steel", (Bar,), {"material": "steel", "process": "none"})()
        self.b = Bar().at(100 * mm, 0 * mm, 0 * mm)


def test_a_contact_bearing_is_judged_on_its_weaker_printed_side():
    c = _check(SteelPushed())
    assert not c.passed and "the contact a–b bears 3kN" in c.message, c.message


def test_a_head_with_no_moves_has_no_dangling_separator():
    c = _check(Lapped())  # its pinned bound a mechanism: no moves to say, so none joined in
    assert "; )" not in c.message and not c.message.rstrip(")").endswith("; "), c.message


class Tapped(Part):
    """A PETG plate with an M5 tapped hole through it, held on its underside."""

    process = "fdm"
    material = "petg"

    def build(self):
        from aicad import hole as hole_

        self.plate = Box(40 * mm, 40 * mm, 8 * mm)
        self.tap = Holes(hole_.tapped(M5), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)
        self.seat_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("seat", self.seat_frame)


class Stud(Part):
    """A steel axle whose foot is a modelled M5 thread (a `Thread` feature, its spec a ThreadSpec: no `purpose`)."""

    process = "none"
    material = "steel"

    def build(self):
        from aicad import Cylinder, Thread, thread

        self.stud = Thread(thread.metric("M5"), 6 * mm)
        self.shank = Cylinder(2.5 * mm, 30 * mm).at(0 * mm, 0 * mm, 6 * mm)
        self.tip_frame = Datum.frame(at=(0 * mm, 0 * mm, 36 * mm), normal="+z")
        self.port("tip", self.tip_frame)


class Threaded(Assembly):
    """The CoreXY probe's t15.py: a threaded stud in a tapped plate, pushed across at its tip."""

    def build(self):
        self.plate = Tapped()
        self.axle = Stud().at(0 * mm, 0 * mm, 2 * mm)

    def checks(self):
        yield holds_ok(self.plate, self.axle, loads=Load(self.axle.tip, (30 * N, 0 * N, 0 * N), kind="short"),
                    supports=Support(self.plate.seat, "fixed"))


def test_a_modelled_thread_on_the_path_does_not_crash_holds():
    """The CoreXY probe: "the kernel failed to measure this check ('ThreadSpec' object has no attribute
    'purpose')": a Thread feature has a spec, but it is no hole spec."""
    c = _check(Threaded(), Profile(process="fdm", material="petg"))
    assert "failed to measure" not in c.message and "purpose" not in c.message, c.message


# --- false passes and crashes (#192, #194) ------------------------------------------------------------------------


class HotCantilever(Cantilever):
    """`Cantilever` in PLA at its HDT - 5°C, where no strength is left."""

    def build(self):
        self.bar = type("Hot", (Bar,), {"material": "pla", "service_temp": 50})()


def test_a_part_with_no_strength_left_at_its_temperature_fails_saying_so():
    c = _check(HotCantilever(), Profile(process="fdm", material="pla", sections={"fdm": {"infill": 1.0}}))
    assert not c.passed and "failed to measure" not in c.message, c.message
    assert "a higher HDT" in c.message and "HDT - 5°C" in c.message, c.message


class Seated(Bar):
    """`Bar` with a pulley's seat on top, 10mm in from its tip."""

    def build(self):
        super().build()
        self.seat_frame = Datum.frame(at=(40 * mm, 0 * mm, 10 * mm), normal="+z")
        self.port("seat", self.seat_frame)


class HalfBelt(Assembly):
    """One of a belt's two pulleys on the path, the other's stand off it: the belt pulls the bar and closes no loop."""

    def build(self):
        self.bar = Seated()
        self.stand = Seated().at(0 * mm, 80 * mm, 0 * mm)
        self.pa, self.pb = mech.Pulley(20), mech.Pulley(20)
        for bar, pulley in ((self.bar, self.pa), (self.stand, self.pb)):
            joint(bar.seat, pulley.bore)
        self.belt = mech.Belt([(self.pa, "ccw"), (self.pb, "ccw")], closed=True, tension=1 * N)

    def checks(self):
        yield holds_ok(self.bar, loads=self.belt, supports=Support(self.bar.root, "fixed"), deflection=0.001 * mm)


def test_a_belt_with_one_pulley_on_the_path_is_held_to_the_deflection_limit():
    c = _check(HalfBelt())
    assert not c.passed and "over 0.001mm" in c.message, c.message
    assert c.measured.value > c.expected.value


def test_a_metal_part_over_its_metals_limit_has_no_strength_to_rate():
    """#283: a metal's yield was read at room temperature whatever the part's `service_temp`."""
    def rig(temp):
        class Hot(Assembly):
            def build(self):
                self.bar = type("Bar", (Bar,), {"material": "aluminium_6061", "process": "cnc", "service_temp": temp})()

            def checks(self):
                yield holds_ok(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -2 * N), kind="short"),
                               supports=Support(self.bar.root, "fixed"))
        return _check(Hot(), Profile(process="cnc", material="aluminium_6061"))

    assert rig(25).passed and rig(150).passed
    hot = rig(300)
    assert not hot.passed and "failed to measure" not in hot.message and "170°C" in hot.message, hot.message
