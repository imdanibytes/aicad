"""Fuzz the relations' any-depth resolver and `relate()`'s ends (W1, relations spec §3.2, §7): in a random tree of
nested assemblies, `relate()` takes two parts at any depth below the recording assembly and refuses (`bad-relation`)
an end outside it; `holder_child(a, p)` is a direct child of `a` that is `p` or holds it, and None for a part not
below `a`. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import Assembly, Box, Part, mm, relate
from aicad.core.graph import ModelError
from aicad.core.relations import below, holder_child


class Leaf(Part):
    def build(self):
        self.body = Box(2 * mm, 2 * mm, 2 * mm)


_LEVELS: dict = {}


def _level(depth: int) -> type:
    """An assembly class holding a chain `depth` assemblies deep, a `Leaf` at its bottom, and a `Leaf` of its own."""
    if depth not in _LEVELS:
        def build(self, below_=depth - 1):
            self.inner = _level(below_)() if below_ > 0 else Leaf()
            self.side = Leaf()

        _LEVELS[depth] = type(f"Level{depth}", (Assembly,), {"build": build})
    return _LEVELS[depth]


def _chain(depth: int):
    return _level(depth)() if depth > 0 else Leaf()


def _leaf(node, depth: int):
    for _ in range(depth):
        node = node.inner
    return node


def _walk(part):
    yield part
    for child in part.children.values():
        yield from _walk(child)


@given(depth_a=st.integers(0, 3), depth_b=st.integers(0, 3), outside=st.sampled_from([None, "a", "b"]))
def test_relate_is_accepted_iff_both_ends_are_below(depth_a, depth_b, outside):
    stray = _chain(depth_b if outside == "b" else depth_a)

    class Top(Assembly):
        def build(self):
            self.one = _chain(depth_a)
            self.two = _chain(depth_b)
            a = _leaf(stray if outside == "a" else self.one, depth_a)
            b = _leaf(stray if outside == "b" else self.two, depth_b)
            relate(a, b, "rests")

    top = Top()
    if outside is None:
        (r,) = top.relations
        assert below(top, r.a) and below(top, r.b)
        assert holder_child(top, r.a) is top.one and holder_child(top, r.b) is top.two
    else:
        with pytest.raises(ModelError) as info:
            top.record()
        assert info.value.code == "bad-relation" and "not one" in str(info.value)


@given(depth=st.integers(0, 4), pick=st.integers(0, 1000))
def test_holder_child_is_a_direct_child_holding_the_part(depth, pick):
    class Top(Assembly):
        def build(self):
            self.chain = _chain(depth)
            self.other = Leaf()

    top = Top().record()
    parts = list(_walk(top))[1:]
    p = parts[pick % len(parts)]
    held = holder_child(top, p)
    assert held is not None and held.owner is top and held.name in top.children
    assert held is p or below(held, p)
    assert below(top, p) and not below(p, top) and not below(p, p)
    assert holder_child(p, top) is None and holder_child(top, top) is None
    stray = Leaf()
    assert holder_child(top, stray) is None and not below(top, stray)
