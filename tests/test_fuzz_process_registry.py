"""Process registry fuzz (open core spec §4.3, `aicad.kit.process_section`): processes registered by kits, on random kits.

- Order: kits with distinct process kinds (and lints) registered in any order give the same processes and lints,
  each kit's in the order it declares them, the core's `none` last; unregistering them in any order restores the
  registry as it was.
- Ownership: a kit declaring a kind or a lint code another kit (or the built-in kits, the core's `none`) has is
  refused naming both kits, and the refusal changes nothing.

    uv run pytest tests/test_fuzz_process_registry.py --hypothesis-profile=fuzz
"""
from hypothesis import given, strategies as st

from aicad import kit as registry
from aicad.kit import Kit, KitError
from aicad.lints import LintInfo, lints
from aicad.process import Process, processes

NAMES = tuple(f"fzp{i}" for i in range(4))
KINDS = ("fzk-a", "fzk-b", "fzk-c", "fzk-d", "fzk-e")


def _process(kind: str, codes=()) -> Process:
    infos = tuple(LintInfo(c, "warning", (kind,), "what it measures", "its fix") for c in codes)
    return Process(kind, f"a fuzz process {kind}", None, tuple(codes), lint_infos=infos)


def _kit(name: str, kinds, codes=()) -> Kit:
    """A kit declaring `kinds`, its first process bringing `codes` (lints)."""
    procs = tuple(_process(k, codes if i == 0 else ()) for i, k in enumerate(kinds))
    return Kit(name=name, module=f"tests.fuzz.{name}", processes=procs)


def _state() -> tuple:
    return list(processes().items()), list(lints().items())


# kits with distinct kinds: a partition of a sample of KINDS among NAMES, each kit one or two kinds
splits = st.permutations(KINDS).flatmap(lambda ks: st.lists(st.integers(1, 2), min_size=len(NAMES),
                                                            max_size=len(NAMES)).map(lambda sizes, ks=ks: _split(ks, sizes)))


def _split(kinds, sizes) -> dict:
    out, at = {}, 0
    for name, n in zip(NAMES, sizes):
        if at < len(kinds):
            out[name] = tuple(kinds[at:at + n])
            at += n
    return out


@given(split=splits, order=st.data())
def test_kits_with_distinct_kinds_register_in_any_order_to_one_registry(split, order):
    registry.load_builtin()
    before = _state()
    names = list(split)
    kits = {n: _kit(n, split[n], codes=(f"{split[n][0]}-lint",)) for n in names}
    first, last = order.draw(st.permutations(names)), order.draw(st.permutations(names))
    registry.unregister(*NAMES)
    try:
        for n in first:
            registry.register(kits[n])
        every = processes()
        assert list(every)[-1] == "none"
        mine = [k for k in every if k.startswith("fzk-")]
        assert sorted(mine) == sorted(k for ks in split.values() for k in ks)
        for n in names:  # each kit's kinds together, in its declared order, after the built-in kits'
            got = [k for k in mine if k in split[n]]
            assert got == list(split[n])
            assert every[split[n][0]] is kits[n].processes[0]
        assert list(every)[:len(before[0]) - 1] == [k for k, _ in before[0][:-1]]  # the built-in kits' first
        for n in names:  # its lint, the kit's
            code = f"{split[n][0]}-lint"
            assert lints()[code].origin == f"tests.fuzz.{n}" and lints()[code].processes == (split[n][0],)
        registered = (sorted(mine), sorted(c for c in lints() if c.startswith("fzk-")))
    finally:
        registry.unregister(*last)
    assert _state() == before
    # another order, the same registry
    try:
        for n in reversed(first):
            registry.register(kits[n])
        assert (sorted(k for k in processes() if k.startswith("fzk-")),
                sorted(c for c in lints() if c.startswith("fzk-"))) == registered
        assert list(processes())[-1] == "none"
    finally:
        registry.unregister(*NAMES)
    assert _state() == before


@given(mine=st.sets(st.sampled_from(KINDS), min_size=1, max_size=3), theirs=st.sets(st.sampled_from(KINDS + ("cnc",
                                                                                                             "none")),
                                                                                       min_size=1, max_size=3))
def test_a_kind_has_one_kit(mine, theirs):
    registry.load_builtin()
    first = _kit(NAMES[0], tuple(sorted(mine)))
    second = _kit(NAMES[1], tuple(sorted(theirs)))
    try:
        registry.register(first)
        before = _state()
        taken = sorted(set(theirs) & (set(mine) | {"cnc", "none"}))
        try:
            registry.register(second)
        except KitError as e:
            assert taken, e
            text = str(e)
            assert f"kit '{NAMES[1]}'" in text and "process '" in text
            kind = text.split("process '")[1].split("'")[0]
            owner = {**dict.fromkeys(mine, f"the {NAMES[0]} kit's"), "cnc": "the machining kit's", "none": "the core's"}
            assert kind in taken and owner[kind] in text, text
            assert _state() == before and NAMES[1] not in registry.KITS
        else:
            assert not taken
    finally:
        registry.unregister(*NAMES[:2])


@given(codes=st.lists(st.sets(st.sampled_from(("fzk-x", "fzk-y", "fzk-z")), min_size=1, max_size=2), min_size=2,
                      max_size=4))
def test_a_lint_code_has_one_kit(codes):
    registry.load_builtin()
    owner: dict = {}
    names = [f"fzp{i}" for i in range(len(codes))]
    try:
        for i, mine in enumerate(codes):
            kit = _kit(names[i], (KINDS[i],), codes=tuple(sorted(mine)))
            taken = sorted(c for c in mine if c in owner)
            before = _state()
            try:
                registry.register(kit)
            except KitError as e:
                assert taken, e
                code = str(e).split("code '")[1].split("'")[0]
                assert code in taken and f"is the {owner[code]} kit's" in str(e) and f"kit '{names[i]}'" in str(e), e
                assert _state() == before
            else:
                assert not taken
                owner.update(dict.fromkeys(mine, kit.name))
    finally:
        registry.unregister(*names)
