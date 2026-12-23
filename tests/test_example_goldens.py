"""The examples' goldens' bookkeeping (`tests/examples/golden.py`), read without building anything: every example
target has exactly one golden test, bound in its example's own test file in `tests/examples/`; every golden has its
target (one whose target is gone, an example renamed or removed, is stale: delete it on purpose); and the help's
golden, the index and every `aicad help <topic>` page, `project` among them, is unchanged.

Re-record the help on purpose: `AICAD_RECORD_GOLDEN=1 uv run pytest tests/test_example_goldens.py`."""
import ast
from collections import defaultdict
from pathlib import Path

from tests.examples.golden import GOLDEN, RECORD, REPO, _read, _rel, _write, golden_path, targets

EXAMPLE_TESTS = Path(__file__).resolve().parent / "examples"


def _bound() -> dict[str, list[str]]:
    """{target: [the test files binding it]}: each `test_unchanged = golden_test(...)` in `tests/examples/test_*.py`."""
    found = defaultdict(list)
    for path in sorted(EXAMPLE_TESTS.glob("test_*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = {t.id: node.value.value for node in tree.body if isinstance(node, ast.Assign)
                 and isinstance(node.value, ast.Constant) for t in node.targets if isinstance(t, ast.Name)}
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "golden_test"):
                for arg in node.args:  # a target written out, or a module constant naming it (TARGET)
                    found[names[arg.id] if isinstance(arg, ast.Name) else arg.value].append(path.name)
    return found


def test_every_target_has_exactly_one_golden_test():
    bound = _bound()
    missing = [t for t in targets() if t not in bound]
    assert not missing, f"targets with no golden test (bind `test_unchanged = golden_test(...)` in its example's " \
                        f"tests/examples/test_<example>.py): {missing}"
    twice = {t: files for t, files in bound.items() if len(files) > 1}
    assert not twice, f"targets bound more than once: {twice}"
    unknown = sorted(set(bound) - set(targets()))
    assert not unknown, f"golden tests of no target: {unknown}"


def test_each_golden_test_is_bound_as_test_unchanged():
    for path in sorted(EXAMPLE_TESTS.glob("test_*.py")):
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            value = getattr(node, "value", None)
            if isinstance(value, ast.Call) and getattr(value.func, "id", None) == "golden_test":
                assert isinstance(node, ast.Assign) and [t.id for t in node.targets] == ["test_unchanged"], path.name


def test_every_golden_has_its_target():
    want = {golden_path(t).name for t in targets()}
    stale = sorted(p.name for p in GOLDEN.glob("*.json.gz") if p.name not in want and p.name != "help.json.gz")
    assert not stale, f"goldens with no target: {stale}"


def _help() -> dict:
    """Every help page with no project loaded: the kits of the last one built in this process stay registered until
    the next load, and the pages list them."""
    from aicad import project
    from aicad.help.pages import help_index_text, topic_names, topic_text

    project._purge()
    return {"index": help_index_text(), **{t: topic_text(t) for t in topic_names()}}


def test_help_unchanged():
    got = _rel(_help(), REPO)
    path = GOLDEN / "help.json.gz"
    if RECORD:
        _write(path, got)
        return
    assert path.exists(), "no help golden: record it on purpose (AICAD_RECORD_GOLDEN=1)"
    want = _read(path)
    assert got.keys() == want.keys(), f"help topics differ: new {sorted(got.keys() - want.keys())}, " \
                                      f"gone {sorted(want.keys() - got.keys())}"
    for topic in got:
        assert got[topic] == want[topic], f"aicad help {topic} differs"
