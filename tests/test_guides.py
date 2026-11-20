"""The shipped design guides (M2c Task 5): `woodwork-casework` and
`fdm-enclosures`, read from the real package directory with the strict
check. Their front matter, their five sections, and every `python` block,
built as a part file in its own project with the `toml project.toml` block
before it."""
import contextlib
import io
import json
import os
import re
from pathlib import Path

import pytest

from aicad import guides
from aicad.cli import main
from aicad.guides import code_blocks, project_blocks
from aicad.materials import known
from aicad.process import processes

NAMES = ["fdm-enclosures", "woodwork-casework"]
SECTIONS = ["## Structure", "## Joinery and fasteners", "## Rules of thumb", "## In aicad", "## Checks"]
WOODS = {"pine", "oak", "plywood", "mdf", "birch", "beech", "maple", "walnut", "ash"}
FRONT = {
    "woodwork-casework": ("Woodwork: casework, furniture, frames and boxes", ("none", "cnc"),
                          ("pine", "oak", "plywood", "mdf", "birch", "beech", "maple", "walnut", "ash")),
    "fdm-enclosures": ("FDM printing: printed parts and enclosures", ("fdm",), ()),
}


@pytest.fixture(autouse=True)
def package_guides(monkeypatch):
    """The package's own guides, whatever the environment adds: no installed
    add-on's entry point, no registered directory, no `AICAD_GUIDE_DIRS`."""
    monkeypatch.setattr(guides, "GUIDE_DIRS", [guides.PACKAGE_DIR])
    monkeypatch.setattr(guides, "REGISTERED", [])
    monkeypatch.setattr(guides, "_entry_point_dirs", lambda problems=None: [])
    monkeypatch.delenv("AICAD_GUIDE_DIRS", raising=False)
    monkeypatch.delenv("AICAD_GUIDE_DIRS_ONLY", raising=False)


def _shipped() -> dict:
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(guides, "GUIDE_DIRS", [guides.PACKAGE_DIR])
        mp.setattr(guides, "REGISTERED", [])
        mp.setattr(guides, "_entry_point_dirs", lambda problems=None: [])
        mp.delenv("AICAD_GUIDE_DIRS", raising=False)
        mp.delenv("AICAD_GUIDE_DIRS_ONLY", raising=False)
        return guides.load_guides(strict=True)


def _text(name: str) -> str:
    return (guides.PACKAGE_DIR / f"{name}.md").read_text(encoding="utf-8")


# --- front matter and sections ----------------------------------------------------------------------


def test_the_shipped_guides_are_exactly_the_two():
    assert list(guides.load_guides(strict=True)) == NAMES
    assert list(guides.check_guides()) == NAMES


@pytest.mark.parametrize("name", NAMES)
def test_front_matter(name):
    g = guides.load_guides(strict=True)[name]
    title, kinds, materials = FRONT[name]
    assert (g.title, g.processes, g.materials) == (title, kinds, materials)
    assert g.summary.strip() and g.summary.count(". ") == 0 and g.summary.endswith(".")
    assert all(p in processes() for p in g.processes)
    assert all(known(m) or m in WOODS for m in g.materials)


@pytest.mark.parametrize("name", NAMES)
def test_five_sections_in_order_and_under_400_lines(name):
    text = _text(name)
    headings = [line.rstrip() for line in text.split("\n") if line.startswith("## ")]
    assert headings == SECTIONS
    assert len(text.split("\n")) < 400


@pytest.mark.parametrize("name", NAMES)
def test_only_m2_spellings_and_a_pointer_to_the_frames(name):
    text = _text(name)
    assert "mate(" not in text
    assert "aicad://reference/frames" in text or "aicad help frames" in text


@pytest.mark.parametrize("name", NAMES)
def test_every_fragment_compiles(name):
    for block in code_blocks(_text(name), path=name):
        if block.lang == "python" and block.info == "fragment":
            compile(block.code, f"{name}.md:{block.line}", "exec")


# --- every python block builds ----------------------------------------------------------------------


def _cli(*argv) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(list(argv))
    return code, out.getvalue()


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> dict:
    """Each guide's building blocks, by guide: (root, target, reply) each."""
    assert os.environ.get("AICAD_GUIDE_DIRS_ONLY") != "1", "the build worker must see the package's guides"
    shipped = _shipped()
    out = {}
    for name in NAMES:
        text = _text(name)
        blocks = project_blocks(text, path=shipped[name].path)
        rows = []
        for i, (block, project) in enumerate(blocks):
            root = tmp_path_factory.mktemp(f"{name}_{i}")
            assert project is not None, f"{name} block {i} has no toml project.toml block before it"
            (root / "project.toml").write_text(project)
            (root / "parts").mkdir()
            target = f"parts/block_{i}.py"
            (root / target).write_text(block.code)
            code, text_out = _cli("build", target, "--root", str(root), "--json")
            reply = json.loads(text_out)
            rows.append((root, target, reply, code, block))
        out[name] = rows
    return out


def _by_class(built, name, cls):
    found = [row for row in built[name] if row[2]["tree"]["class"] == cls]
    assert len(found) == 1, [row[2]["tree"]["class"] for row in built[name]]
    return found[0]


@pytest.mark.parametrize("name", NAMES)
def test_every_block_builds_clean(built, name):
    rows = built[name]
    assert len(rows) >= 2
    for root, target, reply, code, block in rows:
        where = f"{name} block at line {block.line}"
        assert code == 0 and reply["ok"] is True, (where, reply["diagnostics"])
        assert not [d for d in reply["diagnostics"] if d["level"] == "error"], where
        assert not [d for d in reply["diagnostics"] if d["code"] == "deprecated"], where
        assert reply["checks"], where
        assert all(c["status"] == "pass" for c in reply["checks"]), (where, reply["checks"])


def _parts(node):
    return [c for c in node["children"] if c["kind"] == "part"]


def test_the_bookcase(built):
    _, _, reply, _, _ = _by_class(built, "woodwork-casework", "Bookcase")
    tree = reply["tree"]
    assert tree["kind"] == "assembly" and len(_parts(tree)) >= 7
    assert reply["guides"] == ["aicad://guides/woodwork-casework"]
    names = [c["name"] for c in reply["checks"]]
    assert any(n.startswith("no_interference(") for n in names)
    gaps = [c for c in reply["checks"] if c["name"].startswith("gap(shelves[")]
    shelves = [c for c in _parts(tree) if ".shelves[" in c["path"]]
    assert len(shelves) == 3 and len(gaps) == 2 * len(shelves)  # one per shelf end
    assert {c["class"] for c in _parts(tree)} >= {"Side", "Shelf", "Back"}
    assert all(c["status"] == "pass" for c in reply["checks"])
    assert any("span" in n for n in names)


def test_the_frame(built):
    _, _, reply, _, _ = _by_class(built, "woodwork-casework", "Frame")
    rails = _parts(reply["tree"])
    assert len(rails) == 4 and {r["class"] for r in rails} == {"Rail"}
    assert reply["guides"] == ["aicad://guides/woodwork-casework"]


def test_the_enclosure(built):
    _, _, reply, _, _ = _by_class(built, "fdm-enclosures", "Enclosure")
    tree = reply["tree"]
    assert reply["guides"] == ["aicad://guides/fdm-enclosures"]  # the fr4 board matches no guide
    assert tree["kind"] == "assembly" and len(_parts(tree)) == 3
    names = [c["name"] for c in reply["checks"]]
    assert any(n.startswith("fits(") for n in names)
    assert sum(n.startswith("no_interference(") for n in names) == 2
    assert any(n.startswith("min_wall") for n in names)


def test_the_enclosure_lid_is_screwed_and_the_socket_reaches_the_outside(built):
    root, target, reply, _, _ = _by_class(built, "fdm-enclosures", "Enclosure")
    [reach] = [c for c in reply["checks"] if c["name"] == "gap(pcb.plug, case.outside)"]
    assert reach["status"] == "pass" and reach["measured"]["value"] <= 1.5
    code, out = _cli("measure", target, "distance(enclosure.pcb.socket.left, enclosure.case.body.left)", "--root",
                     str(root), "--json")
    assert code == 0, out
    # 1mm back, to the opening's edge (L1: the socket is USB_C's, 8.94 x 3.26mm, its centre socket_h / 2 up)
    assert json.loads(out)["value"]["value"] == pytest.approx(1.066, abs=1e-3)
    code, out = _cli("inspect", target, "enclosure.lid", "--root", str(root))
    assert code == 0 and "enclosure.lid.screws" in out and "enclosure.lid.notches" in out, out
    code, out = _cli("inspect", target, "enclosure.case", "--root", str(root))
    assert code == 0 and "enclosure.case.lid_inserts" in out and "enclosure.case.bosses" in out, out


def test_the_holder_keeps_a_solid_floor(built):
    root, target, reply, _, _ = _by_class(built, "fdm-enclosures", "Holder")
    assert reply["guides"] == ["aicad://guides/fdm-enclosures"]
    code, out = _cli("measure", target, "distance(holder.pocket.end, holder.body.start)", "--root", str(root),
                     "--json")
    assert code == 0, out
    value = json.loads(out)["value"]
    assert value["unit"] == "mm" and value["value"] == pytest.approx(2.0, abs=1e-6)
    names = [c["name"] for c in reply["checks"]]
    assert any(n.startswith("min_wall") for n in names) and "solid floor" in names


@pytest.mark.parametrize("name", NAMES)
def test_numbers_carry_units_in_prose(name):
    """A bare number in prose (`18 thick`) reads as no unit: every rule's number names one."""
    prose = re.sub(r"(```|~~~).*?\1", "", _text(name), flags=re.S)
    prose = re.sub(r"`[^`]*`", "", prose)
    bare = re.findall(r"(?<![\w.#-])\d+(?:\.\d+)?(?:–\d+(?:\.\d+)?)?(?=\s+(?:thick|wide|deep|long|high)\b)", prose)
    assert not bare, bare
