"""The parts catalog's invariants, fuzzed (`aicad.library`):

- Every entry `search` gives for a query of words holds each word (a row aside: lookup's rules find those), and an
  entry asked for by its own id is that entry.
- The project source marks a class a part exactly when a chain of bases within the files reaches Part, Assembly
  or a part class aicad exports, whatever order the classes are written in.

    uv run pytest tests/library/test_fuzz_library.py --hypothesis-profile=fuzz
"""
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import library
from aicad.library import scan

_ENTRIES = library.entries()
words = st.lists(st.sampled_from(["gland", "m16", "spring", "nema", "cabinet", "bolt", "door", "plate", "x", "2",
                                  "o", "ring", "seal", "hinge", "panel", "zz"]), min_size=1, max_size=3)


@given(words)
def test_every_word_matched_entry_holds_every_word(ws):
    for e in library.search(" ".join(ws)):
        if e.ref == "row" and e.source in ("aicad", "aicad.parts"):
            continue
        assert all(w in e.haystack() for w in ws), (ws, e.id)


@given(st.sampled_from(_ENTRIES))
def test_an_entry_found_by_its_id_is_itself(e):
    assert library.find(e.id) == e
    assert library.Entry(**{k: v for k, v in e.to_dict().items() if k not in ("params", "words")},
                         params=e.params, words=e.words, ref=e.ref) == e


NAMES = [f"C{i}" for i in range(8)]


@settings(deadline=None, max_examples=40)
@given(st.lists(st.sampled_from(NAMES + ["Part", "Assembly", "Nema", "object", "Plain"]), min_size=8, max_size=8),
       st.permutations(range(8)))
def test_a_class_is_a_part_exactly_when_its_bases_reach_one(tmp_path_factory, bases, order):
    root = tmp_path_factory.mktemp("proj")
    (root / "project.toml").write_text("")
    body = ["from aicad import Assembly, Part", "from aicad.parts import Nema", "class Plain: pass"]
    body += [f"class {NAMES[i]}({bases[i]}): pass" for i in order]
    (root / "a.py").write_text("\n".join(body) + "\n")
    expected, changed = set(), True
    while changed:
        changed = False
        for i, name in enumerate(NAMES):
            if name not in expected and (bases[i] in ("Part", "Assembly", "Nema") or bases[i] in expected):
                expected.add(name)
                changed = True
    known = frozenset({"Nema"})
    found = {node.name for _, node, _, _ in scan.classes(root, known)}
    assert found == expected
