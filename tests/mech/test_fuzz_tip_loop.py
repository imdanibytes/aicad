"""R2 Task 6's property: the loop (`blocks_between`) is exactly the vertices on some simple path between the tip and
the work, on any small graph (checked against every simple path, enumerated)."""
from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.structure.kernel.stiffness_loops import blocks_between

V = list("abcdefg")


def _simple_paths(adj, s, t):
    out, stack = set(), [(s, (s,))]
    while stack:
        v, path = stack.pop()
        if v == t:
            out |= set(path)
            continue
        for w in adj.get(v, ()):
            if w not in path:
                stack.append((w, path + (w,)))
    return out


@given(st.lists(st.tuples(st.sampled_from(V), st.sampled_from(V)), min_size=1, max_size=14),
       st.sampled_from(V), st.sampled_from(V))
def test_the_loop_is_every_vertex_on_a_simple_path(edges, s, t):
    adj: dict = {v: set() for v in V}
    for a, b in edges:
        if a != b:
            adj[a].add(b)
            adj[b].add(a)
    if s == t:
        return
    want = _simple_paths(adj, s, t)
    assert blocks_between(adj, s, t) == want
