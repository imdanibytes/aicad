"""T-slot extrusions, their T-nuts and corner brackets (R1 spec §2): Misumi's sections and masses, the slots a T-nut
sits in, the tapped ends, a bracketed corner whose screws fit and are reached, M8 in the catalog."""
import dataclasses

import pytest

from aicad import M5, M6, M8, Assembly, N, build, deg, evaluate, joint, mm, no_interference, reach, screw_fits
from aicad.catalog import clearance_table
from aicad.kernel.faces import bounds, volume_props
from aicad.kits.cnc import Bracket, Extrusion, TNut
from aicad.kits.cnc import frame_data as fd
from aicad.parts import PartError
from aicad.materials import density, names


@pytest.mark.parametrize("name, area, ix, iy, kg_m, tap", [
    ("HFS5-2020", 183, 7420, 7420, 0.50, "M5"),
    ("HFS5-2040", 324, 51300, 13580, 0.88, "M5"),
    ("HFS6-3030", 333, 28300, 28300, 0.90, "M8"),
])
def test_the_profiles_are_misumis(name, area, ix, iy, kg_m, tap):
    s = fd.extrusion(name)
    assert s.area.value == pytest.approx(area) and s.ix.value == pytest.approx(ix) and s.iy.value == pytest.approx(iy)
    assert s.mass_per_m.value == pytest.approx(kg_m * 1000) and s.tap.name == tap
    # R3 Task 6 (spec §2): Misumi publishes no It, so its J is the warping solve on its traced outline, labelled a
    # single-module or a multi-module (closed joint cells) solve. Was 0.1·iy, `TORSION_TYPICAL`
    assert s.j.value == fd.SOLVED[name][0] and s.j.source is (fd.TORSION_SOLVED if name != "HFS5-2040" else
                                                               fd.TORSION_SOLVED_CELLS)
    assert s.ix.source.kind == "maker"


def test_a_profile_by_its_size_alone():
    assert fd.extrusion("2040") is fd.HFS5_2040 and fd.extrusion("3060") is fd.HFS6_3060
    with pytest.raises(PartError) as exc:
        fd.extrusion("4080")
    assert "HFS5-2020, HFS5-2040" in exc.value.message


@pytest.mark.parametrize("name", list(fd.EXTRUSIONS))
def test_each_profile_weighs_misumis_mass_per_metre(name):
    part = Extrusion(name, length=1000 * mm)
    grams = volume_props(evaluate(part).body.shape).Mass() / 1000 * density(part.material)
    assert grams == pytest.approx(fd.EXTRUSIONS[name].mass_per_m.value, rel=0.005)


def test_a_2040_has_six_slots_and_tapped_ends():
    beam = Extrusion("HFS5-2040", length=200 * mm).record()
    slots = sorted(n for n in beam.ports if n.startswith("slot_"))
    assert slots == ["slot_nx0", "slot_nx1", "slot_ny0", "slot_x0", "slot_x1", "slot_y0"]  # batch 8 (M4): was slot_-x0
    assert str(beam.end_a.spec) == "hole.tapped(M5)" and beam.ports["bottom"].hardware is fd.HFS5_2040


class Corner(Assembly):
    """A 2020 post, a 2020 beam butting its +x face, an HBLFSN5 in the corner above the beam, a T-nut under each
    hole: the beam's top slot under leg a, the post's +x slot behind leg b."""

    def build(self):
        self.post = Extrusion("HFS5-2020", length=200 * mm)
        self.beam = Extrusion("HFS5-2020", length=200 * mm).at(10 * mm, 0 * mm, 80 * mm, axis="+x")  # top at z 90
        self.bracket = Bracket("HBLFSN5")
        joint(self.post.slot_x0, self.bracket.face_b)  # its back on the post's +x slot, at z = 100
        self.nut_a = TNut("HNTT5-5").at(20 * mm, 0 * mm, 90 * mm, turn=90 * deg)
        self.nut_b = TNut("HNTT5-5").at(10 * mm, 0 * mm, 100 * mm, axis="+x")

    def checks(self):
        for a, b in ((self.post, self.beam), (self.bracket, self.post), (self.bracket, self.beam),
                     (self.nut_a, self.beam), (self.nut_b, self.post)):
            yield no_interference(a, b)
        yield screw_fits(M5, 10 * mm, through=self.bracket.holes_a, into=self.nut_a.thread)
        yield screw_fits(M5, 10 * mm, through=self.bracket.holes_b, into=self.nut_b.thread)
        yield reach(self.bracket.holes_a)
        yield reach(self.bracket.holes_b)


def test_a_bracketed_corner_fits_and_its_screws_are_reached():
    result = build(Corner())
    assert result.ok and all(c.passed for c in result.checks), [c.message for c in result.checks]
    nut = bounds(result.built.children["nut_a"].shape)
    assert nut[2] == pytest.approx(84.2) and nut[5] == pytest.approx(90.0)  # 5.8 deep in the 6mm slot, flush


def test_the_brackets_rating_is_misumis():
    b = fd.bracket("HBLFSN5")
    assert b.allowable.value == pytest.approx(1176) and b.allowable.source is fd.MISUMI_BRACKETS
    assert b.leg.source is fd.BRACKET_TYPICAL and b.screw is M5 and fd.HBLFSSW5.holes == 2
    assert fd.t_nut("hntt6-6").screw.name == "M6" and fd.t_nut("HNTT6-6").slot.value == 8


def test_m8_is_in_the_catalog():
    assert (M8.d, M8.head_d, M8.head_h, M8.pitch) == (8 * mm, 13 * mm, 8 * mm, 1.25 * mm)
    assert clearance_table(M8) == {"close": 8.4 * mm, "normal": 9 * mm, "loose": 10 * mm}


def test_the_catalog_line_says_how_to_import_and_place_an_extrusion(capsys):
    """The reply's `module` key is the import's: a spec field of that name (the profile's grid) would overwrite it."""
    from aicad.cli import main

    assert main(["catalog", "hfs5-2040"]) == 0
    line = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("extrusion HFS5-2040"))
    assert "(from aicad.kits.cnc import HFS5_2040)" in line and "grid=20mm" in line, line
    assert 'place it: Extrusion("HFS5-2040", length=...)' in line and line.count("check your part") == 1, line



# --- the batch-3 review (the T5 minors) ----------------------------------------------------------------------------


@pytest.mark.parametrize("given", ["40", "60", "80", "0", "20"])
def test_a_size_that_is_not_a_whole_profile_name_is_refused(given):
    """extrusion("40") gave HFS5-2040 (a suffix match): a size is matched whole, "2040", or refused."""
    with pytest.raises(PartError) as exc:
        fd.extrusion(given)
    assert "HFS5-2020, HFS5-2040" in exc.value.message, exc.value.message


@pytest.mark.parametrize("size, name", [("2040", "HFS5-2040"), ("3060", "HFS6-3060"), ("2020", "HFS5-2020")])
def test_the_catalog_finds_one_profile_by_its_size(size, name):
    from aicad.library.catalogue_search import lookup

    found = [i for i in lookup(size) if isinstance(i, fd.ExtrusionSpec)]
    assert [i.name for i in found] == [name], [i.name for i in found]
    assert [i.name for i in lookup("hfs6")] == ["HFS6-3030", "HFS6-3060"]
    assert len([i for i in lookup("extrusion") if isinstance(i, fd.ExtrusionSpec)]) == 6


@pytest.mark.parametrize("cls, name", [(TNut, "HNTT5-5"), (Bracket, "HBLFSN5")])
def test_the_docstring_names_each_port(cls, name):
    """The docstrings named ports that are Holes (`thread`, `holes_a`): agents read them through help."""
    part = cls(name).record()
    for port in part.ports:
        assert f"`{port}`" in cls.__doc__, (cls.__name__, port)
    assert "Ports `slot`" in TNut.__doc__ and "Holes `thread`" in TNut.__doc__
    assert "Holes `holes_a`" in Bracket.__doc__


def test_each_profile_cites_its_own_page():
    assert fd.HFS5_2080.area.source.url.endswith("P2_0531-0532_F40_DE.pdf")
    assert fd.HFS6_3060.area.source.url.endswith("p2_573.pdf")
    assert fd.HFS5_2040.area.source.url.endswith("p2_529.pdf") and fd.HFS6_3030.area.source.url.endswith("p2_571.pdf")


def test_part_numbers_not_in_the_research_say_so():
    for value, listed in ((fd.HNTT6_5.slot, "HNTT6-6"), (fd.HBLFSN6.allowable, "HBLFSL6")):
        assert value.source.note.startswith("assumed:") and listed in value.source.note, value.source.note
    assert fd.TORSION_TYPICAL.note.startswith("assumed:"), fd.TORSION_TYPICAL.note


def test_a_profile_of_your_own_weighs_its_own_mass_and_leaves_the_registry_alone():
    """A spec of your own carries its density (mass per metre over its modelled section): it builds and weighs its
    mass; nothing is added to the registry (`aicad.materials`). A catalogue profile's density there is the same
    formula."""
    import dataclasses

    from aicad.core.units import Quantity
    from aicad.process import material_of
    from aicad.profile import Profile

    before = {n: density(n) for n in names()}
    mine = dataclasses.replace(fd.HFS5_2040, name="MY-2040", mass_per_m=Quantity(1000, "linear density"))
    part = Extrusion(spec=mine, length=1000 * mm)
    own = material_of(part, Profile()).density.value
    grams = volume_props(evaluate(part).body.shape).Mass() / 1000 * own
    assert grams == pytest.approx(1000, rel=0.005) and {n: density(n) for n in names()} == before
    for spec in fd.EXTRUSIONS.values():
        assert density(spec.material) == pytest.approx(spec.effective_density(), rel=0.002), spec.name


@pytest.mark.parametrize("field, words", [("mass", "give mass_per_m= above zero"), ("slots", "an outline (w=, h=)")])
def test_a_profile_of_your_own_with_no_mass_or_no_section_is_refused(field, words):
    """Batch 4 (B3 minor): ExtrusionSpec.effective_density refuses a spec it cannot weigh, naming the fields."""
    import dataclasses

    from aicad.core.units import Quantity

    change = ({"mass_per_m": Quantity(0, "linear density")} if field == "mass" else
              {"slot_depth": Quantity(500, "length")})  # its slots' channels wider than its outline
    mine = dataclasses.replace(fd.HFS5_2040, name="MY-2040", **change)
    with pytest.raises(PartError) as exc:
        mine.effective_density()
    assert exc.value.code == "bad-part" and "ExtrusionSpec MY-2040 has no mass or no section" in exc.value.message
    assert words in exc.value.message, exc.value.message
    result = build(Extrusion(spec=mine, length=100 * mm))
    assert not result.ok and words in result.diagnostics[0].message, result.diagnostics[0].message


# --- batch 7 (the R1 audit: C1, I13, m10; the fact-check's M5 tap) --------------------------------------------------


class ScrewedCorner(Corner):
    """The Corner, one M5 of `screw_l` through leg a into its T-nut."""

    screw_l = 10

    def checks(self):
        yield screw_fits(M5, self.screw_l * mm, through=self.bracket.holes_a, into=self.nut_a.thread)


@pytest.mark.parametrize("length", [16, 40])
def test_a_screw_longer_than_the_nut_and_the_slot_under_it_bottoms_out(length):
    """Audit C1: the T-nut's thread was a through tap with no depth, so an M5x40 passed engaging 36mm in a 5.8mm nut
    whose slot's floor is 0.2mm under it. Its thread now ends at the slot's floor (the nut's height and the slot's
    free depth under it): a longer screw bottoms out, naming the stock length that fits (the leg is 4mm: M5x10)."""
    [c] = build(type("C", (ScrewedCorner,), {"screw_l": length})()).checks
    # batch 9 (review of carry-over 14): was "M5x10 engages 6.0mm" in the hint: it counted the 0.2mm of air under the
    # nut that the passing message leaves out
    assert c.status == "fail" and "bottoms out" in c.message and "M5x10 engages 5.8mm of its 5.8mm thread, its tip " \
        "0.2mm past it" in c.message and "6.0mm" not in c.message.split(";")[1], c.message


def test_the_stock_screw_into_a_t_nut_engages_the_nut_to_the_slots_floor():
    [c] = build(ScrewedCorner()).checks
    # batch 8 (carry-over 14): was "engages 6.0mm in the 6mm tapped hole (needs 5mm: exactly that, no margin)": the
    # 6.0 counted the slot's 0.2mm of air under the 5.8mm nut, and the zero margin was to the floor, not to the 5mm
    assert c.status == "pass" and "M5x10 engages 5.8mm of its 5.8mm thread, its tip 0.2mm past it in the 6mm tapped " \
        "hole (needs 5mm; its tip at the hole's floor, no room past it)" in c.message, c.message
    assert "exactly that" not in c.message, c.message
    nut = TNut("HNTT5-5").record()
    assert nut.thread.depth == pytest.approx(fd.HNTT5_5.height.value + fd.NUT_FREE.value)  # the slot's 6mm
    assert fd.NUT_FREE.source is fd.NUT_TYPICAL and "slot" in TNut.__doc__ and "bottoms out" in TNut.__doc__


class ThinNutCorner(ScrewedCorner):
    """The ScrewedCorner with a T-nut of your own `height` tall (its tapped hole that and the slot's 0.2mm under it),
    one M5 of `screw_l` into it."""

    height = 4.9
    screw_l = 9

    def build(self):
        self.post = Extrusion("HFS5-2020", length=200 * mm)
        self.beam = Extrusion("HFS5-2020", length=200 * mm).at(10 * mm, 0 * mm, 80 * mm, axis="+x")
        self.bracket = Bracket("HBLFSN5")
        joint(self.post.slot_x0, self.bracket.face_b)
        spec = dataclasses.replace(fd.HNTT5_5, name="MY_THIN", height=self.height * mm)
        self.nut_a = TNut(spec=spec).at(20 * mm, 0 * mm, 90 * mm, turn=90 * deg)


def test_a_nut_whose_thread_is_under_1d_is_said_to_be_short_not_bottomed_out():
    """Batch 9 (review of carry-over 14): a 4.9mm T-nut of your own for M5 (its hole 5.1mm), an M5x9 through the 4mm
    leg engages 5.0mm: it fails only on the nut's 4.9mm thread, yet read "deeper than the 5.1mm tapped hole: it
    bottoms out". It says the thread is under 1·d, and a taller nut; the 5mm one it names passes."""
    [c] = build(ThinNutCorner()).checks
    assert c.status == "fail" and "bottoms out" not in c.message, c.message
    assert "thread is 4.9mm, shorter than the 5mm" in c.message and "a taller nut" in c.message, c.message
    [c] = build(type("C", (ThinNutCorner,), {"height": 5.0})()).checks
    assert c.status == "pass", c.message


@pytest.mark.parametrize("name, centres", [
    ("HFS5-2020", [(0, 0)]),
    ("HFS5-2040", [(0, -10), (0, 10)]),
    ("HFS5-2080", [(0, -30), (0, -10), (0, 10), (0, 30)]),
    ("HFS5-4040", [(-10, -10), (-10, 10), (10, -10), (10, 10)]),
    ("HFS6-3030", [(0, 0)]),
    ("HFS6-3060", [(0, -15), (0, 15)]),
])
def test_each_module_of_a_profile_is_tapped_at_its_bore(name, centres):
    """Audit I13: the end taps sat at the section's centre for every profile, where a 2040, 2080, 4040 or 3060 has no
    bore (Misumi drills one per module: "4-Ø4.2 corner holes on the 2040 and 4040"). One tap per module's bore, at
    each end."""
    from aicad.hole.kernel.hole_checks import hole_axes

    part = Extrusion(name, length=100 * mm)
    built = evaluate(part)
    for holes, z in ((part.end_a, 0.0), (part.end_b, 100.0)):
        found = sorted((round(a.point[0], 6) + 0.0, round(a.point[1], 6) + 0.0) for a in hole_axes(built, holes))
        assert found == sorted(centres), (name, found)
        assert all(a.point[2] == pytest.approx(z) for a in hole_axes(built, holes))


def test_the_end_tap_and_its_m5_say_they_are_assumed():
    """Fact-check: Misumi's p. 2-529 prints only the Ø4.2 bore; M5 (its tap drill's thread) is read off it, so the
    maker's source no longer credits the page for M5, and the end tap's source says it is assumed."""
    assert "(M5)" not in fd.MISUMI_5.where and "(M8)" not in fd.MISUMI_6.where
    note = fd.END_TAP.note
    assert note.startswith("assumed:") and "Ø4.2" in note and "M5" in note and "module" in fd.END_TAP.where, note


@pytest.mark.parametrize("length", [-5 * mm, 0 * mm])
def test_an_extrusion_with_no_length_is_refused_naming_the_field(length):
    """Audit m10: Extrusion(length=-5*mm) was refused as the kernel's "Box dz"."""
    result = build(Extrusion("HFS5-2040", length=length))
    assert not result.ok
    [message] = [d.message for d in result.diagnostics if d.level == "error"]
    assert "Extrusion(\"HFS5-2040\", length=" in message and "length= is its cut length" in message \
        and "Extrusion(\"HFS5-2040\", length=400*mm)" in message and "Box" not in message, message


@pytest.mark.parametrize("length", [10 * mm, 15 * mm])
def test_an_extrusion_no_longer_than_its_end_taps_is_refused_naming_them(length):
    """Batch 10 (fuzz B20): 15mm or shorter recorded, then failed to build: "extrusion.end_b: cut had no effect" (its
    first 15mm end tap ran through it). 15.001mm builds."""
    result = build(Extrusion("HFS5-2020", length=length))
    assert not result.ok
    [message] = [d.message for d in result.diagnostics if d.level == "error"]
    assert (f"Extrusion(\"HFS5-2020\", length={length}): a cut length over 15mm, its end taps' depth (each end is "
            f"tapped 15mm deep)") in message and "no effect" not in message, message
    assert build(Extrusion("HFS5-2020", length=15.001 * mm)).ok


# --- batch 8 (M4, carry-over 12): the slots' names, a T-nut of the slot's series --------------------------------------


class InnerNut(Assembly):
    """A T-nut in a 2040's -x slot, by its attribute name."""

    def build(self):
        self.beam = Extrusion("HFS5-2040", length=200 * mm)
        self.nut = TNut("HNTT5-5")
        joint(self.beam.slot_nx0, self.nut.slot)

    def checks(self):
        yield no_interference(self.beam, self.nut)


def test_a_negative_side_slot_is_written_as_an_attribute():
    """M4: `self.beam.slot_-x0` parsed as `slot_ - x0`: the -x and -y slots are slot_nx0, slot_ny0."""
    result = build(InnerNut())
    assert result.ok and all(c.passed for c in result.checks), [c.message for c in result.checks]
    assert "slot_nx0" in Extrusion.__doc__ and "slot_-x0" not in Extrusion.__doc__


class WrongSeries(Assembly):
    def build(self):
        self.beam = Extrusion("HFS6-3030", length=200 * mm)
        self.nut = TNut("HNTT5-5")
        joint(self.beam.slot_y0, self.nut.slot)


def test_a_t_nut_for_another_slot_is_refused_naming_the_ones_that_fit():
    """Carry-over 12: an HNTT5 (6mm slot) built clean in an HFS6's 8mm slot."""
    result = build(WrongSeries())
    assert not result.ok
    message = result.diagnostics[0].message
    assert "HNTT5-5" in message and "HFS6-3030" in message and "8mm" in message and "HNTT6-6" in message, message
    assert 'TNut("HNTT6-5")' in message, message


# --- batch 8 (M9): a metal joint's load is not rated as "x0 of its capacity" ------------------------------------------


def _loaded(load, shear):
    class LoadedCorner(Corner):
        def checks(self):
            yield screw_fits(M5, 10 * mm, through=self.bracket.holes_a, into=self.nut_a.thread, load=load,
                             shear=shear)

    return LoadedCorner()


@pytest.mark.parametrize("load, shear", [(50000 * N, None), (None, 500 * N), (200 * N, 300 * N)])
def test_a_metal_joints_load_is_capacity_unknown(load, shear):
    """M9: a bracket into a T-nut under 50kN passed as "x0 of its capacity" (an M5 8.8's proof load is about 9kN), and
    a shear printed "infkN": metal on metal, the screw's own strength is not rated: capacity-unknown, no inf."""
    [c] = build(_loaded(load, shear)).checks
    assert c.passed and c.warns == "capacity-unknown", (c.warns, c.message)
    assert "metal on metal" in c.message and "x0 of its capacity" not in c.message, c.message
    record = " ".join([c.message, *(str(i.value) for i in getattr(c, "inputs", ()) or ())])
    assert "inf" not in record, record


# --- batch 8 (carry-over 11): a T-nut in its slot holds the frame together -------------------------------------------


class HeldCorner(Corner):
    def checks(self):
        from aicad import Load, Support, holds_ok

        yield holds_ok(self, loads=Load(self.beam.top, (0 * N, 0 * N, -20 * N), kind="short"),
                    supports=Support(self.post.bottom, "fixed"))


def test_a_t_nut_placed_in_its_slot_joins_its_profile():
    """Carry-over 11: a T-nut placed with .at() was linked to nothing, so holds called the bracketed corner a
    mechanism ("bracket is free to move along z") with fixes an extrusion cannot take."""
    [c] = build(HeldCorner()).checks
    assert "mechanism" not in c.message, c.message
    assert c.passed and "by a T-nut in its slot (the short loads): capacity unknown (Misumi rates a bracket" in \
        c.message, c.message
    assert "press fit or glue" not in c.message, c.message


# --- R1 batch 9 (router after-probe c): a bracket's holes on its profiles' slots -------------------------------------


def _inside_corner(bracket: str, profile: str):
    """A `bracket` at the origin in an inside corner of two `profile`s, both along y, each across its slot: the one
    under leg a (its top at z 0, its -x edge at x 0) and the one behind leg b (its +x face at x 0, its bottom at z 0).
    A T-nut in the slot under each hole (placed by its slot, not by the hole), a screw through each leg into them."""
    spec, beam = fd.bracket(bracket), fd.extrusion(profile)
    nut, screw, length = ("HNTT5-5", M5, 10) if spec.screw is M5 else ("HNTT6-6", M6, 12)
    w, h, n = beam.w, beam.h, round(beam.h.value / beam.grid.value)
    along = [0 * mm] if spec.holes == 1 else [-spec.width / 4, spec.width / 4]

    class InsideCorner(Assembly):
        def build(self):
            self.bracket = Bracket(bracket)
            self.under = Extrusion(profile, length=100 * mm).at(w / 2, -50 * mm, -h / 2, axis="+y")
            self.behind = Extrusion(profile, length=100 * mm).at(-w / 2, -50 * mm, h / 2, axis="+y")
            # the slot nearest each leg's corner: the -x edge's on the top face, the bottom one on the +x face
            for tag, slot in (("a", self.under.slot_ny0), ("b", getattr(self.behind, f"slot_x{n - 1}"))):
                for i, y in enumerate(along):
                    setattr(self, f"nut_{tag}{i}", TNut(nut))
                    joint(slot, getattr(self, f"nut_{tag}{i}").slot, offset=(0 * mm, y, 0 * mm), turn=90 * deg)

        def checks(self):
            for tag, holes, profile_part in (("a", self.bracket.holes_a, self.under),
                                             ("b", self.bracket.holes_b, self.behind)):
                nuts = [getattr(self, f"nut_{tag}{i}") for i in range(len(along))]
                yield no_interference(self.bracket, profile_part)
                yield screw_fits(screw, length * mm, through=holes, into=[x.thread for x in nuts])

    return InsideCorner()


@pytest.mark.parametrize("bracket, profile", [(b.name, e.name) for b in fd.BRACKETS.values()
                                              for e in fd.EXTRUSIONS.values() if e.slot.value == b.slot.value])
def test_every_brackets_holes_land_on_every_matching_profiles_slots(bracket, profile):
    """Batch 9 (router after-probe c, 11 failures): an HBLFSN5's holes were 12mm from its corner (the middle of its
    4..20mm leg), a 20-series slot's centre 10mm: "2.00mm off-axis", with a move that sank the bracket into the
    profile. Each leg's hole is on its profile's slot centre, half the series from the corner's outside face."""
    result = build(_inside_corner(bracket, profile))
    assert result.ok, [d.message for d in result.diagnostics]
    assert all(c.passed for c in result.checks), [c.message for c in result.checks if not c.passed]


def test_the_brackets_hole_place_is_labelled():
    for b in fd.BRACKETS.values():
        assert b.hole_at.value == pytest.approx(b.leg.value / 2), b.name
    assert "slot" in fd.BRACKET_TYPICAL.where and fd.BRACKET_TYPICAL.note.startswith("assumed:")


class SlotJointed(Assembly):
    """An HBLFSN5's leg a jointed to a 2040's slot by its face, a T-nut jointed to the same slot: the hole lines up."""

    def build(self):
        self.beam = Extrusion("HFS5-2040", length=200 * mm)
        self.bracket = Bracket("HBLFSN5")
        joint(self.beam.slot_y0, self.bracket.face_a)
        self.nut = TNut("HNTT5-5")
        joint(self.beam.slot_y0, self.nut.slot, turn=90 * deg)

    def checks(self):
        yield no_interference(self.beam, self.bracket)
        # batch 9 (router after-probe c, its command 7): the ports were refused; each is its Holes
        yield screw_fits(M5, 10 * mm, through=self.bracket.screws_a, into=self.nut.screws)


def test_a_bracket_face_jointed_to_a_slot_puts_its_hole_over_the_slot():
    result = build(SlotJointed())
    assert result.ok and all(c.passed for c in result.checks), [c.message for c in result.checks]


def _hole_nut(**kw):
    class HoleNut(Assembly):
        """An HBLFSN5 on a 2040's slot, a T-nut jointed to its leg a's hole, hole to hole (router after-probe b)."""

        def build(self):
            self.beam = Extrusion("HFS5-2040", length=200 * mm)
            self.bracket = Bracket("HBLFSN5")
            joint(self.beam.slot_y0, self.bracket.face_a)
            self.nut = TNut("HNTT5-5")
            joint(self.bracket.screws_a, self.nut.screws, **kw)

        def checks(self):
            yield no_interference(self.beam, self.nut)
            yield no_interference(self.bracket, self.nut)
            yield screw_fits(M5, 10 * mm, through=self.bracket.holes_a, into=self.nut.thread)

    return HoleNut()


def test_a_t_nut_jointed_hole_to_hole_names_the_joint_that_sets_it_in_its_slot():
    """Batch 9 (router after-probe b): `ambiguous-joint: b0.screws_b and n0.screws join at any turn; say which` named no
    fix, and turn= alone sets the nut on the screw's head side. The message names turn=, flip= and the offset to the
    leg's far face; that joint, as given, builds the nut in the slot and the screw fits."""
    import re

    result = build(_hole_nut())
    [d] = [d for d in result.diagnostics if d.level == "error"]
    assert d.code == "ambiguous-joint", d.message
    fix = "joint(self.bracket.screws_a, self.nut.screws, offset=(0*mm, 0*mm, -4*mm), turn=0*deg, flip=True)"
    assert fix in d.message and "(4mm: hole_nut.bracket at the hole, as modelled)" in d.message, d.message
    # review of batch 9 F1: the turn is read from the profile under the hole (was "lays its length along its slot,
    # 0deg or 90deg")
    assert "say which with turn=" in d.message and "its length along hole_nut.beam's slot" in d.message, d.message
    offset, turn = re.search(r"offset=\(0\*mm, 0\*mm, (-?[\d.]+)\*mm\), turn=(\d+)\*deg, flip=True", d.message).groups()
    fixed = build(_hole_nut(offset=(0 * mm, 0 * mm, float(offset) * mm), turn=float(turn) * deg, flip=True))
    assert fixed.ok and all(c.passed for c in fixed.checks), [c.message for c in fixed.checks]


# --- review of batch 9 F1: the T-nut's joint read through a sub-assembly's export, and its turn -----------------------


def _fix_of(message: str):
    """The offset and turn the ambiguous-joint names for a T-nut, as given."""
    import re

    found = re.search(r"offset=\(0\*mm, 0\*mm, (-?[\d.]+)\*mm\), turn=(\d+)\*deg, flip=True\)", message)
    assert found, message
    return (0 * mm, 0 * mm, float(found.group(1)) * mm), float(found.group(2)) * deg


def _sub_nut(**kw):
    class Sub(Assembly):
        """A 2040 with an HBLFSN5 on its slot, exporting the bracket's leg a holes."""

        def build(self):
            self.rail = Extrusion("HFS5-2040", length=200 * mm)
            self.br = Bracket("HBLFSN5")
            joint(self.rail.slot_y0, self.br.face_a)
            self.port("holes", self.br.screws_a)

    class Outer(Assembly):
        """A T-nut jointed hole to hole to the sub-assembly's exported bracket holes."""

        def build(self):
            self.sub = Sub()
            self.n = TNut("HNTT5-5")
            joint(self.sub.holes, self.n.screws, **kw)

        def checks(self):
            yield no_interference(self.sub, self.n)

    return Outer()


def test_a_t_nut_jointed_to_a_sub_assemblys_exported_holes_names_its_joint():
    """Review of batch 9 F1: the depth was read on the sub-assembly, not the bracket inside it that holds the holes:
    `not-measurable: outer.sub.br.holes_a was not drilled in outer.sub's build`, naming no fix (was ambiguous-joint)."""
    result = build(_sub_nut())
    [d] = [d for d in result.diagnostics if d.level == "error"]
    assert d.code == "ambiguous-joint", d.message
    assert "joint(self.sub.holes, self.n.screws, offset=(0*mm, 0*mm, -4*mm), turn=0*deg, flip=True)" in d.message
    assert "(4mm: outer.sub.br at the hole, as modelled)" in d.message, d.message
    offset, turn = _fix_of(d.message)
    fixed = build(_sub_nut(offset=offset, turn=turn, flip=True))
    assert fixed.ok and all(c.passed for c in fixed.checks), [c.message for c in fixed.checks]


def _turned_nut(bracket_turn, rail_after=False, **kw):
    class TurnedNut(Assembly):
        """A 4040 rail, an HBLFSN5's face b on its slot_x0 at `bracket_turn`, a T-nut jointed to leg b's hole (review
        of batch 9 F1: at bracket turn 90deg, the named turn=0*deg put the nut across the slot, 129.92mm³ in the
        rail)."""

        def build(self):
            self.rail = Extrusion("HFS5-4040", length=200 * mm)
            self.br = Bracket("HBLFSN5")
            joint(self.rail.slot_x0, self.br.face_b, turn=bracket_turn * deg)
            self.n = TNut("HNTT5-5")
            joint(self.br.screws_b, self.n.screws, **kw)

        def checks(self):
            yield no_interference(self.rail, self.n)
            yield no_interference(self.br, self.n)
            yield screw_fits(M5, 10 * mm, through=self.br.holes_b, into=self.n.thread)

    return TurnedNut()


@pytest.mark.parametrize("bracket_turn, turn", [(0, 0), (90, 90)])
def test_the_t_nuts_joint_lays_it_along_the_profiles_slot(bracket_turn, turn):
    """The turn the message names lays the nut's length along the slot of the profile under the hole, read from
    that profile's axis; that joint, as given, builds the nut clear of the rail."""
    result = build(_turned_nut(bracket_turn))
    [d] = [d for d in result.diagnostics if d.level == "error"]
    assert d.code == "ambiguous-joint", d.message
    offset, named = _fix_of(d.message)
    assert named.value == turn and "its length along turned_nut.rail's slot" in d.message, d.message
    fixed = build(_turned_nut(bracket_turn, offset=offset, turn=named, flip=True))
    assert fixed.ok and all(c.passed for c in fixed.checks), [c.message for c in fixed.checks]


def test_with_no_profile_under_the_hole_the_turn_is_a_labelled_guess_along_the_brackets_width():
    """No profile under the hole: the nut's length goes along the bracket's width (where a bracket jointed face to
    slot puts the slot), said to be a guess, with the other turn to try."""

    class Loose(Assembly):
        def build(self):
            self.br = Bracket("HBLFSN5").at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)
            self.n = TNut("HNTT5-5")
            joint(self.br.screws_a, self.n.screws)

    d = build(Loose()).diagnostics[0]
    assert d.code == "ambiguous-joint", d.message
    _, turn = _fix_of(d.message)
    assert turn.value == 0, d.message
    assert ("its length along loose.br's width (a guess: no profile is under the hole; if no_interference finds the "
            "nut in the profile, turn=90*deg)") in d.message, d.message


def test_a_t_nut_under_a_plates_hole_with_no_profile_says_which_turn_to_try():
    """Neither a profile under the hole nor a bracket to guess from: 0deg, said to be a guess, and the other turn."""
    from aicad import Box, Holes, Part, hole

    class Plate(Part):
        def build(self):
            self.body = Box(40 * mm, 40 * mm, 6 * mm)
            self.hole = Holes(hole.clearance(M5)).through(self.body.top)
            self.port("screw", self.hole)

    class OnPlate(Assembly):
        def build(self):
            self.plate = Plate()
            self.n = TNut("HNTT5-5")
            joint(self.plate.screw, self.n.screws)

    d = build(OnPlate()).diagnostics[0]
    assert d.code == "ambiguous-joint", d.message
    assert ("offset=(0*mm, 0*mm, -6*mm), turn=0*deg, flip=True) sets its top there (6mm: on_plate.plate at the hole, "
            "as modelled), at the turn that lays its length along the slot (a guess: no profile is under the hole; if "
            "no_interference finds the nut in the profile, turn=90*deg)") in d.message, d.message


# --- quick fixes (probe FINDINGS quick fix 4): a port-mismatch names what each port joins --------------------------------


def test_a_t_nut_jointed_to_a_brackets_face_names_what_each_joins():
    """CoreXY run 1: `port-mismatch t.nut_a.slot (HNTT5-5) joined to t.br.face_a (HBLFSN5)` named no fix, and the
    agent spent three calls inspecting ports. The message names, in its first 200 characters, the joint each takes."""

    class T(Assembly):
        def build(self):
            self.beam = Extrusion("HFS5-2040", length=200 * mm)
            self.nut_a = TNut("HNTT5-5")
            self.br = Bracket("HBLFSN5")
            joint(self.beam.slot_y0, self.br.face_a)
            joint(self.br.face_a, self.nut_a.slot)

    [d] = [d for d in build(T()).diagnostics if d.level == "error"]
    assert d.code == "port-mismatch", d.message
    head = d.message[:200]
    assert "t.br.face_a (HBLFSN5) joined to t.nut_a.slot (HNTT5-5)" in head, d.message
    assert "each joins an extrusion's slot" in head, d.message
    assert "joint(self.beam.slot_y0, self.br.face_a)" in head, d.message
    assert "joint(self.beam.slot_y0, self.nut_a.slot)" in head, d.message
