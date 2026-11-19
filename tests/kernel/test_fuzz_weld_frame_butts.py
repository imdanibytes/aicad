"""Fuzz the weld kit's frame reading of a butted tube (`weld_frame._Run`): each butt, taper and middle station is a
station of the run, or merged into one within `MERGE`; each stretch between stations reads a wall no thicker than
the tube's anywhere along it (`weld.wall_at` sampled through it), and no thinner than its least within `MERGE` of
the stretch. So a frame check never reads a wall thicker than the tube has, and a weld's end reads its butt.
`ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import mm
from aicad.kits import weld
from aicad.kits.weld.weld_frame import MERGE, _Run


@settings(deadline=None)
@given(st.floats(450, 800), st.floats(0.6, 1.4), st.floats(0.3, 0.9), st.floats(0, 150), st.floats(10, 150),
       st.floats(0.5, 60), st.one_of(st.none(), st.floats(0.6, 1.4)))
def test_each_stretch_reads_its_least_wall(length, butt, thin, l0, l1, taper, end):
    middle = butt * thin
    if end is not None:
        end = max(end, middle + 0.05)
    t = weld.tube((0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, length * mm), od=28.6 * mm, wall=butt * mm,
                  butt=weld.Butt(middle * mm, length=(l0 * mm, l1 * mm), taper=taper * mm,
                                 ends=None if end is None else (butt * mm, end * mm)))
    run = _Run(t, [((0.0, 0.0, 0.0), (0.0, 0.0, length))])
    at = sorted(run.stations)
    for s, _ in weld.butt_stations(t):
        assert min(abs(s - a) for a in at) < MERGE + 1e-9, (s, at)
    for s0, s1 in zip(at, at[1:]):
        wall = run.wall(s0, s1)
        inside = [weld.wall_at(t, s0 + (s1 - s0) * k / 50) for k in range(51)]
        near = [weld.wall_at(t, s0 - MERGE + (s1 - s0 + 2 * MERGE) * k / 50) for k in range(51)]
        near += [w for s, w in weld.butt_stations(t) if s0 - MERGE < s < s1 + MERGE]
        assert wall <= min(inside) + 1e-9, (s0, s1, wall, min(inside))
        assert wall >= min(near) - 1e-9, (s0, s1, wall, min(near))
    first, last = weld.end_walls(t)
    assert run.wall(at[0], at[1]) <= first + 1e-9 and run.wall(at[-2], at[-1]) <= last + 1e-9
