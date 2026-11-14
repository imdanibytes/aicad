"""Fuzz the Lego example's invariants (`ci` and `fuzz` profiles, `--hypothesis-profile=fuzz` for the long run):
`Layout`'s clutch is symmetric and an element is held exactly when a chain of clutches reaches it from the
baseplate; a turned element's cells are its footprint's; the house's bond covers each run exactly, no piece across
a joint; the box sweep's earlier-meeting lists are the double loop's (the pattern guard's, `kernel.ops`); a sweep
the build order skips as behind is one its walk goes clear (`kernel.states`); the plane tables keep every pair of
faces the contacts' double loop reads (`kernel.connections`)."""
import importlib.util
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st

from aicad.parts import lego
from aicad.parts.lego import (
    Brick1x2,
    Brick1x4,
    Brick2x2,
    Brick2x4,
    Layout,
    PlacedElement,
    Plate2x4,
    Slope2x2,
    Slope4x2,
)

KINDS = st.sampled_from([Brick1x2, Brick1x4, Brick2x2, Brick2x4, Plate2x4, Slope2x2, Slope4x2])
ITEM = st.tuples(KINDS, st.integers(0, 10), st.integers(0, 10), st.integers(0, 12), st.sampled_from(lego.TURNS))
HOUSE = Path(__file__).parents[2] / "examples" / "lego" / "parts" / "house.py"


def _house():
    spec = importlib.util.spec_from_file_location("lego_house_fuzz", HOUSE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@given(st.lists(ITEM, max_size=25))
def test_the_clutch_is_symmetric_and_held_is_reachable(items):
    lay = Layout()
    for kind, i, j, level, turn in items:
        lay.add(kind, i, j, level, turn)
    links = lay.holds()
    for n, others in links.items():
        for m in others:
            assert n in links[m]
    unheld = lay.unheld()
    held = [n for n, p in enumerate(lay.items) if p not in unheld]
    for n in held:  # each held element is on the baseplate or clutched to another held one
        assert -1 in links[n] or any(m in held for m in links[n])
    for n, p in enumerate(lay.items):
        if p.level == 0:
            assert p not in unheld  # every cell of the baseplate has a stud


@given(KINDS, st.integers(-5, 5), st.integers(-5, 5), st.sampled_from(lego.TURNS))
def test_a_turned_elements_cells_are_its_footprint(kind, i, j, turn):
    p = PlacedElement(kind, i, j, 0, turn)
    fx, fy = p.size
    assert sorted(p.cells()) == sorted((i + a, j + b) for a in range(fx) for b in range(fy))
    assert set(p.stud_cells()) <= set(p.cells())
    x, y, _ = p.centre()
    assert (x, y) == (lego.PITCH * (i + fx / 2), lego.PITCH * (j + fy / 2))


@given(st.integers(-8, 8), st.integers(0, 30), st.integers(-4, 4))
def test_the_bond_covers_a_run_with_no_piece_across_a_joint(start, length, phase):
    house = _house()
    pieces = house._pieces(start, start + length, phase, house.WALL_BRICKS)
    at = start
    for p, n in pieces:
        assert p == at and n in house.WALL_BRICKS
        assert all((c + phase) % 4 for c in range(p + 1, p + n))  # no joint inside the piece
        at += n
    assert at == start + max(length, 0)


@given(st.lists(st.tuples(*[st.floats(-20, 20, allow_nan=False)] * 3, *[st.floats(0, 8, allow_nan=False)] * 3),
                max_size=30))
def test_earlier_meeting_is_the_double_loops(raw):
    from aicad.kernel import op_guards
    from aicad.kernel.boxes import double_loop

    boxes = [(x, y, z, x + dx, y + dy, z + dz) for x, y, z, dx, dy, dz in raw]
    real = op_guards.bounds
    op_guards.bounds = lambda shape: shape  # each fake tool's shape is its box
    try:
        got = op_guards._earlier_meeting([type("Tool", (), {"shape": b})() for b in boxes])
    finally:
        op_guards.bounds = real
    want = [[] for _ in boxes]
    for i, j in double_loop(boxes, tol=1e-7):
        want[j].append(i)
    assert got == want


def _block(x, y, z, dx, dy, dz):
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.gp import gp_Pnt

    return BRepPrimAPI_MakeBox(gp_Pnt(x, y, z), dx, dy, dz).Shape()


BLOCK = st.tuples(*[st.floats(-15, 15, allow_nan=False)] * 3, *[st.floats(0.5, 10, allow_nan=False)] * 3)
WAY = st.sampled_from([(0, 0, 1), (0, 0, -1), (1, 0, 0), (0, -1, 0), (0.6, 0, 0.8), (-0.48, 0.6, 0.64)])


@given(BLOCK, BLOCK, WAY, st.floats(1, 40))
def test_a_sweep_skipped_as_behind_is_the_walks_clear(a, b, d, length):
    """`states._behind` (the Lego example's build order) ends a sweep only where the walk itself goes clear."""
    import aicad.kernel.states as S

    mover, other = (S._Body(None, None, s, S._box(s)) for s in (_block(*a), _block(*b)))
    skipped = S._Travel(mover, other, d, length)
    real = S._behind
    S._behind = lambda corners, d: False
    try:
        walked = S._Travel(mover, other, d, length).run()
    finally:
        S._behind = real
    if skipped.done and skipped.front:  # ended by `_behind`, not by its boxes
        assert walked is None
    assert skipped.run() == walked


@given(BLOCK, BLOCK)
def test_the_plane_tables_keep_every_pair_the_double_loop_does(a, b):
    """`connections._candidates` (read once per part, the Lego baseplate's thousand stud tops) is a superset of the
    pairs `contacts`' double loop reads, in its order."""
    from aicad.kernel.connections import FLUSH, _candidates, _PlaneTable

    ta, tb = _PlaneTable(_block(*a)), _PlaneTable(_block(*b))
    want = [(i, j) for i, (_, na, ca, ba) in enumerate(ta.planes) for j, (_, nb, cb, bb) in enumerate(tb.planes)
            if not (na @ nb > -0.9999 or ba.IsOut(bb) or abs(float((cb - ca) @ na)) > FLUSH)]
    got = list(_candidates(ta, tb))
    assert set(want) <= set(got) and got == sorted(got)
