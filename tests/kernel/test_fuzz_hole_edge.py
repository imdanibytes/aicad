"""Fuzz the `hole-edge` lint (`kernel.hole_edge`) on random plates with one round hole, plain or a clearance hole:
it warns exactly when the hole's wall to the nearest edge (written out: the plate's half side less the centre's
offset less the radius) is under 0.1mm (a break-out), on a made and a bought-in part alike; and on a made part a
clearance hole whose centre lies under 1.2·d from the edge (otherwise whole) is an info reporting that distance.
`ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from aicad import M3, M4, M5, Box, Holes, Part, build, hole, mm
from aicad.profile import Profile

PROFILES = {"cnc": Profile(process="cnc", material="aluminium_6061"), "none": Profile(process="none")}
BAND = 0.02  # mm: walls this near a line are not judged (the rays and the boolean's noise)


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"
    w, h, d, x, y, screw = 40.0, 30.0, 4.0, 0.0, 0.0, None

    def build(self):
        self.body = Box(self.w * mm, self.h * mm, 6 * mm)
        spec = self.d * mm if self.screw is None else hole.clearance(self.screw)
        self.holes = Holes(spec, at=[(self.x * mm, self.y * mm)]).through(self.body.top)


SCREWS = {M3: 3.4, M4: 4.5, M5: 5.5}  # a clearance hole's nominal bore (cnc, none: no allowance)


@settings(deadline=None)
@given(st.floats(20, 80), st.floats(20, 80), st.sampled_from([2.5, 3.4, 4.5, 5.5, 8.0, M3, M4, M5]),
       st.floats(0, 1), st.floats(0, 1), st.sampled_from([-1, 1]), st.sampled_from(["cnc", "none"]))
def test_the_lint_fires_exactly_where_the_wall_written_out_says(w, h, size, fx, fy, sign, process):
    screw, d = (None, size) if isinstance(size, float) else (size, SCREWS[size])
    x, y = sign * fx * (w / 2), fy * (h / 2)
    centre = min(w / 2 - abs(x), h / 2 - abs(y))
    wall = centre - d / 2
    assume(abs(wall - 0.1) > BAND and abs(centre - 1.2 * d) > BAND)
    assume(wall > -d / 2 + BAND)  # the centre on the plate
    # a hole across both edges at a corner cuts the corner off (no build): crossing one edge at most
    assume(min(max(w / 2 - abs(x), h / 2 - abs(y)) - d / 2, abs(w / 2 - abs(x) - d / 2), abs(h / 2 - abs(y) - d / 2))
           > BAND)
    P = type("P", (Plate,), {"w": w, "h": h, "d": d, "x": x, "y": y, "screw": screw, "process": process})
    found = [f for f in build(P(), PROFILES[process]).diagnostics if f.code == "hole-edge"]
    if wall < 0.1:
        assert [(f.level, f.expected) for f in found] == [("warning", ">= 0.1mm")], [f.message for f in found]
        assert abs(float(found[0].measured.removesuffix("mm")) - max(wall, 0.0)) < 0.006
    elif screw is not None and process != "none" and centre < 1.2 * d:
        assert [(f.level, f.expected) for f in found] == [("info", f">= {1.2 * d:g}mm")], [f.message for f in found]
        assert abs(float(found[0].measured.removesuffix("mm")) - centre) < 0.006
    else:
        assert found == [], [f.message for f in found]
