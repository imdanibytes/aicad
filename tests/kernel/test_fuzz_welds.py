"""Fuzz the weld kit's cope (the bicycle frame): for a random branch meeting a random run at a random angle and offset,
the analytic cope line (`kernel.welds.cope_ends`) lies on both tubes' outsides; the built tube's coped end reaches as
far back as the analytic line says (its span along its axis, within 0.02mm); a centred joint's smallest dihedral
angle is the angle between the axes; and the template's depth is the line's own. `ci` profile in the suite;
`--hypothesis-profile=fuzz` for more."""
import math

import numpy as np
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad import Assembly, build, mm
from aicad.processes.tube.kernel.tube_lints import span
from aicad.processes.tube.kernel.welds import cope_ends, dihedrals, template
from aicad.kits import weld
from aicad.profile import Profile

STEEL = Profile(process="none", material="steel_4130")
R = 15.875  # a 1-1/4in run


def tee(angle: float, beta: float, offset: float):
    a = math.radians(angle)

    class Tee(Assembly):
        def build(self):
            self.run = weld.tube((-200 * mm, 0 * mm, 0 * mm), (200 * mm, 0 * mm, 0 * mm), od=2 * R * mm,
                                 wall=0.889 * mm)
            self.branch = weld.tube((0 * mm, offset * mm, 0 * mm),
                                    (200 * math.cos(a) * mm, offset * mm, 200 * math.sin(a) * mm),
                                    od=2 * R * beta * mm, wall=0.711 * mm)
            self.j = weld.cope(self.branch, onto=self.run)

    return build(Tee(), STEEL)


@given(angle=st.floats(35, 90), beta=st.floats(0.3, 0.95), off=st.floats(-0.6, 0.6))
def test_the_cope_line_lies_on_both_tubes_and_matches_the_built_end(angle, beta, off):
    rb = R * beta
    offset = off * (R - rb)  # the branch's side stays inside the run's outside
    r = tee(angle, beta, offset)
    assume(not [d for d in r.diagnostics if d.level == "error"])
    branch, run = r.built.children["branch"], r.built.children["run"]
    data = cope_ends(branch, [run])[0]
    p, d, _ = data["axes"][0]
    q = data["points"] - p
    off_axis = np.linalg.norm(q - np.outer(q @ d, d), axis=1)
    assert np.allclose(off_axis, R + weld.FIT, atol=1e-6)  # on the run's (fit-up) outside
    assert np.allclose(np.hypot(data["points"][:, 0], data["points"][:, 1]), rb, atol=1e-9)
    z0, _ = span(branch.local_body.shape)
    assert abs(z0 - data["s"].min()) < 0.02, (z0, data["s"].min())
    _, depth = template(0, data)
    assert abs(depth.max() - (data["s"].max() - data["s"].min())) < 1e-9 and depth.min() == 0
    if abs(offset) < 1e-9:
        psi = dihedrals(0, data)
        assert abs(np.nanmin(psi) - angle) < 0.5, (np.nanmin(psi), angle)


@given(angle=st.floats(35, 90), beta=st.floats(0.3, 0.95))
def test_a_centred_joints_least_dihedral_is_the_angle_between_its_axes(angle, beta):
    r = tee(angle, beta, 0.0)
    data = cope_ends(r.built.children["branch"], [r.built.children["run"]])[0]
    assert abs(np.nanmin(dihedrals(0, data)) - angle) < 0.5
