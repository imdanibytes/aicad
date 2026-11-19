"""Kit registry fuzz (open core spec §4.2, `aicad.kit`): its invariants on random kit graphs.

- Requirements: kits registered in a random order, each requiring random others (and names no kit has), register
  exactly when every requirement is registered by then; the registry's order always puts a kit after what it requires.
- Loading by name: a random graph of installed kits (each a module named by an entry point, registering on import
  and requiring others) loads from any root exactly when the root's requirements reach no missing name and close no
  cycle; a refusal says which ("needs" or "cycle").
- Ownership: two kits taking one code are refused, naming the first owner; a refusal changes nothing.

    uv run pytest tests/test_fuzz_kit_registry.py --hypothesis-profile=fuzz
"""
import itertools
import sys
import tempfile
from pathlib import Path

from hypothesis import given, strategies as st

from aicad import kit as registry
from aicad.analysis import facets
from aicad.analysis.kits import Code
from aicad.kit import Kit, KitError

NAMES = tuple(f"fzr{i}" for i in range(5))
_RUN = itertools.count()


def _respects(order: list) -> bool:
    at = {n: i for i, n in enumerate(order)}
    return all(at[r] < at[k.name] for k in registry.KITS.values() for r in k.requires if r in at)


graphs = st.fixed_dictionaries({n: st.lists(st.sampled_from((*NAMES, "fzr_none")), max_size=2, unique=True)
                                .map(lambda rs, n=n: tuple(r for r in rs if r != n)) for n in NAMES})


@given(graph=graphs, order=st.permutations(NAMES))
def test_a_kit_registers_exactly_when_its_requirements_are_there(graph, order):
    registry.load_builtin()
    try:
        for name in order:
            kit = Kit(name=name, module=f"tests.fuzz.{name}", requires=graph[name])
            ok = all(r in registry.KITS for r in kit.requires)
            before = list(registry.KITS)
            try:
                registry.register(kit)
            except KitError as e:
                assert not ok and "needs" in str(e), e
                assert list(registry.KITS) == before
            else:
                assert ok
            assert _respects(list(registry.KITS))
    finally:
        for name in NAMES:
            registry.unregister(name)


def _reach(graph: dict, root: str):
    """`("ok" | "needs" | "cycle")` of loading `root` depth-first by name, as `aicad.kit._requirements` does."""
    done, stack = set(), []

    def visit(n):
        if n not in graph:
            return "needs"
        stack.append(n)
        for r in graph[n]:
            if r in done:
                continue
            if r in stack:
                return "cycle"
            why = visit(r)
            if why:
                return why
        stack.pop()
        done.add(n)
        return None

    return visit(root) or "ok"


@given(graph=graphs, root=st.sampled_from(NAMES))
def test_installed_kits_load_by_name_or_are_refused_for_a_missing_one_or_a_cycle(graph, root):
    registry.load_builtin()
    run = next(_RUN)
    module = {n: f"fzr_mod_{run}_{n}" for n in NAMES}
    old_entries = registry._STATE["entries"]
    with tempfile.TemporaryDirectory() as folder:
        for n in NAMES:
            (Path(folder) / f"{module[n]}.py").write_text(
                f"from aicad.kit import Kit, register\nregister(Kit(name={n!r}, module=__name__, "
                f"requires={graph[n]!r}))\n", encoding="utf-8")
        sys.path.insert(0, folder)
        registry._STATE["entries"] = {**(old_entries or {}), **{n: module[n] for n in NAMES}}
        try:
            want = _reach(graph, root)
            try:
                __import__(module[root])
            except KitError as e:
                assert want != "ok" and want in str(e), (want, e)
                assert root not in registry.KITS
            else:
                assert want == "ok", want
                assert root in registry.KITS
                assert _respects(list(registry.KITS))
        finally:
            registry._STATE["entries"] = old_entries
            sys.path.remove(folder)
            for n in NAMES:
                sys.modules.pop(module[n], None)
                registry.unregister(n)


@given(codes=st.lists(st.sets(st.sampled_from(("fzr-a", "fzr-b", "fzr-c")), max_size=2), min_size=2, max_size=4))
def test_one_code_one_kit(codes):
    registry.load_builtin()
    owner: dict = {}
    try:
        for i, mine in enumerate(codes):
            kit = Kit(name=f"fzr{i}", module=f"tests.fuzz.own{i}", codes=tuple(Code(c, "fuzz") for c in sorted(mine)))
            taken = sorted(c for c in mine if c in owner)
            before = (list(registry.KITS), dict(facets.FACETS))
            try:
                registry.register(kit)
            except facets.AnalysisError as e:
                assert taken and f"is the {owner[taken[0]]} kit's" in str(e), e
                assert (list(registry.KITS), dict(facets.FACETS)) == before
            else:
                assert not taken
                owner.update(dict.fromkeys(mine, kit.name))
    finally:
        for i in range(len(codes)):
            registry.unregister(f"fzr{i}")
