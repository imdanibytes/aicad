"""The build cache (plan 1c Task 3, spec §5.3): per-part keys over source,
transitive project imports, params, profile, versions and child keys; each
part's local body cached as JSON plus BRep, in memory and on disk; and
`build()` recording into a fresh copy of the tree when the profile changes."""
import json
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from aicad import M3, Box, Cylinder, Holes, Length, Part, Shell, build, clearance, mate, mm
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
    assert result.to_dict()["cache"] is None
    cached = build(Cap(), cache=BuildCache(None))
    assert cached.to_dict()["cache"] == {"hits": [], "misses": ["cap"]}


def test_a_change_to_a_profile_field_no_part_read_misses_nothing():
    """Profile-field keying (1d Task 6): a key holds only the fields the
    part's recording read; `min_wall` is read by the lints alone."""
    cache = BuildCache(None)
    build(Group(), Profile(), cache=cache)
    other = build(Group(), Profile(sections={"fdm": {"min_wall": 1 * mm}}), cache=cache)
    assert paths(other) == (["group", "group.base", "group.base.board", "group.base.cap"], [])


def test_a_change_to_a_profile_field_a_part_read_misses_it():
    cache = BuildCache(None)
    build(Drilled(), Profile(), cache=cache)
    loose = Profile(fits={**Profile().fits, "clearance": 1 * mm})
    assert paths(build(Drilled(), loose, cache=cache)) == ([], ["drilled"])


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


class ShelledTray(Part):
    def build(self):
        self.base = Box(80 * mm, 60 * mm, 30 * mm)
        self.cavity = Shell(self.base.top, 2 * mm)
        self.a = Box(10 * mm, 10 * mm, 5 * mm).on(self.cavity.inner(self.base.bottom), offset=(-25 * mm, 0 * mm))


def test_shell_inner_frames_survive_the_cache():
    cache = BuildCache(None)
    build(ShelledTray(), cache=cache)
    cached, fresh = build(ShelledTray(), cache=cache), build(ShelledTray())
    assert paths(cached) == (["shelled_tray"], [])
    floor = lambda r: r.built.part.cavity.inner(r.built.part.base.bottom).tag  # noqa: E731
    got = cached.built.local_body.frames[floor(cached)]
    assert got == fresh.built.local_body.frames[floor(fresh)]
    assert got.origin == pytest.approx((0, 0, 2), abs=1e-12)  # the nominal centre, not the centroid


def test_evaluate_takes_a_cache_too():
    cache = BuildCache(None)
    stats = {"hits": [], "misses": []}
    evaluate(Cap(), cache, stats=stats)
    stats = {"hits": [], "misses": []}
    built = evaluate(Cap(), cache, stats=stats)
    assert stats == {"hits": ["cap"], "misses": []}
    assert fingerprint(built) == fingerprint(evaluate(Cap()))


# --- the key -------------------------------------------------------------------------------------


def test_key_material_names_every_input():
    material = key_material(Base(), Profile())
    assert set(material) == {"class", "root", "module", "sources", "class_state", "params", "external", "data",
                             "profile", "import_profile", "versions", "kits", "children"}
    assert material["class"] == "Base"
    assert material["module"].endswith("test_cache.py")
    assert set(material["versions"]) >= {"aicad", "aicad_source", "build123d", "OCP", "format"}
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
    assert part_key(Drilled(), Profile(fits=fits_a)) == part_key(Drilled(), Profile(fits=fits_b))
    assert part_key(Drilled(), Profile()) != part_key(Drilled(), Profile(fits={**fits_a, "clearance": 0.4 * mm}))
    # a field the part never read is not in its key
    assert part_key(Cap(), Profile()) == part_key(Cap(), Profile(sections={"fdm": {"nozzle": 0.6 * mm}}))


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


def test_a_disk_cache_writes_each_parts_body_and_findings_and_one_entry_for_the_verdicts(project, tmp_path):
    directory = tmp_path / "cache"
    _build(project, BuildCache(directory))
    entries = sorted(p.name for p in directory.iterdir())
    # three parts' bodies, their findings (what they read, and what they found: `kernel.kept_findings`), the verdicts
    assert len(entries) == 3 + 2 * 3 + 1 and all(e.endswith(".aicb") for e in entries)
    verdicts = [p for p in directory.iterdir() if p.read_bytes().startswith(b'{"format":')]
    assert len(verdicts) == 1  # `aicad.verdicts`: the build's lints and checks, as JSON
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



# --- the memory bound ----------------------------------------------------------------------------


def test_the_memory_store_is_an_lru_bounded_by_total_bytes():
    cache = BuildCache(None, max_memory_bytes=100)
    cache.put("a", b"x" * 40)
    cache.put("b", b"x" * 40)
    assert cache.get("a") is not None  # a is now the most recently used
    cache.put("c", b"x" * 40)  # 120 bytes > 100: evicts the least recently used, b
    assert cache.get("b") is None and cache.get("a") is not None and cache.get("c") is not None
    assert cache.memory_bytes == 80 and cache.memory_entries == 2
    cache.put("a", b"y" * 10)  # replacing an entry recounts its bytes
    assert cache.memory_bytes == 50


def test_an_entry_larger_than_the_bound_is_not_kept_in_memory():
    cache = BuildCache(None, max_memory_bytes=100)
    cache.put("small", b"x" * 10)
    cache.put("huge", b"x" * 101)
    assert cache.get("huge") is None and cache.get("small") is not None
    assert cache.memory_bytes == 10


def test_an_evicted_entry_comes_back_from_disk(tmp_path):
    cache = BuildCache(tmp_path, max_memory_bytes=50)
    cache.put("a", b"x" * 40)
    cache.put("b", b"y" * 40)  # evicts a from memory, not from disk
    assert cache.memory_entries == 1
    assert cache.get("a") == b"x" * 40  # read back from disk, and kept in memory again
    assert cache.get("b") == b"y" * 40
    assert cache.memory_bytes <= 50


def test_the_default_memory_bound_is_256_mb():
    assert BuildCache().max_memory_bytes == 256 * 1024 * 1024


def test_discard_forgets_the_bytes_too():
    cache = BuildCache(None)
    cache.put("a", b"x" * 40)
    cache.discard("a")
    assert cache.memory_bytes == 0 and cache.memory_entries == 0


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
    copy = build(part, Profile(sections={"fdm": {"min_wall": 1 * mm}})).built.part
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


# --- fix round 1: stale hits -----------------------------------------------------------------------


def _project(root: Path, files: dict[str, str], toml: bool = True) -> Path:
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text))
    if toml:
        (root / "project.toml").write_text("")
    return root


def _stats(root, target, cache, **kwargs):
    result = build_file(target, root=root, cache=cache, **kwargs)
    assert result.ok, str(result)
    fresh = build_file(target, root=root, **kwargs)
    assert fingerprint(result.built) == fingerprint(fresh.built), "a stale hit"
    return paths(result)


DIMS_A = """
from aicad import Box, Part, mm
from parts.dims import W


class A(Part):
    def build(self):
        self.b = Box(W, 10 * mm, 10 * mm)
"""


def test_imports_resolve_against_an_explicit_root_without_project_toml(tmp_path):
    root = _project(tmp_path / "p", {"parts/dims.py": "from aicad import mm\nW = 5 * mm\n", "parts/a.py": DIMS_A},
                    toml=False)
    cache = BuildCache(None)
    assert _stats(root, "parts/a.py", cache) == ([], ["a"])
    (root / "parts" / "dims.py").write_text("from aicad import mm\nW = 7 * mm\n")
    assert _stats(root, "parts/a.py", cache) == ([], ["a"])
    assert _stats(root, "parts/a.py", cache) == (["a"], [])


def test_a_function_local_import_is_keyed(tmp_path):
    root = _project(tmp_path / "p", {
        "lib/__init__.py": "",
        "lib/k.py": "from aicad import mm\nW = 5 * mm\n",
        "parts/a.py": """
            from aicad import Box, Part, mm


            class A(Part):
                def build(self):
                    from lib.k import W
                    self.b = Box(W, 10 * mm, 10 * mm)
        """,
    })
    cache = BuildCache(None)
    _stats(root, "parts/a.py", cache)
    (root / "lib" / "k.py").write_text("from aicad import mm\nW = 7 * mm\n")
    assert _stats(root, "parts/a.py", cache) == ([], ["a"])


def test_an_unresolvable_project_import_is_not_cached(tmp_path):
    root = _project(tmp_path / "p", {
        "lib/__init__.py": "",
        "parts/a.py": """
            from aicad import Box, Part, mm
            try:
                from lib.missing import W
            except ImportError:
                W = 5 * mm


            class A(Part):
                def build(self):
                    self.b = Box(W, 10 * mm, 10 * mm)
        """,
    })
    cache = BuildCache(None)
    assert _stats(root, "parts/a.py", cache) == ([], ["a"])
    assert _stats(root, "parts/a.py", cache) == ([], ["a"])


def test_a_class_attribute_set_by_another_module_is_keyed(tmp_path):
    asm = """
        from aicad import Part, mm
        from parts.a import A
        A.W = {w} * mm


        class Asm(Part):
            def build(self):
                self.a = A()
    """
    root = _project(tmp_path / "p", {
        "parts/a.py": """
            from aicad import Box, Part, mm


            class A(Part):
                W = 5 * mm

                def build(self):
                    self.b = Box(self.W, 10 * mm, 10 * mm)
        """,
        "parts/asm.py": asm.format(w=5),
    })
    cache = BuildCache(None)
    _stats(root, "parts/asm.py", cache)
    (root / "parts" / "asm.py").write_text(textwrap.dedent(asm.format(w=9)))
    assert _stats(root, "parts/asm.py", cache) == ([], ["asm", "asm.a"])


def test_the_aicad_package_source_is_keyed(monkeypatch):
    import aicad.cache as cache_module

    before = part_key(Cap(), Profile())
    real = cache_module._package_sources()
    edited = [(rel, data + b"\n# CLEARANCE edited\n" if rel == "catalog/data.py" else data) for rel, data in real]
    assert edited != real
    monkeypatch.setattr(cache_module, "_package_sources", lambda: edited)
    cache_module._versions.cache_clear()
    try:
        assert part_key(Cap(), Profile()) != before
    finally:
        monkeypatch.undo()
        cache_module._versions.cache_clear()
    assert part_key(Cap(), Profile()) == before


def test_the_package_digest_skips_caches_and_dotfiles_inside_it(tmp_path):
    """A skill example built in place writes `.aicad/cache/` inside the
    package: keyed, each entry would change every part key in every project."""
    from aicad.cache import _package_sources

    (tmp_path / "skills" / "x" / "example" / ".aicad" / "cache").mkdir(parents=True)
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "part.py").write_text("x = 1\n")
    (tmp_path / "skills" / "x" / "example" / "part.py").write_text("y = 2\n")
    before = _package_sources(tmp_path)
    (tmp_path / "skills" / "x" / "example" / ".aicad" / "cache" / "k.aicb").write_bytes(b"entry")
    (tmp_path / ".DS_Store").write_bytes(b"finder")
    (tmp_path / "__pycache__" / "part.cpython-314.pyc").write_bytes(b"pyc")
    assert _package_sources(tmp_path) == before == [("part.py", b"x = 1\n"), ("skills/x/example/part.py", b"y = 2\n")]


def test_the_package_digest_leaves_out_skills_help_text_and_front_ends(tmp_path):
    """`UNKEYED` is left out, except a skill's example (a project a build
    runs); every other file is keyed, a new module included."""
    from aicad.cache import UNKEYED, _package_sources

    left_out = ["skills/__init__.py", "skills/x/SKILL.md", "skills/x/aicad.toml", "skills/x/resources/numbers.md",
                "_dirs.py", "help/pages.py", "help/layouts.py", "reference.py",
                "prompts.py", "hole/help.py", "thread/help.py", "kits/mech/help.py", "parts/help.py",
                "structure/help.py", "help/rendering.py", "help/fab.py", "drawing/help.py", "cli/__init__.py", "mcp_server.py", "replies.py", "compare.py", "trace.py",
                "store_gc.py"]
    kept = ["skills/x/example/parts/p.py", "skills/x/example/project.toml", "kernel/ops.py", "checks.py", "lints.py",
            "catalog/data.py", "errors.py", "hole/checks.py", "kits/mech/checks.py", "parts/screw_data.py",
            "worker.py", "supervise.py", "actions.py", "timing.py", "new_module.py", "docs.md", "kernel/help.py"]
    for name in UNKEYED:  # a case for each
        assert any(rel.startswith(name) if name.endswith("/") else rel == name for rel in left_out), name
    for rel in left_out + kept:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(rel)
    assert [rel for rel, _ in _package_sources(tmp_path)] == sorted(kept)


@pytest.fixture
def package(tmp_path, monkeypatch):
    """A copy of the aicad package's files, which the source digest
    (`_versions()`) reads instead of the package's own: a test edits it."""
    import aicad.cache as cache_module

    copy = Path(shutil.copytree(Path(cache_module._PACKAGE), tmp_path / "aicad",
                                ignore=shutil.ignore_patterns("__pycache__", ".*")))
    real = cache_module._package_sources
    monkeypatch.setattr(cache_module, "_package_sources", lambda: real(copy))
    cache_module._versions.cache_clear()
    yield copy
    monkeypatch.undo()
    cache_module._versions.cache_clear()


def _rebuilt_after_editing(package: Path, files: list[str]):
    """`(the second build's (hits, misses), the cache entries it added)`:
    `Base` built, `files` of the package copy edited, `Base` built again."""
    import aicad.cache as cache_module

    cache = BuildCache(None)
    first = build(Base(), cache=cache)
    assert first.ok and paths(first)[0] == [], str(first)
    entries = cache.memory_entries
    for rel in files:
        with open(package / rel, "a") as f:
            f.write("\n# edited\n")
    cache_module._versions.cache_clear()
    second = build(Base(), cache=cache)
    assert second.ok, str(second)
    return paths(second), cache.memory_entries - entries


BASE_PARTS = ["base", "base.board", "base.cap"]


def test_editing_a_skill_or_a_help_page_keeps_the_cache_warm(package):
    """No key changes: every part hits and the verdicts do too (no entry is
    added)."""
    edited = ["skills/designing-an-object/SKILL.md", "skills/fitting-parts/resources/numbers.md",
              "skills/fitting-parts/aicad.toml", "skills/__init__.py", "help/pages.py",
              "hole/help.py", "help/layouts.py", "reference.py", "cli/__init__.py", "replies.py", "mcp_server.py"]
    assert _rebuilt_after_editing(package, edited) == ((BASE_PARTS, []), 0)


@pytest.mark.parametrize("module", ["kernel/evaluate.py", "kernel/ops.py", "kernel/lint.py", "checks.py",
                                    "kits/mech/checks.py", "catalog/data.py", "errors.py",
                                    "skills/designing-an-object/example/parts/hook.py"])
def test_editing_a_module_that_can_change_a_result_misses_every_part(package, module):
    """Every part misses, and its verdicts are stored again under a new key."""
    (hits, misses), added = _rebuilt_after_editing(package, [module])
    assert (hits, misses) == ([], BASE_PARTS)
    assert added == 3 * len(BASE_PARTS) + 1  # each part's body, what its findings read and what they are


A5 = """
from aicad import Box, Part, mm


class A(Part):
    def build(self):
        self.b = Box(5 * mm, 10 * mm, 10 * mm)
"""


def test_a_source_edited_after_loading_is_not_cached(tmp_path):
    from aicad.project import load_part_class

    root = _project(tmp_path / "p", {"parts/a.py": A5})
    directory = tmp_path / "cache"
    cls = load_part_class("parts/a.py", root=root)
    (root / "parts" / "a.py").write_text(A5.replace("5 * mm", "9 * mm"))
    cache = BuildCache(directory)
    stale = build(cls(), cache=cache)
    assert paths(stale) == ([], ["a"])
    assert part_key(cls(), Profile()) is None
    assert not directory.exists() or not list(directory.iterdir())
    assert _stats(root, "parts/a.py", cache) == ([], ["a"])  # nothing poisoned


def test_a_class_from_an_earlier_load_is_not_cached(tmp_path):
    from aicad.project import load_part_class

    root = _project(tmp_path / "p", {"parts/a.py": DIMS_A, "parts/dims.py": "from aicad import mm\nW = 5 * mm\n"})
    old = load_part_class("parts/a.py", root=root)
    (root / "parts" / "dims.py").write_text("from aicad import mm\nW = 7 * mm\n")
    load_part_class("parts/a.py", root=root)  # a newer load of the same files
    assert part_key(old(), Profile()) is None


EXTRA_A = """
from aicad import Box, Part, mm


class A(Part):
    extra = 0

    def build(self):
        self.b = Box((5 + self.extra) * mm, 10 * mm, 10 * mm)
"""


def test_an_attribute_a_parent_sets_on_a_child_is_keyed(tmp_path):
    asm = """
        from aicad import Part
        from parts.a import A


        class Asm(Part):
            def build(self):
                self.a = A()
                self.a.extra = {extra}
    """
    root = _project(tmp_path / "p", {"parts/a.py": EXTRA_A, "parts/asm.py": asm.format(extra=1)})
    cache = BuildCache(None)
    _stats(root, "parts/asm.py", cache)
    (root / "parts" / "asm.py").write_text(textwrap.dedent(asm.format(extra=4)))
    assert _stats(root, "parts/asm.py", cache) == ([], ["asm", "asm.a"])


def test_an_attribute_set_on_the_root_is_keyed(tmp_path):
    from aicad.project import load_part_class

    root = _project(tmp_path / "p", {"parts/a.py": EXTRA_A})
    cls = load_part_class("parts/a.py", root=root)
    cache = BuildCache(None)
    build(cls(), cache=cache)
    part = cls()
    part.extra = 4
    result = build(part, cache=cache)
    assert paths(result) == ([], ["a"])
    assert bounds(result.built.body.shape)[3] - bounds(result.built.body.shape)[0] == pytest.approx(9)
    again = cls()
    again.extra = 4
    assert paths(build(again, cache=cache)) == (["a"], [])


def test_attributes_set_inside_build_are_not_keyed():
    class Helper(Part):
        def build(self):
            self.note = object()  # a different repr every time
            self.b = Box(5 * mm, 5 * mm, 5 * mm)

    cache = BuildCache(None)
    build(Helper(), cache=cache)
    assert paths(build(Helper(), cache=cache)) == (["helper"], [])


def test_a_fresh_copy_keeps_attributes_set_from_outside(tmp_path):
    from aicad.project import load_part_class

    root = _project(tmp_path / "p", {"parts/a.py": EXTRA_A})
    cls = load_part_class("parts/a.py", root=root)
    part = cls()
    part.extra = 4
    first = build(part, Profile())
    second = build(part, Profile(sections={"fdm": {"min_wall": 1 * mm}}))
    assert second.built.part is not part
    for result in (first, second):
        assert bounds(result.built.body.shape)[3] - bounds(result.built.body.shape)[0] == pytest.approx(9)


def test_a_part_recorded_under_another_profile_is_not_cached():
    tight = Profile(fits={"clearance": 0 * mm, "close": 0 * mm, "press": 0 * mm})
    loose = Profile(fits={"clearance": 1 * mm, "close": 0 * mm, "press": 0 * mm})
    from aicad.profile import using

    cache = BuildCache(None)
    part = Drilled()
    with using(tight):
        part.record()
    with using(loose):
        stats = {"hits": [], "misses": []}
        evaluate(part, cache, stats=stats)
    assert stats["misses"] == ["drilled"]
    result = build(Drilled(), loose, cache=cache)
    assert paths(result) == ([], ["drilled"])
    assert _hole_d(result, result.built.part) == pytest.approx(4.4)


def test_a_miss_prunes_frames_like_a_hit():
    cache = BuildCache(None)
    miss = build(Drilled(), cache=cache)
    hit = build(Drilled(), cache=cache)
    assert paths(hit) == (["drilled"], [])
    names = lambda r: {(t.feature.name, t.role) for t in r.built.local_body.frames}  # noqa: E731
    assert names(miss) == names(hit)
    assert not any(t.feature is miss.built.part.hole for t in miss.built.local_body.frames)


def test_a_tampered_header_frame_is_a_miss(project, tmp_path):
    directory = tmp_path / "cache"
    first = _build(project, BuildCache(directory))
    entry = directory / f"{part_key(first.built.part, find_profile(project))}.aicb"
    data = entry.read_bytes()
    old = b"4.0]"  # the floor's top frame origin z
    assert old in data
    entry.write_bytes(data.replace(old, b"5.0]"))
    result = _build(project, BuildCache(directory))
    assert paths(result) == (["asm.a", "asm.b"], ["asm"])
    assert fingerprint(result.built) == fingerprint(first.built)


def test_a_cached_child_is_reused_under_another_parent(tmp_path):
    root = _project(tmp_path / "p", {"parts/lib.py": """
        from aicad import Box, Cylinder, Holes, Length, Part, Shell, mate, mm


        class Cup(Part):
            w: Length = 20 * mm

            def build(self):
                self.base = Box(self.w, 20 * mm, 10 * mm)
                self.boss = Cylinder(2 * mm, 3 * mm).on(self.base.top, (5 * mm, 5 * mm))
                self.hole = Holes(3 * mm, at=[(-5 * mm, -5 * mm)]).through(self.base.top)
                self.shell = Shell(self.base.bottom, 1 * mm)
                self.port("top", self.base.top)


        class One(Part):
            def build(self):
                self.cup = Cup()


        class Two(Part):
            def build(self):
                self.floor = Box(50 * mm, 50 * mm, 3 * mm)
                self.port("top", self.floor.top)
                self.left = Cup()
                mate(self.top, self.left.top)
    """})
    directory = tmp_path / "cache"
    _stats(root, "parts/lib.py:One", BuildCache(directory))
    cache = BuildCache(directory)
    assert _stats(root, "parts/lib.py:Two", cache) == (["two.left"], ["two"])
    cached = build_file("parts/lib.py:Two", root=root, cache=cache)
    fresh = build_file("parts/lib.py:Two", root=root)
    cup, fresh_cup = cached.built.part.left, fresh.built.part.left

    from aicad.kernel.faces import area, centroid

    def geometry(result, ref):
        return sorted(
            (round(area(k.face), 6), tuple(round(c, 6) for c in centroid(k.face))) for k in result.built.faces(ref)
        )

    for name in ("top", "front"):
        assert geometry(cached, getattr(cup.base, name)) == geometry(fresh, getattr(fresh_cup.base, name))
    assert geometry(cached, cup.shell.inner(cup.base.front)) == geometry(
        fresh, fresh_cup.shell.inner(fresh_cup.base.front))


# --- project data files --------------------------------------------------------------------------


def test_a_project_data_file_read_in_build_is_keyed(tmp_path):
    root = _project(tmp_path / "p", {
        "parts/dims.json": '{"w": 5}',
        "parts/a.py": """
            import json
            from aicad import Box, Part, mm, read_project_file


            class A(Part):
                def build(self):
                    w = json.loads(read_project_file("parts/dims.json"))["w"]
                    self.b = Box(w * mm, 10 * mm, 10 * mm)
        """,
        "parts/asm.py": """
            from aicad import Part
            from parts.a import A
            from parts.b import B


            class Asm(Part):
                def build(self):
                    self.a = A()
                    self.b = B()
        """,
        "parts/b.py": B,
    })
    cache = BuildCache(None)
    _stats(root, "parts/asm.py", cache)
    assert _stats(root, "parts/asm.py", cache) == (["asm", "asm.a", "asm.b"], [])
    (root / "parts" / "dims.json").write_text('{"w": 9}')
    assert _stats(root, "parts/asm.py", cache) == (["asm.b"], ["asm", "asm.a"])


def test_a_project_data_file_read_at_import_is_keyed(tmp_path):
    root = _project(tmp_path / "p", {
        "parts/dims.json": '{"w": 5}',
        "parts/a.py": """
            import json
            from aicad import Box, Part, mm, read_project_file

            W = json.loads(read_project_file("parts/dims.json", mode="bytes"))["w"]


            class A(Part):
                def build(self):
                    self.b = Box(W * mm, 10 * mm, 10 * mm)
        """,
    })
    cache = BuildCache(None)
    _stats(root, "parts/a.py", cache)
    (root / "parts" / "dims.json").write_text('{"w": 9}')
    assert _stats(root, "parts/a.py", cache) == ([], ["a"])


def test_reading_outside_the_project_is_an_error(tmp_path):
    (tmp_path / "secret.txt").write_text("x")
    root = _project(tmp_path / "p", {"parts/a.py": """
        from aicad import Box, Part, mm, read_project_file


        class A(Part):
            def build(self):
                read_project_file("../secret.txt")
                self.b = Box(5 * mm, 5 * mm, 5 * mm)
    """})
    result = build_file("parts/a.py", root=root)
    [error] = [d for d in result.diagnostics if d.level == "error"]
    assert error.code == "bad-project-path"

    from aicad import read_project_file
    from aicad.errors import AicadError

    with pytest.raises(AicadError) as info:
        read_project_file(str(tmp_path / "secret.txt"))
    assert info.value.code == "bad-project-path"


# --- fix round 2: frozen parts, changed inputs, dynamic imports -------------------------------------


KID = """
from aicad import Box, Length, Part, mm


class Kid(Part):
    t: Length = 0 * mm
    extra = 0
    sizes = (5,)

    def build(self):
        self.b = Box(sum(self.sizes) * mm + self.t + self.extra * mm, 10 * mm, 10 * mm)
        self.port("bottom", self.b.bottom)
"""


def _asm(body: str) -> str:
    return "from aicad import Box, Part, mate, mm\nfrom parts.kid import Kid\n\n\n" + textwrap.dedent(body)


def _kid_width(result) -> float:
    x0, _, _, x1, _, _ = bounds(result.built.children["k"].local_body.shape)
    return round(x1 - x0, 6)


def _error(result):
    [error] = [d for d in result.diagnostics if d.level == "error"]
    return error


def test_setting_a_param_after_the_child_was_recorded_is_frozen_part(tmp_path):
    root = _project(tmp_path / "p", {"parts/kid.py": KID, "parts/asm.py": _asm("""
        class Asm(Part):
            def build(self):
                self.b = Box(40 * mm, 40 * mm, 2 * mm)
                self.port("top", self.b.top)
                self.k = Kid()
                mate(self.top, self.k.bottom)
                self.k.t = 4 * mm  # too late
    """)})
    error = _error(build_file("parts/asm.py", root=root, cache=BuildCache(None)))
    assert error.code == "frozen-part"
    assert error.path == "asm.k"
    assert error.source.endswith(f"asm.py:{line_of(root / 'parts' / 'asm.py', 'too late')}")
    assert "cannot change t after asm.k was recorded" in error.message
    assert f"asm.py:{line_of(root / 'parts' / 'asm.py', 'mate(')}" in error.message  # what recorded it
    assert "Kid(t=4*mm)" in error.message


def test_setting_an_attribute_after_the_child_was_recorded_is_frozen_part(tmp_path):
    root = _project(tmp_path / "p", {"parts/kid.py": KID, "parts/asm.py": _asm("""
        class Asm(Part):
            def build(self):
                self.b = Box(40 * mm, 40 * mm, 2 * mm)
                self.port("top", self.b.top)
                self.k = Kid()
                mate(self.top, self.k.bottom)
                self.k.extra = 4
    """)})
    error = _error(build_file("parts/asm.py", root=root, cache=BuildCache(None)))
    assert error.code == "frozen-part"
    assert "cannot change extra after asm.k was recorded" in error.message


def test_setting_an_attribute_before_recording_builds_and_caches(tmp_path):
    root = _project(tmp_path / "p", {"parts/kid.py": KID, "parts/asm.py": _asm("""
        class Asm2(Part):
            def build(self):
                self.b = Box(40 * mm, 40 * mm, 2 * mm)
                self.port("top", self.b.top)
                self.k = Kid()
                self.k.extra = 4
                mate(self.top, self.k.bottom)
    """)})
    cache = BuildCache(None)
    assert _stats(root, "parts/asm.py", cache) == ([], ["asm2", "asm2.k"])
    assert _stats(root, "parts/asm.py", cache) == (["asm2", "asm2.k"], [])
    assert _kid_width(build_file("parts/asm.py", root=root, cache=cache)) == pytest.approx(9)


def test_a_recorded_root_is_frozen_outside_build():
    from aicad.core.graph import ModelError

    part = Board()
    build(part)
    with pytest.raises(ModelError) as info:
        part.thickness = 3 * mm
    assert info.value.code == "frozen-part"
    assert info.value.source.endswith(f"test_cache.py:{line_of(Path(__file__), 'part.thickness = 3 * mm')}")
    with pytest.raises(ModelError):
        part.note = "x"
    unrecorded = Board()
    unrecorded.note = "fine"  # nothing recorded yet


def test_a_list_mutated_after_recording_is_not_cached(tmp_path):
    root = _project(tmp_path / "p", {"parts/kid.py": KID, "parts/asm.py": _asm("""
        class Asm(Part):
            def build(self):
                self.b = Box(40 * mm, 40 * mm, 2 * mm)
                self.port("top", self.b.top)
                self.k = Kid()
                self.k.sizes = [5]
                mate(self.top, self.k.bottom)
                self.k.sizes.append(3)  # in place: cannot be intercepted
    """)})
    directory = tmp_path / "cache"
    result = build_file("parts/asm.py", root=root, cache=BuildCache(directory))
    assert result.ok, str(result)
    assert paths(result) == ([], ["asm", "asm.k"])
    assert not directory.exists() or not list(directory.iterdir())
    [info] = [d for d in result.diagnostics if d.code == "uncacheable-part"]
    assert info.level == "info" and info.path == "asm.k"
    assert "changed after it was built" in info.message
    assert _kid_width(result) == pytest.approx(5)  # recorded with [5]: geometry and key agree with that


def test_a_dynamic_import_is_not_cached(tmp_path):
    root = _project(tmp_path / "p", {
        "lib/__init__.py": "",
        "lib/k.py": "from aicad import mm\nW = 5 * mm\n",
        "parts/a.py": """
            import importlib
            from aicad import Box, Part, mm


            class A(Part):
                def build(self):
                    self.b = Box(importlib.import_module("lib.k").W, 10 * mm, 10 * mm)
        """,
        "parts/b.py": """
            from aicad import Box, Part, mm


            class B(Part):
                def build(self):
                    self.b = Box(__import__("lib.k", fromlist=["W"]).W, 10 * mm, 10 * mm)
        """,
    })
    for target in ("parts/a.py", "parts/b.py"):
        cache = BuildCache(None)
        _stats(root, target, cache)
        assert _stats(root, target, cache)[0] == []



# Each loads lib/k.py's W in a way no static `import` names. Any module that
# imports importlib, runpy, pkgutil, pydoc or zipimport, or calls
# exec/eval/__import__, aliased or not, is uncacheable.
DYNAMIC = {
    "aliased-import-module": """
        from importlib import import_module as im
        W = im("lib.k").W
    """,
    "aliased-importlib": """
        import importlib as il
        W = il.import_module("lib.k").W
    """,
    "importlib-util": """
        import importlib.util
        spec = importlib.util.find_spec("lib.k")
        from aicad import mm
        W = 5 * mm
    """,
    "runpy": """
        import runpy
        W = runpy.run_module("lib.k")["W"]
    """,
    "from-runpy": """
        from runpy import run_module as rm
        W = rm("lib.k")["W"]
    """,
    "exec": """
        scope = {}
        exec("from lib.k import W", scope)
        W = scope["W"]
    """,
    "eval": """
        W = eval("__import__('lib.k', fromlist=['W']).W")
    """,
    "builtins-import": """
        import builtins
        W = builtins.__import__("lib.k", fromlist=["W"]).W
    """,
    "aliased-dunder-import": """
        load = __import__
        W = load("lib.k", fromlist=["W"]).W
    """,
    "pkgutil-resolve-name": """
        import pkgutil
        W = pkgutil.resolve_name("lib.k:W")
    """,
    "from-pkgutil": """
        from pkgutil import resolve_name as rn
        W = rn("lib.k").W
    """,
    "pydoc-locate": """
        from pydoc import locate
        W = locate("lib.k.W")
    """,
    "zipimport": """
        import zipimport
        from aicad import mm
        W = 5 * mm
    """,
}


@pytest.mark.parametrize("helper", DYNAMIC.values(), ids=DYNAMIC.keys())
def test_any_dynamic_import_in_a_source_module_is_not_cached(tmp_path, helper):
    """The reviewer's case (`from importlib import import_module as im`)
    and its relatives, in a project module the part imports."""
    root = _project(tmp_path / "p", {
        "lib/__init__.py": "",
        "lib/k.py": "from aicad import mm\nW = 5 * mm\n",
        "lib/helper.py": helper,
        "parts/a.py": """
            from aicad import Box, Part, mm
            from lib.helper import W


            class A(Part):
                def build(self):
                    self.b = Box(W, 10 * mm, 10 * mm)
        """,
    })
    cache = BuildCache(None)
    _stats(root, "parts/a.py", cache)
    assert _stats(root, "parts/a.py", cache)[0] == []


def test_a_static_import_of_the_same_module_is_still_cached(tmp_path):
    root = _project(tmp_path / "p", {
        "lib/__init__.py": "",
        "lib/k.py": "from aicad import mm\nW = 5 * mm\n",
        "lib/helper.py": "from lib.k import W\n",
        "parts/a.py": """
            from aicad import Box, Part, mm
            from lib.helper import W


            class A(Part):
                def build(self):
                    self.b = Box(W, 10 * mm, 10 * mm)
        """,
    })
    cache = BuildCache(None)
    _stats(root, "parts/a.py", cache)
    assert _stats(root, "parts/a.py", cache)[0] == ["a"]


def line_of(path: Path, marker: str) -> int:
    for number, text in enumerate(path.read_text().splitlines(), start=1):
        if marker in text:
            return number
    raise LookupError(marker)


# --- cache stats on failed builds (m1c final review, items 5 and 6) -------------------------------


class Overfilleted(Part):
    def build(self):
        from aicad import Fillet

        self.plate = Box(20 * mm, 20 * mm, 2 * mm)
        self.round = Fillet(5 * mm, edges_of=self.plate.top)


class HoldsOverfilleted(Part):
    def build(self):
        self.base = Box(30 * mm, 30 * mm, 5 * mm)
        self.bad = Overfilleted()


def test_the_part_that_fails_is_listed_in_misses():
    result = build(Overfilleted(), cache=BuildCache(None))
    assert result.built is None and result.diagnostics[0].code == "feature-failed"
    assert result.cache == {"hits": [], "misses": ["overfilleted"]}
    result = build(HoldsOverfilleted(), cache=BuildCache(None))
    assert result.cache == {"hits": [], "misses": ["holds_overfilleted", "holds_overfilleted.bad"]}


@pytest.mark.parametrize("target, overrides, code", [
    ("parts/nope.py", None, "bad-target"),
    ("parts/asm.py", {"asm.zzz": "3mm"}, "unknown-param"),
    ("parts/asm.py", {"asm.a.width": "3deg"}, "unit-mismatch"),
])
def test_a_build_given_a_cache_always_reports_cache_stats(project, target, overrides, code):
    result = build_file(target, root=project, overrides=overrides, cache=BuildCache(None))
    assert not result.ok
    if code is not None:
        assert result.diagnostics[0].code == code
    assert result.cache is not None and result.cache["hits"] == []
    assert result.to_dict()["cache"]["hits"] == []
    assert build_file(target, root=project, overrides=overrides).cache is None


def test_a_load_error_reports_empty_cache_stats(project):
    result = build_file("parts/nope.py", root=project, cache=BuildCache(None))
    assert result.cache == {"hits": [], "misses": []}
    assert result.to_dict()["cache"] == {"hits": [], "misses": []}
