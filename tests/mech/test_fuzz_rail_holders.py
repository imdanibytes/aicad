"""R2 Task 8's property: a rail screwed to T-nuts is held by the extrusion the T-nuts sit in (one, however many nuts);
T-nuts in two different members, or a rail screwed to nothing, is held by no one part (the loop then says so)."""
from types import SimpleNamespace

from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.structure.kernel.stiffness_loops import _holder_of
from aicad.kits.cnc import TNut


def _graph(nuts: int, members: int):
    kids = {"rail": SimpleNamespace(part=object())}
    links, neighbours = {}, {"rail": []}
    for m in range(members):
        kids[f"beam{m}"] = SimpleNamespace(part=object())
        neighbours[f"beam{m}"] = []
    for n in range(nuts):
        name = f"nut{n}"
        kids[name] = SimpleNamespace(part=TNut("HNTT5-3"))
        beam = f"beam{n % members}" if members else None
        neighbours["rail"].append(name)
        neighbours[name] = ["rail"] + ([beam] if beam else [])
        links[frozenset(("rail", name))] = SimpleNamespace(screws=[1], jointed=None)
        if beam:
            neighbours[beam].append(name)
            links[frozenset((name, beam))] = SimpleNamespace(screws=[], jointed=SimpleNamespace(how="a T-nut in its slot"))
    kinds = {k: ("member" if k.startswith("beam") else "block") for k in kids}
    g = SimpleNamespace(kids=kids, neighbours=lambda u: neighbours.get(u, []),
                        link=lambda a, b: links.get(frozenset((a, b)), SimpleNamespace(screws=[], jointed=None)))
    return g, kinds


@given(st.integers(1, 20), st.integers(0, 3))
def test_a_rail_on_t_nuts_is_held_by_the_one_extrusion_they_sit_in(nuts, members):
    g, kinds = _graph(nuts, members)
    got = _holder_of(g, "rail", kinds)
    distinct = len({n % members for n in range(nuts)}) if members else 0
    if nuts == 1:
        assert got == "nut0"  # one screwed part: that part (a block)
    elif distinct == 1:
        assert got == "beam0"
    else:
        assert got is None
