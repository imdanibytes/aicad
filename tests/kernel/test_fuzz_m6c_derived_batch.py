"""M6c Task 7 fuzz (spec 2026-10-24-aicad-m6c-scale-design.md §7, §11):
random small add or cut patterns on a derived face (a blind hole's bottom,
which has no nominal frame). The batched pattern (one boolean) and the
one-at-a-time route give the same `describe()`, or the same error; both
read the face's frame once, before the feature, so the pattern's geometry
also equals one single feature per instance placed on that frame frozen in
a datum. `ci` and `fuzz` profiles (`tests/conftest.py`):
`--hypothesis-profile=fuzz` for the long run."""
from hypothesis import given
from hypothesis import strategies as st

from aicad import Box, Datum, Extrude, Holes, Part, Pose, Sketch, deg, mm
from aicad.errors import AicadError
from aicad.kernel import evaluate as evaluate_module
from aicad.kernel.evaluate import evaluate
from aicad.kernel.fingerprint import describe

instance = st.tuples(st.floats(-22, 22), st.floats(-22, 22), st.sampled_from([0.0, 15.0, 45.0, 90.0]))
patterns = st.tuples(
    st.booleans(),  # cut
    st.floats(1.5, 6), st.floats(1.5, 6),  # the rect
    st.floats(0.5, 2.5),  # depth (the pit is 4mm deep, the floor below it 4mm thick)
    st.floats(70, 80),  # pit diameter
    st.lists(instance, min_size=2, max_size=4),
)


def _sketch(w, h):
    return Sketch.rect(w * mm, h * mm)


def _pattern_part(cut, w, h, depth, dia, at):
    class OnPit(Part):
        def build(self):
            self.base = Box(100 * mm, 100 * mm, 8 * mm)
            self.pit = Holes(dia * mm, 4 * mm).through(self.base.top)
            poses = [Pose(u * mm, v * mm, turn=t * deg) for u, v, t in at]
            self.f = Extrude(_sketch(w, h).on(self.pit.bottom).at_each(poses), depth * mm, cut=cut)

    return OnPit()


def _seat_part(cut, w, h, depth, dia, at):
    class OnSeat(Part):
        def build(self):
            self.base = Box(100 * mm, 100 * mm, 8 * mm)
            self.pit = Holes(dia * mm, 4 * mm).through(self.base.top)
            self.seat = Datum.offset(self.pit.bottom, 0 * mm)
            for i, (u, v, t) in enumerate(at):
                setattr(self, f"f{i}", Extrude(_sketch(w, h).on(self.seat, offset=(u * mm, v * mm), turn=t * deg),
                                               depth * mm, cut=cut))

    return OnSeat()


def _built(make, args):
    try:
        return evaluate(make(*args)), None
    except AicadError as err:
        return None, err.code


def _geometry(built) -> list:
    out = []
    for solid in describe(built):
        faces = [{k: v for k, v in f.items() if k != "tags"} for f in solid["faces"]]
        faces.sort(key=lambda f: (f["surface"], f["area"], f["centroid"]))
        out.append({"volume": solid["volume"], "bounds": solid["bounds"], "faces": faces})
    return out


@given(patterns)
def test_a_random_pattern_on_a_derived_face_batched_equals_one_at_a_time_on_the_frame_before_it(args):
    batched, code = _built(_pattern_part, args)
    saved = evaluate_module.BATCH_PATTERNS
    evaluate_module.BATCH_PATTERNS = False
    try:
        single, single_code = _built(_pattern_part, args)
    finally:
        evaluate_module.BATCH_PATTERNS = saved
    assert code == single_code
    if batched is None:
        return
    assert describe(batched) == describe(single)
    seat, seat_code = _built(_seat_part, args)
    assert seat_code is None
    assert _geometry(batched) == _geometry(seat)
