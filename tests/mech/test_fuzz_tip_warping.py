"""R3 Task 6: tip_ok's warping band (`kernel.tip._warping`, `_member_band`) never raises a member's stiff-end
compliance, wherever its joints and entries lie and whatever its section. `ci` by default,
`--hypothesis-profile=fuzz` for the long run."""
from types import SimpleNamespace

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from aicad import mm
from aicad.kits.structure.kernel.plate_measured import PlateAttachment
from aicad.kits.structure.kernel.stiffness_loops import _member_band, _warping
from aicad.kits.cnc import EXTRUSIONS, Extrusion
from aicad.kits.structure import member_bands as mb

E, G = 69000.0, 26000.0
KINDS = st.sampled_from(["rail", "screws", "point", "joint"])
PATTERNS = st.sampled_from(["spread", "line", "single"])


def _member(length):
    return SimpleNamespace(start=0.0, length=length, axis=np.array((1.0, 0.0, 0.0)), e=E, g=G)


def _points(draw_xs, length):
    return [np.array((x * length, 0.0, 0.0)) for x in draw_xs]


@given(st.floats(50.0, 2000.0), st.floats(1.0, 1e7), st.floats(1e-3, 1e12), st.floats(1.0, 300.0),
       st.lists(st.tuples(st.floats(0.0, 1.0), PATTERNS), max_size=4),
       st.lists(st.tuples(st.floats(0.0, 1.0), KINDS), max_size=5))
def test_warping_never_raises_the_stiff_end(length, j, cw, depth, joints, entries):
    m = _member(length)
    js = [(p, pat) for p, (_, pat) in zip(_points([x for x, _ in joints], length), joints)]
    at = [(p, PlateAttachment(k)) for p, (_, k) in zip(_points([x for x, _ in entries], length), entries)]
    band = _warping(m, j, cw, depth, js, at)
    if band is not None:
        assert 0 < band.torsion[0] <= 1.0 and band.torsion[1] == 1.0
        assert mb.thin_walled(j, cw, depth)


@given(st.sampled_from(sorted(EXTRUSIONS)), st.floats(100.0, 1500.0),
       st.lists(st.tuples(st.floats(0.0, 1.0), PATTERNS), max_size=4),
       st.lists(st.tuples(st.floats(0.0, 1.0), KINDS), max_size=5))
def test_a_catalogue_members_stiff_end_is_at_most_its_fixtures(name, length, joints, entries):
    """Its band with any joints is its band with none at the soft end, and at most it at the stiff end."""
    m = _member(length)
    beam = SimpleNamespace(part=Extrusion(name, length=length * mm))
    js = [(p, pat) for p, (_, pat) in zip(_points([x for x, _ in joints], length), joints)]
    at = [(p, PlateAttachment(k)) for p, (_, k) in zip(_points([x for x, _ in entries], length), entries)]
    band, _ = _member_band(m, beam, js, at)
    bare, _ = _member_band(m, beam, (), ())
    assert band.torsion[1] == bare.torsion[1] and band.torsion[0] <= bare.torsion[0]
