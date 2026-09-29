"""Fuzzing feature patterns (spec §8.8, the patterns row): random pose
lists (1-8 poses, each in its own cell of a 5 x 5 grid so no two instances
overlap, with random jitter and turns), for an add `Box` pattern and a cut
(`Extrude(..., cut=True)`) pattern on a plate's top.

Invariants:
- `count == len(poses)`;
- the union of the instances' faces is the set ref's faces, per role;
- every instance of an add pattern has faces (top and each side);
- removing the last pose leaves instances 0..n-2 at the same face
  centroids."""
from hypothesis import given
from hypothesis import strategies as st

from aicad import Box, Extrude, Part, Pose, Sketch, deg, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import centroid, is_valid, solids_of

PITCH = 9.0  # a cell; an instance's footprint (3 x 2mm, any turn) stays inside it
ROLES = ("end", "side")

pose = st.tuples(st.floats(-1.5, 1.5), st.floats(-1.5, 1.5), st.floats(-360, 360, allow_nan=False))
programs = st.tuples(
    st.sampled_from(["add", "cut"]),
    st.lists(st.integers(0, 24), min_size=1, max_size=8, unique=True),
    st.lists(pose, min_size=8, max_size=8),
)


def _poses(cells, jitter):
    out = []
    for cell, (du, dv, turn) in zip(cells, jitter):
        i, j = cell % 5, cell // 5
        out.append(Pose(((i - 2) * PITCH + du) * mm, ((j - 2) * PITCH + dv) * mm, turn=turn * deg))
    return out


def _part(kind, poses):
    class Pattern(Part):
        def build(self):
            self.plate = Box(60 * mm, 60 * mm, 6 * mm)
            if kind == "add":
                self.feats = Box(3 * mm, 2 * mm, 2 * mm).on(self.plate.top).at_each(poses)
            else:
                self.feats = Extrude(Sketch.rect(3 * mm, 2 * mm).on(self.plate.top).at_each(poses), 2 * mm, cut=True)

    return Pattern()


def _centroids(built, ref):
    return sorted(tuple(round(c, 6) for c in centroid(k.face)) for k in built.faces(ref))


@given(programs)
def test_random_pose_patterns(program):
    kind, cells, jitter = program
    poses = _poses(cells, jitter)
    p = _part(kind, poses)
    built = evaluate(p)
    assert p.feats.count == len(poses)
    assert is_valid(built.body.shape) and len(solids_of(built.body.shape)) == 1
    for role in ROLES:
        whole = set(built.faces(getattr(p.feats, role)))
        union = set().union(*(set(built.faces(getattr(p.feats[i], role))) for i in range(len(poses))))
        assert union == whole
    for i in range(len(poses)):
        inst = p.feats[i]
        if kind == "add":
            assert len(built.faces(inst.end)) == 1
            for key in ("+u", "-u", "+v", "-v"):
                assert len(built.faces(inst.side[key])) == 1
        else:
            assert len(built.faces(inst.side)) == 4
    if len(poses) > 1:
        q = _part(kind, poses[:-1])
        shorter = evaluate(q)
        assert q.feats.count == len(poses) - 1
        for i in range(len(poses) - 1):
            for role in ROLES:
                assert _centroids(shorter, getattr(q.feats[i], role)) == _centroids(built, getattr(p.feats[i], role))
