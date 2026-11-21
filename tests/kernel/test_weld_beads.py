"""The weld kit's butted tubes, bends on a bender and beads (plan rev 2 item 10, `aicad.kits.weld`): a butted bore
swept through its stations (its volume the closed form's: cylinders and frusta), refused when a butt is no thicker
than the middle or the butts overrun the tube, named by its profile in `tube-stock`; `tube-bend` and the springback
(`tube_rules.springback`); a cope's bead as a body, its volume near the closed form at a square tee, counted in the
mass, no BOM row or build step, no `parts-overlap`, and `beads=False`."""
import math

import numpy as np
import pytest

from aicad.materials import dense
from aicad import Assembly, build, check, g, kg, mass, mm
from aicad.kits.weld import tube_rules as rules
from aicad.kernel.faces import solids_of, volume
from aicad.kits import weld
from aicad.profile import Profile

STEEL = Profile(process="none", material="steel_4130")
R = 14.2875  # a 1-1/8in tube's radius


def butted_volume(r: float, stations: list) -> float:
    """The closed form of a round butted tube's material: its outside less a bore of cylinders and frusta, the wall
    `w` at each station `(s, w)` and linear between."""
    def frustum(h, a, b):
        return math.pi * h / 3 * (a * a + a * b + b * b)

    bore = sum(frustum(s1 - s0, r - w0, r - w1) for (s0, w0), (s1, w1) in zip(stations, stations[1:]))
    return math.pi * r * r * stations[-1][0] - bore


def one_tube(length=500.0, **kw):
    class One(Assembly):
        def build(self):
            self.t = weld.tube((0 * mm, 0 * mm, 0 * mm), (length * mm, 0 * mm, 0 * mm), od=2 * R * mm, **kw)

    return build(One(), STEEL)


@pytest.mark.parametrize("walls, lengths", [
    ((0.9, 0.6, 0.9), (100.0, 100.0)),  # double-butted
    ((0.9, 0.6, 1.1), (120.0, 80.0)),  # triple-butted: its ends' walls differ
    ((1.0, 0.7, 0.7), (150.0, 0.0)),  # single-butted at its start
])
def test_a_butted_bore_is_swept_through_its_stations(walls, lengths):
    t0, tm, t1 = walls
    ends = (t0, t1 if lengths[1] > 0 else t0)
    r = one_tube(wall=t0 * mm, butt=weld.Butt(tm * mm, length=tuple(v * mm for v in lengths), taper=40 * mm,
                                               ends=tuple(v * mm for v in ends)))
    assert not [d for d in r.diagnostics if d.level == "error"], r.diagnostics
    body = r.built.children["t"].local_body.shape
    assert len(solids_of(body)) == 1
    (l0, l1), end = lengths, t1 if lengths[1] > 0 else tm
    stations = [(0, t0), (l0, t0), (l0 + 40, tm)] + ([(500 - l1 - 40, tm), (500 - l1, end)] if l1 else []) + [
        (500, end)]
    want = butted_volume(R, stations)
    assert abs(volume(body) - want) < 1e-6 * want
    [d] = [d for d in r.diagnostics if d.code == "tube-stock"]
    kind = {(100.0, 100.0): "double", (120.0, 80.0): "triple", (150.0, 0.0): "single"}[lengths]
    assert f"{kind}-butted" in d.message and "its start square, its end square" in d.message, d.message
    assert "not a listed size" not in d.message


def test_a_butted_profile_reads_start_middle_end():
    r = one_tube(wall=0.9 * mm, butt=weld.Butt(0.6 * mm, length=100 * mm))
    [d] = [d for d in r.diagnostics if d.code == "tube-stock"]
    assert "Ø28.57 x 0.9/0.6/0.9mm double-butted (butts 100 and 100mm, tapers 40mm" in d.message, d.message
    thin = one_tube(wall=0.9 * mm, butt=weld.Butt(0.3 * mm, length=100 * mm))  # no set's middle is that thin
    [d] = [d for d in thin.diagnostics if d.code == "tube-stock"]
    assert "not a listed size" in d.message, d.message


@pytest.mark.parametrize("butt, words", [
    (weld.Butt(0.9 * mm, length=100 * mm), "no thicker than the middle"),
    (weld.Butt(0.6 * mm, length=(300 * mm, 200 * mm), taper=40 * mm), "take 580mm of the tube's 500mm"),
    (weld.Butt(0.6 * mm, length=0 * mm), "a butt at neither end"),
])
def test_a_butt_thinner_than_the_middle_or_overrunning_the_tube_is_refused(butt, words):
    r = one_tube(wall=0.9 * mm, butt=butt)
    [err] = [d for d in r.diagnostics if d.level == "error"]
    assert err.code == "bad-feature-args" and words in err.message, err.message


def test_a_butted_tube_bends_and_ovalises():
    class Bent(Assembly):
        def build(self):
            self.t = weld.tube((0 * mm, 0 * mm, 0 * mm), (300 * mm, 0 * mm, 0 * mm), via=[(150 * mm, 0 * mm, 60 * mm)],
                               bend=200 * mm, od=22.225 * mm, wall=1.0 * mm, butt=weld.Butt(0.7 * mm, length=50 * mm),
                               oval=weld.Oval(16 * mm, length=20 * mm, blend=40 * mm, end="start"))

    r = build(Bent(), STEEL)
    assert not [d for d in r.diagnostics if d.level == "error"], r.diagnostics
    t = r.built.children["t"]
    assert len(solids_of(t.local_body.shape)) == 1
    stations = weld.butt_stations(t.part)
    assert [w for _, w in stations] == [1.0, 1.0, 0.7, 0.7, 1.0, 1.0]
    assert weld.wall_at(t.part, 70.0) == pytest.approx(0.85)  # halfway down its first taper
    [bend] = [d for d in r.diagnostics if d.code == "tube-bend"]
    assert bend.level == "info" and "Ø22.23 x 0.7mm" in bend.message, bend.message  # its middle's wall at the bend


def test_springback_is_the_fully_plastic_sections_elastic_recovery():
    od, wall, radius, angle, e, sy = 22.225, 1.245, 450.0, 10.0, 190000.0, 440.0
    s = rules.springback(od, wall, radius, angle, e, sy)
    d = od - 2 * wall
    dk = sy * (od ** 3 - d ** 3) / 6 / (e * math.pi * (od ** 4 - d ** 4) / 64)
    assert s["dk"] == pytest.approx(dk)
    assert s["die"] == pytest.approx(1 / (1 / radius + dk))  # springs back to 1/R
    assert s["bend_to"] * s["die"] == pytest.approx(angle * radius)  # the arc it keeps
    assert s["opens"] == pytest.approx(angle * dk * radius) and s["relaxed"] == pytest.approx(1 / (1 / radius - dk))
    with pytest.raises(ValueError, match="never yields"):
        rules.springback(od, wall, 5000.0, angle, e, sy)


def test_a_bend_tighter_than_a_standard_die_warns():
    class Tight(Assembly):
        def build(self):
            self.t = weld.tube((0 * mm, 0 * mm, 0 * mm), (200 * mm, 0 * mm, 0 * mm), via=[(100 * mm, 0 * mm, 100 * mm)],
                               bend=25 * mm, od=22.225 * mm, wall=0.889 * mm)

    [d] = [d for d in build(Tight(), STEEL).diagnostics if d.code == "tube-bend"]
    assert d.level == "warning" and "1.1 D is tighter than a shop's standard rotary-draw die" in d.message, d.message
    assert "a mandrel and a wiper" in d.message  # wall factor 25 at 1.1 D
    assert rules.bend_tooling(50.8, 1.651, 101.6)[2] == "a mandrel and a wiper"  # Tingley's example: R2W
    assert rules.bend_tooling(22.225, 1.245, 450.0)[2] == "none"


def tee(beta=0.5, leg=None, beads=True, angle=90.0):
    a = math.radians(angle)

    class Tee(Assembly):
        def build(self):
            self.run = weld.tube((-150 * mm, 0 * mm, 0 * mm), (150 * mm, 0 * mm, 0 * mm), od=38.1 * mm, wall=1.65 * mm)
            self.branch = weld.tube((0 * mm, 0 * mm, 0 * mm), (200 * math.cos(a) * mm, 0 * mm, 200 * math.sin(a) * mm),
                                    od=38.1 * beta * mm, wall=0.889 * mm)
            self.j = weld.cope(self.branch, onto=self.run, leg=leg, beads=beads)

        def checks(self):
            yield from weld.checks(self)
            yield check("mass", mass(self) > 0 * kg, measured=mass(self))

    return build(Tee(), STEEL)


def square_tee_bead(r_run: float, r_branch: float, g: float, fit: float = weld.FIT) -> float:
    """The closed form of a square tee's bead: over the annulus r_branch + fit .. r_branch + g round the branch, the
    height between the run's envelope (r_run + fit) and its outside grown by g, integrated."""
    rr = np.linspace(r_branch + fit, r_branch + g, 801)
    phi = np.linspace(0.0, 2 * math.pi, 1441)
    rad, ph = np.meshgrid(rr, phi)
    y = rad * np.sin(ph)
    h = np.sqrt((r_run + g) ** 2 - y ** 2) - np.sqrt((r_run + fit) ** 2 - y ** 2)
    return float(np.trapezoid(np.trapezoid(h * rad, rr, axis=1), phi))


def test_a_square_tees_bead_fills_a_fillets_section_round_the_branch():
    r = tee(beta=0.5, leg=2 * mm)
    assert not [d for d in r.diagnostics if d.level in ("error", "warning")], r.diagnostics
    bead = r.built.children["j_bead_run"]
    assert bead.part.leg == 2.0 and len(solids_of(bead.local_body.shape)) == 1
    v = volume(bead.local_body.shape)
    assert v == pytest.approx(square_tee_bead(19.05, 9.525, 2 / math.sqrt(2)), rel=0.01)
    c = next(c for c in r.checks if c.name.startswith("weld j"))
    assert "leg 2mm" in c.message and f"its bead {v:.0f}mm³" in c.message, c.message


def test_a_bead_counts_in_the_mass_and_is_no_bom_row_or_build_step():
    from aicad.kernel.build_order import orders_of
    from aicad.kernel.fab_bom import bom_build

    on, off = tee(), tee(beads=False)
    assert "j_bead_run" not in off.built.children
    bead = volume(on.built.children["j_bead_run"].local_body.shape) * 7.85 / 1000
    m_on, m_off = (next(c for c in x.checks if c.name.startswith("mass")).measured.value for x in (on, off))
    assert m_on - m_off == pytest.approx(bead, rel=1e-3)  # the mass check reads to 0.01g
    leg = 0.889  # the thinner wall where it is welded
    assert on.built.children["j_bead_run"].part.leg == leg
    rows = bom_build(on, STEEL).rows
    assert not [row for row in rows if "bead" in row.designation.lower() or "bead" in str(row.used_on)]
    steps = [s.part for plan in orders_of(on) for s in plan.steps]
    assert not [s for s in steps if "bead" in str(s)], steps


def test_a_down_tube_coped_onto_a_shell_and_a_seat_tube_gets_a_bead_on_each():
    class Shell(Assembly):
        def build(self):
            self.shell = weld.tube((0 * mm, -34 * mm, 0 * mm), (0 * mm, 34 * mm, 0 * mm), od=40 * mm, wall=2.6 * mm)
            self.seat = weld.tube((0 * mm, 0 * mm, 0 * mm), (-160 * mm, 0 * mm, 560 * mm), od=28.575 * mm,
                                  wall=0.9 * mm, butt=weld.Butt(0.6 * mm, length=100 * mm))
            self.down = weld.tube((0 * mm, 0 * mm, 0 * mm), (420 * mm, 0 * mm, 460 * mm), od=31.75 * mm, wall=0.9 * mm)
            self.chain = weld.tube((0 * mm, 21.5 * mm, 0 * mm), (-400 * mm, 60 * mm, 70 * mm), od=22.225 * mm,
                                   wall=0.889 * mm)
            self.st = weld.cope(self.seat, onto=self.shell, vent=True)
            self.dt = weld.cope(self.down, onto=[self.shell, self.seat], vent=True)
            self.cs = weld.cope(self.chain, onto=self.shell, vent=True)

        def checks(self):
            yield from weld.checks(self)

    r = build(Shell(), STEEL)
    loud = [d for d in r.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]
    beads = sorted(k for k in r.built.children if "_bead_" in k and not k.endswith("_trimmed"))
    assert beads == ["cs_bead_shell", "dt_bead_seat", "dt_bead_shell", "st_bead_shell"]
    for k in beads:
        assert len(solids_of(r.built.children[k].local_body.shape)) == 1, k
    assert r.built.children["st_bead_shell"].part.leg == 0.9  # the seat tube's butt at the shell


def test_the_welds_pack_lists_each_beads_metal_and_each_bends_springback(tmp_path):
    from aicad.kernel.fab_bom import bom_build
    from aicad.kits.weld.kernel.fab_welds import write_welds

    class Fork(Assembly):
        def build(self):
            self.run = weld.tube((-150 * mm, 0 * mm, 0 * mm), (150 * mm, 0 * mm, 0 * mm), od=38.1 * mm, wall=1.65 * mm)
            self.blade = weld.tube((0 * mm, 0 * mm, 0 * mm), (0 * mm, 60 * mm, 300 * mm),
                                   via=[(0 * mm, 0 * mm, 150 * mm)], bend=200 * mm, od=22.225 * mm, wall=1.245 * mm)
            self.j = weld.cope(self.blade, onto=self.run)

    r = build(Fork(), STEEL)
    _, text, _ = write_welds(r.built, bom_build(r, STEEL), tmp_path, STEEL)
    schedule = text.split("## Weld schedule")[1].split("##")[0]
    [row] = [line for line in schedule.splitlines() if line.startswith("| j |")]
    grams = volume(r.built.children["j_bead_run"].local_body.shape) * 7.85 / 1000
    assert f"| {grams:.1f} |" in row, row
    bends = text.split("## Bends")[1].split("##")[0]
    [row] = [line for line in bends.splitlines() if line.startswith("| `blade`")]
    spring = rules.springback(22.225, 1.245, 200.0, math.degrees(math.atan2(60, 150)), 190000.0, 440.0)
    assert f"| {spring['bend_to']:.1f} | {spring['die']:.0f} |" in row and "| none |" in row, row


def test_a_bead_is_its_branchs_material_and_weighed_by_the_projects_density(tmp_path):
    """Review: a bead took the assembly's material, and the welds pack weighed it by the built-in table only (a
    project's [materials] entry gave no grams). A titanium branch's bead is titanium, weighed at its density."""
    from aicad.core.units import Quantity
    from aicad.kernel.fab_bom import bom_build
    from aicad.kits.weld.kernel.fab_welds import write_welds

    class Ti(weld.Tube):
        material = "ti_3al_2v"

    profile = Profile(process="none", material="steel_4130",
                      materials={"ti_3al_2v": dense("ti_3al_2v", "project", 4.48)})

    class Tee(Assembly):
        def build(self):
            self.run = weld.tube((-150 * mm, 0 * mm, 0 * mm), (150 * mm, 0 * mm, 0 * mm), od=38.1 * mm,
                                 wall=1.65 * mm, cls=Ti)
            self.branch = weld.tube((0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, 200 * mm), od=19.05 * mm,
                                    wall=0.889 * mm, cls=Ti)
            self.j = weld.cope(self.branch, onto=self.run)

        def checks(self):
            yield check("mass", mass(self) > 0 * kg, measured=mass(self))

    r = build(Tee(), profile)
    node = r.built.children["j_bead_run"]
    assert node.part.material == "ti_3al_2v"
    grams = volume(node.local_body.shape) * 4.48 / 1000
    _, text, _ = write_welds(r.built, bom_build(r, profile), tmp_path, profile)
    [row] = [line for line in text.split("## Weld schedule")[1].splitlines() if line.startswith("| j |")]
    assert f"| {grams:.1f} |" in row, row
    tubes = sum(volume(r.built.children[n].local_body.shape) for n in ("run", "branch")) * 4.48 / 1000
    m = next(c for c in r.checks if c.name.startswith("mass")).measured.to(g)
    assert m == pytest.approx(tubes + grams, rel=1e-3)  # the bead counted at titanium's density, not steel's
