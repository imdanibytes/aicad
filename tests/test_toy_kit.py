"""The toy kit (open core spec §4.9): `tests/kits_toy/pottery`, a kit that lives in the tests, never in `src`, and
plugs in with no core edit. O1: it registers as a `Kit`, lists, and its catalog part is found by `aicad catalog`.
Each section a later step adds (O2-O5) has its test here, skipped until it lands."""
import pytest

from aicad import kit as registry
from aicad.library import builtin
from tests.kits_toy import pottery


@pytest.fixture
def kit():
    builtin._parts.cache_clear()  # the catalog reads the registry once a process
    with registry.registered(pottery.KIT) as registered:
        yield registered
    builtin._parts.cache_clear()


def test_it_registers_and_lists(kit):
    assert registry.KITS["pottery"] is kit and list(registry.KITS)[-1] == "pottery"
    assert registry.modules()["pottery"] == "tests.kits_toy.pottery"
    assert kit.requires == () and kit.parts == "tests.kits_toy.pottery.parts"


def test_it_is_gone_once_its_block_ends():
    with registry.registered(pottery.KIT):
        pass
    assert "pottery" not in registry.KITS


def test_its_part_is_in_the_catalog(kit, capsys):
    from aicad import library
    from aicad.cli import main

    assert "tests.kits_toy.pottery.parts" in builtin.kit_modules()
    entry = library.find("KilnShelfPost")
    assert entry.id == "tests.kits_toy.pottery.parts:KilnShelfPost" and entry.kind == "part"
    assert [n for n, _ in entry.params] == ["side", "height"]
    assert main(["catalog", "kiln shelf post"]) == 0
    assert "KilnShelfPost" in capsys.readouterr().out


def test_nothing_in_the_core_names_it():
    from pathlib import Path

    src = Path(__file__).resolve().parents[1] / "src" / "aicad"
    named = [p for p in src.rglob("*.py") if any(w in p.read_text(encoding="utf-8")
                                                  for w in ("pottery", "KilnShelfPost", "kits_toy"))]
    assert not named, named


LATER = "lands in O2..O5"


@pytest.mark.skip(reason=LATER)
def test_its_process():
    """O2: a `clay` process with its hooks, the part's `process = "clay"`."""


@pytest.mark.skip(reason=LATER)
def test_its_feature():
    """O2: a `Glaze` feature on a part of the clay process."""


@pytest.mark.skip(reason=LATER)
def test_its_lint():
    """O2: a min-wall lint of the clay process, raised on a thin wall."""


@pytest.mark.skip(reason=LATER)
def test_its_drawing_note():
    """O2: a kiln drawing note on a clay part's drawing."""


@pytest.mark.skip(reason=LATER)
def test_its_settings():
    """O3: a `[pottery]` section in project.toml (firing shrinkage)."""


@pytest.mark.skip(reason=LATER)
def test_its_material():
    """O4: a `stoneware` material."""


@pytest.mark.skip(reason=LATER)
def test_its_property():
    """O4: a fired-strength property, given per material."""


@pytest.mark.skip(reason=LATER)
def test_its_trait():
    """O5: a `kiln-shelf` trait."""
