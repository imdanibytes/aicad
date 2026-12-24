"""A cable's body (W1 spec §5): a circle of its od swept along each piece of its path on its own, its volume checked
(OCCT-049); it weighs its g/m; seen inside an open-channel drag chain that weighs what R1's envelope did; a chain and
the cable it carries never interfere; a cable joins nothing in `holds`."""
import math

import pytest

from aicad import Assembly, Box, Datum, Length, Part, build, evaluate, mm, no_interference
from aicad.kernel.faces import bounds, volume
from aicad.kernel.mass import MassReader
from aicad.kits.wiring import Cable
from aicad.kits.cnc import DragChain
from aicad.kits.cnc.chains import PA_DENSITY
from aicad.profile import Profile


class Stub(Part):
    """A small block with a frame port `end` at its origin, n along `n`."""

    process = "none"
    material = "aluminium_6061"
    n = "+x"

    def build(self):
        self.body = Box(4 * mm, 4 * mm, 4 * mm).at(-6 * mm, 0 * mm, -2 * mm)
        self.end_frame = Datum.frame(normal=self.n)
        self.port("end", self.end_frame)


class InChain(Assembly):
    """A cable whose free spans have no length: its ends at the chain's brackets, along its runs: all of it inside
    the chain, so a render shows it only through the chain's open side."""

    chain_kind = DragChain

    def build(self):
        self.chain = self.chain_kind("IGUS_08_20_R38", stroke=300 * mm)
        self.a = Stub().at(0 * mm, 0 * mm, 85.65 * mm)  # the moving bracket, built mid-stroke
        self.b = Stub().at(0 * mm, 0 * mm, 9.65 * mm)  # the fixed bracket
        self.cable = Cable("CF10_4X05C", ends=(self.a.end, self.b.end), via=[self.chain])

    def checks(self):
        yield no_interference(self.chain, self.cable)


class Tight(Assembly):
    """A cable from one stub to another `gap` beside it, facing back: a U-turn at R27.5 (5·5.5mm) needs 55mm, so at
    40mm the span can't turn and is drawn as its chord."""

    gap: Length = 40 * mm

    def build(self):
        self.a = Stub()
        self.b = type("Back", (Stub,), {"n": "-x"})().at(0 * mm, self.gap, 0 * mm)
        self.cable = Cable("CF9_4X05", ends=(self.a.end, self.b.end))


def test_a_span_that_cant_turn_is_drawn_whole_along_its_chord():
    """OCCT-049's guard: a span that can't turn is drawn as its chord, each piece swept on its own, so the body is
    whole (this cable is that one chord; a chord kinked between arcs is `test_fuzz_body`'s kinked path)."""
    from aicad.kits.wiring.kernel.solve import solve_cable

    part = Tight()
    built = evaluate(part)
    solved = solve_cable(built, part.cable)
    assert solved.free[0].span is None and solved.free[0].length == pytest.approx(40)
    body = built.children["cable"].shape
    assert volume(body) == pytest.approx(math.pi * 2.75 ** 2 * 40, rel=0.01)


def test_the_guard_sweeps_occt_049s_own_kinked_path_whole():
    """W1 fix batch 4 (the final review's I3 (b): the test above sweeps one straight chord, which one pipe along the
    whole path sweeps whole too): OCCT-049's own trigger, two 100mm lines meeting at 90deg at r 3.5, through
    `cable_shape`: two pipes, one per piece, and the volume of both (πr²·200 within 1%), where one pipe along the
    joined path stops at the kink, half of it."""
    from types import SimpleNamespace

    from aicad.kits.wiring.kernel.solve import Free, SolvedCable, cable_shape
    from aicad.kits.wiring.path import PathLine, Way

    spine = ((0.0, 0.0, 0.0), (100.0, 0.0, 0.0), (100.0, 100.0, 0.0))
    pieces = tuple(PathLine(a, b) for a, b in zip(spine, spine[1:]))
    cable = SimpleNamespace(spec=SimpleNamespace(od=7 * mm), path="spine", source=None)
    free = Free(0, "a", "b", ("port", None), ("port", None), Way(spine[0], (1.0, 0.0, 0.0)),
                Way(spine[-1], (0.0, 1.0, 0.0)), 35.0, False, None, pieces)
    shape, _, pipes = cable_shape(SolvedCable(cable, (free,)))
    assert len(pipes) == 2
    assert volume(shape) == pytest.approx(math.pi * 3.5 ** 2 * 200, rel=0.01)


def test_a_short_sweep_is_refused_naming_the_cable(monkeypatch):
    """The guard's check: a piece's pipe more than 1% short of πr²·its length is `bad-cable` (never a silent stub)."""
    from aicad.kits.wiring.kernel import solve as cables
    from aicad.kits.wiring.path import PathLine

    real = cables._pipe
    monkeypatch.setattr(cables, "_pipe", lambda piece, r: real(PathLine(piece.start, tuple(
        (a + b) / 2 for a, b in zip(piece.start, piece.end))) if isinstance(piece, PathLine) else piece, r))
    result = build(Tight())
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "bad-cable" and "OpenCascade swept tight.cable's span0 short (50% of its volume, OCCT-049)" \
        in error.message, error.message


def test_a_cable_weighs_its_g_per_m_and_one_with_none_nothing():
    """Spec §1: its body weighs its g/m (CF9 4x0,5: 36g/m); a cable with no published weight has no mass."""
    from aicad.kits.wiring.kernel.solve import solve_cable

    part = Tight(gap=100 * mm)
    built = evaluate(part)
    length = solve_cable(built, part.cable).free_length
    assert MassReader(built, Profile())(part.cable) == pytest.approx(36 * length / 1000, rel=1e-6)
    lapp = Cable("LAPP_SERVO_FD796CP_4G15", ends=(part.a.end, part.b.end))
    assert lapp.own_density(lapp.material).value == 0.0


def test_the_open_channel_weighs_r1s_envelope_and_keeps_its_outside():
    """Spec §5: R1's numbers don't move: 0.61kg/m on an 08.20, its bounds, one solid."""
    chain = DragChain("IGUS_08_20_R38", stroke=300 * mm)
    built = evaluate(chain)
    s = chain.spec
    envelope = (chain.length.value - math.pi * 38 - 0.02) * 28.2 * 19.3 + math.pi * 38 * 19.3 * 28.2
    assert MassReader(built, Profile())(chain) == pytest.approx(PA_DENSITY * envelope / 1000, rel=1e-6)
    assert MassReader(built, Profile())(chain) / chain.length.value == pytest.approx(0.6095, abs=1e-4)  # kg/m
    assert bounds(built.shape) == pytest.approx((0.01, -14.1, 0.0, chain.bend(0 * mm).value + 47.65, 14.1, 95.3),
                                                abs=1e-6)
    assert len(built.solids()) == 1 and volume(built.shape) < 0.5 * envelope  # open: its inside is no keep-out
    assert s.inner_w.value == 20 and s.inner_h.value == 15


def test_a_cable_shows_inside_its_open_chain():
    """Spec §5, §10: the top view of a cable that lies wholly inside its chain shows it (the highlight changes the
    picture); inside R1's solid envelope it did not."""
    from aicad.actions import _render

    def picture(part, highlight):
        return _render(build(part), {"views": ["top"], "size": [160, 120], "highlight": highlight, "labels": False,
                                     "section": None, "print_pose": False, "part": None})["views"][0]["png"]

    assert picture(InChain(), ["in_chain.cable"]) != picture(InChain(), None)

    class Solid(DragChain):
        """R1's envelope, for the comparison: its runs and ring solid."""

        def build(self):
            from aicad import Cylinder, Extrude, Holes, Sketch

            s = self.spec
            r, h, w = s.r.value * mm, s.outer_h.value * mm, s.outer_w.value * mm
            q, gap = self.position, 0.01 * mm
            b = self.bend(q)
            mid = h / 2 + r
            self.ring = Cylinder(r + h / 2, w).at(b, -w / 2, mid, axis="+y")
            self.ring_frame = Datum.frame(at=(b, w / 2, mid), normal="+y")
            self.inner = Holes(2 * r - h).through(self.ring_frame)
            self.half_frame = Datum.frame(at=(b - (r + h), 0 * mm, 2 * r + 3 * h / 2), normal="+z")
            self.half = Extrude(Sketch.rect(2 * (r + h), 2 * w).on(self.half_frame), 2 * r + 2 * h, cut=True)
            self.lower = Box(b - gap, w, h).at((b + gap) / 2, 0 * mm, 0 * mm)
            self.upper = Box(b - q - gap, w, h).at((b + q + gap) / 2, 0 * mm, 2 * r)
            self.fixed_frame = Datum.frame(at=(0 * mm, 0 * mm, h / 2), normal="-x")
            self.moving_frame = Datum.frame(at=(q, 0 * mm, 2 * r + h / 2), normal="-x")
            self.port("fixed", self.fixed_frame, hardware=s)
            self.port("moving", self.moving_frame)

    hidden = type("Hidden", (InChain,), {"chain_kind": Solid})
    assert picture(hidden(), ["hidden.cable"]) == picture(hidden(), None)


def test_a_chain_and_its_cable_never_interfere_by_design():
    [check] = build(InChain()).checks
    assert check.passed and "in_chain.chain carries in_chain.cable: their fit is cables_ok's slot and width" in \
        check.message, check.message


def test_a_cable_joins_nothing_in_holds():
    """Spec §4: its end cap on a port's face would read as a contact in compression; it is left out of the finder."""
    from aicad.kernel.connections import Graph
    from aicad.kernel.units import view

    part = Tight(gap=100 * mm)
    graph = Graph(view(evaluate(part)))
    assert set(graph.kids) == {"a", "b"}
