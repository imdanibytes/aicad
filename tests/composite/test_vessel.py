"""A wound vessel's sections built (the COPV): the liner's cavity holds what `capacity()` says, the plies stand apart
from the liner and each other, the helical plies thicken toward the openings; a `wound` part cut across its fibres is
`wound-cut`, and a revolved spline is turned (`turn-off-axis` reads it about its axis); refusals at the line."""
import math

import pytest

from aicad import Assembly, Datum, Holes, Part, Revolve, build, mm, no_interference
from aicad.kernel.faces import volume
from aicad.kits import composite
from aicad.kits.composite import CompositeError
from aicad.profile import Profile

DOME = composite.Dome.isotensoid(40 * mm, 10 * mm)
V = composite.Vessel(DOME, 60 * mm, liner=composite.Liner(composite.AL6061_T6, 2 * mm, neck=12 * mm, boss=6 * mm),
                     helical=composite.Plies(composite.T700_EPOXY, 2, 0.5 * mm),
                     hoop=composite.Plies(composite.T700_EPOXY, 3, 0.4 * mm),
                     cover=composite.Plies(composite.EGLASS_EPOXY, 1, 0.4 * mm), band=6 * mm)


class Liner(Part):
    process = "turn"
    material = "aluminium_6061"

    def build(self):
        self.axial = Datum.axial("+z")
        self.body = Revolve(V.liner_section().on(self.axial))
        self.cavity = Revolve(V.cavity_section().on(self.axial), cut=True)


class Cavity(Part):  # the cavity alone, to measure
    def build(self):
        self.axial = Datum.axial("+z")
        self.body = Revolve(V.cavity_section().on(self.axial))


class Plies(Part):
    process = "wound"
    material = "carbon_epoxy"
    section = "helical_section"

    def build(self):
        self.axial = Datum.axial("+z")
        self.body = Revolve(getattr(V, self.section)().on(self.axial))


class Hoop(Plies):
    section = "hoop_section"


class Cover(Plies):
    section = "cover_section"


class Drilled(Hoop):  # a hole through the hoop plies: it severs their fibres
    def build(self):
        super().build()
        self.side = Datum.frame(at=(60 * mm, 0 * mm, 30 * mm), normal="+x")
        self.hole = Holes(5 * mm, depth=30 * mm).through(self.side)


class Vessel(Assembly):
    def build(self):
        self.liner = Liner()
        self.helical = Plies()
        self.hoop = Hoop()
        self.cover = Cover()

    def checks(self):
        yield no_interference(self.liner, self.helical)
        yield no_interference(self.helical, self.hoop)
        yield no_interference(self.hoop, self.cover)


@pytest.fixture(scope="module")
def built():
    return build(Vessel(), Profile())


def test_the_plies_stand_apart_and_nothing_is_cut_across_them(built):
    assert built.built is not None
    assert all(c.passed for c in built.checks), [c.message for c in built.checks if not c.passed]
    codes = {d.code for d in built.diagnostics}
    assert "wound-cut" not in codes and "turn-off-axis" not in codes  # revolved splines are turned and wound


def test_the_cavity_holds_its_capacity():
    r = build(Cavity(), Profile())
    assert volume(r.built.local_body.shape) == pytest.approx(V.capacity(), rel=2e-3)


def test_the_helical_plies_thicken_toward_the_opening():
    assert V.helical_t(40) == pytest.approx(1.0)
    assert V.helical_t(20) > V.helical_t(30) > V.helical_t(40)
    assert V.helical_t(10) == V.helical_t(16)  # held one band width out from the opening
    assert V.angle() == pytest.approx(math.asin(10 / 40))


def test_a_hole_through_the_plies_is_wound_cut():
    found = [d for d in build(Drilled(), Profile()).diagnostics if d.code == "wound-cut"]
    assert len(found) == 1 and "severs their fibres" in found[0].message and found[0].level == "warning"


def test_refusals():
    liner = composite.Liner(composite.AL6061_T6, 2 * mm)
    helical = composite.Plies(composite.T700_EPOXY, 2, 0.5 * mm)
    with pytest.raises(CompositeError, match="band"):
        composite.Vessel(DOME, 60 * mm, liner=liner, helical=helical, band=40 * mm)
    with pytest.raises(CompositeError, match="step back"):
        composite.Vessel(DOME, 10 * mm, liner=liner, helical=helical,
                         hoop=composite.Plies(composite.T700_EPOXY, 8, 0.4 * mm))
    with pytest.raises(CompositeError, match="takes a composite.Dome"):
        composite.Vessel("dome", 60 * mm, liner=liner, helical=helical)
    with pytest.raises(CompositeError, match="whole number"):
        composite.Plies(composite.T700_EPOXY, 0, 0.5 * mm)
    with pytest.raises(CompositeError, match="0.05 to 3mm"):
        composite.Plies(composite.T700_EPOXY, 2, 5 * mm)
    with pytest.raises(CompositeError, match="folds"):
        knee = [(40, 0), (38, 8), (30, 14), (17, 16), (13, 19), (11, 26)]  # a hollow under a neck's fillet
        composite.Vessel(composite.Dome.through([(r * mm, z * mm) for r, z in knee]), 60 * mm, liner=liner,
                         helical=composite.Plies(composite.T700_EPOXY, 6, 2 * mm), band=2 * mm)


def test_a_hollow_in_the_dome_bridges():
    knee = [(40, 0), (38, 8), (30, 14), (17, 16), (13, 19), (11, 26)]
    v = composite.Vessel(composite.Dome.through([(r * mm, z * mm) for r, z in knee]), 60 * mm,
                         liner=composite.Liner(composite.AL6061_T6, 2 * mm),
                         helical=composite.Plies(composite.T700_EPOXY, 1, 0.2 * mm), band=2 * mm)
    least, at = composite.bridging(v)
    assert least < 0 and 12 < at < 20  # the fibres span the hollow under the knee
    assert composite.bridging(V)[0] > 0  # an isotensoid has none


class Wound(Vessel):
    def build(self):
        super().build()
        self.on_liner = composite.wound(self.helical, onto=self.liner)
        self.on_helical = composite.wound(self.hoop, onto=self.helical)


def test_wound_plies_are_joined_for_good():
    from aicad.kernel.build_order import _made_up
    from aicad.kits import joins

    w = Wound()
    build(w, Profile())
    assert [(j.a.name, j.b.name) for j in joins(w) if j.for_good] == [("helical", "liner"), ("hoop", "helical")]
    assert _made_up(w, ["helical", "liner"]) == "wound and cured as one"
    with pytest.raises(Exception, match="belongs in an Assembly"):
        composite.wound(Plies(), onto=Liner())


def test_a_cover_stepped_past_the_cylinders_middle_is_refused():
    """The cover begins one drop in from the hoop's last ply: a cylinder with nothing left between its ends is refused
    where the Vessel is made, not in the section (#127)."""
    one = composite.Plies(composite.T700_EPOXY, 1, 0.5 * mm)

    def vessel(length):
        return composite.Vessel(DOME, length * mm, liner=V.liner, helical=one, hoop=one, cover=one, drop=10 * mm)

    with pytest.raises(CompositeError, match="a cylinder over 60mm"):
        vessel(60)
    shells = vessel(61).cover_section(), vessel(61).hoop_section()
    assert all(shells)


def test_two_ends_and_hoop_plies_over_them():
    """The aft end's own dome, hoop plies wound onto both, a wall even to a radius: the sections stand apart."""
    aft = composite.Dome.isotensoid(40 * mm, 14 * mm)
    hoop = composite.Plies(composite.T700_EPOXY, 3, 0.4 * mm, reach=(8 * mm, 5 * mm))
    v = composite.Vessel(DOME, 60 * mm, aft=aft, liner=composite.Liner(composite.AL6061_T6, 2 * mm, even_to=30 * mm),
                         helical=composite.Plies(composite.T700_EPOXY, 2, 0.5 * mm), hoop=hoop, band=5 * mm)
    assert v.span("hoop") == (-8, 65) and v.span("hoop", 1) == (-6, 63)
    assert v.wall(35) == 2 and v.wall(20) > 2
    assert v.angle(dome=aft) > v.angle()

    class Helical(Part):
        def build(self):
            self.axial = Datum.axial("+z")
            self.body = Revolve(v.helical_section().on(self.axial))

    class Round(Part):
        def build(self):
            self.axial = Datum.axial("+z")
            self.body = Revolve(v.hoop_section().on(self.axial))

    class Two(Assembly):
        def build(self):
            self.helical, self.hoop = Helical(), Round()

        def checks(self):
            yield no_interference(self.helical, self.hoop)

    r = build(Two(), Profile())
    assert all(c.passed for c in r.checks) and r.checks


def test_hoop_plies_taper_along_a_dome_that_falls_away_faster():
    """The steps' taper follows the dome: a straight line from the last ply's end to the first's would cut through it."""
    v = composite.Vessel(DOME, 60 * mm, liner=V.liner, helical=composite.Plies(composite.T700_EPOXY, 1, 0.5 * mm),
                         hoop=composite.Plies(composite.T700_EPOXY, 6, 0.2 * mm, reach=(12 * mm, 12 * mm)), band=6 * mm)

    class Round(Part):
        def build(self):
            self.axial = Datum.axial("+z")
            self.body = Revolve(v.hoop_section().on(self.axial))

    r = build(Round(), Profile())
    assert not [d for d in r.diagnostics if d.level == "error"]
    assert composite.Vessel(DOME, 60 * mm, liner=V.liner, helical=V.helical, hoop=V.hoop, drop=0 * mm).hoop_section()
    r_in = v.hoop_r()[0]
    assert volume(r.built.local_body.shape) == pytest.approx(2 * math.pi * (r_in + 0.6) * 1.2 * 72, rel=0.05)


def test_a_reach_past_what_lies_under_it_is_refused():
    def vessel(hoop, cover):
        ply = composite.T700_EPOXY
        return composite.Vessel(DOME, 60 * mm, liner=V.liner, helical=composite.Plies(ply, 1, 0.5 * mm),
                                hoop=composite.Plies(ply, 1, 0.5 * mm, reach=(hoop * mm, hoop * mm)),
                                cover=composite.Plies(ply, 1, 0.5 * mm, reach=(cover * mm, cover * mm)))

    vessel(6, 4)
    for hoop, cover, said in ((40, 4, "past what lies under them"), (6, 6, "past what lies under them"),
                              (-31, -33, "nothing to cover")):
        with pytest.raises(CompositeError, match=said):
            vessel(hoop, cover)
