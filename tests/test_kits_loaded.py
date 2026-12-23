"""Which installed kits a design loads (`aicad.kit`: Installed and loaded): those it names, by import, by a name they own
or by a kit that requires them. The rest cost it nothing, are in none of its keys and cannot break it. Each case runs
in a process of its own, as a build does: what is loaded is the process's."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BLOCK = """
from aicad import *
from aicad import kit as registry

class Block(Part):
    {top}
    def build(self):
        self.body = Box(20*mm, 20*mm, 20*mm)

def loaded():
    return set(registry.KITS)
"""


@pytest.fixture
def site(tmp_path):
    """`site(name, body, manifest)`: a package `kiln_<name>` installed with a kit's entry point; `.run(code)` runs with
    those on the path and returns what it printed."""
    folder = tmp_path / "site"
    folder.mkdir()

    def add(name: str, body: str, manifest: str | None = "") -> None:
        module = f"kiln_{name}"
        (folder / f"{module}.py").write_text(body, encoding="utf-8")
        if manifest is not None:
            (folder / f"{module}.kit.toml").write_text(f'module = "{module}"\n[names]\n{manifest}', encoding="utf-8")
        info = folder / f"{module}-1.dist-info"
        info.mkdir()
        (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {module}\nVersion: 1\n", encoding="utf-8")
        (info / "entry_points.txt").write_text(f"[aicad.kits]\n{name} = {module}\n", encoding="utf-8")

    def run(code: str) -> str:
        code = f"import sys; sys.path.insert(0, {str(folder)!r})\n{code}"
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT)
        assert out.returncode == 0, out.stderr
        return out.stdout.strip()

    add.run = run
    return add


def _kit(name: str, declared: str = "") -> str:
    return ("from aicad.kit import Kit, register\nfrom aicad.materials import Material, Value\n"
            "from aicad.core.sources import Source\nfrom aicad.settings import Settings\n"
            f"KIT = register(Kit(name={name!r}, module=__name__, {declared}))\n")


CLAY = "materials=(Material('clay', 'clay', None, {'density': Value(1.9, 'g/cm³', Source('t', 't', 'typical'))}),)"
OWNS = 'material = ["clay"]\n"material value" = ["clay\'s density"]\n'


def test_a_design_loads_the_kits_it_names_alone(site):
    out = site.run(BLOCK.format(top="pass") + "assert build(Block()).ok\nprint(loaded() & {'wood', 'rf', 'cast', 'sewn'})")
    assert out == "set()"


@pytest.mark.parametrize("top, kit", [("process = 'cast'", "cast"), ("material = 'oak'", "wood"),
                                      ("traits = frozenset({'foot'})", None)])
def test_a_name_loads_the_kit_that_owns_it(site, top, kit):
    out = site.run(BLOCK.format(top=top) + "build(Block())\nprint(loaded() & {'cast', 'wood', 'rf'})")
    assert out == (repr({kit}) if kit else "set()")


def test_a_broken_installed_kit_breaks_what_names_it_alone(site):
    site("bad", "raise RuntimeError('half written')\n", 'material = ["glaze"]\n')
    out = site.run(BLOCK.format(top="pass") + "print(build(Block()).ok, 'kiln_bad' in sys.modules)\n"
                   "registry.every_kit()\nprint(registry.refused())")
    assert out.startswith("True False") and "half written" in out


def test_two_installed_kits_with_one_material_are_refused_where_it_is_read(site):
    for name in ("one", "two"):
        site(name, _kit(name, CLAY), OWNS)
    out = site.run(BLOCK.format(top="pass") + "print(build(Block()).ok, loaded() & {'one', 'two'})")
    assert out == "True set()"
    out = site.run("from aicad import materials\ntry:\n    materials.material('clay')\n"
                   "except Exception as e:\n    print(e)")
    assert "in two installed kits, 'one' and 'two'" in out and "project.toml" in out
    out = site.run("from aicad import kit, materials\nkit.load('two')\nprint(materials.material('clay').name)")
    assert out == "clay"


def test_an_installed_kit_no_design_names_is_in_no_key(site):
    site("one", _kit("one", CLAY), OWNS)
    keys = ("from aicad.cache import part_key\nfrom aicad.profile import Profile\nfrom aicad.kit import outside\n"
            "from aicad.cache import kit_sources\nb = Block(); print(build(b).ok, outside(), kit_sources())")
    assert site.run(BLOCK.format(top="pass") + keys) == "True () []"
    named = site.run(BLOCK.format(top="material = 'clay'") + keys)
    assert named.startswith("True ('kiln_one',) [['kiln_one.py'"), named


def test_a_kit_without_a_manifest_is_loaded_by_the_first_name_nobody_has(site):
    site("one", _kit("one", CLAY), None)
    out = site.run("from aicad import kit, materials\nprint('one' in kit.KITS, materials.material('clay').name)")
    assert out == "False clay"


def test_a_kit_whose_manifest_leaves_a_name_out_is_refused_saying_how_to_write_it(site):
    site("one", _kit("one", CLAY), 'material = ["slip"]\n')
    out = site.run("from aicad import kit\ntry:\n    kit.load('one')\nexcept kit.KitError as e:\n    print(e)")
    assert "leaves out the material 'clay'" in out and "python -m aicad.kit manifest kiln_one" in out


def test_importing_a_kits_package_loads_the_kit_inside_it(site, tmp_path):
    """`import kiln_pack`, where the kit is `kiln_pack.kit` and the package's own import does not run it."""
    site("pack", _kit("pack", CLAY), OWNS)
    folder = tmp_path / "site"
    (folder / "kiln_pack").mkdir()
    (folder / "kiln_pack" / "__init__.py").write_text("", encoding="utf-8")
    (folder / "kiln_pack.py").rename(folder / "kiln_pack" / "kit.py")
    (folder / "kiln_pack.kit.toml").unlink()
    (folder / "kiln_pack-1.dist-info" / "entry_points.txt").write_text("[aicad.kits]\npack = kiln_pack.kit\n",
                                                                        encoding="utf-8")
    manifest = f'module = "kiln_pack.kit"\n[names]\n{OWNS}'
    (folder / "kiln_pack" / "kit.kit.toml").write_text(manifest, encoding="utf-8")
    out = site.run("from aicad import kit\nbefore = [k.name for k in kit.kits()]\nimport kiln_pack\n"
                   "print('pack' in before, 'pack' in [k.name for k in kit.kits()])")
    assert out == "False True"


def test_a_bought_part_does_not_load_every_installed_kit(site):
    """What the build says of its hardware is found among the kits its design loaded."""
    site("one", _kit("one", CLAY), OWNS)
    out = site.run(BLOCK.format(top="spec: Bearing = BEARING_608") + "assert build(Block()).ok\nprint(loaded() & {'one', 'rf'})")
    assert out == "set()"


def test_a_stored_body_is_found_whichever_kits_have_loaded_since(site, tmp_path):
    """A drilled part's body reads the direction it is printed in: a printing kit loaded later adds nothing to its key
    unless the project sets that kit up."""
    (tmp_path / "site" / "drilled.py").write_text("""
from aicad import *
from aicad import hole

class Block(Part):
    process = "fdm"
    def build(self):
        self.body = Box(20*mm, 20*mm, 20*mm)
        self.holes = Holes(hole.clearance(M3), at=[(0*mm, 0*mm)]).through(self.body.top)
""", encoding="utf-8")
    out = site.run("""
from aicad import build, kit
from aicad.cache import BuildCache
from drilled import Block
cache = BuildCache(None)
assert build(Block(), cache=cache).ok
kit.load("resin")
print(build(Block(), cache=cache).cache)
""")
    assert "'misses': []" in out and "'hits': ['" in out, out
