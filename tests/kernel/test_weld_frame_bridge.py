"""The weld kit's frame checks that the truss bridge added (`weld.Weight`, `weld.Buckling`, `weld.Deflection`,
`weld.Frequency`), and EN 10210-2's structural sizes in the tube-stock lint, each against a hand calculation."""
import math

import pytest

from aicad import Assembly, Hz, N, mm
from aicad.kits.weld import tube_rules
from aicad.core.graph import ModelError
from aicad.kits import weld
from aicad.kits.mech.stands import buckling
from aicad.core.surroundings import STANDARD_GRAVITY
from aicad.kits.weld.weld_frame import _own_weight, tube_frame
from aicad.profile import Profile, using

S355 = Profile(process="none", material="steel_s355")
E = 210000.0
RUN, POST, H = (219.1, 10.0), (114.3, 6.3), 3000.0


def _p(x, y, z):
    return (x * mm, y * mm, z * mm)


class Portal(Assembly):
    """A post standing between a base run and a top run, both along x, coped onto both."""

    def build(self):
        self.base = weld.tube(_p(-300, 0, 0), _p(300, 0, 0), od=RUN[0] * mm, wall=RUN[1] * mm)
        self.top = weld.tube(_p(-300, 0, H), _p(300, 0, H), od=RUN[0] * mm, wall=RUN[1] * mm)
        self.post = weld.tube(_p(0, 0, 0), _p(0, 0, H), od=POST[0] * mm, wall=POST[1] * mm)
        self.foot = weld.cope(self.post, onto=self.base, beads=False)
        self.head = weld.cope(self.post, onto=self.top, beads=False)


def _portal():
    a = Portal()
    a.record()
    return a


def _section(od, wall):
    d = od - 2 * wall
    return math.pi / 4 * (od ** 2 - d ** 2), math.pi / 64 * (od ** 4 - d ** 4)


def _run(p, **over):
    a = _portal()
    holds = [weld.Hold(_p(-300, 0, 0), fix="all"), weld.Hold(_p(300, 0, 0), fix="all"),
             weld.Hold(_p(-300, 0, H), fix="xy"), weld.Hold(_p(300, 0, H), fix="xy")]
    args = {"holds": holds, "cases": {"press": [weld.FrameLoad(_p(0, 0, H), (0 * N, 0 * N, -p * N))]},
            "buckling": weld.Buckling(curve="a", gamma_m1=1.1)}
    args.update(over)
    with using(S355):
        return a, weld.frame_checks(a, **args)


def test_a_post_buckles_over_its_length_between_welds():
    """The post carries the load down from the top run (held only across): N = P, over its 3000mm between the
    two welds, against chi A f_y / 1.1 on curve a."""
    _, (_yld, buck) = _run(300e3)
    a, i = _section(*POST)
    nb = buckling(a, i, H, 355.0, E, "a", 1.1)[0]
    assert buck.ok and buck.measured.value == pytest.approx(300e3, rel=1e-3)
    assert f"{nb / 1000:.3g}kN" in buck.expected and "3000mm" in buck.note and "post" in buck.note
    _, (_, over) = _run(1.05 * nb)
    assert not over.ok and "post buckles" in over.fix


def test_a_tube_in_tension_is_not_read_for_buckling():
    _, (_, buck) = _run(-300e3)
    assert buck.ok and buck.expected == "information" and "no tube" in buck.note


def test_own_weight_is_each_stretch_halved_onto_its_nodes():
    a = _portal()
    with using(S355):
        tf = tube_frame(a)
        shares = _own_weight(tf, 1.35, None)
    total = sum(_section(*RUN)[0] * 600 for _ in range(2)) + _section(*POST)[0] * H
    assert sum(shares.values()) == pytest.approx(total * 7.85e-6 * STANDARD_GRAVITY * 1.35, rel=1e-9)


def test_weight_counts_in_a_case():
    """The post's own weight and the top run's reach its foot: the post's compression is the load plus the top's
    weight plus (at its foot) its own."""
    _, (_, buck) = _run(100e3, cases={"press": [weld.Weight(), weld.FrameLoad(_p(0, 0, H), (0 * N, 0 * N, -100e3 * N))]})
    _, (_, plain) = _run(100e3)
    assert buck.measured.value > plain.measured.value


def test_deflection_and_frequency_of_a_cantilever():
    """A branch straight out sideways from a run held all round, a weight W at its tip: it sags u (the deflection
    check reads it), and Rayleigh's quotient on one mass is sqrt(g / u) / 2 pi."""
    a = _portal()
    tip = _p(0, 0, H)
    w = 2000.0
    with using(S355):
        out = weld.frame_checks(a, holds=[weld.Hold(_p(-300, 0, 0), fix="all"), weld.Hold(_p(300, 0, 0), fix="all")],
                                cases={"weigh": [weld.FrameLoad(tip, (w * N, 0 * N, -w * N))]},
                                deflection=[weld.Deflection("weigh", at=tip, along=(0, 0, -1), limit=50 * mm)],
                                frequency=[weld.Frequency("weigh", floor=1 * Hz)])
    _, sag, freq = out
    assert sag.ok and sag.measured.dim == "length" and sag.measured.value > 0
    # the top run's own node at the tip carries the load: its downward motion is the sag
    assert freq.measured.value == pytest.approx(math.sqrt(STANDARD_GRAVITY * 1000 / sag.measured.value) / (2 * math.pi),
                                                rel=1e-6)
    assert freq.ok and ">= 1Hz" in freq.expected


@pytest.mark.parametrize("over, words", [
    ({"buckling": weld.Buckling(curve="z")}, "buckling= is a weld.Buckling"),
    ({"deflection": [weld.Deflection("nope", at=_p(0, 0, H))]}, "deflection= takes"),
    ({"frequency": [weld.Frequency("nope")]}, "frequency= takes"),
    ({"cases": {"press": [weld.Weight(), weld.Weight()]}}, "at most one weld.Weight"),
])
def test_refusals(over, words):
    with pytest.raises(ModelError) as e:
        _run(1e3, **over)
    assert words in str(e.value) and e.value.code == "bad-check-args"


def test_en_10210_sizes_are_listed():
    assert tube_rules.structural_for(219.1, 10.0) == (219.1, 10.0)
    assert tube_rules.structural_for(114.3, 6.3) == (114.3, 6.3)
    assert tube_rules.structural_for(114.3, 7.0) is None and tube_rules.structural_for(100.0, 5.0) is None
