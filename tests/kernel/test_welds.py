"""The weld kit (the bicycle frame, `aicad.kits.weld`): tubes placed between points, copes, slots and sockets as cuts,
and `weld.checks`: each joint touches and leaves no stub, a cope's dihedral angles and weld length, the vents; the
`tube-stock` lint; and `apart`."""
import math

import numpy as np
import pytest

from aicad import Assembly, Box, Part, apart, build, mm
from aicad.kits import weld
from aicad.profile import Profile

STEEL = Profile(process="none", material="steel_4130")
R = 19.05  # a 1-1/2in run's radius


def run_at(angle, beta=0.5, length=300.0, reach=None):
    """A run along x through the origin and a branch from its axis at `angle` to it (deg), `beta` its OD over the
    run's."""
    a = math.radians(angle)
    reach = length if reach is None else reach

    class Tee(Assembly):
        def build(self):
            self.run = weld.tube((-150 * mm, 0 * mm, 0 * mm), (150 * mm, 0 * mm, 0 * mm), od=2 * R * mm,
                                 wall=1.65 * mm)
            start = length - reach  # 0: from the run's axis
            self.branch = weld.tube((start * math.cos(a) * mm, 0 * mm, start * math.sin(a) * mm),
                                    (length * math.cos(a) * mm, 0 * mm, length * math.sin(a) * mm),
                                    od=2 * R * beta * mm, wall=0.889 * mm)
            self.j = weld.cope(self.branch, onto=self.run)

        def checks(self):
            yield from weld.checks(self)

    return build(Tee(), STEEL)


def joint(result):
    return next(c for c in result.checks if c.name.startswith("weld j"))


def test_a_square_tee_reads_90deg_at_its_crown_and_more_at_its_flanks():
    c = joint(run_at(90, beta=0.5))
    assert c.passed and c.warns is None, c.message
    assert c.measured == "90.0deg"
    flank = 180 - math.degrees(math.acos(0.5))  # 120deg where the branch's side meets the run
    assert f"to {flank:.1f}deg" in c.message or f"to {flank - 0.1:.1f}deg" in c.message, c.message


def test_a_branch_at_45deg_reads_45deg_at_its_toe():
    c = joint(run_at(45, beta=0.6))
    assert c.passed and abs(float(c.measured.removesuffix("deg")) - 45) < 0.3, c.message


def test_an_acute_branch_warns_and_a_very_acute_one_fails():
    c = joint(run_at(25, beta=0.4))
    assert c.passed and c.warns == "weld-acute", c.message
    c = joint(run_at(12, beta=0.3))
    assert not c.passed and "under 15deg" in c.message, c.message


def test_a_branch_through_its_run_leaves_a_stub():
    r = run_at(90, beta=0.5, reach=360)  # from 60mm below the run's axis: the cope leaves a piece past the run
    [d] = [d for d in r.diagnostics if d.level == "error"]
    assert d.code == "invalid-solid" and "2 pieces" in d.message, d.message


def test_a_branch_wider_than_its_run_is_refused():
    r = run_at(90, beta=1.2)
    assert "bad-joinery" in {d.code for d in r.diagnostics if d.level == "error"}


def test_the_weld_length_is_the_saddles():
    """A square tee's cope line, (r cos φ, r sin φ, √(R² − r² sin² φ)), integrated finely."""
    beta = 0.5
    c = joint(run_at(90, beta=beta))
    r = R * beta + 0.0
    phi = np.linspace(0, 2 * math.pi, 200001)
    rr = R + weld.FIT
    pts = np.stack([r * np.cos(phi), r * np.sin(phi), np.sqrt(rr ** 2 - (r * np.sin(phi)) ** 2)], axis=1)
    want = float(np.sum(np.linalg.norm(np.diff(pts, axis=0), axis=1)))
    got = float(c.message.split("weld ")[2].split("mm")[0])
    assert abs(got - want) < 0.1, (got, want)


class Sealed(Assembly):
    """A tube between two runs, coped onto both: sealed unless a cope vents it."""

    vent = False

    def build(self):
        self.a = weld.tube((0 * mm, -100 * mm, 0 * mm), (0 * mm, 100 * mm, 0 * mm), od=38.1 * mm, wall=1.65 * mm)
        self.b = weld.tube((300 * mm, -100 * mm, 0 * mm), (300 * mm, 100 * mm, 0 * mm), od=38.1 * mm, wall=1.65 * mm)
        self.t = weld.tube((0 * mm, 0 * mm, 0 * mm), (300 * mm, 0 * mm, 0 * mm), od=25.4 * mm, wall=0.889 * mm)
        self.ta = weld.cope(self.t, onto=self.a, vent=type(self).vent)
        self.tb = weld.cope(self.t, onto=self.b)

    def checks(self):
        yield from weld.checks(self)


def test_a_tube_sealed_at_both_ends_warns_until_vented():
    [c] = [c for c in build(Sealed(), STEEL).checks if c.name == "weld vents"]
    assert c.warns == "weld-vent" and "t (sealed by a, b)" in c.message, c.message
    vented = type("Vented", (Sealed,), {"vent": True})()
    [c] = [c for c in build(vented, STEEL).checks if c.name == "weld vents"]
    assert c.warns is None and "t: a vent into a" in c.message, c.message
    tool = build(vented, STEEL).built.children["ta_vent"]
    assert tool.part.kind == "tool"


def test_the_tube_stock_lint_names_a_listed_size_and_one_that_is_not():
    r = build(Sealed(), STEEL)
    found = {d.path.rsplit(".", 1)[1]: d for d in r.diagnostics if d.code == "tube-stock"}
    assert "(1in x .035in)" in found["t"].message and "its start coped, its end coped" in found["t"].message
    assert "(1-1/2in x .065in)" in found["a"].message and "its start square" in found["a"].message

    class Odd(Assembly):
        def build(self):
            self.t = weld.tube((0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, 50 * mm), od=40 * mm, wall=2.6 * mm)

    [d] = [d for d in build(Odd(), STEEL).diagnostics if d.code == "tube-stock"]
    assert "not a listed size" in d.message


class Plate(Part):
    process = "cnc"

    def build(self):
        self.plate = Box(60 * mm, 5 * mm, 40 * mm).at(0 * mm, 0 * mm, -20 * mm)


class Slotted(Assembly):
    """A tube along x whose end runs 20mm over a plate in the xz plane: slotted."""

    over = 20.0

    def build(self):
        self.plate = Plate()
        self.t = weld.tube(((30 - type(self).over) * mm, 0 * mm, 0 * mm), (300 * mm, 0 * mm, 0 * mm),
                           od=19.05 * mm, wall=0.889 * mm)
        self.s = weld.slot(self.t, onto=self.plate)

    def checks(self):
        yield from weld.checks(self)


def test_a_slot_welds_along_its_edges_and_one_that_misses_fails():
    c = next(c for c in build(Slotted(), STEEL).checks if c.name.startswith("weld s"))
    got = float(c.message.split("weld ")[2].split("mm")[0])
    assert c.passed and abs(got - (4 * 20 + 2 * 5)) < 0.5, c.message  # each wall's slot: 20mm a side, 5mm across
    away = type("Away", (Slotted,), {"over": -5.0})()  # the tube stops 5mm short of the plate
    [d] = [d for d in build(away, STEEL).diagnostics if d.level == "error"]
    assert d.code == "no-effect" and "does not overlap" in d.message, d.message  # the Cut itself refuses it


class Block(Part):
    process = "cnc"

    def build(self):
        self.block = Box(60 * mm, 60 * mm, 20 * mm)


class Socketed(Assembly):
    def build(self):
        self.block = Block()
        self.t = weld.tube((0 * mm, 0 * mm, 5 * mm), (0 * mm, 0 * mm, 200 * mm), od=25.4 * mm, wall=0.889 * mm)
        self.s = weld.socket(self.t, into=self.block)

    def checks(self):
        yield from weld.checks(self)


def test_a_socket_welds_round_its_mouth():
    c = next(c for c in build(Socketed(), STEEL).checks if c.name.startswith("weld s"))
    assert c.passed, c.message
    got = float(c.message.split("weld ")[2].split("mm")[0])
    assert abs(got - math.pi * (25.4 + 2 * weld.FIT)) < 0.05, c.message  # one rim: the socket is blind


@pytest.mark.parametrize("butts, leg", [((0.0, 100.0), 0.6), ((100.0, 0.0), 0.9)])
def test_a_butted_tubes_socket_leg_is_its_wall_at_the_socket(butts, leg):
    """Review: a butted tube's `wall` (its butts') was the leg everywhere; set in its socket by its unbutted end,
    the leg is the middle's wall there (single-butted at its far end), and the butt's where the butt is set in."""
    class Butted(Assembly):
        def build(self):
            self.block = Block()
            self.t = weld.tube((0 * mm, 0 * mm, 5 * mm), (0 * mm, 0 * mm, 400 * mm), od=25.4 * mm, wall=0.9 * mm,
                               butt=weld.Butt(0.6 * mm, length=tuple(v * mm for v in butts), taper=40 * mm))
            self.s = weld.socket(self.t, into=self.block)

        def checks(self):
            yield from weld.checks(self)

    c = next(c for c in build(Butted(), STEEL).checks if c.name.startswith("weld s"))
    assert c.passed and f"leg about the thinner wall ({leg:g}mm)" in c.message, c.message


def test_a_kit_call_outside_an_assembly_or_on_a_loose_part_is_refused():
    from aicad.core.graph import ModelError

    with pytest.raises(ModelError):
        weld.cope(weld.Tube(), onto=weld.Tube())

    class NotPlaced(Assembly):
        def build(self):
            self.a = weld.Tube().at(0 * mm, 0 * mm, 0 * mm)
            self.b = weld.tube((0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, 50 * mm), od=10 * mm, wall=1 * mm)
            self.j = weld.cope(self.b, onto=self.a)

    r = build(NotPlaced(), STEEL)
    assert "bad-feature-args" in {d.code for d in r.diagnostics if d.level == "error"}


def test_a_tubes_zero_line_points_up():
    from aicad.core.placement import axis_frame
    from aicad.kits.weld import _turn_for

    for axis in ((1, 0, 0), (0.3, 0.2, 0.9), (-0.5, 0.1, -0.2), (0, 1, 0)):
        n = np.array(axis, float) / np.linalg.norm(axis)
        t = math.radians(_turn_for(tuple(n), (0.0, 0.0, 1.0)))
        u, v, _ = (np.array(c) for c in axis_frame(tuple(n)))
        x = math.cos(t) * u + math.sin(t) * v
        up = np.array((0, 0, 1.0)) - n[2] * n
        assert np.allclose(x, up / np.linalg.norm(up), atol=1e-9), axis


class Pair(Assembly):
    gap = 5.0

    def build(self):
        self.a = Plate()
        self.b = Plate().at((60 + type(self).gap) * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield apart(self.a, self.b, 4 * mm)


def test_apart_reads_the_nearest_distance():
    [c] = build(Pair(), STEEL).checks
    assert c.passed and "5mm apart" in c.message, c.message
    [c] = build(type("Near", (Pair,), {"gap": 3.0})(), STEEL).checks
    assert not c.passed and "3mm apart, under 4mm" in c.message, c.message


class Headset(Assembly):
    """A steerer through a head tube tilted 17deg off z, 2.6mm clear all round: neither comes off along an axis of
    the assembly; each comes off along the bore they share."""

    def build(self):
        a = math.radians(17)
        top, low = (150 * math.sin(a), 0, 150 * math.cos(a)), (-50 * math.sin(a), 0, -50 * math.cos(a))
        self.head = weld.tube((0 * mm, 0 * mm, 0 * mm), tuple(c * mm for c in top), od=38.1 * mm, wall=2.1 * mm)
        self.steerer = weld.tube(tuple(c * mm for c in low), tuple(1.4 * c * mm for c in top), od=28.575 * mm,
                                 wall=1.65 * mm)

    def checks(self):
        from aicad import build_order

        yield build_order(self)


def test_a_shaft_comes_out_of_a_tilted_bore_along_it():
    [c] = [c for c in build(Headset(), STEEL, deferred=True).checks if c.name.startswith("build_order")]
    assert c.passed, c.message


def test_a_copes_cutter_has_no_build_step_and_no_bom_row():
    from aicad.kernel.fab_bom import bom_build

    class Ordered(Sealed):
        vent = True

        def checks(self):
            from aicad import build_order

            yield build_order(self)

    r = build(Ordered(), STEEL, deferred=True)
    [c] = [c for c in r.checks if c.name.startswith("build_order")]
    assert c.passed and "ta_" not in c.message and "tb_" not in c.message, c.message
    names = {n for row in bom_build(r, STEEL).rows for n in row.used_on.split(", ") if n}
    assert names == {"a", "b", "t"}, names


# --- bent and ovalised tubes -------------------------------------------------------------------------------------

def _tee_at_end(bent: bool, oval=None):
    """A branch coped at its end onto a run along x: straight down z from 200mm, or bent: along -x from x 150 at z
    250, round a 50mm bend, then down z, its last leg the straight branch's line."""

    class Tee(Assembly):
        def build(self):
            self.run = weld.tube((-150 * mm, 0 * mm, 0 * mm), (150 * mm, 0 * mm, 0 * mm), od=2 * R * mm,
                                 wall=1.65 * mm)
            if bent:
                self.branch = weld.tube((150 * mm, 0 * mm, 250 * mm), (0 * mm, 0 * mm, 0 * mm),
                                        via=[(0 * mm, 0 * mm, 250 * mm)], bend=50 * mm, od=19.05 * mm,
                                        wall=0.889 * mm, oval=oval)
            else:
                self.branch = weld.tube((0 * mm, 0 * mm, 200 * mm), (0 * mm, 0 * mm, 0 * mm), od=19.05 * mm,
                                        wall=0.889 * mm, oval=oval)
            self.j = weld.cope(self.branch, onto=self.run)

        def checks(self):
            yield from weld.checks(self)

    return build(Tee(), STEEL)


def test_a_bent_tubes_end_is_coped_on_its_last_leg_as_a_straight_ones():
    from aicad.processes.tube.kernel.welds import cope_ends, weld_lengths

    straight, bent = _tee_at_end(False), _tee_at_end(True)
    for r in (straight, bent):
        assert joint(r).passed, joint(r).message
    ds = [cope_ends(r.built.children["branch"], [r.built.children["run"]]) for r in (straight, bent)]
    assert list(ds[0]) == list(ds[1]) == [1]  # the end, on the run
    a, b = ds[0][1], ds[1][1]
    assert weld_lengths(a)[0] == pytest.approx(weld_lengths(b)[0], abs=1e-6)
    assert (a["s"].max() - a["s"].min()) == pytest.approx(b["s"].max() - b["s"].min(), abs=1e-6)
    assert joint(straight).measured == joint(bent).measured  # the least dihedral, 90deg


def test_a_bent_tube_reads_its_bend_and_its_square_start():
    r = _tee_at_end(True)
    [d] = [d for d in r.diagnostics if d.code == "tube-stock" and d.path.endswith("branch")]
    assert "bent once at 50mm centreline radius" in d.message and "its start square, its end coped" in d.message
    spine = weld.tube_spine(r.built.children["branch"].part)
    assert r.built.children["branch"].part.length.value == pytest.approx(spine.length)


def test_an_ovalised_end_keeps_its_girth_and_its_template_unrolls_round_it():
    from aicad.processes.tube.kernel.welds import cope_ends, template

    oval = weld.Oval(14 * mm, length=20 * mm, blend=30 * mm, end="end")
    r = _tee_at_end(False, oval)
    assert joint(r).passed, joint(r).message
    part = r.built.children["branch"].part
    [(end, a, b, held, blend)] = part.ovals
    assert end == 1 and b == 7 and a > 19.05 / 2
    girth = math.pi * (3 * (a + b) - math.sqrt((3 * a + b) * (a + 3 * b)))
    assert girth == pytest.approx(math.pi * 19.05, rel=1e-9)
    data = cope_ends(r.built.children["branch"], [r.built.children["run"]])[1]
    pts = data["points"]
    assert np.allclose((pts[:, 0] / a) ** 2 + (pts[:, 1] / b) ** 2, 1)
    x, _ = template(1, data)
    assert x[-1] + (x[1] - x[0]) == pytest.approx(girth, rel=1e-4)
    [d] = [d for d in r.diagnostics if d.code == "tube-stock" and d.path.endswith("branch")]
    assert "its end ovalised" in d.message


def test_a_cope_onto_a_bent_runs_leg():
    class Tee(Assembly):
        def build(self):
            self.run = weld.tube((-150 * mm, 0 * mm, 100 * mm), (150 * mm, 0 * mm, 0 * mm),
                                 via=[(-50 * mm, 0 * mm, 0 * mm)], bend=80 * mm, od=2 * R * mm, wall=1.65 * mm)
            self.branch = weld.tube((80 * mm, 0 * mm, 0 * mm), (80 * mm, 0 * mm, 200 * mm), od=19.05 * mm,
                                    wall=0.889 * mm)
            self.j = weld.cope(self.branch, onto=self.run)

        def checks(self):
            yield from weld.checks(self)

    c = joint(build(Tee(), STEEL))
    straight = joint(run_at(90, beta=19.05 / (2 * R)))
    assert c.passed and c.measured == straight.measured == "90.0deg", c.message
    assert c.message.split("weld ")[2].split("mm")[0] == straight.message.split("weld ")[2].split("mm")[0]


def test_a_bent_tube_needs_a_bend_radius_wider_than_itself():
    from aicad.core.graph import ModelError

    with pytest.raises(ModelError, match="give bend="):
        weld.tube((0 * mm, 0 * mm, 0 * mm), (100 * mm, 0 * mm, 100 * mm), via=[(0 * mm, 0 * mm, 100 * mm)],
                  od=20 * mm, wall=1 * mm)
    with pytest.raises(ModelError, match="fold over"):
        weld.tube((0 * mm, 0 * mm, 0 * mm), (100 * mm, 0 * mm, 100 * mm), via=[(0 * mm, 0 * mm, 100 * mm)],
                  bend=8 * mm, od=20 * mm, wall=1 * mm)
    with pytest.raises(ModelError, match="squashes"):
        weld.tube((0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, 100 * mm), od=20 * mm, wall=1 * mm,
                  oval=weld.Oval(25 * mm, length=10 * mm, blend=10 * mm))
