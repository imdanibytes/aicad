"""The build cache (plan 1c Task 3, spec §5.3): per-part keys over source,
transitive project imports, params, profile, versions and child keys; each
part's local body cached as JSON plus BRep, in memory and on disk; and
`build()` recording into a fresh copy of the tree when the profile changes."""
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from aicad import M3, Box, Cylinder, Holes, Length, Part, build, clearance, mate, mm
from aicad.cache import BuildCache, key_material, part_key
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import bounds
from aicad.kernel.fingerprint import fingerprint
from aicad.profile import Profile, find_profile
from aicad.project import build_file

REPO = Path(__file__).parents[1]


# --- in-module parts -----------------------------------------------------------------------------


class Board(Part):
    thickness: Length = 1.6 * mm

    def build(self):
        self.plate = Box(30 * mm, 20 * mm, self.thickness)
        self.port("bottom", self.plate.bottom)


class Cap(Part):
    def build(self):
        self.plate = Box(12 * mm, 12 * mm, 2 * mm)
        self.port("bottom", self.plate.bottom)


class Base(Part):
    """The board is mated onto the floor's top, which a boss off to one side
    has made asymmetric: its centroid is no longer its nominal centre."""

    def build(self):
        self.floor = Box(80 * mm, 40 * mm, 4 * mm)
        self.boss = Cylinder(3 * mm, 6 * mm).on(self.floor.top, (30 * mm, 10 * mm))
        self.port("top", self.floor.top)
        self.board = Board()
        self.cap = Cap()
        mate(self.top, self.board.bottom)


class Group(Part):
    """No body of its own: only children."""

    def build(self):
        self.base = Base()


def paths(result) -> tuple[list[str], list[str]]:
    return sorted(result.cache["hits"]), sorted(result.cache["misses"])


def test_first_build_misses_and_a_second_hits_every_part():
    cache = BuildCache(None)
    first = build(Group(), cache=cache)
    assert first.ok, str(first)
    assert paths(first) == ([], ["group", "group.base", "group.base.board", "group.base.cap"])
    second = build(Group(), cache=cache)
    assert paths(second) == (["group", "group.base", "group.base.board", "group.base.cap"], [])
    assert fingerprint(second.built) == fingerprint(build(Group()).built)
    assert fingerprint(second.built) == fingerprint(first.built)


def test_the_same_instance_hits_too():
    cache = BuildCache(None)
    part = Base()
    build(part, cache=cache)
    again = build(part, cache=cache)
    assert paths(again)[1] == []
    assert again.built.faces(part.floor.top)


def test_without_a_cache_the_result_has_no_cache_stats():
    result = build(Cap())
    assert result.cache is None
    assert "cache" not in result.to_dict()
    cached = build(Cap(), cache=BuildCache(None))
    assert cached.to_dict()["cache"] == {"hits": [], "misses": ["cap"]}


def test_a_profile_change_makes_everything_miss():
    cache = BuildCache(None)
    build(Group(), Profile(), cache=cache)
    other = build(Group(), Profile(min_wall=1 * mm), cache=cache)
    assert paths(other)[0] == []
    assert len(paths(other)[1]) == 4


def test_changing_one_childs_param_misses_only_it_and_its_ancestors():
    class Pair(Part):
        t: Length = 1.6 * mm

        def build(self):
            self.board = Board(thickness=self.t)
            self.cap = Cap()

    class Outer(Part):
        t: Length = 1.6 * mm

        def build(self):
            self.pair = Pair(t=self.t)
            self.other = Cap()

    cache = BuildCache(None)
    build(Outer(), cache=cache)
    result = build(Outer(t=2 * mm), cache=cache)
    assert paths(result) == (["outer.other", "outer.pair.cap"], ["outer", "outer.pair", "outer.pair.board"])
    assert fingerprint(result.built) == fingerprint(build(Outer(t=2 * mm)).built)


def test_placement_on_a_cached_body_equals_placement_on_a_fresh_one():
    cache = BuildCache(None)
    build(Base(), cache=cache)
    cached = build(Base(), cache=cache)
    fresh = build(Base())
    assert paths(cached)[1] == []
    board_cached, board_fresh = cached.built.children["board"], fresh.built.children["board"]
    assert bounds(board_cached.body.shape) == pytest.approx(bounds(board_fresh.body.shape), abs=1e-9)
    # the board sits on the floor's *nominal* centre (0, 0), not on the
    # top face's centroid, which the boss has pulled aside
    x0, y0, z0, x1, y1, z1 = bounds(board_cached.body.shape)
    assert ((x0 + x1) / 2, (y0 + y1) / 2, z0) == pytest.approx((0, 0, 4), abs=1e-6)
    # the frames survived the round trip (nominal, not re-derived)
    part = cached.built.part
    assert cached.built.local_body.frames[part.floor.top.tag] == fresh.built.local_body.frames[
        fresh.built.part.floor.top.tag
    ]


def test_evaluate_takes_a_cache_too():
    cache = BuildCache(None)
    stats = {"hits": [], "misses": []}
    evaluate(Cap(), cache, stats=stats)
    stats = {"hits": [], "misses": []}
    built = evaluate(Cap(), cache, stats=stats)
    assert stats == {"hits": ["cap"], "misses": []}
    assert fingerprint(built) == fingerprint(evaluate(Cap()))


def test_a_part_without_a_source_file_is_never_cached():
    namespace = {"__name__": "not_a_real_module"}
    exec(textwrap.dedent("""
        from aicad import Box, Part, mm
        class Ghost(Part):
            def build(self):
                self.body = Box(5 * mm, 5 * mm, 5 * mm)
    """), namespace)
    Ghost = namespace["Ghost"]
    assert part_key(Ghost(), Profile()) is None
    cache = BuildCache(None)
    build(Ghost(), cache=cache)
    assert paths(build(Ghost(), cache=cache)) == ([], ["ghost"])


# --- the key -------------------------------------------------------------------------------------


def test_key_material_names_every_input():
    material = key_material(Base(), Profile())
    assert set(material) == {"class", "module", "sources", "params", "profile", "versions", "children"}
    assert material["class"] == "Base"
    assert material["module"].endswith("test_cache.py")
    assert set(material["versions"]) >= {"aicad", "build123d", "OCP", "catalog", "format"}
    assert [name for name, _ in material["children"]] == ["board", "cap"]
    assert part_key(Base(), Profile()) == part_key(Base(), Profile())
    assert len(part_key(Base(), Profile())) == 64


def test_params_are_keyed_at_full_precision():
    # str() of a Quantity is rounded to 6 significant digits; the key is not
    a = part_key(Board(thickness=1.6 * mm), Profile())
    b = part_key(Board(thickness=1.6000001 * mm), Profile())
    assert a != b


def test_profile_dump_is_canonical():
    fits_a = {"clearance": 0.3 * mm, "close": 0.15 * mm, "press": -0.1 * mm}
    fits_b = dict(reversed(list(fits_a.items())))
    assert part_key(Cap(), Profile(fits=fits_a)) == part_key(Cap(), Profile(fits=fits_b))
    assert part_key(Cap(), Profile()) != part_key(Cap(), Profile(nozzle=0.6 * mm))


# --- projects on disk ----------------------------------------------------------------------------


ASM = """\
from aicad import Box, Cylinder, Part, mate, mm
from parts.a import A
from parts.b import B


class Asm(Part):
    def build(self):
        self.floor = Box(80 * mm, 40 * mm, 4 * mm)
        self.boss = Cylinder(3 * mm, 2 * mm).on(self.floor.top, (30 * mm, 10 * mm))
        self.port("top", self.floor.top)
        self.a = A()
        self.b = B()
        mate(self.top, self.a.bottom)
"""

A = """\
from aicad import Box, Length, Part, mm
from parts.dims import A_HEIGHT


class A(Part):
    width: Length = 20 * mm

    def build(self):
        self.block = Box(self.width, 10 * mm, A_HEIGHT)
        self.port("bottom", self.block.bottom)
"""

B = """\
from aicad import Box, Part, mm


class B(Part):
    def build(self):
        self.plate = Box(15 * mm, 15 * mm, 3 * mm)
"""


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "asm.py").write_text(ASM)
    (root / "parts" / "a.py").write_text(A)
    (root / "parts" / "b.py").write_text(B)
    (root / "parts" / "dims.py").write_text("from aicad import mm\n\nA_HEIGHT = 5 * mm\n")
    return root


def _build(root, cache=None, **kwargs):
    result = build_file("parts/asm.py", root=root, cache=cache, **kwargs)
    assert result.ok, str(result)
    return result


def test_editing_a_childs_module_misses_only_it_and_its_ancestors(project):
    cache = BuildCache(None)
    assert paths(_build(project, cache)) == ([], ["asm", "asm.a", "asm.b"])
    assert paths(_build(project, cache)) == (["asm", "asm.a", "asm.b"], [])
    (project / "parts" / "a.py").write_text(A.replace("10 * mm", "12 * mm"))
    edited = _build(project, cache)
    assert paths(edited) == (["asm.b"], ["asm", "asm.a"])
    assert fingerprint(edited.built) == fingerprint(_build(project).built)


def test_editing_a_transitive_project_import_misses_its_importers(project):
    cache = BuildCache(None)
    _build(project, cache)
    (project / "parts" / "dims.py").write_text("from aicad import mm\n\nA_HEIGHT = 7 * mm\n")
    edited = _build(project, cache)
    assert paths(edited) == (["asm.b"], ["asm", "asm.a"])
    assert fingerprint(edited.built) == fingerprint(_build(project).built)


def test_an_override_on_one_child_misses_only_it_and_its_ancestors(project):
    cache = BuildCache(None)
    _build(project, cache)
    result = _build(project, cache, overrides={"asm.a.width": "25mm"})
    assert paths(result) == (["asm.b"], ["asm", "asm.a"])


def test_key_sources_are_the_transitive_project_files(project):
    from aicad.project import load_part_class

    cls = load_part_class("parts/asm.py", root=project)
    material = key_material(cls(), Profile())
    assert material["module"] == "parts/asm.py"
    assert [path for path, _ in material["sources"]] == [
        "parts/a.py", "parts/asm.py", "parts/b.py", "parts/dims.py",
    ]


def test_a_disk_cache_writes_one_entry_per_part(project, tmp_path):
    directory = tmp_path / "cache"
    _build(project, BuildCache(directory))
    entries = sorted(p.name for p in directory.iterdir())
    assert len(entries) == 3 and all(e.endswith(".aicb") for e in entries)
    assert not [p for p in directory.iterdir() if not p.name.endswith(".aicb")]  # no temp files left
    assert BuildCache.for_root(project).dir == project / ".aicad" / "cache"


def _entry_of(result, child: str, root) -> Path:
    part = result.built.children[child].part
    return part_key(part, find_profile(root))


def test_a_corrupt_disk_entry_is_a_miss_and_is_replaced(project, tmp_path):
    directory = tmp_path / "cache"
    first = _build(project, BuildCache(directory))
    entry = directory / f"{_entry_of(first, 'b', project)}.aicb"
    good = entry.read_bytes()
    for damage in (b"not an entry", good[: len(good) // 2], good[:-50] + b"\x00" * 50):
        entry.write_bytes(damage)
        result = _build(project, BuildCache(directory))  # a new instance: nothing in memory
        assert paths(result) == (["asm", "asm.a"], ["asm.b"])
        assert entry.read_bytes() == good
        assert fingerprint(result.built) == fingerprint(first.built)


def test_an_unreadable_disk_entry_never_raises(project, tmp_path):
    directory = tmp_path / "cache"
    first = _build(project, BuildCache(directory))
    entry = directory / f"{_entry_of(first, 'b', project)}.aicb"
    entry.unlink()
    entry.mkdir()  # reading it fails, and so does replacing it
    result = _build(project, BuildCache(directory))
    assert paths(result) == (["asm", "asm.a"], ["asm.b"])


def test_a_disk_cache_survives_a_new_process(project, tmp_path):
    directory = tmp_path / "cache"
    first = _build(project, BuildCache(directory))
    script = textwrap.dedent("""
        import json, sys
        from aicad.cache import BuildCache
        from aicad.kernel.fingerprint import fingerprint
        from aicad.project import build_file
        result = build_file("parts/asm.py", root=sys.argv[1], cache=BuildCache(sys.argv[2]))
        print(json.dumps({"ok": result.ok, "cache": result.cache, "fingerprint": fingerprint(result.built)}))
    """)
    out = subprocess.run(
        [sys.executable, "-c", script, str(project), str(directory)],
        capture_output=True, text=True, cwd=REPO, timeout=300,
    )
    assert out.returncode == 0, out.stderr
    report = json.loads(out.stdout.strip().splitlines()[-1])
    assert report["ok"]
    assert sorted(report["cache"]["hits"]) == ["asm", "asm.a", "asm.b"] and report["cache"]["misses"] == []
    assert report["fingerprint"] == fingerprint(first.built)


# --- re-recording under another profile ------------------------------------------------------------


class Drilled(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 5 * mm)
        self.hole = Holes(clearance(M3)).through(self.body.top)


def _hole_d(result, part) -> float:
    (wall,) = result.built.faces(part.hole.wall)
    x0, _, _, x1, _, _ = bounds(wall.face)
    return x1 - x0


def test_a_profile_change_records_a_fresh_copy_and_older_results_stay_valid():
    tight = Profile(fits={"clearance": 0 * mm, "close": 0 * mm, "press": 0 * mm})
    loose = Profile(fits={"clearance": 1 * mm, "close": 0 * mm, "press": 0 * mm})
    part = Drilled()
    a = build(part, tight)
    assert a.built.part is part
    b = build(part, loose)
    assert b.built.part is not part and type(b.built.part) is Drilled
    assert b.built.part.path == part.path
    # the older result still resolves the original part's references
    assert _hole_d(a, part) == pytest.approx(3.4)
    assert _hole_d(b, b.built.part) == pytest.approx(4.4)
    assert part.recorded_under(tight)
    # back to the profile `part` was recorded under: `part` itself again
    assert build(part, tight).built.part is part


def test_a_fresh_copy_keeps_the_params():
    part = Board(thickness=3 * mm)
    build(part, Profile())
    copy = build(part, Profile(min_wall=1 * mm)).built.part
    assert copy is not part and copy.thickness == 3 * mm


def test_overrides_on_a_recorded_part_use_a_fresh_copy(project):
    from aicad.project import Overrides, load_part_class

    cls = load_part_class("parts/asm.py", root=project)
    part = cls()
    first = build(part, Profile())
    width = lambda r: bounds(r.built.children["a"].local_body.shape)[3] - bounds(r.built.children["a"].local_body.shape)[0]  # noqa: E731
    assert width(first) == pytest.approx(20)
    second = build(part, Profile(), overrides=Overrides({"asm.a.width": "25mm"}, "asm"))
    assert second.ok, str(second)
    assert width(second) == pytest.approx(25)
    assert second.built.part is not part
    assert first.built.faces(part.floor.top)  # the first result is untouched
