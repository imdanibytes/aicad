"""M2d criterion 2 (spec M2d §6): `port-obstructed` fires on the
first-attempt shelf brackets, and `opening-too-small` on the first-attempt
enclosure; neither fires on the examples or on the M2c re-run enclosure.

- `bracket_f6ab7e0`: the practice shelf bracket at f6ab7e0, byte for byte:
  its `seat` port is on the arm's top, where the upright and gusset stand.
- `bracket_seed2`: seed 2 (`docs/superpowers/practice/m2/seeds/shelf_bracket-2`),
  byte for byte: its `shelf` port is on the base's top, the same miss.
- Seed 1 (`shelf_bracket-1`) is not applicable: it declares no port, so no
  port lint can fire on it (Decision for the user 1); the skills catch a
  bracket with no loaded port.
- `enclosure_f6ab7e0`: the first-attempt enclosure at f6ab7e0 with only
  the annotation of Decision for the user 2 added (marked `# M2d criterion
  2 annotation`): the board declares its USB-C socket and the assembly
  places a `Plug` in it. The M2c re-run enclosure gets the same annotation,
  read from that fixture, in a copy made here."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "projects" / "m2d_lints"
MARK = "# M2d criterion 2 annotation"
CODES = ("port-obstructed", "opening-too-small")


def of(result, code):
    return [d for d in result.diagnostics if d.code == code]


def _show_f6ab7e0(path):
    """The practice file as M2d's criterion commit held it; a shallow clone (a cloud session's) lacks that commit."""
    import subprocess

    if subprocess.run(["git", "cat-file", "-e", "f6ab7e0^{commit}"], cwd=ROOT, capture_output=True).returncode:
        pytest.skip("f6ab7e0 is not in this clone's history (shallow?): `git fetch --unshallow` to run this")
    return subprocess.run(["git", "show", f"f6ab7e0:{path}"], cwd=ROOT, capture_output=True, check=True).stdout


def test_the_bracket_fixtures_are_the_practice_files_byte_for_byte():
    shown = _show_f6ab7e0("docs/superpowers/practice/m2/shelf_bracket/parts/shelf_bracket.py")
    assert (FIXTURES / "bracket_f6ab7e0" / "parts" / "shelf_bracket.py").read_bytes() == shown
    seed = ROOT / "docs" / "superpowers" / "practice" / "m2" / "seeds" / "shelf_bracket-2"
    for name in ("project.toml", "parts/shelf_bracket.py"):
        assert (FIXTURES / "bracket_seed2" / name).read_bytes() == (seed / name).read_bytes()


def test_the_enclosure_fixture_adds_only_the_marked_annotation():
    shown = _show_f6ab7e0("docs/superpowers/practice/m2/enclosure/parts/enclosure.py").decode()
    text = (FIXTURES / "enclosure_f6ab7e0" / "parts" / "enclosure.py").read_text()
    head, mark, _ = text.partition(MARK)
    assert mark and head.rstrip("\n") == shown.rstrip("\n")


@pytest.mark.parametrize("fixture, port", [("bracket_f6ab7e0", "seat"), ("bracket_seed2", "shelf")])
def test_port_obstructed_fires_on_the_first_attempt_brackets(fixture, port):
    result = build_file("parts/shelf_bracket.py", root=FIXTURES / fixture)
    [d] = of(result, "port-obstructed")
    assert d.path == f"shelf_bracket.{port}" and d.level == "warning"
    assert "upright and gusset stand on" in d.message


def test_opening_too_small_fires_on_the_first_attempt_enclosure():
    result = build_file("parts/enclosure.py", root=FIXTURES / "enclosure_f6ab7e0")
    [d] = of(result, "opening-too-small")
    assert d.path == "enclosure.plug" and d.level == "warning"
    assert d.message.startswith("enclosure.plug (USB_C plug) cannot reach its seat: moving out along -x it hits "
                                "enclosure.case from 7.50mm to 9.50mm out")


def _annotated_rerun(tmp_path: Path) -> Path:
    source = ROOT / "docs" / "superpowers" / "practice" / "m2" / "enclosure"
    target = tmp_path / "enclosure"
    (target / "parts").mkdir(parents=True)
    shutil.copy(source / "project.toml", target / "project.toml")
    annotation = (FIXTURES / "enclosure_f6ab7e0" / "parts" / "enclosure.py").read_text()
    annotation = annotation[annotation.index(MARK):]
    text = (source / "parts" / "enclosure.py").read_text()
    (target / "parts" / "enclosure.py").write_text(text.rstrip("\n") + "\n\n\n" + annotation)
    return target


@pytest.mark.parametrize("target, root", [
    ("examples/wall_bracket.py", None),
    ("parts/enclosure.py", "examples/enclosure"),
    ("rerun", None),
])
def test_neither_fires_on_the_examples_or_the_rerun_enclosure(target, root, tmp_path):
    if target == "rerun":
        result = build_file("parts/enclosure.py", root=_annotated_rerun(tmp_path))
        assert result.built is not None and any(n == "plug" for n in result.built.children)
    elif root is None:
        result = build_file(str(ROOT / target))
    else:
        result = build_file(target, root=ROOT / root)
    assert result.built is not None, result.diagnostics
    assert [d for d in result.diagnostics if d.code in CODES] == []
