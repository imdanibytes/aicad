"""Project loading (plan 1c Task 1): `find_root`, `load_part_class` and
`build_file` with overrides; the lazy `aicad` package; frozen features; and
the kernel reading `Node.owner`/`Node.name` instead of private attributes."""
import os
import re
import shutil
import subprocess
import sys
import textwrap
import types
from pathlib import Path

import pytest

import aicad
from aicad import project as loader
from aicad import M3, M4, Box, Length, Part, m, mm
from aicad.core.graph import ModelError
from aicad.core.graph import ReservedNameError
from aicad.errors import AicadError
from aicad.profile import Profile
from aicad.settings import parse_quantity
from aicad.project import build_file, find_root, load_part_class
from tests.helpers import without_deprecated

FIXTURES = Path(__file__).parent / "fixtures" / "projects"
ENCLOSURE = FIXTURES / "enclosure"
ERRORS = FIXTURES / "errors"
SRC = Path(__file__).parents[1] / "src" / "aicad"
TESTS = Path(__file__).parent
NOROOT = TESTS / "fixtures" / "noroot"
HERE = str(Path(__file__).resolve())


def line_of(path: Path, marker: str) -> int:
    for number, text in enumerate(path.read_text().splitlines(), start=1):
        if marker in text:
            return number
    raise LookupError(marker)


def only(result, code):
    assert not result.ok
    errors = [d for d in result.diagnostics if d.level == "error"]
    assert [d.code for d in errors] == [code], [str(d) for d in errors]
    return errors[0]


# --- find_root -----------------------------------------------------------------------------------


def test_find_root_is_the_nearest_project_toml(tmp_path):
    assert find_root(ENCLOSURE / "parts" / "enclosure.py") == ENCLOSURE.resolve()
    assert find_root(ENCLOSURE / "parts") == ENCLOSURE.resolve()
    lonely = tmp_path / "lonely"
    lonely.mkdir()
    assert find_root(lonely) == lonely.resolve()
    assert find_root(lonely / "a.py") == lonely.resolve()


# --- target forms --------------------------------------------------------------------------------


def test_single_part_file():
    cls = load_part_class("parts/pcb.py", root=ENCLOSURE)
    assert cls.__name__ == "Pcb" and issubclass(cls, Part)


def test_explicit_class():
    cls = load_part_class("parts/enclosure.py:Lid", root=ENCLOSURE)
    assert cls.__name__ == "Lid"


def test_main_part_picks_among_several():
    cls = load_part_class("parts/enclosure.py", root=ENCLOSURE)
    assert cls.__name__ == "Enclosure"


def test_absolute_target_finds_its_own_root():
    cls = load_part_class(str(ENCLOSURE / "parts" / "enclosure.py"))
    assert cls.__name__ == "Enclosure"


def test_sys_path_is_restored():
    before = list(sys.path)
    load_part_class("parts/enclosure.py", root=ENCLOSURE)
    assert sys.path == before


# --- loading errors ------------------------------------------------------------------------------


def test_ambiguous_part():
    with pytest.raises(AicadError) as exc:
        load_part_class("parts/two.py", root=ERRORS)
    assert exc.value.code == "ambiguous-part"
    # probe FINDINGS #17 (quick fix 4): the Strandbeest's cut -c1-300 dropped the fix after a long list of parts; the
    # fixes lead, the parts follow
    assert str(exc.value) == (
        "parts/two.py: several parts: name one (parts/two.py:Alpha), set __main_part__ = Alpha, or mark a helper "
        "module __main_part__ = None (aicad test skips it); its parts: Alpha, Beta"
    )


def test_a_helper_module_marked_none_has_no_main_part(tmp_path):
    # the E1 after-probe's stuck point 5: shared part classes under parts/ (aicad test built every file)
    root = tmp_path / "helpers"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "shared.py").write_text(textwrap.dedent("""\
        from aicad import Box, Part, mm

        class Alpha(Part):
            def build(self):
                self.body = Box(1 * mm, 1 * mm, 1 * mm)

        class Beta(Alpha):
            pass

        __main_part__ = None
    """))
    with pytest.raises(AicadError) as exc:
        load_part_class("parts/shared.py", root=root)
    assert exc.value.code == "no-part"
    assert "__main_part__ = None: a helper module" in str(exc.value)
    assert load_part_class("parts/shared.py:Beta", root=root).__name__ == "Beta"  # a named class still builds


def test_a_module_imported_another_way_never_shadows_the_projects_own(tmp_path, monkeypatch):
    """A `lib` (or `parts`) package the process imported some other way (a script's `sys.path.insert` and `import
    lib.dims`, another copy of the project, a test module's collection-time import) is set aside when a project with
    its own `lib` loads: `from lib.dims import W` reads the project's file, fresh, whatever ran before in the
    process. The full suite's router builds read the repository's `parts/router.py` in place of their copy's when a
    test module had imported it at collection, and `tip_ok`'s cache saw "no stored body"."""
    other = tmp_path / "other" / "lib"
    other.mkdir(parents=True)
    (other / "__init__.py").write_text("")
    (other / "dims.py").write_text("W = 1\n")
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "lib").mkdir()
    (root / "project.toml").write_text("")
    (root / "lib" / "__init__.py").write_text("")
    (root / "lib" / "dims.py").write_text("W = 7\n")
    (root / "parts" / "a.py").write_text(textwrap.dedent("""\
        from aicad import Box, Part, mm
        from lib.dims import W

        class A(Part):
            WIDTH = W

            def build(self):
                self.body = Box(W * mm, 1 * mm, 1 * mm)
    """))
    monkeypatch.syspath_prepend(str(other.parent))
    import lib.dims

    assert lib.dims.W == 1 and sys.modules["lib.dims"] is lib.dims
    for _ in range(2):  # and again, with the first build's modules in place
        result = build_file("parts/a.py", root=root)
        assert result.ok, result.diagnostics
        assert type(result.built.part).WIDTH == 7
        assert sys.modules["lib.dims"].__file__ == str(root / "lib" / "dims.py")


def test_an_installed_folder_never_hides_the_projects_own(tmp_path, monkeypatch):
    """A wheel may leave a folder with no `__init__.py` in site-packages (Netgen's leaves `lib`), and any `import lib`
    outside a load finds it; the project's own `lib` still loads after."""
    site = tmp_path / "site"
    (site / "lib" / "cmake").mkdir(parents=True)
    root = tmp_path / "proj"
    (root / "lib").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "lib" / "dims.py").write_text("W = 7\n")
    (root / "a.py").write_text("from aicad import Box, Part, mm\nfrom lib.dims import W\n\n\nclass A(Part):\n"
                               "    def build(self):\n        self.body = Box(W * mm, 1 * mm, 1 * mm)\n")
    protected = loader._protected()
    monkeypatch.setattr(loader, "_protected", lambda: (*protected, os.path.join(os.path.realpath(site), "")))
    folder = types.ModuleType("lib")
    folder.__path__ = [str(site / "lib")]
    monkeypatch.setitem(sys.modules, "lib", folder)
    result = build_file("a.py", root=root)
    assert result.ok, result.diagnostics


def test_no_part():
    with pytest.raises(AicadError) as exc:
        load_part_class("parts/none.py", root=ERRORS)
    assert exc.value.code == "no-part"
    assert str(exc.value) == "parts/none.py: no Part subclass defined here; define one or set __main_part__"


def test_bad_target_missing_file():
    with pytest.raises(AicadError) as exc:
        load_part_class("parts/nope.py", root=ERRORS)
    assert exc.value.code == "bad-target"
    assert str(exc.value).startswith("parts/nope.py: no such file: paths are relative to --root "), str(exc.value)
    assert str(exc.value).endswith(", else to the working directory"), str(exc.value)


def test_bad_target_missing_class():
    with pytest.raises(AicadError) as exc:
        load_part_class("parts/two.py:Gamma", root=ERRORS)
    assert exc.value.code == "bad-target"
    assert str(exc.value) == "parts/two.py:Gamma: no such class (parts: Alpha, Beta)"


def test_bad_target_not_a_part():
    with pytest.raises(AicadError) as exc:
        load_part_class("parts/two.py:helper", root=ERRORS)
    assert exc.value.code == "bad-target"
    assert str(exc.value) == "parts/two.py:helper: not a Part subclass"


def test_bad_target_main_part_not_a_part():
    with pytest.raises(AicadError) as exc:
        load_part_class("parts/mainbad.py", root=ERRORS)
    assert exc.value.code == "bad-target"
    assert str(exc.value) == "parts/mainbad.py: __main_part__ must be a Part subclass, got 3"


def test_import_error_points_at_the_users_line():
    path = ERRORS / "parts" / "badimport.py"
    with pytest.raises(AicadError) as exc:
        load_part_class("parts/badimport.py", root=ERRORS)
    err = exc.value
    assert err.code == "import-error"
    assert err.source == f"{path.resolve()}:{line_of(path, 'marker: bad-import')}"
    assert err.message == "ModuleNotFoundError: No module named 'parts.missing'"


def test_syntax_error_points_at_the_users_line(tmp_path):
    (tmp_path / "project.toml").write_text("")
    (tmp_path / "broken.py").write_text("from aicad import Part\n\n\nclass Oops(Part)\n    pass\n")
    with pytest.raises(AicadError) as exc:
        load_part_class("broken.py", root=tmp_path)
    err = exc.value
    assert err.code == "import-error"
    assert err.source == f"{(tmp_path / 'broken.py').resolve()}:4"
    assert err.message == "SyntaxError: expected ':'"


def test_syntax_error_in_a_sibling_points_at_the_sibling(tmp_path):
    (tmp_path / "project.toml").write_text("")
    (tmp_path / "helpers.py").write_text("X = (\n")
    (tmp_path / "main.py").write_text("from aicad import Part\nimport helpers\n\n\nclass Main(Part):\n    pass\n")
    with pytest.raises(AicadError) as exc:
        load_part_class("main.py", root=tmp_path)
    assert exc.value.code == "import-error"
    assert exc.value.source == f"{(tmp_path / 'helpers.py').resolve()}:1"
    assert exc.value.message.startswith("SyntaxError: ")


def test_a_sibling_imported_by_its_bare_name_suggests_its_project_path(tmp_path):
    """G2b final fixes (the after-probe): `from pcb import Pcb` in parts/main.py fails (the project root is on the
    path, not parts/); the error names the import that works."""
    (tmp_path / "project.toml").write_text("")
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "pcb.py").write_text("X = 1\n")
    (tmp_path / "parts" / "main.py").write_text("from aicad import Part\nfrom pcb import X\n\n\nclass Main(Part):\n"
                                                "    pass\n")
    with pytest.raises(AicadError) as exc:
        load_part_class("parts/main.py", root=tmp_path)
    assert exc.value.code == "import-error"
    assert exc.value.message == ("ModuleNotFoundError: No module named 'pcb': a project module imports by its path "
                                 "from the project root: from parts.pcb import ..."), exc.value.message


def test_the_sibling_import_is_documented_where_projects_are():
    from aicad.help.pages import api_text

    guide = (Path(__file__).parents[1] / "docs" / "guide" / "projects.md").read_text()  # the README's "A project"
    assert "from parts.pcb import Pcb" in api_text() and "from parts.pcb import Pcb" in guide


# --- reload --------------------------------------------------------------------------------------


@pytest.fixture
def project(tmp_path):
    root = tmp_path / "enclosure"
    shutil.copytree(ENCLOSURE, root)
    return root


def test_reload_picks_up_an_edited_file(project):
    first = load_part_class("parts/pcb.py", root=project)
    assert first().thickness == 1.6 * mm
    pcb = project / "parts" / "pcb.py"
    # Same size, and very likely the same second: a stale bytecode cache would hide this.
    pcb.write_text(pcb.read_text().replace("1.6 * mm", "2.5 * mm"))
    second = load_part_class("parts/pcb.py", root=project)
    assert second is not first
    assert second().thickness == 2.5 * mm


def test_reload_picks_up_an_edited_sibling_module(project):
    assert load_part_class("parts/enclosure.py", root=project)().pcb.thickness == 1.6 * mm
    pcb = project / "parts" / "pcb.py"
    pcb.write_text(pcb.read_text().replace("1.6 * mm", "2.5 * mm"))
    assert load_part_class("parts/enclosure.py", root=project)().pcb.thickness == 2.5 * mm


def test_projects_with_the_same_package_names_do_not_mix(project, tmp_path):
    other = tmp_path / "other"
    (other / "parts").mkdir(parents=True)
    (other / "project.toml").write_text("")
    (other / "parts" / "pcb.py").write_text(textwrap.dedent("""
        from aicad import Box, Length, Part, mm

        class Pcb(Part):
            thickness: Length = 9 * mm

            def build(self):
                self.board = Box(40 * mm, 25 * mm, self.thickness)
                self.port("bottom", self.board.bottom)
    """))
    (other / "parts" / "main.py").write_text(textwrap.dedent("""
        from aicad import Part
        from parts.pcb import Pcb

        class Main(Part):
            def build(self):
                self.pcb = Pcb()
    """))
    assert load_part_class("parts/enclosure.py", root=project)().pcb.thickness == 1.6 * mm
    assert load_part_class("parts/main.py", root=other)().pcb.thickness == 9 * mm


def test_loading_never_purges_modules_it_did_not_load():
    import tests.conftest
    import tests.test_project  # noqa: F401  (both loaded, the names the assertion below needs)

    before = {name: sys.modules[name] for name in sys.modules if name == "tests" or name.startswith("tests.")}
    assert "tests.test_project" in before
    # The tests directory as the root, as the no-project.toml fallback would give for a file there.
    assert load_part_class("fixtures/noroot/solo.py", root=TESTS).__name__ == "Solo"
    assert load_part_class(str(NOROOT / "solo.py")).__name__ == "Solo"  # root: its own directory
    assert find_root(NOROOT / "solo.py") == NOROOT.resolve()
    for name, module in before.items():
        assert sys.modules.get(name) is module, name


# --- build_file and overrides --------------------------------------------------------------------


def test_build_file_end_to_end():
    result = build_file("parts/enclosure.py", root=ENCLOSURE)
    assert result.ok, str(result)
    root = result.built.part
    assert type(root).__name__ == "Enclosure"
    assert set(root.children) == {"lid", "pcb"}
    assert type(root.pcb).__module__ != type(root).__module__  # the child from another file
    assert set(result.built.children) == {"lid", "pcb"}


def test_build_file_uses_the_projects_profile(tmp_path):
    root = tmp_path / "p"
    shutil.copytree(ENCLOSURE, root)
    (root / "project.toml").write_text('[fdm]\nmin_wall = "5mm"\n')
    result = build_file("parts/enclosure.py", root=root)
    assert any(d.code == "thin-wall" for d in result.diagnostics)
    # an explicit profile wins
    result = build_file("parts/enclosure.py", root=root, profile=Profile())
    assert not any(d.code == "thin-wall" for d in result.diagnostics)


def test_root_overrides_short_and_full():
    result = build_file("parts/enclosure.py", root=ENCLOSURE, overrides={"wall": "3mm"})
    assert result.ok, str(result)
    assert result.built.part.wall == 3 * mm
    result = build_file("parts/enclosure.py", root=ENCLOSURE, overrides={"enclosure.wall": "2.5 mm"})
    assert result.built.part.wall == 2.5 * mm


def test_overrides_take_every_length_unit():
    """The shed: `-o length=3.6m` was refused, as overrides took only mm, cm and in. Metres and micrometres too."""
    from aicad.project import Overrides

    class Beam(Part):
        length: Length = 3 * m

        def build(self):
            self.body = Box(self.length, 47 * mm, 100 * mm)

    for text, value in (("3.6m", 3600), ("3.6 m", 3600), ("2500um", 2.5), ("2500µm", 2.5), ("0.5in", 12.7)):
        assert Overrides({"length": text}, "beam").construct(Beam).length == value * mm, text


def test_child_overrides_in_this_and_another_file():
    result = build_file(
        "parts/enclosure.py", root=ENCLOSURE,
        overrides={"enclosure.lid.thickness": "3mm", "enclosure.pcb.thickness": "1cm"},
    )
    assert result.ok, str(result)
    assert result.built.part.lid.thickness == 3 * mm
    assert result.built.part.pcb.thickness == 10 * mm


def test_catalog_override():
    result = build_file("parts/enclosure.py", root=ENCLOSURE, overrides={"bolt": "M4"})
    assert result.ok, str(result)
    assert result.built.part.bolt is M4
    assert build_file("parts/enclosure.py", root=ENCLOSURE).built.part.bolt is M3


def test_a_bought_parts_spec_overrides_by_its_name():
    """Batch 10 (batch 9 leftover): `-o end_mill=C3D_102` failed: the override searched the catalog's own items only,
    not the bought parts' specs."""
    from aicad.kits.cnc import tool_data
    from aicad.project import OverrideError, Overrides

    class Stage(Part):
        end_mill: tool_data.EndMillSpec = tool_data.C3D_201

        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

    assert Overrides({"end_mill": "C3D_102"}, "stage").construct(Stage).end_mill is tool_data.C3D_102
    assert Overrides({"end_mill": " c3d_211 "}, "stage").construct(Stage).end_mill is tool_data.C3D_211
    with pytest.raises(OverrideError) as exc:
        Overrides({"end_mill": "C3D_999"}, "stage").construct(Stage)
    assert "expected a EndMillSpec (C3D_102," in exc.value.message, exc.value.message


def test_unknown_param_suggests_the_closest_path():
    result = build_file("parts/enclosure.py", root=ENCLOSURE, overrides={"enclosure.lid.thicknes": "3mm"})
    d = only(result, "unknown-param")
    assert d.path == "enclosure.lid.thicknes"
    assert d.message == "unknown parameter; did you mean enclosure.lid.thickness?"


def test_unknown_param_without_a_close_match_lists_the_parameters():
    result = build_file("parts/enclosure.py", root=ENCLOSURE, overrides={"zzz": "3mm"})
    d = only(result, "unknown-param")
    assert d.path == "zzz"
    assert d.message == (
        "unknown parameter (parameters: enclosure.bolt, enclosure.lid.thickness, enclosure.pcb.thickness, "
        "enclosure.wall)"
    )


def test_override_with_the_wrong_unit():
    d = only(build_file("parts/enclosure.py", root=ENCLOSURE, overrides={"wall": "30deg"}), "unit-mismatch")
    assert d.path == "wall"
    assert d.message == "expected a length like 30mm, got '30deg'"
    d = only(build_file("parts/enclosure.py", root=ENCLOSURE, overrides={"wall": "3"}), "unit-mismatch")
    assert d.message == "expected a length like 3mm, got '3'"


def test_root_override_errors_point_at_the_build_file_call():
    result = build_file("parts/enclosure.py", root=ENCLOSURE, overrides={"wall": "abc"})  # marker: root-override
    d = only(result, "bad-override")
    assert d.source == f"{HERE}:{line_of(Path(HERE), 'marker: root-override')}"


def test_child_override_with_the_wrong_unit():
    result = build_file("parts/enclosure.py", root=ENCLOSURE, overrides={"enclosure.pcb.thickness": "5deg"})
    d = only(result, "unit-mismatch")
    assert d.path == "enclosure.pcb.thickness"


def test_bad_override_values():
    d = only(build_file("parts/enclosure.py", root=ENCLOSURE, overrides={"wall": "thick"}), "bad-override")
    assert d.path == "wall"
    assert d.message == "expected a length like 1.2mm, got 'thick'"
    d = only(build_file("parts/enclosure.py", root=ENCLOSURE, overrides={"bolt": "M7"}), "bad-override")
    assert d.path == "bolt"
    # L1 Task 9: the catalog gains M2 (spec §8), so the bolts it lists start with it; R1 Task 5: and M8; hardware spec §5: the
    # thread-forming screws (Bolts too)
    assert d.message == "expected a Bolt (M2, M2_5, M3, M4, M5, M6, M8, M10, M12, 6-32, 1/4-20, 3/8-16, M3_FLAT, M4_FLAT, M5_FLAT, M6_FLAT, PT_K22, PT_K25, PT_K30, PT_K35, PT_K40, PT_K50), got 'M7'"


def test_build_file_reports_loading_errors_as_diagnostics():
    d = only(build_file("parts/two.py", root=ERRORS), "ambiguous-part")
    assert d.path == "parts/two.py"
    only(build_file("parts/nope.py", root=ERRORS), "bad-target")
    d = only(build_file("parts/badimport.py", root=ERRORS), "import-error")
    assert d.source.endswith(f"badimport.py:{line_of(ERRORS / 'parts' / 'badimport.py', 'marker: bad-import')}")


def test_build_file_reports_a_bad_profile(tmp_path):
    (tmp_path / "project.toml").write_text("[fdm]\nnope = 1\n")
    (tmp_path / "p.py").write_text("from aicad import Box, Part, mm\n\nclass P(Part):\n"
                                   "    def build(self):\n        self.b = Box(5 * mm, 5 * mm, 5 * mm)\n")
    only(build_file("p.py", root=tmp_path), "bad-profile")


def test_parse_quantity_helper():
    assert parse_quantity("3mm") == 3 * mm
    assert parse_quantity(" 1.5 cm ") == 15 * mm
    assert parse_quantity("30deg") == 30 * aicad.deg
    assert parse_quantity("3") is None
    assert parse_quantity("abc") is None


# --- overrides meeting the parent's own use of a child (m1c final review, items 1 and 2) ---------

LID_PARTS = textwrap.dedent("""
    from aicad import Box, Length, Part, mate, mm


    class Lid(Part):
        thickness: Length = 2 * mm

        def build(self):
            self.plate = Box(20 * mm, 20 * mm, self.thickness)
            self.port("under", self.plate.bottom)


    class PreRecorded(Part):
        def build(self):
            self.base = Box(30 * mm, 30 * mm, 5 * mm)
            self.port("top", self.base.top)
            lid = Lid()
            under = lid.under  # marker: used-early
            self.lid = lid  # marker: assigned-late
            mate(self.top, under)


    class SetAfter(Part):
        def build(self):
            self.base = Box(30 * mm, 30 * mm, 5 * mm)
            self.port("top", self.base.top)
            self.lid = Lid()
            self.lid.thickness = 4 * mm  # marker: set-after
            mate(self.top, self.lid.under)


    class Kwarg(Part):
        def build(self):
            self.base = Box(30 * mm, 30 * mm, 5 * mm)
            self.port("top", self.base.top)
            self.lid = Lid(thickness=4 * mm)
            mate(self.top, self.lid.under)


    class Clamped(Part):
        thickness: Length = 2 * mm

        def build(self):
            self.thickness = max(self.thickness, 4 * mm)  # marker: own-set
            self.plate = Box(20 * mm, 20 * mm, self.thickness)


    class HoldsClamped(Part):
        def build(self):
            self.lid = Clamped()
""")


@pytest.fixture
def lids(tmp_path) -> Path:
    (tmp_path / "project.toml").write_text("")
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "lids.py").write_text(LID_PARTS)
    return tmp_path


def _lid_volume(result) -> float:
    from aicad.kernel.faces import volume

    return round(volume(result.built.children["lid"].body.shape), 6)


def test_an_override_on_a_child_used_before_it_was_assigned_is_frozen_part(lids):
    file = lids / "parts" / "lids.py"
    result = build_file("parts/lids.py:PreRecorded", root=lids, overrides={"pre_recorded.lid.thickness": "3mm"})
    d = only(result, "frozen-part")
    used = f"{file}:{line_of(file, 'marker: used-early')}"
    assert d.path == "pre_recorded.lid"
    assert d.source == used
    assert d.message == (
        f"pre_recorded.lid: was used at {used} before being assigned to self.lid, so the override "
        "pre_recorded.lid.thickness can't apply; assign it first (self.lid = Lid(...)) and use it afterwards"
    )


def test_a_child_used_before_it_was_assigned_still_builds_without_an_override(lids):
    result = build_file("parts/lids.py:PreRecorded", root=lids)
    assert result.ok, str(result)
    assert _lid_volume(result) == pytest.approx(20 * 20 * 2)


@pytest.mark.parametrize("cls", ["SetAfter", "Kwarg"])
def test_an_override_wins_over_the_parents_own_value(lids, cls):
    """Set by constructor keyword or by a later `self.lid.thickness = ...`,
    the override is what the child is built with."""
    key = f"{'set_after' if cls == 'SetAfter' else 'kwarg'}.lid.thickness"
    result = build_file(f"parts/lids.py:{cls}", root=lids, overrides={key: "3mm"})
    assert result.ok, str(result)
    assert _lid_volume(result) == pytest.approx(20 * 20 * 3)
    assert result.built.part.lid.thickness == 3 * mm


def test_an_override_kept_over_a_later_setattr_is_reported(lids):
    file = lids / "parts" / "lids.py"
    result = build_file("parts/lids.py:SetAfter", root=lids, overrides={"set_after.lid.thickness": "3mm"})
    [d] = [d for d in result.diagnostics if d.code == "override-kept"]
    assert d.level == "info" and d.path == "set_after.lid"
    assert d.message == "set_after.lid.thickness: kept override 3mm; build() set 4mm"
    assert d.source == f"{file}:{line_of(file, 'marker: set-after')}"
    assert result.ok


def test_without_an_override_a_later_setattr_applies(lids):
    result = build_file("parts/lids.py:SetAfter", root=lids)
    assert result.ok, str(result)
    assert _lid_volume(result) == pytest.approx(20 * 20 * 4)
    assert not [d for d in result.diagnostics if d.code == "override-kept"]


@pytest.mark.parametrize("target, key", [
    ("parts/lids.py:HoldsClamped", "holds_clamped.lid.thickness"),
    ("parts/lids.py:Clamped", "clamped.thickness"),  # the root's own override
])
def test_an_override_the_part_s_own_build_replaces_is_reported(lids, target, key):
    """Clamping in the part's own build() may legitimately replace an
    override: it applies, and an info row says so."""
    file = lids / "parts" / "lids.py"
    result = build_file(target, root=lids, overrides={key: "3mm"})
    assert result.ok, str(result)
    [d] = [d for d in result.diagnostics if d.code == "override-overwritten"]
    path = key.rpartition(".")[0]
    assert d.level == "info" and d.path == path
    assert d.message == f"{key}: override 3mm replaced by build() (4mm)"
    assert d.source == f"{file}:{line_of(file, 'marker: own-set')}"


def test_an_override_the_part_s_own_build_keeps_is_not_reported(lids):
    result = build_file("parts/lids.py:HoldsClamped", root=lids, overrides={"holds_clamped.lid.thickness": "5mm"})
    assert result.ok, str(result)
    assert not [d for d in result.diagnostics if d.code == "override-overwritten"]
    assert without_deprecated(build_file("parts/lids.py:HoldsClamped", root=lids).diagnostics) == []


def test_override_overwritten_is_advisory():
    from aicad.diagnostics import ADVISORY

    assert "override-overwritten" in ADVISORY

    class Hush(Part):
        def build(self):
            self.body = Box(5 * mm, 5 * mm, 5 * mm)
            self.allow("override-overwritten", reason="shh")

    d = only(aicad.build(Hush()), "cannot-allow")
    assert "'override-overwritten': it is advice that never fails the build" in d.message


def test_override_kept_is_advisory():
    from aicad.diagnostics import ADVISORY

    assert "override-kept" in ADVISORY

    class Hush(Part):
        def build(self):
            self.body = Box(5 * mm, 5 * mm, 5 * mm)
            self.allow("override-kept", reason="shh")

    d = only(aicad.build(Hush()), "cannot-allow")
    assert "'override-kept': it is advice that never fails the build" in d.message


# --- lazy package --------------------------------------------------------------------------------


def test_importing_aicad_does_not_import_the_kernel():
    code = textwrap.dedent("""
        import sys, types
        import aicad, aicad.core.part
        heavy = sorted(m for m in sys.modules
                       if m.split(".")[0] in ("OCP", "build123d") or m.startswith("aicad.kernel"))
        assert not heavy, heavy
        assert set(aicad.__all__) <= set(dir(aicad))
        ns = {}
        exec("from aicad import *", ns)
        assert set(aicad.__all__) <= set(ns)
        assert isinstance(aicad.build, types.FunctionType) and ns["build"] is aicad.build
        assert "OCP" in sys.modules
        print("ok")
    """)
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "ok"


def test_unknown_attribute_of_the_package():
    with pytest.raises(AttributeError, match="no attribute 'nope'"):
        aicad.nope  # noqa: B018


# --- frozen features -----------------------------------------------------------------------------


class Stack(Part):
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 10 * mm)
        self.cap = Box(5 * mm, 5 * mm, 5 * mm).on(self.base.top)


def test_features_are_frozen_after_record():
    part = Stack().record()
    with pytest.raises(ModelError) as exc:
        part.cap.on(part.base.top)
    assert exc.value.code == "frozen-feature"
    assert str(exc.value) == "stack.cap: cannot change after stack was recorded; edit build() instead"
    with pytest.raises(ModelError, match="frozen|cannot change"):
        part.cap.size = (1, 1, 1)


def test_holes_through_is_frozen_too():
    class Drilled(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 10 * mm)
            self.hole = aicad.Holes(2 * mm).through(self.base.top)

    part = Drilled().record()
    with pytest.raises(ModelError) as exc:
        part.hole.through(part.base.bottom)
    assert exc.value.code == "frozen-feature"


def test_a_parent_cannot_change_a_recorded_childs_feature():
    class Parent(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 5 * mm)
            self.child = Stack()
            self.child.cap.on(self.child.base.bottom)

    result = aicad.build(Parent())
    d = only(result, "frozen-feature")
    assert d.message == "cannot change after parent.child was recorded; edit build() instead"


def test_reset_unfreezes():
    part = Stack().record()
    cap = part.cap
    part._reset()
    cap.on(cap.top)  # no longer frozen: its part forgot it


def test_features_can_change_during_build():
    class Late(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 10 * mm)
            self.cap = Box(5 * mm, 5 * mm, 5 * mm)
            self.cap.on(self.base.top)

    assert Late().record().cap.on_ref is not None


# --- public owner/name ---------------------------------------------------------------------------


def test_node_owner_and_name_are_public_and_read_only():
    part = Stack().record()
    assert part.cap.owner is part and part.cap.name == "cap"
    assert part.owner is None and part.name is None
    box = Box(1 * mm, 1 * mm, 1 * mm)
    with pytest.raises(ReservedNameError) as exc:
        box.name = "x"  # marker: feature-name
    assert isinstance(exc.value, AttributeError) and exc.value.code == "reserved-name"
    assert exc.value.source == f"{HERE}:{line_of(Path(HERE), 'marker: feature-name')}"
    with pytest.raises(ReservedNameError):
        box.owner = None


class Labelled(Part):
    def build(self):
        self.body = Box(5 * mm, 5 * mm, 5 * mm)
        self.name = "x"  # marker: part-name


def test_assigning_a_reserved_name_in_build_is_a_diagnostic():
    result = aicad.build(Labelled())
    d = only(result, "reserved-name")
    assert d.path == "labelled"
    assert d.message == (
        "'name' is reserved by aicad (it is the node's own name); use a different attribute, e.g. 'label'"
    )
    assert d.source == f"{HERE}:{line_of(Path(HERE), 'marker: part-name')}"


def test_every_public_read_only_node_property_is_reserved():
    class Owned(Part):
        def build(self):
            self.owner = Box(5 * mm, 5 * mm, 5 * mm)

    class Pathed(Part):
        def build(self):
            self.path = 3

    assert only(aicad.build(Owned()), "reserved-name").message.startswith("'owner' is reserved by aicad")
    assert only(aicad.build(Pathed()), "reserved-name").message.startswith("'path' is reserved by aicad")


def test_a_param_with_a_reserved_name_is_rejected_at_class_definition():
    with pytest.raises(ReservedNameError) as exc:
        class Named(Part):
            name: aicad.Length = 2 * mm

    assert exc.value.code == "reserved-name"
    assert str(exc.value).startswith("Named: 'name' is reserved by aicad")
    with pytest.raises(ReservedNameError):
        class Owner(Part):
            owner: aicad.Length  # no default: still rejected
    with pytest.raises(ReservedNameError):
        class Shadow(Part):
            path = "x"  # a plain class attribute would shadow the property


def test_kernel_never_reads_private_owner_or_name():
    offenders = [
        f"{path.name}:{n}: {line.strip()}"
        for path in sorted((SRC / "kernel").rglob("*.py"))
        for n, line in enumerate(path.read_text().splitlines(), start=1)
        if re.search(r"\._(owner|name)\b", line)
    ]
    assert offenders == []


# --- G1 final fix I1: the part module is imported under the project's profile ------------------------------------

NOZZLE_PART = """from aicad import Box, Part, mm
from aicad.profile import active_profile

NOZZLE = active_profile().settings("fdm").nozzle  # module level, as a solver's call, fit() or clearance() there reads it


class P(Part):
    def build(self):
        self.b = Box(NOZZLE * 10, 5 * mm, 5 * mm)
"""


def _nozzle_project(root: Path, nozzle: str) -> None:
    (root / "project.toml").write_text(f'[project]\nprocess = "fdm"\n\n[fdm]\nnozzle = "{nozzle}"\n')


def test_a_part_module_is_imported_under_the_projects_profile(tmp_path):
    """Module-level code runs under the project's profile, in build_file and load_part_class alike (and so in
    every command that builds: compare, render, export, measure, test and the worker go through build_file)."""
    _nozzle_project(tmp_path, "0.6mm")
    (tmp_path / "p.py").write_text(NOZZLE_PART)
    result = build_file("p.py", root=tmp_path)
    assert result.ok, str(result)
    assert sys.modules[type(result.built.part).__module__].NOZZLE == 0.6 * mm
    cls = load_part_class("p.py", root=tmp_path)
    assert sys.modules[cls.__module__].NOZZLE == 0.6 * mm


def test_a_changed_profile_re_imports_the_module_and_misses_the_cache(tmp_path):
    """A profile field read at import is keyed like one read while recording: changing project.toml re-imports the
    module and rebuilds the part, never reusing the body built under the old value."""
    from aicad.cache import BuildCache
    from aicad.kernel.faces import volume

    _nozzle_project(tmp_path, "0.6mm")
    (tmp_path / "p.py").write_text(NOZZLE_PART)
    cache = BuildCache(None)
    first = build_file("p.py", root=tmp_path, cache=cache)
    assert first.ok and round(volume(first.built.body.shape), 6) == 150.0
    again = build_file("p.py", root=tmp_path, cache=cache)
    assert again.cache["hits"] == ["p"]  # unchanged: a hit
    _nozzle_project(tmp_path, "0.4mm")
    second = build_file("p.py", root=tmp_path, cache=cache)
    assert second.cache["hits"] == [] and round(volume(second.built.body.shape), 6) == 100.0


def test_import_time_reads_are_keyed_at_the_values_the_module_saw(tmp_path):
    """G1 final N1: a module imported under the toml's 0.4mm nozzle, then built through the Python API under an
    explicit 0.6mm profile, is keyed at the 0.4mm it saw; a later build_file with the toml at 0.6mm (the module
    re-imported, seeing 0.6mm) must not get the 0.4mm body back."""
    from aicad.cache import BuildCache
    from aicad.kernel.faces import volume

    _nozzle_project(tmp_path, "0.4mm")
    (tmp_path / "p.py").write_text(NOZZLE_PART)
    cache = BuildCache(None)
    cls = load_part_class("p.py", root=tmp_path)  # NOZZLE = 0.4mm
    first = aicad.build(cls(), Profile(process="fdm", sections={"fdm": {"nozzle": 0.6 * mm}}), cache=cache)
    assert first.ok and round(volume(first.built.body.shape), 6) == 100.0
    _nozzle_project(tmp_path, "0.6mm")
    second = build_file("p.py", root=tmp_path, cache=cache)
    assert second.cache["hits"] == [] and round(volume(second.built.body.shape), 6) == 150.0
    again = build_file("p.py", root=tmp_path, cache=cache)
    assert again.cache["hits"] == ["p"]  # the same values seen: a hit


# --- a load inside another -----------------------------------------------------------------------------------------


_NESTED = """\
import sys
import shared
from aicad import Box, Part, mm
from aicad.project import build_file

before = {name: module for name, module in sys.modules.items() if name in ("shared", __name__)}
inner = build_file("parts/inner.py", root=%r, checks=False)
kept = all(sys.modules.get(name) is module for name, module in before.items())
import other


class Outer(Part):
    def build(self):
        self.b = Box(shared.SIZE, shared.SIZE, other.SIZE)
"""
_INNER = """\
import other, shared
from aicad import Box, Part


class Inner(Part):
    def build(self):
        self.b = Box(other.SIZE, other.SIZE, other.SIZE)
"""


def _sized(root, size):
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "shared.py").write_text(f"from aicad import mm\nSIZE = {size} * mm\n")
    (root / "other.py").write_text(f"from aicad import mm\nSIZE = {size} * mm\n")
    (root / "parts" / "inner.py").write_text(_INNER)


@pytest.mark.parametrize("same", [True, False])
def test_a_load_inside_another_leaves_the_outer_loads_modules(tmp_path, same):
    """#112: the outer build keeps the modules it imported (and stays keyed), and what it imports next is its own."""
    from aicad.cache import part_key
    from aicad.profile import Profile

    _sized(tmp_path / "a", 5)
    _sized(tmp_path / "b", 7)
    (tmp_path / "a" / "parts" / "outer.py").write_text(_NESTED % str(tmp_path / ("a" if same else "b")))
    result = build_file("parts/outer.py", root=tmp_path / "a", checks=False)
    assert result.ok, result.diagnostics
    module = sys.modules[type(result.built.part).__module__]
    assert module.kept and module.inner.ok and module.other.SIZE == 5 * mm
    assert part_key(result.built.part, Profile()) is not None
    assert sys.modules[type(module.inner.built.part).__module__].Inner is type(module.inner.built.part)


def test_a_kit_an_inner_load_registers_goes_with_it(tmp_path):
    from aicad import kit

    _sized(tmp_path / "a", 5)
    _sized(tmp_path / "b", 7)
    (tmp_path / "b" / "project.toml").write_text('[project]\nkits = ["inner_kit"]\n')
    (tmp_path / "b" / "inner_kit.py").write_text(
        'from aicad.kit import Kit, register\nKIT = register(Kit(name="inner", module=__name__, summary="a toy"))\n')
    (tmp_path / "a" / "parts" / "outer.py").write_text(_NESTED % str(tmp_path / "b"))
    before = dict(kit.KITS)
    assert build_file("parts/outer.py", root=tmp_path / "a", checks=False).ok
    assert kit.KITS == before and "inner_kit" not in sys.modules


@pytest.mark.parametrize("line", ["from aicad.parts import Cable", "from aicad import cables_ok"])
def test_an_import_of_a_name_a_kit_has_says_which(tmp_path, line):
    (tmp_path / "part.py").write_text(line + "\n")
    with pytest.raises(AicadError, match=f"it is the wiring kit's: from aicad.kits.wiring import {line.split()[-1]}$"):
        load_part_class("part.py", root=tmp_path)
