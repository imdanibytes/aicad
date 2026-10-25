"""M6c Task 2 fuzz (spec 2026-10-24-aicad-m6c-scale-design.md §11): for random part trees, the printed tree fits
`TREE_BUDGET`, every node is reachable by a path it names (printed, inside a printed range, or below a marker's
`inspect PATH`), and a tree that fits prints in full; a collapsed diagnostic list expands back to exactly the
original; a failure over patterns names its first pairs and counts all of them. `ci` and `fuzz` profiles
(`tests/conftest.py`): `--hypothesis-profile=fuzz` for the long run."""
import itertools
import re

from hypothesis import given
from hypothesis import strategies as st

from aicad.diagnostics import PAIRS_SHOWN, Diagnostic, alike_groups, alike_row, clash_text
from aicad.replies import TREE_BUDGET, _own_lines, class_counts, _part_lines, _short_own, inspect_text, paged_tree, short_tree

# --- random trees --------------------------------------------------------------------------------------------------


@st.composite
def specs(draw, level=0):
    """A part's shape: `(class, features, children)`, each child `("one", spec)` or `("pattern", count, spec,
    odd, cut)` (`odd`: an instance index given an extra feature, so it differs, or None; `cut`: an instance a Cut
    changed, which the text does not print but must tell apart, or None)."""
    features = draw(st.integers(0, 3))
    children = []
    if level < 3:
        for _ in range(draw(st.integers(0, 4 if level == 0 else 2))):
            child = draw(specs(level + 1))
            if draw(st.booleans()):
                count = draw(st.integers(2, 40 if level == 0 else 5))
                odd = draw(st.none() | st.integers(0, count - 1))
                cut = draw(st.none() | st.integers(0, count - 1))
                children.append(("pattern", count, child, odd, cut))
            else:
                children.append(("one", child))
    return (f"C{draw(st.integers(0, 5))}", features, children)


def materialize(spec, path, extra=0, pattern=None, index=None) -> dict:
    cls, features, children = spec
    node = {"path": path, "class": cls, "source": f"/p/{cls}.py:{features + 1}", "params": {}, "ports": [],
            "features": [{"path": f"{path}.f{i}", "type": "Box", "source": "/p/x.py:9"}
                         for i in range(features + extra)],
            "children": [], "kind": "assembly" if children else "part", "placement": None}
    if pattern is not None:
        node["pattern"], node["index"] = pattern, index
    for j, child in enumerate(children):
        if child[0] == "one":
            node["children"].append(materialize(child[1], f"{path}.s{j}"))
        else:
            _, count, sub, odd, cut = child
            for i in range(count):
                node["children"].append(materialize(sub, f"{path}.p{j}[{i}]", int(i == odd), f"{path}.p{j}", i))
                node["children"][-1]["cut_by"] = [f"{path}.c{j}"] if i == cut else []
    return node


def size(node) -> int:
    return 1 + sum(map(size, node["children"]))


trees = specs().map(lambda s: materialize(s, "m")).filter(lambda t: size(t) <= 800)


def walk(node, ancestors=()):
    yield node, ancestors
    for child in node["children"]:
        yield from walk(child, ancestors + (node["path"],))


def expand(path: str) -> set[str]:
    """`a.p0[0-2,5].s1` -> its paths (`a.p0[0].s1`, ...): every bracket's runs."""
    cells = re.split(r"\[([0-9,\-]+)\]", path)
    choices = []
    for i, cell in enumerate(cells):
        if i % 2 == 0:
            choices.append([cell])
            continue
        values = []
        for run in cell.split(","):
            a, _, b = run.partition("-")
            values += [f"[{v}]" for v in range(int(a), int(b or a) + 1)]
        choices.append(values)
    return {"".join(p) for p in itertools.product(*choices)}


_HEAD = re.compile(r"^ *part (\S+) ")
_SHORT = re.compile(r"^ *(\S+)  ")
_BELOW = re.compile(r"\(\+\d+ parts? below: (?:inspect ([^\s,)]+))?[^)]*\)")


def counted(tree, lines) -> None:
    """A paged tree's `classes:` line (just before its trailer) counts each class's leaves; a tree that fits has
    none."""
    if not lines or not lines[-1].startswith("tree: "):
        assert not any(line.startswith("classes: ") for line in lines)
        return
    tally = {}
    for node, _ in walk(tree):
        if node is not tree and not node["children"]:
            tally[node["class"]] = tally.get(node["class"], 0) + 1
    assert lines[-2] == class_counts(tree)
    cells = lines[-2].removeprefix("classes: ").split(", ")
    shown = dict(c.split(" x") for c in cells if not c.endswith(" more"))
    assert shown.items() <= {k: str(v) for k, v in tally.items()}.items()
    assert len(shown) == len(tally) or cells[-1] == f"+{len(tally) - len(shown)} more"


def reachable(tree, lines, head) -> None:
    named, below = set(), set()
    for line in lines:
        m = head.match(line)
        if m:
            named |= expand(m.group(1))
        for b in _BELOW.findall(line):
            below |= expand(b) if b else set()
            if m:  # a collapsed range's marker names its first instance: inspect any of them the same way
                below |= expand(m.group(1))
    for node, ancestors in walk(tree):
        assert node["path"] in named or any(a in below for a in ancestors), node["path"]
    for path in below:  # each marker names a part that is printed itself
        assert path in named


@given(trees)
def test_the_inspected_tree_fits_names_every_node_and_prints_in_full_when_it_fits(tree):
    lines = inspect_text({"kind": "part", "node": tree}, "/p")
    full = _part_lines(tree, "/p")
    if len("\n".join(full).encode()) <= TREE_BUDGET:
        assert lines == full
    assert len("\n".join(lines).encode()) <= TREE_BUDGET
    reachable(tree, lines, _HEAD)
    counted(tree, lines)
    own = _own_lines(tree, "/p", 0)  # the inspected node's own lines are whole, whatever is shed below it
    assert [lines[0].split("  (+")[0], *lines[1:len(own)]] == own
    cut = {n["path"] for n, _ in walk(tree) if n.get("cut_by")}
    for line in lines:  # an instance a Cut changed never hides in a range
        m = _HEAD.match(line)
        if m and re.search(r"\[[0-9]+[-,][0-9,\-]*\]$", m.group(1)):  # its own bracket a range (an outer one may be)
            assert not (expand(m.group(1)) & cut), line
    assert lines == inspect_text({"kind": "part", "node": tree, "kinds": ["port", "param", "feature", "part"]}, "/p")


@given(trees)
def test_the_short_tree_fits_names_every_node_and_prints_in_full_when_it_fits(tree):
    lines = short_tree(tree)
    full = []
    for node, ancestors in walk(tree):
        full += _short_own(node, len(ancestors), None, None)
    if len("\n".join(full).encode()) <= TREE_BUDGET:
        assert lines == full
    assert len("\n".join(lines).encode()) <= TREE_BUDGET
    reachable(tree, lines, _SHORT)
    counted(tree, lines)


@given(trees, st.integers(0, 3), st.sets(st.sampled_from(["part", "feature", "port", "param"]), min_size=1))
def test_an_explicit_depth_and_kinds_still_name_every_node(tree, depth, kinds):
    kinds = [k for k in ("part", "feature", "port", "param") if k in kinds]
    lines = paged_tree(tree, lambda n, level, ks, c: _part_lines_own(n, level, ks, c), depth=depth, kinds=kinds)
    reachable(tree, lines, _HEAD)


def _part_lines_own(node, level, kinds, n):
    return _own_lines(node, "/p", level, kinds, n)


# --- diagnostics ---------------------------------------------------------------------------------------------------

paths = st.tuples(st.sampled_from(["a.b", "a.c"]), st.integers(0, 6), st.none() | st.integers(0, 4))


@given(st.lists(st.tuples(paths, st.sampled_from(["is thin", "overhangs"]), st.sampled_from(["warning", "info"]),
                          st.integers(1, 2)), max_size=40, unique_by=lambda e: e[:3]))
def test_collapsed_diagnostics_expand_back_to_exactly_the_original(drawn):
    entries = []
    for (head, i, j), words, level, n in drawn:
        path = f"{head}[{i}]" + (f".s[{j}]" if j is not None else "")
        entries.append((Diagnostic(level, "thin-wall", path, f"{path} {words}", source="p.py:1"), n))
    groups = alike_groups(entries)
    assert sorted(id(d) for g in groups for d, _ in g) == sorted(id(d) for d, _ in entries)
    for group in groups:
        path, message = alike_row(group)
        assert expand(path) == {d.path for d, _ in group}  # the ranges are exactly the group
        assert len({(d.level, n) for d, n in group}) == 1
        if len(group) > 1:
            assert message.startswith(f"({len(group)} alike)  ")
            generic = message.split("  ", 1)[1]
            for d, _ in group:  # each member's message is the row's, its indices put back
                values = iter(re.findall(r"\[(\d+)\]", d.path))
                rebuilt = re.sub(r"\[(\w+)\]", lambda m: f"[{next(values)}]", generic, count=0)
                assert rebuilt == d.message


# --- a failure over patterns ---------------------------------------------------------------------------------------


@given(st.lists(st.tuples(st.integers(0, 50), st.integers(0, 50), st.sampled_from([5, 7.5])), min_size=1,
                max_size=60, unique=True))
def test_a_failure_names_its_first_pairs_and_counts_all_of_them(pairs):
    pieces = [f"a.p[{i}] and a.q[{j}] overlap by {v}mm³ in a box, bounded by a.p[{i}]: x; a.q[{j}]: y"
              for i, j, v in pairs]
    message = "; ".join(pieces) + " (99mm³ in all)"
    text = clash_text(message)
    if len(pieces) <= PAIRS_SHOWN:
        assert text == message
        return
    assert text.startswith("; ".join(pieces[:PAIRS_SHOWN]) + "; and ")
    assert text.count(" overlap by ") == PAIRS_SHOWN
    rest = len(pieces) - PAIRS_SHOWN
    assert f"and {rest} more pair" in text and text.endswith("99mm³ in all)")
    tail = text.split("; and ", 1)[1]
    if tail.startswith(f"{rest} more {'pair' if rest == 1 else 'pairs'} alike ("):
        return  # all alike: the count is the rest
    assert sum(int(n) for n in re.findall(r"(\d+) (?:alike:|others?;)", tail)) == rest
