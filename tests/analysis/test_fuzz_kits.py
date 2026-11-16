"""Analysis kits fuzz (analysis layer spec §2.8): the registry's invariants on random kits.

- One name, one kit: registering a random sequence of kits (facets, codes, plugins, views, topics drawn from small
  pools, so they collide) succeeds exactly where no name is another registered kit's, and a refusal changes nothing.
- Registering is undone by unregistering: the facets, the codes `allow()` takes, the analysis codes and the kits are
  what they were.
- The built-in kits' order is the list's, whatever order they are registered in again (a kit imported by its user
  before the registry was first read).

    uv run pytest tests/analysis/test_fuzz_kits.py --hypothesis-profile=fuzz
"""
from dataclasses import dataclass, replace
from typing import ClassVar

import pytest
from hypothesis import given, strategies as st

from aicad.analysis import facets, kits
from aicad.analysis.facets import AnalysisError, Facet

POOL = ("f_a", "f_b", "f_c", "f_d")
CODES = ("c-a", "c-b", "c-c")


def _plugin(name: str):
    @dataclass(frozen=True)
    class P:
        name: ClassVar[str]
        version: ClassVar[int] = 1
        reads: ClassVar[tuple] = ()
        writes: ClassVar[tuple] = ()
        source: ClassVar[str | None] = None

    P.name = name
    return P


@st.composite
def kit_specs(draw, i: int):
    return kits.AnalysisKit(
        name=f"fz{i}", module=f"tests.fuzz.kit{i}",
        facets=tuple(Facet(n, ("part",), "1") for n in draw(st.sets(st.sampled_from(POOL), max_size=2))),
        codes=tuple(kits.Code(c, "fuzz") for c in draw(st.sets(st.sampled_from(CODES), max_size=2))),
        plugins=tuple(_plugin(n) for n in draw(st.sets(st.sampled_from(("p.a", "p.b", "p.c")), max_size=1))),
        views=tuple(kits.KitView(n, "m:f") for n in draw(st.sets(st.sampled_from(("v_a", "v_b")), max_size=1))),
        topic=draw(st.sampled_from([None, kits.Topic("fz-topic", "m:f", "fuzz")])))


def _state() -> tuple:
    from aicad.diagnostics import allowable, analysis_codes

    return (list(kits.KITS), dict(facets.FACETS), allowable(), analysis_codes())


def _names(kit) -> set:
    return {*(("facet", f.name) for f in kit.facets), *(("code", c.code) for c in kit.codes),
            *(("plugin", n) for n in kit.plugin_names), *(("view", v.name) for v in kit.views),
            *(("topic", t.name) for t in [kit.topic] if t is not None)}


@given(st.data())
def test_one_name_one_kit_and_registering_is_undone(data):
    kits.load_builtin()
    before = _state()
    taken = set().union(*(_names(k) for k in kits.kits()))
    done = []
    try:
        for i in range(data.draw(st.integers(1, 4))):
            kit = data.draw(kit_specs(i))
            clash = _names(kit) & taken
            if clash:
                state = _state()
                with pytest.raises(AnalysisError, match="a name has one kit"):
                    kits.register(kit)
                assert _state() == state  # a refusal changes nothing
            else:
                kits.register(kit)
                done.append(kit.name)
                taken |= _names(kit)
                assert all(facets.FACETS[f.name] is f for f in kit.facets)
                assert list(kits.KITS)[-1] == kit.name  # after the built-in kits and those before it
    finally:
        for name in reversed(done):
            kits.unregister(name)
    assert _state() == before


@given(st.permutations(range(3)))
def test_the_builtin_kits_keep_the_lists_order_whatever_order_they_register_in(order):
    builtin = kits.kits()
    want = (list(kits.KITS), list(facets.FACETS))
    for i in order:
        kits.register(builtin[i % len(builtin)])
    assert (list(kits.KITS), list(facets.FACETS)) == want


@given(st.sampled_from(POOL), st.sampled_from(CODES))
def test_a_kit_registered_for_a_block_is_in_every_view_of_the_registry(facet, code):
    kit = kits.AnalysisKit(name="fzb", module="tests.fuzz.block", facets=(Facet(facet, ("part",), "1"),),
                           codes=(kits.Code(code, "fuzz"),), tables=(kits.Table(facet),))
    from aicad.diagnostics import allowable, analysis_codes

    with kits.registered(kit):
        assert facets.facet_named(facet) is kit.facets[0] and code in allowable() and code in analysis_codes()
        assert facet in kits.tables() and kits.words()["fzb"][:2] == ("tests.fuzz.block", code)
    assert facet not in facets.FACETS and code not in allowable() and facet not in kits.tables()
    with pytest.raises(AnalysisError):
        replace(kit, facets=("not a facet",))
