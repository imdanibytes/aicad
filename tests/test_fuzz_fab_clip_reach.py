"""Fab gaps 2026-11-07, fuzzed: a clip screw under one plate at any height and offset is never left blocked (the one
part in its way is the one to fit after it), and a plate straight over it within the key's height is named as
the part it goes on before. `ci` profile in the suite; `--hypothesis-profile=fuzz`
for more."""
from hypothesis import given
from hypothesis import strategies as st

from aicad import Assembly, Box, Part, build, mm, xyz
from aicad.kernel.mount_reach import mount_screw_reach
from aicad.kits.wiring import Clip
from tests.test_fab_clip_reach import Base


def _reach(over: float, dx: float):
    class Roof(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(30 * mm, 30 * mm, 3 * mm).at(dx * mm, 0 * mm, over * mm)

    class Rig(Assembly):
        def build(self):
            self.base = Base()
            self.roof = Roof()
            self.clip = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x", fix="screw")

    [r] = mount_screw_reach(build(Rig(), checks=False).built)
    return r


@given(st.floats(10, 250), st.floats(-120, 120))
def test_one_plate_over_a_clip_is_never_a_blockage_only_an_order(over, dx):
    r = _reach(over, dx)
    assert r.blocked is None and r.before in ((), ("roof",)), r
    # a roof straight over the clip, within the key's height, is in its way; the envelope is not a cylinder (the
    # key's swing and the hand widen it upward, and it ends), so a clear roof raised further is not always clear
    if over <= 60:
        assert _reach(over, 0.0).before == ("roof",), over
