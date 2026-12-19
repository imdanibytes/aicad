"""The test-selection tooling: the recorder behind `--record-deps`
(`tools/testing/deps_recorder.py`), the plugin's groups and map, and
`tools/affected_tests.py`'s selection from a recorded map."""
import os
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tools import affected_tests
from tools.testing import plugin

ROOT = Path(__file__).resolve().parents[1]


def _clean_env(**extra) -> dict[str, str]:
    """This process' environment without a `--record-deps` run's (when this suite is being recorded): an inner
    run must not inherit the outer recorder, which holds its sys.monitoring tool id in every subprocess."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("AICAD_TESTDEPS_")}
    path = [p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p and p != str(plugin.SITE)]
    env["PYTHONPATH"] = os.pathsep.join(path)
    return {**env, **extra}


def _lines(directory: Path) -> set[tuple[str, str, str]]:
    out = set()
    for path in directory.iterdir():
        for line in path.read_text().splitlines():
            out.add(tuple(line.split("\t")))
    return out


def test_the_recorder_attributes_what_runs_is_read_and_listed_to_the_current_test_file(tmp_path):
    # in a fresh interpreter: the recorder installs an audit hook and a monitoring tool for good
    script = textwrap.dedent(f"""
        import os, subprocess, sys
        sys.path.insert(0, {str(ROOT)!r})
        sys.path.insert(0, {str(ROOT / "src")!r})
        from tools.testing.deps_recorder import ENV_DIR, Recorder
        os.environ[ENV_DIR] = {str(tmp_path)!r}
        os.environ["PYTHONPATH"] = {str(plugin.SITE)!r} + os.pathsep + {str(ROOT / "src")!r}
        recorder = Recorder(os.path.join({str(tmp_path)!r}, "main.jsonl"))
        from aicad.core import units                     # imported before any test file: not recorded
        recorder.switch("tests/test_a.py")
        units.to_mm(2 * units.mm, "x")
        open({str(ROOT / "README.md")!r}).close()
        os.listdir({str(ROOT / "examples")!r})
        subprocess.run([sys.executable, "-c", "import aicad.core.pattern"], check=True)
        recorder.switch("tests/test_b.py")
        units.to_mm(3 * units.mm, "x")                   # ran for test_a too: reported again
        recorder.switch(None)
        units.to_mm(4 * units.mm, "x")
    """)
    subprocess.run([sys.executable, "-c", script], check=True, cwd=tmp_path, env=_clean_env())
    lines = _lines(tmp_path)
    assert ("tests/test_a.py", "run", "src/aicad/core/units.py") in lines
    assert ("tests/test_a.py", "read", "README.md") in lines
    assert ("tests/test_a.py", "list", "examples") in lines
    assert ("tests/test_a.py", "run", "src/aicad/core/pattern.py") in lines  # by the subprocess
    assert ("tests/test_b.py", "run", "src/aicad/core/units.py") in lines
    assert ("tests/test_a.py", "fn", "src/aicad/core/units.py::to_mm") in lines  # the functions of src/ it ran
    assert ("tests/test_b.py", "fn", "src/aicad/core/units.py::to_mm") in lines
    assert not any(kind == "fn" and not path.startswith("src/") for _, kind, path in lines)
    assert not any("__pycache__" in path or path.startswith(".venv/") for _, _, path in lines)
    assert {test for test, _, _ in lines} == {"tests/test_a.py", "tests/test_b.py"}


@pytest.mark.parametrize("workers", [[], ["-n", "2"]])
def test_record_deps_writes_the_map_for_the_files_it_ran(tmp_path, workers):
    target = "tests/core/test_units.py"
    env = _clean_env(AICAD_TESTDEPS_MAP=str(tmp_path / "deps.jsonl"))
    run = subprocess.run([sys.executable, "-m", "pytest", target, "-q", "--record-deps", *workers],
                         cwd=ROOT, env=env, capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
    recorded = plugin.load_map(tmp_path / "deps.jsonl")
    assert list(recorded) == [target]
    assert "src/aicad/core/units.py" in recorded[target]["run"]
    assert "to_mm" in recorded[target]["funcs"]["src/aicad/core/units.py"].split()
    assert recorded[target]["seconds"] >= 0


def test_a_file_after_another_in_its_process_keeps_no_functions(tmp_path):
    """What an earlier file imported or cached never runs again for the next one, so only a file that had its process
    to itself keeps its functions; `tools/record_map.py` gives every file a process of its own."""
    files = ["tests/core/test_units.py", "tests/core/test_patterns.py"]
    env = _clean_env(AICAD_TESTDEPS_MAP=str(tmp_path / "shared.jsonl"))
    run = subprocess.run([sys.executable, "-m", "pytest", *files, "-q", "-p", "no:randomly", "-p", "no:xdist",
                          "--record-deps"], cwd=ROOT, env=env, capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
    shared = plugin.load_map(tmp_path / "shared.jsonl")
    assert "funcs" in shared[files[0]] and "funcs" not in shared[files[1]]
    assert "src/aicad/core/pattern.py" in shared[files[1]]["run"]  # its files still: picked file by file
    env = _clean_env(AICAD_TESTDEPS_MAP=str(tmp_path / "alone.jsonl"))
    run = subprocess.run([sys.executable, "tools/record_map.py", *files, "-j", "2", "--", "-q"],
                         cwd=ROOT, env=env, capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
    alone = plugin.load_map(tmp_path / "alone.jsonl")
    assert all("funcs" in alone[f] for f in files)
    assert len(alone[files[1]]["funcs"]) >= len(shared[files[1]]["run"]) / 2


def test_groups_come_from_the_directory_and_the_file_name():
    assert plugin._groups_of("tests/kernel/test_fuzz_ops.py") == ["kernel", "fuzz"]
    assert plugin._groups_of("tests/test_cli.py") == ["toplevel"]
    assert {"kernel", "occt", "mech", "structure"} <= set(plugin.AREAS)


def test_a_group_marker_selects_its_tests():
    run = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-m", "helix", "tests/helix", "tests/refs"],
                         cwd=ROOT, env=_clean_env(), capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
    ids = [line for line in run.stdout.splitlines() if "::" in line]
    assert ids and all(i.startswith("tests/helix/") for i in ids)


def test_every_test_of_a_slow_file_is_slow(tmp_path):
    plugin.save_map({"tests/helix/test_twist.py": {"seconds": plugin.SLOW_FILE_SECONDS}}, tmp_path / "deps.jsonl")
    run = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-m", "slow", "tests/helix"],
                         cwd=ROOT, env=_clean_env(AICAD_TESTDEPS_MAP=str(tmp_path / "deps.jsonl")),
                         capture_output=True, text=True)
    ids = [line for line in run.stdout.splitlines() if "::" in line]
    assert ids and {i.split("::")[0] for i in ids} == {"tests/helix/test_twist.py"}, run.stdout + run.stderr


TESTS = ["tests/test_one.py", "tests/test_two.py", "tests/kernel/test_three.py"]
RECORDED = {
    "tests/test_one.py": {"run": ["src/aicad/core/units.py"], "read": ["examples/router/project.toml"], "seconds": 1.0},
    "tests/test_two.py": {"run": ["src/aicad/core/part.py"], "list": ["src/aicad/skills"], "seconds": 2.0},
}


def test_a_test_file_is_picked_by_what_it_ran_read_or_listed():
    def picked(*changed):
        return affected_tests.select(list(changed), RECORDED, TESTS)[0]

    # test_three has no entry: always picked until a recording has one
    assert picked("src/aicad/fab/bom.py") == ["tests/kernel/test_three.py"]
    assert "tests/test_one.py" in picked("src/aicad/core/units.py")
    assert picked("examples/router/project.toml") == ["tests/kernel/test_three.py", "tests/test_one.py"]
    assert picked("src/aicad/skills/new-skill.md") == ["tests/kernel/test_three.py", "tests/test_two.py"]
    assert picked("tests/test_two.py") == ["tests/kernel/test_three.py", "tests/test_two.py"]
    assert picked("uv.lock") == sorted(TESTS)
    # part.py imports pattern.py: a module whose code never ran is still a dependency
    assert "tests/test_two.py" in picked("src/aicad/core/pattern.py")
    _, _, unused = affected_tests.select(["docs/notes.md"], RECORDED, TESTS)
    assert unused == ["docs/notes.md"]


def test_an_examples_test_is_picked_by_its_example_not_by_aicads_code():
    """tests/examples/: a change to src/ leaves it to the unit and area tests (and CI's whole master run); a change to
    its example, to itself or to another file it ran picks it; `examples=True` picks it by src/ as any test."""
    recorded = {"tests/examples/test_router.py": {"run": ["src/aicad/fab/bom.py", "examples/router/parts/router.py",
                                                           "tests/examples/golden.py"]},
                "tests/fab/test_bom.py": {"run": ["src/aicad/fab/bom.py"]}}
    tests = sorted(recorded)

    def picked(*changed, examples=False):
        return affected_tests.select(list(changed), recorded, tests, examples=examples)[0]

    assert picked("src/aicad/fab/bom.py") == ["tests/fab/test_bom.py"]
    assert picked("src/aicad/fab/bom.py", examples=True) == tests
    assert picked("examples/router/parts/router.py") == ["tests/examples/test_router.py"]
    assert picked("tests/examples/golden.py") == ["tests/examples/test_router.py"]
    assert picked("tests/examples/test_router.py") == ["tests/examples/test_router.py"]
    assert picked("uv.lock") == tests
    _, _, unused = affected_tests.select(["src/aicad/fab/bom.py"], {"tests/examples/test_router.py":
                                                                    recorded["tests/examples/test_router.py"]},
                                         ["tests/examples/test_router.py"])
    assert unused == []  # it depends on the file: a src/ change it is not picked by is not "no test depends on"


def test_from_aicad_import_follows_the_lazy_table():
    imports = affected_tests.Imports().of("examples/wall_bracket.py")  # from aicad import M4, Bolt, ..., Part, ...
    assert {"src/aicad/__init__.py", "src/aicad/core/part.py", "src/aicad/catalog/__init__.py"} <= imports
    assert "src/aicad/kernel/evaluate.py" not in imports  # a name it does not import


PATHS = st.sampled_from(["src/aicad/a.py", "src/aicad/b.py", "src/aicad/data/c.json", "examples/x/parts/y.py",
                         "src/aicad/skills", "docs/z.md"])
ENTRY = st.fixed_dictionaries({}, optional={"run": st.lists(PATHS, unique=True), "read": st.lists(PATHS, unique=True),
                                            "list": st.lists(PATHS, unique=True),
                                            "seconds": st.floats(0, 1e4, allow_nan=False)})


def _normal(tests: dict[str, dict]) -> dict[str, dict]:
    return {t: {k: sorted(v) if isinstance(v, list) else v for k, v in e.items() if v != []} for t, e in tests.items()}


@given(st.dictionaries(st.sampled_from(TESTS), ENTRY))
def test_the_map_round_trips(tests):
    path = Path(os.environ.get("TMPDIR", "/tmp")) / f"aicad-map-{os.getpid()}.jsonl"
    try:
        plugin.save_map(_normal(tests), path)
        assert plugin.load_map(path) == _normal(tests)
    finally:
        path.unlink(missing_ok=True)


def _git(root: Path, *args: str) -> str:
    run = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=root, capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
    return run.stdout


def _clone(tmp_path: Path, origin: Path, name: str, tests: list[str]) -> Path:
    root = tmp_path / name
    _git(tmp_path, "clone", "-q", str(origin), name)
    for key, value in (("user.name", "t"), ("user.email", "t@t")):  # test_map's own git calls commit here too
        _git(root, "config", key, value)
    for test in TESTS:
        (root / test).parent.mkdir(parents=True, exist_ok=True)
        (root / test).write_text("") if test in tests else (root / test).unlink(missing_ok=True)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "tests", "--allow-empty")
    return root


def test_the_map_is_shared_through_its_own_branch_and_publishes_merge(tmp_path):
    from tools import test_map

    origin = tmp_path / "origin.git"
    _git(tmp_path, "init", "-q", "--bare", str(origin))
    one = _clone(tmp_path, origin, "one", TESTS)
    _git(one, "push", "-q", "origin", "HEAD:master")
    two = _clone(tmp_path, origin, "two", TESTS[:2])  # a checkout without tests/kernel/test_three.py
    assert not test_map.fetch(root=two, path=two / "map.jsonl")  # nothing published yet
    plugin.save_map(RECORDED, one / "map.jsonl")
    test_map.publish(root=one, path=one / "map.jsonl")
    assert test_map.fetch(root=two, path=two / "map.jsonl")
    assert plugin.load_map(two / "map.jsonl") == RECORDED
    # a narrower recording elsewhere replaces only its own entries; a test file that checkout lacks is dropped
    newer = {"tests/test_two.py": {"run": ["src/aicad/core/pattern.py"], "seconds": 3.0},
             "tests/kernel/test_three.py": {"seconds": 1.0}}
    plugin.save_map(newer, two / "map.jsonl")
    test_map.publish(root=two, path=two / "map.jsonl")
    assert test_map.fetch(root=one, path=one / "fetched.jsonl")
    assert plugin.load_map(one / "fetched.jsonl") == {"tests/test_one.py": RECORDED["tests/test_one.py"],
                                                      "tests/test_two.py": newer["tests/test_two.py"]}
    assert len(_git(one, "log", "--oneline", f"{test_map.TRACKING}").splitlines()) == 2  # one commit per publish
    assert "deps.jsonl" not in _git(one, "ls-tree", "-r", "--name-only", "HEAD")  # and never on the code branches


@given(st.dictionaries(st.sampled_from(TESTS), ENTRY), st.lists(PATHS, unique=True), st.lists(PATHS, unique=True))
def test_more_changes_never_pick_fewer_tests(recorded, changed, more):
    picked = set(affected_tests.select(changed, recorded, TESTS)[0])
    assert picked <= set(affected_tests.select(sorted({*changed, *more}), recorded, TESTS)[0])


def test_under_xdist_each_worker_runs_blas_single_threaded(tmp_path):
    probe = tmp_path / "test_probe.py"
    probe.write_text("import os\n\ndef test_env():\n    assert os.environ['OMP_NUM_THREADS'] == '1'\n"
                     "    assert os.environ['OPENBLAS_NUM_THREADS'] == '1'\n")
    env = {k: v for k, v in _clean_env().items() if not k.endswith(("_NUM_THREADS", "MAXIMUM_THREADS"))}
    run = subprocess.run([sys.executable, "-m", "pytest", "-p", "tools.testing.plugin", "-n", "1", "-q",
                          "--rootdir", str(tmp_path), "-c", os.devnull, str(probe)],
                         cwd=ROOT, env={**env, "PYTHONPATH": str(ROOT)}, capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr


def test_a_change_to_bindings_alone_names_what_it_changed():
    """#35: a kit's `__init__.py` exporting one more class changes a binding, not code."""
    old = 'from .slide import Slide\n__all__ = ["Slide"]\nX = 1\n\ndef f():\n    return X\n'
    added = 'from .slide import Slide, LinkSlide\n__all__ = ["Slide", "LinkSlide"]\nX = 1\n\ndef f():\n    return X\n'
    change = affected_tests.Change
    assert affected_tests.change_of(old, added) == change(frozenset({"Slide", "LinkSlide", "__all__"}))
    assert affected_tests.change_of(old, old.replace("X = 1", "X = 2")) == change(frozenset({"X"}))
    assert affected_tests.change_of(None, old) is None  # a new file
    assert affected_tests.change_of(old, "def (") is None


def test_a_change_inside_functions_names_the_functions():
    old = textwrap.dedent("""
        import os

        def f():
            return 1

        class C:
            size = 2

            def m(self):
                return 3

            class D:
                def n(self):
                    return 4
    """)
    change, of = affected_tests.Change, affected_tests.change_of
    assert of(old, old) == change()
    assert of(old, old.replace("return 1", "return 10")) == change(funcs=frozenset({"f"}))
    assert of(old, old.replace("return 3", "return 30")) == change(funcs=frozenset({"C.m"}))
    assert of(old, old.replace("return 4", "return 40")) == change(funcs=frozenset({"C.D.n"}))
    assert of(old, old.replace("def f():", "def f(x=1):")) == change(funcs=frozenset({"f"}))  # its signature
    assert of(old, old.replace("def m(self):\n        return 3", "def m(self):\n        return 30\n\n    def k(self):\n        return 5")) == change(frozenset({"k"}), frozenset({"C.m"}))
    gone = of(old, old.replace("def f():\n    return 1\n", ""))
    assert gone == change(frozenset({"f"}), frozenset({"f"}))  # its callers ran it, or name it
    # code that runs at import: every test that ran the module
    assert of(old, old.replace("size = 2", "size = 3")) is None  # a class's own statements
    assert of(old, old.replace("class C:", "class C(dict):")) is None  # its bases
    assert of(old, old + "\n@register\ndef g():\n    pass\n") is None  # a decorator runs at import
    assert of(old, old.replace("    def m(self):", "    def __eq__(self, other):\n        return True\n\n    def m(self):")) is None
    assert of(old, old + "\nprint(1)\n") is None


def _no_imports(monkeypatch):
    class NoImports:
        def of(self, rel):
            return set()

    monkeypatch.setattr(affected_tests, "Imports", NoImports)


def test_a_binding_change_picks_only_the_tests_that_name_it(tmp_path, monkeypatch):
    monkeypatch.setattr(affected_tests, "ROOT", tmp_path)
    _no_imports(monkeypatch)
    (tmp_path / "tests").mkdir()
    (tmp_path / "src").mkdir()
    (tmp_path / "tests/test_uses.py").write_text("from kit import LinkSlide\n")
    (tmp_path / "tests/test_other.py").write_text("from kit import Slide\n")
    (tmp_path / "tests/test_help.py").write_text("import kit\nnames = kit.__all__\n")
    (tmp_path / "src/kit.py").write_text("__all__ = ['Slide', 'LinkSlide']\n")
    tests = ["tests/test_help.py", "tests/test_other.py", "tests/test_uses.py"]
    recorded = {t: {"run": ["src/kit.py"]} for t in tests}
    changes = {"src/kit.py": affected_tests.Change(frozenset({"LinkSlide", "__all__"}))}
    picked, why, _ = affected_tests.select(["src/kit.py"], recorded, tests, changes=changes)
    assert picked == ["tests/test_help.py", "tests/test_uses.py"]  # the one reading __all__, the one naming it
    assert "names LinkSlide" in why["tests/test_uses.py"]
    assert affected_tests.select(["src/kit.py"], recorded, tests)[0] == tests  # unnarrowed: every one


def test_a_function_change_picks_only_the_tests_that_ran_it(tmp_path, monkeypatch):
    monkeypatch.setattr(affected_tests, "ROOT", tmp_path)
    _no_imports(monkeypatch)
    for t in ("tests/test_f.py", "tests/test_g.py", "tests/test_old.py", "tests/test_reads.py"):
        (tmp_path / t).parent.mkdir(exist_ok=True)
        (tmp_path / t).write_text("")
    tests = ["tests/test_f.py", "tests/test_g.py", "tests/test_old.py", "tests/test_reads.py"]
    recorded = {
        "tests/test_f.py": {"run": ["src/m.py"], "funcs": {"src/m.py": "<module> C.f"}},
        "tests/test_g.py": {"run": ["src/m.py"], "funcs": {"src/m.py": "<module> g"}},
        "tests/test_old.py": {"run": ["src/m.py"]},  # recorded before functions were: any of them
        "tests/test_reads.py": {"read": ["src/m.py"], "funcs": {}},  # it reads the text: any change
    }
    changes = {"src/m.py": affected_tests.Change(funcs=frozenset({"C.f"}))}
    picked, why, _ = affected_tests.select(["src/m.py"], recorded, tests, changes=changes)
    assert picked == ["tests/test_f.py", "tests/test_old.py", "tests/test_reads.py"]
    assert "ran C.f" in why["tests/test_f.py"]


IDENT = st.from_regex(r"[A-Z][a-z]{2,8}", fullmatch=True)


@pytest.mark.fuzz
@given(st.lists(IDENT, min_size=1, max_size=5, unique=True), IDENT)
def test_a_new_export_is_always_among_the_changed_names(names, new):
    """Fuzz (#35): exporting one more name from a module, however its other exports read, always names it, and a
    module compared with itself changes nothing."""
    body = "".join(f"from .m import {n}\n" for n in names) + f"__all__ = {names!r}\n"
    more = body + f"from .m import {new}\n"
    assert affected_tests.change_of(body, body) == affected_tests.Change()
    assert new in affected_tests.change_of(body, more).names


@pytest.mark.fuzz
@given(st.lists(IDENT, min_size=1, max_size=5, unique=True), st.data())
def test_a_function_body_changed_is_the_one_function_named(names, data):
    """Fuzz: in a module of functions and a class of methods, changing one body names that one function (as its
    `co_qualname`) and nothing else, and no binding."""
    funcs = "".join(f"def {n.lower()}():\n    return {i}\n\n" for i, n in enumerate(names))
    methods = "".join(f"    def {n.lower()}(self):\n        return {i}\n\n" for i, n in enumerate(names))
    old = f"import os\n\n{funcs}class K:\n{methods}"
    i = data.draw(st.integers(0, len(names) - 1))
    in_class = data.draw(st.booleans())
    name = names[i].lower()
    if in_class:
        new = old.replace(f"    def {name}(self):\n        return {i}\n", f"    def {name}(self):\n        return -1\n")
    else:
        new = old.replace(f"def {name}():\n    return {i}\n", f"def {name}():\n    return -1\n")
    expected = f"K.{name}" if in_class else name
    assert affected_tests.change_of(old, new) == affected_tests.Change(funcs=frozenset({expected}))
