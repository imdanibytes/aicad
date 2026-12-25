"""R3 Task 6 (spec §2): where tip_ok's loop gives a member Vlasov's warping band (`kernel.tip._warping`): an open
thin-walled member whose ends are both joined to the loop by a spread screw group within its section's depth of its
end faces, the torque's form read from where the tip's load comes into it (a carriage, its rail, a drive, the tip;
never a screw group to another part). A member here is a 500mm stand-in on x (its start, length, axis, E and G, what
`_warping` reads of a `kernel.members.PathMember`); the 2020 is a catalogue `Extrusion` on it (`_member_band`). The router's
own X bed: tests/examples/test_router.py."""
from types import SimpleNamespace

import numpy as np
import pytest

from aicad import mm
from aicad.kits.structure.kernel.plate_measured import PlateAttachment
from aicad.kits.structure.kernel.stiffness_loops import _member_band, _warping
from aicad.kits.cnc import Extrusion
from aicad.kits.cnc import frame_data as fd
from aicad.kits.structure import member_bands as mb

E, G = 69000.0, 26000.0
U = (6.063e5, 1.787e9, 120.0)  # the X bed U: J, C_w, its depth
L = 500.0
RAIL, JOINT = PlateAttachment("rail"), PlateAttachment("joint")


def _member(length=L):
    return SimpleNamespace(start=0.0, length=length, axis=np.array((1.0, 0.0, 0.0)), e=E, g=G)


def _p(x):
    return np.array((x, 0.0, 0.0))


def _ends(at=(0.0, L), pattern="spread"):
    return [(_p(x), pattern) for x in at]


def test_spread_groups_within_its_depth_of_each_end_get_the_credit():
    band = _warping(_member(), *U, _ends((60.0, L - 100.0)), [(_p(L / 2), RAIL)])
    assert band is not None and band.torsion == (pytest.approx(mb.vlasov(*U[:2], E, G, L, "mid-span")), 1.0)
    assert band.torsion[0] == pytest.approx(0.372, abs=1.5e-3)  # the study's 500mm, mid-span


@pytest.mark.parametrize("ends", [(0.0, L - 121.0), (121.0, L), (0.0,)], ids=["right too far in", "left too far in",
                                                                           "one end only"])
def test_a_group_further_in_than_its_depth_denies_it(ends):
    assert _warping(_member(), *U, _ends(ends), [(_p(L / 2), RAIL)]) is None


def test_a_line_or_single_pattern_at_an_end_denies_it():
    joints = [(_p(0.0), "spread"), (_p(L), "line")]
    assert _warping(_member(), *U, joints, [(_p(L / 2), RAIL)]) is None


def test_the_entry_sets_mid_span_or_end():
    """Mid-span where an entry lies in the middle half, else the end form (less credit, kL/2); a screw group to another
    part mid-span is where the load passes on, not where it enters, unless the member has no other entry."""
    def form(attach):
        band = _warping(_member(), *U, _ends(), attach)
        return {round(mb.vlasov(*U[:2], E, G, L, f), 9): f for f in ("mid-span", "end")}[round(band.torsion[0], 9)]

    assert form([(_p(250.0), RAIL)]) == "mid-span"
    assert form([(_p(130.0), RAIL), (_p(370.0), RAIL)]) == "mid-span"  # 130 is inside the middle half's 125
    assert form([(_p(121.0), RAIL), (_p(379.0), RAIL)]) == "end"
    assert form([(_p(121.0), RAIL), (_p(250.0), JOINT)]) == "end"  # the joint passes the load on
    assert form([(_p(250.0), JOINT)]) == "mid-span"  # with no other entry, its interior screw groups
    assert form([]) == "end"  # nothing between the end zones: the torque enters at an end


def test_a_closed_section_gets_none_whatever_its_joints():
    assert _warping(_member(), 9890.0, 770.0, 20.0, _ends(), [(_p(L / 2), RAIL)]) is None


def test_a_2020_member_takes_its_fixtures_band_times_vlasov():
    """A catalogue HFS5-2020 (C_w/(J·d²) 0.25): its band ±7% on the solved J, its stiff end times Vlasov's."""
    beam = SimpleNamespace(part=Extrusion("HFS5-2020", length=L * mm))
    band, why = _member_band(_member(), beam, _ends(), [(_p(L / 2), RAIL)])
    j, cw, _ = fd.SOLVED["HFS5-2020"]
    f = mb.vlasov(j, cw, E, G, L, "mid-span")
    assert why == "" and 0 < f < 1 and band.torsion == pytest.approx(((1 - mb.IT_FIXTURE) * f, 1 + mb.IT_FIXTURE))
    assert band.short.startswith("It solved ±7%, warping x") and "Vlasov's" in band.model
    alone, _ = _member_band(_member(), beam, _ends((0.0,)), [(_p(L / 2), RAIL)])  # one end free to warp
    assert alone.torsion == pytest.approx((1 - mb.IT_FIXTURE, 1 + mb.IT_FIXTURE))
    cells, _ = _member_band(_member(), SimpleNamespace(part=Extrusion("HFS5-2040", length=L * mm)), _ends(),
                            [(_p(L / 2), RAIL)])  # closed joint cells: not thin-walled
    assert cells.torsion[0] == 1.0 and "Vlasov" not in cells.model
