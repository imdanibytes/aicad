"""A project's own kit (`[project] kits`) seen as the built-in kits are: its source keyed by the build cache, so an
edit to its lint is seen with no `aicad cache --clear`; and its sections, lints, processes and help topics shown by
`aicad help` run inside the project (the open core after-probe's findings 1, 2 and 5)."""
import sys

import pytest

from aicad import kit as registry
from aicad.cache import BuildCache
from aicad.project import build_file

_KIT = '''
"""A toy project kit: process = "glow", its [glow] section and one lint, glow-size."""
from dataclasses import dataclass
from typing import ClassVar

from aicad.core.units import Quantity, mm
from aicad.diagnostics import WARNING, Diagnostic
from aicad.kit import Kit, register
from aicad.lints import LintInfo
from aicad.process import Process
from aicad.settings import Settings, bad_length, setting

WORD = "{word}"
CODES = ("glow-size",)


@dataclass(frozen=True)
class GlowSettings(Settings):
    """`[glow]`: the glow oven's."""

    section: ClassVar[str] = "glow"
    help: ClassVar[str] = "glowing, read on glow parts (the glow-size lint)"

    largest: Quantity = setting(100 * mm, '"100mm"', "glow-size: a body longer warns", unit="length",
                                check=bad_length)


def _size(shape, part, names, sources, profile):
    return [Diagnostic(WARNING, "glow-size", part.path, f"{{WORD}}: a glowing body", source=part._source)]


def lint(code):
    return _size


GLOW = Process("glow", "glowing in the glow oven", "glow", ("glow-size",), lints_module="glow_kit_pk",
               lint_infos=(LintInfo("glow-size", "warning", ("glow",), "every glowing body", "none: a toy"),))

KIT = register(Kit(name="glow", module=__name__, summary="glowing: the glow process, [glow], glow-size",
                   processes=(GLOW,), settings=(GlowSettings,)))
'''

_HELP_TOML = '''format = 1
prefix = "glow_kit_pk"
imports = "import glow_kit_pk"

[[topic]]
name = "glowing"
page = "glow_kit_pk.help_page:text"
summary = "glowing: process = \\"glow\\", [glow], glow-size"
'''

_PART = '''
from aicad import Box, Part, mm


class Lamp(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
'''


@pytest.fixture
def glow_project(tmp_path, monkeypatch):
    """A project whose kit is the package `glow_kit_pk/` beside its `project.toml`; its modules dropped and the kit
    unregistered after the test."""
    monkeypatch.setattr(sys, "dont_write_bytecode", True)  # an edit within the second must be seen
    root = tmp_path / "glowp"
    (root / "parts").mkdir(parents=True)
    (root / "glow_kit_pk").mkdir()
    (root / "glow_kit_pk" / "__init__.py").write_text(_KIT.format(word="first"), encoding="utf-8")
    (root / "glow_kit_pk" / "help.toml").write_text(_HELP_TOML, encoding="utf-8")
    (root / "glow_kit_pk" / "help_page.py").write_text('def text():\n    return "glowing, a project kit"\n',
                                                         encoding="utf-8")
    (root / "parts" / "lamp.py").write_text(_PART, encoding="utf-8")
    (root / "project.toml").write_text('[project]\nkits = ["glow_kit_pk"]\nprocess = "glow"\n\n[glow]\n'
                                       'largest = "50mm"\n', encoding="utf-8")
    yield root
    for name in [n for n in sys.modules if n == "glow_kit_pk" or n.startswith("glow_kit_pk.")]:
        del sys.modules[name]
    if "glow" in registry.KITS:
        registry.unregister("glow")


def _words(result) -> list[str]:
    return [d.message for d in result.diagnostics if d.code == "glow-size"]


def test_an_edit_to_a_project_kits_lint_misses_the_cache(glow_project):
    cache = BuildCache.for_root(glow_project)
    first = build_file("parts/lamp.py", root=glow_project, cache=cache)
    assert _words(first) == ["first: a glowing body"]
    again = build_file("parts/lamp.py", root=glow_project, cache=cache)
    assert _words(again) == ["first: a glowing body"] and again.cache["hits"]  # unchanged: it hits
    from aicad.cache import kit_sources

    keyed = [path for path, _ in kit_sources()]  # every file of the kit's package, by its path from the project
    assert {"glow_kit_pk/__init__.py", "glow_kit_pk/help.toml", "glow_kit_pk/help_page.py"} <= set(keyed)
    kit_file = glow_project / "glow_kit_pk" / "__init__.py"
    kit_file.write_text(_KIT.format(word="second"), encoding="utf-8")
    edited = build_file("parts/lamp.py", root=glow_project, cache=cache)
    assert _words(edited) == ["second: a glowing body"]
    assert edited.cache["misses"] and not edited.cache["hits"]


def test_help_inside_a_project_shows_its_kit(glow_project, monkeypatch, capsys):
    from aicad.cli import main

    monkeypatch.chdir(glow_project)
    assert main(["help"]) == 0
    index = capsys.readouterr().out
    assert "glowing" in index and "glow kit" in index and "glow_kit_pk kit" not in index
    assert main(["help", "project"]) == 0
    assert "[glow]" in capsys.readouterr().out
    assert main(["help", "glowing"]) == 0
    assert "glowing, a project kit" in capsys.readouterr().out


def test_help_with_root_shows_the_projects_kit(glow_project, monkeypatch, capsys, tmp_path):
    from aicad.cli import main

    monkeypatch.chdir(tmp_path)
    assert main(["help", "lints", "--root", str(glow_project)]) == 0
    assert "glow-size" in capsys.readouterr().out


def test_help_outside_a_project_knows_no_project_kit(monkeypatch, capsys, tmp_path):
    from aicad.cli import main

    (tmp_path / "empty").mkdir()
    monkeypatch.chdir(tmp_path / "empty")
    assert main(["help", "lints"]) == 0
    assert "glow-size" not in capsys.readouterr().out




def test_a_projects_kit_leaves_with_it(glow_project, tmp_path):
    """The next project built in the process has none of the last one's kit, whose modules its load drops: a kit left
    behind ran its solvers in the next design, and failed for want of its own module."""
    build_file("parts/lamp.py", root=glow_project)
    assert "glow" in registry.KITS
    other = tmp_path / "other"
    other.mkdir()
    (other / "project.toml").write_text("", encoding="utf-8")
    (other / "lamp.py").write_text(_PART, encoding="utf-8")
    assert build_file("lamp.py", root=other).ok
    assert "glow" not in registry.KITS
    build_file("parts/lamp.py", root=glow_project)
    assert "glow" in registry.KITS  # and back with its project
