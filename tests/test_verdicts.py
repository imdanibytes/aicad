"""Cached verdicts (`aicad.verdicts`): a build whose whole tree hits the
cache takes its lint diagnostics and check results from it, with the same
reply as linting and checking again; a scoped `allow(code, on=x)` covers a
cached diagnostic as it covered the fresh one; anything the key does not
cover is linted afresh."""
import json
import os
import shutil
import textwrap
from pathlib import Path

import pytest

import aicad._build as build_module
from aicad import mm
from aicad.cache import BuildCache
from aicad.profile import Profile
from aicad.project import build_file
from aicad import verdicts
from aicad.checks import PASS, CheckResult
from aicad.core.foretold import Foretold
from aicad.verdicts import load

FINS = """
from aicad import Box, Datum, Part, check, mm


class Fins(Part):
    process = "fdm"

    def build(self):
        self.base = Box(60 * mm, 20 * mm, 5 * mm)
        self.deck = Datum.offset(self.base.top, 0 * mm)
        self.fin_a = Box(0.5 * mm, 20 * mm, 10 * mm).on(self.deck, offset=(-20 * mm, 0 * mm))
        self.fin_b = Box(0.5 * mm, 20 * mm, 10 * mm).on(self.deck, offset=(20 * mm, 0 * mm))
        self.allow("thin-wall", reason="a vent louvre", on=self.fin_a)
        self.allow("thin-wall", reason="the base is thick", on=self.base)

    def checks(self):
        yield check("plain", True, measured=3 * mm)
"""


@pytest.fixture
def lints(monkeypatch) -> list:
    """Each part path `build()` lints, as it lints it."""
    ran, real = [], build_module.lint
    monkeypatch.setattr(build_module, "lint", lambda built, profile, kept: ran.append(built.part.path) or real(built, profile, kept))
    return ran


def _project(root: Path, text: str) -> Path:
    (root / "parts").mkdir(parents=True)
    (root / "parts" / "fins.py").write_text(textwrap.dedent(text))
    (root / "project.toml").write_text("")
    return root


def _reply(result) -> tuple[str, str]:
    data = result.to_dict()
    data.pop("cache")
    return json.dumps(data, sort_keys=True), str(result)


def test_a_full_hit_reads_the_verdicts_and_replies_the_same(tmp_path, lints):
    root, cache = _project(tmp_path, FINS), BuildCache(None)
    first = build_file("parts/fins.py", root=root, cache=cache)
    second = build_file("parts/fins.py", root=root, cache=cache)
    assert lints == ["fins"]  # the second build linted nothing
    assert _reply(second) == _reply(first)
    walls = sorted((d.message, d.suppressed_reason) for d in second.diagnostics if d.code == "thin-wall")
    assert [("fin_a" in m, "fin_b" in m, reason) for m, reason in walls] == [(True, False, "a vent louvre"),
                                                                             (False, True, None)]
    unused = [d.message for d in second.diagnostics if d.code == "unused-allow"]
    assert unused == ["fins: allow('thin-wall', on=fins.base) suppressed nothing: no thin-wall diagnostic flagged "
                      "only fins.base; remove it"]
    assert [(c.name, c.measured) for c in second.checks] == [("plain", 3 * mm)]


def test_the_verdicts_are_kept_on_disk(tmp_path, lints):
    root = _project(tmp_path, FINS)
    first = build_file("parts/fins.py", root=root, cache=BuildCache.for_root(root))
    second = build_file("parts/fins.py", root=root, cache=BuildCache.for_root(root))  # another process's
    assert lints == ["fins"] and _reply(second) == _reply(first)


def test_a_profile_field_no_part_key_holds_lints_again(tmp_path, lints):
    """`min_wall` is read by the lints alone, never by a part's recording, so
    no part key holds it: the verdict key holds the whole profile."""
    root, cache = _project(tmp_path, FINS), BuildCache(None)
    build_file("parts/fins.py", root=root, cache=cache)
    thinner = build_file("parts/fins.py", root=root, cache=cache,
                         profile=Profile(sections={"fdm": {"min_wall": 0.4 * mm}}))
    assert lints == ["fins", "fins"]
    assert not [d for d in thinner.diagnostics if d.code == "thin-wall"]


def test_a_value_with_no_exact_json_form_is_checked_again(tmp_path, lints):
    root, cache = _project(tmp_path, FINS.replace("measured=3 * mm", "measured={'a': 1}")), BuildCache(None)
    first = build_file("parts/fins.py", root=root, cache=cache)
    second = build_file("parts/fins.py", root=root, cache=cache)
    assert lints == ["fins", "fins"]  # not stored, so linted and checked again
    assert _reply(second) == _reply(first)


def test_a_debug_build_is_keyed_apart(tmp_path, lints):
    """An error's `detail` is recorded only by a debug build."""
    root, cache = _project(tmp_path, FINS), BuildCache(None)
    build_file("parts/fins.py", root=root, cache=cache)
    build_file("parts/fins.py", root=root, cache=cache, debug=True)
    assert lints == ["fins", "fins"]


def test_another_checkout_of_aicad_is_keyed_apart(monkeypatch):
    """A diagnostic's source may point into the aicad package, so a copy of
    the same files elsewhere does not replay it."""
    import aicad.cache as cache_module

    here = BuildCache(None).verdict_key("root", Profile(), False)
    monkeypatch.setattr(cache_module, "_PACKAGE", Path("/elsewhere/aicad"))
    assert BuildCache(None).verdict_key("root", Profile(), False) != here


@pytest.mark.parametrize("data", [b"", b"not json", b'{"format": 99}', b'{"format": 1, "linted": true}',
                                  b'{"format": 1, "linted": true, "diagnostics": [{"level": "nope"}], "checks": []}'])
def test_an_entry_that_does_not_read_is_a_miss(data):
    assert load(data) is None


LIMIT = """
from aicad import Box, Part, check, mm, read_project_file


class Fins(Part):
    def build(self):
        self.base = Box(60 * mm, 20 * mm, 5 * mm)

    def checks(self):
        limit = float(read_project_file("limit.txt"))
        yield check("under the limit", limit < 5, measured=limit * mm)
"""


def _limited(result) -> list:
    return [(c.status, c.measured) for c in result.checks if c.name == "under the limit"]


def test_a_project_file_a_check_reads_is_read_again_before_its_verdicts_replay(tmp_path, lints):
    """A check's `read_project_file` read is in no part key (the keys are
    made before the checks run): the entry lists it and is a miss once the
    file changed."""
    root, cache = _project(tmp_path, LIMIT), BuildCache(None)
    (root / "limit.txt").write_text("3")
    first = build_file("parts/fins.py", root=root, cache=cache)
    same = build_file("parts/fins.py", root=root, cache=cache)
    assert lints == ["fins"] and _reply(same) == _reply(first)  # unchanged: served from the cache
    (root / "limit.txt").write_text("9")
    changed = build_file("parts/fins.py", root=root, cache=cache)
    assert lints == ["fins", "fins"]
    assert _limited(first) == [("pass", 3 * mm)] and _limited(changed) == [("fail", 9 * mm)]


def test_a_project_file_a_check_reads_is_read_again_from_a_disk_cache(tmp_path, lints):
    root = _project(tmp_path, LIMIT)
    (root / "limit.txt").write_text("3")
    first = build_file("parts/fins.py", root=root, cache=BuildCache.for_root(root))
    (root / "limit.txt").write_text("9")
    changed = build_file("parts/fins.py", root=root, cache=BuildCache.for_root(root))  # another process's
    assert lints == ["fins", "fins"]
    assert _limited(first) == [("pass", 3 * mm)] and _limited(changed) == [("fail", 9 * mm)]
    again = build_file("parts/fins.py", root=root, cache=BuildCache.for_root(root))
    assert lints == ["fins", "fins"] and _reply(again) == _reply(changed)


ASKS = """
from aicad import Box, Part, check, mm
from aicad.analysis.program import Program, ProgramError


class Fins(Part):
    def build(self):
        self.base = Box(60 * mm, 20 * mm, 5 * mm)

    def checks(self):
        try:
            found = Program("Beamline", "aicad-beamline", install="").version
        except ProgramError:
            found = ""
        yield check("asked", found == "3.1", measured=found or "none")
"""


def test_a_program_put_on_the_machine_or_updated_is_asked_again(tmp_path, monkeypatch):
    root, cache, tools = _project(tmp_path / "p", ASKS), BuildCache(None), tmp_path / "tools"
    tools.mkdir()
    monkeypatch.setenv("PATH", f"{tools}{os.pathsep}{os.environ['PATH']}")

    def asked():
        [c] = build_file("parts/fins.py", root=root, cache=cache).checks
        return c.passed

    def put(name, version):
        real = tools / name
        real.write_text(f"#!/bin/sh\necho beamline {version}\n")
        real.chmod(0o755)
        (tools / "aicad-beamline").unlink(missing_ok=True)
        (tools / "aicad-beamline").symlink_to(real)
    assert not asked()
    put("one", "3.1")
    assert asked()
    monkeypatch.setattr("aicad.verdicts.load", lambda data, load=verdicts.load: load(data) or pytest.fail("not kept"))
    assert asked()  # the same program: replayed
    monkeypatch.setattr("aicad.verdicts.load", load)
    put("two", "4.0")
    assert not asked()  # updated


def test_a_copied_project_reads_its_own_project_files(tmp_path, lints):
    """A project copied with its `.aicad/cache` and then edited only in the
    copy checks again there: the copy's entry never re-reads the
    original's file."""
    original = _project(tmp_path / "original", LIMIT)
    (original / "limit.txt").write_text("3")
    first = build_file("parts/fins.py", root=original, cache=BuildCache.for_root(original))
    copy = tmp_path / "copy"
    shutil.copytree(original, copy)
    (copy / "limit.txt").write_text("9")
    copied = build_file("parts/fins.py", root=copy, cache=BuildCache.for_root(copy))
    assert lints == ["fins", "fins"]
    assert _limited(first) == [("pass", 3 * mm)] and _limited(copied) == [("fail", 9 * mm)]
    assert all(str(original) not in (c.source or "") for c in copied.checks)


def test_a_project_file_a_check_could_not_read_is_read_again(tmp_path, lints):
    root, cache = _project(tmp_path, LIMIT), BuildCache(None)
    missing = build_file("parts/fins.py", root=root, cache=cache)
    (root / "limit.txt").write_text("3")
    found = build_file("parts/fins.py", root=root, cache=cache)
    assert lints == ["fins", "fins"]
    assert _limited(missing) != _limited(found) == [("pass", 3 * mm)]


def _link(link: Path, target: Path) -> None:
    """`link` -> `target`, replacing it; skips the test where symlinks cannot be made."""
    link.unlink(missing_ok=True)
    try:
        os.symlink(target, link)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not available here")


def test_a_retargeted_link_a_check_reads_is_read_again(tmp_path, lints):
    """The entry re-reads the path the check opened, through the link, as
    `read_project_file` would, not the file it pointed to then."""
    root, cache = _project(tmp_path, LIMIT), BuildCache(None)
    (root / "a.txt").write_text("3")
    (root / "b.txt").write_text("9")
    _link(root / "limit.txt", root / "a.txt")
    first = build_file("parts/fins.py", root=root, cache=cache)
    _link(root / "limit.txt", root / "b.txt")
    retargeted = build_file("parts/fins.py", root=root, cache=cache)
    assert lints == ["fins", "fins"]
    assert _limited(first) == [("pass", 3 * mm)] and _limited(retargeted) == [("fail", 9 * mm)]


def test_a_link_out_of_the_root_then_into_it_is_read_again(tmp_path, lints):
    """A read refused as outside the root is listed too: pointed inside, it
    reads."""
    root, cache = _project(tmp_path / "project", LIMIT), BuildCache(None)
    (tmp_path / "outside.txt").write_text("1")
    (root / "a.txt").write_text("3")
    _link(root / "limit.txt", tmp_path / "outside.txt")
    refused = build_file("parts/fins.py", root=root, cache=cache)
    _link(root / "limit.txt", root / "a.txt")
    inside = build_file("parts/fins.py", root=root, cache=cache)
    assert lints == ["fins", "fins"]
    assert _limited(refused) != _limited(inside) == [("pass", 3 * mm)]


NESTED = """
from aicad import Box, Part, build, check, mm, read_project_file


class Inner(Part):
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 5 * mm)

    def checks(self):
        limit = float(read_project_file("limit.txt"))
        yield check("under the limit", limit < 5, measured=limit * mm)


class Fins(Part):
    def build(self):
        self.base = Box(60 * mm, 20 * mm, 5 * mm)

    def checks(self):
        inner = build(Inner())
        yield check("under the limit", all(c.status == "pass" for c in inner.checks), measured=inner.checks[0].measured)
"""


def test_a_project_file_a_build_inside_a_check_reads_is_read_again(tmp_path, lints):
    """A `build()` inside a check keeps its own reads and hands them to the
    build checking."""
    root, cache = _project(tmp_path, NESTED), BuildCache(None)
    (root / "limit.txt").write_text("3")
    first = build_file("parts/fins.py:Fins", root=root, cache=cache)
    (root / "limit.txt").write_text("9")
    changed = build_file("parts/fins.py:Fins", root=root, cache=cache)
    assert lints.count("fins") == 2
    assert _limited(first) == [("pass", 3 * mm)] and _limited(changed) == [("fail", 9 * mm)]


def test_a_format_1_entry_is_a_miss():
    """Format 1 listed no project files read by the checks."""
    assert load(b'{"format":1,"linted":true,"diagnostics":[],"checks":[]}') is None


OVERLAP = """
from aicad import Assembly, Box, Part, mm, no_interference


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


class Pair(Assembly):
    def build(self):
        self.a = Block().at(0 * mm, 0 * mm)
        self.b = Block().at(6 * mm, 0 * mm)

    def checks(self):
        yield no_interference(self.a, self.b)
"""


def test_a_replayed_check_keeps_its_marks_and_local_location(tmp_path, lints):
    """A check carries the faces it marks for `render --highlight diagnostics`
    and its location in the checking part's frame, which the text prints
    (L1): a replayed check keeps both."""
    root, cache = _project(tmp_path, OVERLAP), BuildCache(None)
    first = build_file("parts/fins.py:Pair", root=root, cache=cache)
    second = build_file("parts/fins.py:Pair", root=root, cache=cache)
    assert lints == ["pair"]
    [fresh], [replayed] = first.checks, second.checks
    assert fresh.status == "fail" and fresh.marks and fresh.local_location is not None
    assert (replayed.marks, replayed.local_location) == (fresh.marks, fresh.local_location)
    assert _reply(second) == _reply(first)


ALLOW_BY_ENV = FINS.replace('''        self.allow("thin-wall", reason="a vent louvre", on=self.fin_a)
        self.allow("thin-wall", reason="the base is thick", on=self.base)''', '''        import os
        if os.environ.get("FINS_ALLOW"):  # a condition no key sees
            self.allow("thin-wall", reason="a vent louvre", on=self.fin_a)''')


def test_allows_no_key_shows_are_keyed_apart(tmp_path, lints, monkeypatch):
    """A stored diagnostic's scoped allows are kept as indices into the
    tree's allows, so the verdict key holds the allows themselves: a tree
    whose allows changed under the same part keys is linted again."""
    assert ALLOW_BY_ENV != FINS
    root, cache = _project(tmp_path, ALLOW_BY_ENV), BuildCache(None)
    monkeypatch.delenv("FINS_ALLOW", raising=False)
    plain = build_file("parts/fins.py", root=root, cache=cache)
    monkeypatch.setenv("FINS_ALLOW", "1")
    allowed = build_file("parts/fins.py", root=root, cache=cache)
    assert lints == ["fins", "fins"]
    reasons = lambda r: sorted(str(d.suppressed_reason) for d in r.diagnostics if d.code == "thin-wall")  # noqa: E731
    assert reasons(plain) == ["None", "None"] and reasons(allowed) == ["None", "a vent louvre"]


def test_a_part_class_defined_in_a_function_is_never_replayed(lints):
    """Its closure can change what its `build()` or `checks()` do, and no
    key sees a closure."""
    from aicad import Box, Part, build, check

    limit = [5]

    class Local(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

        def checks(self):
            yield check("under the limit", 3 < limit[0])

    cache = BuildCache(None)
    assert build(Local(), cache=cache).ok
    limit[0] = 2
    assert not build(Local(), cache=cache).ok
    assert lints == ["local", "local"]


SOURCED = FINS.replace("from aicad import Box, Datum, Part, check, mm", """from aicad import Box, Datum, Part, check, mm
from aicad.cards import Source, sourced

HOLDING = sourced(0.48 * mm, Source("a maker's table", "p. 9", "maker"))""").replace("measured=3 * mm",
                                                                                     "measured=HOLDING")


def test_a_sourced_value_is_stored_as_its_plain_quantity(tmp_path, lints):
    """G2b final fixes (P-perf): a card's `Sourced` value (a Quantity with its source) in a check's measured or
    inputs left the verdicts unstored, so every build of a drive checked again (53s on the plotter after-probe).
    It equals its plain quantity, and is stored as one."""
    assert SOURCED != FINS
    root, cache = _project(tmp_path, SOURCED), BuildCache(None)
    first = build_file("parts/fins.py", root=root, cache=cache)
    second = build_file("parts/fins.py", root=root, cache=cache)
    assert lints == ["fins"]  # the second build replayed the verdicts
    assert _reply(second) == _reply(first)


def test_an_array_reading_is_stored_as_its_plain_number():
    """A check that read its figure straight from an array was measured again by every build, and with it the whole
    build's verdicts were never kept (the fan's `turns(rotor)`)."""
    import numpy as np

    for value, plain in ((np.float64(0.1), 0.1), (np.float32(0.5), 0.5), (np.int64(3), 3), (np.bool_(True), True)):
        check = CheckResult("turns(rotor)", "fan", PASS, "clear", measured=value, location=(value, 0.0, 0.0))
        back, _ = verdicts.load_check(verdicts.dump_check(check, []))
        assert back.measured == plain and type(back.measured) is type(plain) and back.location[0] == plain


def test_a_sourced_input_is_stored():
    from aicad.cards import Source, sourced
    from aicad.checks import CheckResult, Input
    from aicad.verdicts import dump

    torque = sourced(0.48 * mm, Source("a maker's table", "p. 9", "maker"))
    result = CheckResult(name="drives(motor)", path="axis", status="pass", message="x5.7", measured=torque,
                         inputs=(Input("holding", torque, "datasheet", "a maker's table, p. 9"),))
    [replayed] = load(dump([], [result], True, [], []))[1]
    assert replayed.measured == torque and replayed.inputs == result.inputs
    assert str(replayed.inputs[0]) == str(result.inputs[0])


def test_a_measurement_that_broke_is_a_failure_no_cache_keeps(tmp_path, monkeypatch):
    """#260: a bug in a measurer fails its check for that build alone, not every later one from the cache."""
    from aicad.kernel.measure import run

    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "plate.py").write_text(
        "from aicad import Box, Part, mm\nfrom aicad.checks import min_wall\n\n\nclass Plate(Part):\n"
        "    def build(self):\n        self.b = Box(20 * mm, 20 * mm, 4 * mm)\n\n"
        "    def checks(self):\n        yield min_wall(2 * mm)\n")

    def once():
        [check] = build_file("parts/plate.py", root=tmp_path, cache=BuildCache(tmp_path / "cache")).checks
        return check

    def broken(node, decl, call):
        raise AttributeError("no such thing")

    with monkeypatch.context() as patched:
        patched.setattr(run, "function", lambda name: broken)
        check = once()
        assert check.broke and check.status == "fail" and "failed to measure" in check.message
    assert once().passed


def test_a_reads_lints_replay_apart_from_a_builds(tmp_path, lints):
    """#34: `render` and `measure` build with no checks; an unchanged model is linted once for them, and a build that
    checks never takes their entry for its own."""
    root = _project(tmp_path, FINS)
    first = build_file("parts/fins.py", root=root, cache=BuildCache(tmp_path / "cache"), checks=False)
    second = build_file("parts/fins.py", root=root, cache=BuildCache(tmp_path / "cache"), checks=False)
    assert lints == ["fins"] and _reply(second) == _reply(first) and not second.checked
    built = build_file("parts/fins.py", root=root, cache=BuildCache(tmp_path / "cache"))
    assert lints == ["fins", "fins"] and [c.name for c in built.checks] == ["plain"]


def test_a_kept_check_foretells_what_it_did():
    """`aicad canary` reads the same sheet from kept results as from fresh ones."""
    said = Foretold("gap", "a caliper", "mm", "together", 1.0, None, None, 0.5, None, ("rig.a",), ("a guess (typical)",))
    check = CheckResult("gap", "rig", PASS, "gap is 1mm", foretells=(said,))
    [back] = load(verdicts.dump([], [check], True, [], []))[1]
    assert back.foretells == (said,)
