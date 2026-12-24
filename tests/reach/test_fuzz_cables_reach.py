"""Fuzzing reach's cables (W2 cable probe, stuck point 13): random rigs, a plate's M3 under a box perhaps in the tool's
way and a cable strung between two posts at random heights and offsets, perhaps one post on a slide and the check at
a position.

Properties: by default reach's result (status, code, message) is the same rig's with the cable taken out: cables are
left out of the tool's way and off the seats, whatever they lie on; and `cables=True` only adds a part in the way: a
screw blocked without the cable stays blocked with it."""
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Part, build, mm, reach
from aicad.kits import mech
from aicad.kits.wiring import Cable
from tests.reach.test_cables_reach import Post
from tests.reach.test_reach import Plate


def _budget(n: int) -> int:
    """`n` examples under the `ci` profile (each one builds its rig three times); the profile's own under `fuzz`."""
    return n if settings.default.max_examples <= 25 else settings.default.max_examples


rigs = st.fixed_dictionaries({
    "box": st.one_of(st.none(), st.tuples(st.integers(-20, 20), st.integers(-20, 20), st.integers(15, 80))),
    "ends": st.tuples(st.integers(-15, 15), st.integers(12, 28), st.integers(-15, 15), st.integers(12, 28)),
    "slides": st.booleans(),
    "lift": st.integers(0, 10),
})


def _rig(r, cable: bool, include):
    ya, za, yb, zb = r["ends"]

    class W(Assembly):
        def build(self):
            self.plate = Plate()
            if r["box"] is not None:
                x, y, z = r["box"]
                self.box = type("Lid", (Part,), {"build": lambda s: setattr(s, "body", Box(
                    12 * mm, 12 * mm, 4 * mm).at(x * mm, y * mm, z * mm))})()
            self.a = type("PA", (Post,), {"y": ya, "z": za})()
            self.b = type("PB", (Post,), {"x": 40.0, "y": yb, "z": zb})()
            if r["slides"]:
                self.lift = mech.Slide(self.b, along="+z", range=(0 * mm, 10 * mm))
            if cable:
                self.wire = Cable("CF9_4X05", ends=(self.a.p, self.b.p))

        def checks(self):
            at = self.lift.to(r["lift"] * mm) if r["slides"] else None
            extra = {} if include is None else {"cables": include}
            yield reach(self.plate.screws, at=at, name="r", **extra)

    [c] = [c for c in build(W()).checks if c.name == "r"]
    return c


@settings(max_examples=_budget(12), deadline=None)
@given(rigs)
def test_cables_are_left_out_by_default_and_only_add_blocks(r):
    bare = _rig(r, cable=False, include=None)
    wired = _rig(r, cable=True, include=None)
    assert (wired.status, wired.code, wired.message) == (bare.status, bare.code, bare.message)
    if bare.status == "fail":
        assert _rig(r, cable=True, include=True).status == "fail"
