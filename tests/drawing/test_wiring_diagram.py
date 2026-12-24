"""W5 Task 6: the wiring diagram (`aicad.kits.wiring.wiring_drawing`, `aicad drawing --wiring`, the fab pack's
`drawings/wiring.svg` and `.pdf`). Its destination labels agree core for core with the landings, and on the recorded
router (no OCCT) with `wiring.md`'s terminal tables and the WireViz harness (criterion 3: one test reads all three),
its bytes are the same for the same model, and the router's sheets have no box over another, no line through a box
and no two lines on one another."""
import importlib.util
import itertools
from pathlib import Path

import pytest

from aicad.drawing.pdf import write_pdf
from aicad.drawing.sheet import drawing_area
from aicad.drawing.svg import write_svg
from aicad.kits.wiring.wiring_drawing import ARROW, OPEN_TEXT, diagram
from aicad.kits.wiring.landing import landings

ROOT = Path(__file__).parents[2]


def _router(monkeypatch):
    from tests.helpers import example_lib

    root = ROOT / "examples" / "router"
    with example_lib(root):
        spec = importlib.util.spec_from_file_location("w5_router_diagram", root / "parts" / "router.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        router = mod.Router()
        router.record()
    return router


@pytest.fixture(scope="module")
def router():
    mp = pytest.MonkeyPatch()
    try:
        yield _router(mp)
    finally:
        mp.undo()


def _below(s: str) -> str:
    return s.split(".", 1)[-1]


def expected(found) -> list:
    """Every (box, port, pin, cable, core, far) a core makes, from the landings alone."""
    out = []
    for ld in found:
        for core in ld.cores:
            if core.how not in ("matched", "declared", "unmodelled"):
                continue
            for end in (0, 1):
                for t in core.at(end):
                    out.append((_below(t.port.owner.path), t.port.name, t.pin.name, _below(ld.cable.path),
                                core.number, tuple(f"{_below(str(f.port))} {f.pin.name}" for f in core.at(1 - end))))
    return out


def test_destination_labels_agree_core_for_core_with_the_landings(router):
    found = landings(router)
    d = diagram(router, found)
    got = [(x.box, x.port, x.pin, x.cable, x.core, x.far) for x in d.dests]
    assert sorted(got) == sorted(expected(found))
    assert len(got) == len(set(got))
    # each label as drawn: the far end's terminals and the cable's core, in every sheet's SVG text
    svg = "".join(write_svg(s) for s in d.sheets)
    for x in d.dests:
        assert x.text.startswith(ARROW + " ")
        assert x.text[2:] in svg.replace("&#x27;", "'").replace("&apos;", "'")
        if x.far:
            ports = {}
            for f in x.far:
                port, _, pin = f.rpartition(" ")
                ports.setdefault(port, []).append(pin)
            for port, pins in ports.items():
                assert f"{port} {'/'.join(pins)}" in x.text
        assert f"({x.cable} {x.core}" in x.text
    # the step cables: S on PUL+, D on DIR+, G bridged on PUL- and DIR-, ENA open
    by = {(x.box, x.port, x.pin): x for x in d.dests}
    assert by[("drv_x", "control", "PUL+")].text == f"{ARROW} board.x_step S (x_step 1)"
    assert by[("drv_x", "control", "PUL-")].text == f"{ARROW} board.x_step G (x_step 3, bridged to DIR-)"
    assert by[("drv_x", "control", "DIR-")].text == f"{ARROW} board.x_step G (x_step 3, link from PUL-)"
    assert by[("board", "x_step", "G")].text == f"{ARROW} drv_x.control PUL-/DIR- (x_step 3)"
    assert "x_step 1" in svg and OPEN_TEXT["open_ok"] in svg and OPEN_TEXT["contact"] in svg
    assert OPEN_TEXT["neutral"] not in svg  # fab gaps 2026-11-07: the inlet's N lands on the box's neutral splice


def test_the_diagram_wiring_md_and_the_harness_agree_on_the_router(router):
    """Criterion 3 on the recorded router: every destination the diagram draws (box, port, pin, cable, core) is a
    row of `wiring.md`'s terminal tables and every landed terminal row a destination; `wiring.md` and the harness
    (`harness` from the landings' records) agree core for core. The cords' earth cores land on the far pins their
    `pe=` names (psu.fg, psu24.fg, governor.pe), each a terminal row (fix batch 4, I1)."""
    from aicad.kits.wiring.wiring_tables import Index, harness_wires, parse_tables, wiring_md
    from aicad.kits.wiring.kernel.harness import harness
    from aicad.kits.wiring.nets import nets
    from tests.test_wiring_outputs import _records, agree

    found = nets(router)
    text = wiring_md(router.path, found, {})
    tables = parse_tables(text)
    rows = set()
    for part, got in tables["terminals"].items():
        for r in got:
            if r["lands"] == "-":
                continue
            cable, _, rest = r["lands"].partition(" core ")
            rows.add((part, r["port"], r["pin"], cable, int(rest.split()[0])))
    d = diagram(router, found.landings)
    dests = {(x.box, x.port, x.pin, x.cable, x.core) for x in d.dests}
    assert dests - rows == set(), dests - rows
    assert rows - dests == set(), rows - dests
    for part, port, pin, cable in (("psu", "fg", "FG", "c_psu"), ("psu24", "fg", "FG", "c_psu24"),
                                   ("governor", "pe", "PE", "c_gov")):
        assert (part, port, pin, cable, 3) in rows, (part, port, pin)
    # fab gaps 2026-11-07: the cords' neutral from the box's splice (neutral=), never "declared None" (fix batch 4)
    gov = {(r["port"], r["pin"]): r for r in tables["terminals"]["governor"]}
    assert gov[("ac_in", "N")]["from"] == "mains.nbar.n N5"
    assert "declared None" not in text
    index = Index(found)
    landed = {ld.cable.path: w for ld in found.landings if (w := harness_wires(ld, index)) is not None}
    h = harness(router.path, _records(found.landings), None, landed)
    assert agree(text, h, router.path) >= 60


def test_the_same_model_writes_the_same_bytes(router, monkeypatch):
    a = diagram(router)
    other = _router(monkeypatch)
    b = diagram(other)
    assert [write_svg(s) for s in a.sheets] == [write_svg(s) for s in b.sheets]
    assert write_pdf(list(a.sheets), title="t") == write_pdf(list(b.sheets), title="t")


def _inside(p, rect, eps=1e-6) -> bool:
    return rect[0] + eps < p[0] < rect[2] - eps and rect[1] + eps < p[1] < rect[3] - eps


def _crosses(a, b, rect) -> bool:
    """Whether the axis-aligned segment a-b runs through the inside of `rect`."""
    x0, y0, x1, y1 = rect
    if abs(a[1] - b[1]) < 1e-9:  # horizontal
        lo, hi = sorted((a[0], b[0]))
        return y0 + 1e-6 < a[1] < y1 - 1e-6 and lo < x1 - 1e-6 and hi > x0 + 1e-6
    lo, hi = sorted((a[1], b[1]))
    return x0 + 1e-6 < a[0] < x1 - 1e-6 and lo < y1 - 1e-6 and hi > y0 + 1e-6


def layout_faults(d) -> list:
    """Boxes over boxes, boxes off the drawing area, lines through boxes, lines on lines (collinear and overlapping)."""
    faults = []
    ax0, ay0, ax1, ay1 = drawing_area("A3")
    for n in {s for s, _, _ in d.boxes}:
        boxes = [(r, label) for s, r, label in d.boxes if s == n]
        for i, (r, label) in enumerate(boxes):
            if r[0] < ax0 - 1e-6 or r[1] < ay0 - 1e-6 or r[2] > ax1 + 1e-6 or r[3] > ay1 + 1e-6:
                faults.append(f"sheet {n}: {label} off the drawing area {r}")
            for r2, label2 in boxes[i + 1:]:
                if r[0] < r2[2] and r2[0] < r[2] and r[1] < r2[3] and r2[1] < r[3]:
                    faults.append(f"sheet {n}: {label} over {label2}")
        segs = []
        for s, pts, label in d.lines:
            if s != n:
                continue
            for a, b in itertools.pairwise(pts):
                assert abs(a[0] - b[0]) < 1e-9 or abs(a[1] - b[1]) < 1e-9, f"{label}: not orthogonal"
                segs.append((a, b, label))
                for r, box in boxes:
                    if _crosses(a, b, r):
                        faults.append(f"sheet {n}: {label} through {box}")
        for i, (a, b, la) in enumerate(segs):
            for c, e, lb in segs[i + 1:]:
                if la == lb:
                    continue
                if abs(a[1] - b[1]) < 1e-9 and abs(c[1] - e[1]) < 1e-9 and abs(a[1] - c[1]) < 0.2:
                    lo, hi = sorted((a[0], b[0]))
                    lo2, hi2 = sorted((c[0], e[0]))
                    if min(hi, hi2) - max(lo, lo2) > 0.2:
                        faults.append(f"sheet {n}: {la} on {lb} (horizontal)")
                if abs(a[0] - b[0]) < 1e-9 and abs(c[0] - e[0]) < 1e-9 and abs(a[0] - c[0]) < 0.2:
                    lo, hi = sorted((a[1], b[1]))
                    lo2, hi2 = sorted((c[1], e[1]))
                    if min(hi, hi2) - max(lo, lo2) > 0.2:
                        faults.append(f"sheet {n}: {la} on {lb} (vertical)")
    return faults


def test_the_routers_diagram_lays_out_clear(router):
    d = diagram(router)
    assert 1 < len(d.sheets) <= 4
    assert [label for label, _ in d.stages] == ["Mains", "Supplies", "Stage 1", "Stage 2", "Loads and sensors"]
    stage = {box: label for label, boxes in d.stages for box in boxes}
    assert stage["mains.inlet"] == stage["mains.k"] == "Mains"
    assert stage["psu"] == stage["psu24"] == stage["governor"] == "Supplies"
    assert stage["drv_x"] == stage["board"] == stage["converter"] == "Stage 1"
    assert stage["x.mplate"] == "Stage 2"  # the gantry's junction
    assert stage["x.motor"] == stage["x_switch.case"] == stage["x.z.spindle"] == "Loads and sensors"
    assert layout_faults(d) == []
    for i, s in enumerate(d.sheets, 1):
        assert (s.number, s.of) == (i, len(d.sheets))


BED = '''"""A W5 bed machine (tests/parts/w5_bed.py's step(): a supply, a board and a driver) as a project."""
import sys

sys.path.insert(0, {repo!r})
from aicad import Assembly  # noqa: E402
from aicad.kits.wiring import Cable  # noqa: E402
from tests.parts import w5_bed as bed  # noqa: E402


class Bed(Assembly):
    def build(self):
        self.psu = bed.supply(0)
        self.board = bed.board(100)
        self.drv = bed.driver(200)
        self.board_feed = Cable("CF9_4X05", ends=(self.psu.dc_out, self.board.dc_in))
        self.drv_feed = Cable("CF9_4X05", ends=(self.psu.dc_out, self.drv.dc_in))
        self.x_step = Cable("CF9_3X014", ends=(self.board.x_step, self.drv.control))


__main_part__ = Bed
'''


@pytest.fixture
def bed_project(tmp_path, monkeypatch):
    root = tmp_path / "bed"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "bed.py").write_text(BED.format(repo=str(ROOT)))
    monkeypatch.chdir(root)
    return root


def test_aicad_drawing_wiring_writes_the_sheets(bed_project, capsys):
    import json

    from aicad.cli import main

    assert main(["drawing", "parts/bed.py", "--wiring", "--json"]) == 0
    (row,) = json.loads(capsys.readouterr().out)["drawings"]
    folder = bed_project / "out" / "drawings"
    assert row["id"] == "WIR" and row["number"] == "bed-WIR" and row["sheets"] == 1
    assert row["files"] == [str(folder / f"wiring.{f}") for f in ("svg", "pdf", "png")]
    svg = (folder / "wiring.svg").read_text()
    assert "drv.control PUL-/DIR- (x_step 3)" in svg and "Wiring diagram" in svg
    first = [Path(f).read_bytes() for f in row["files"][:2]]
    assert main(["drawing", "parts/bed.py", "--wiring", "--format", "svg,pdf"]) == 0
    assert [Path(f).read_bytes() for f in row["files"][:2]] == first
    assert not (folder / "wiring.png").exists()  # a format not written now is removed
    capsys.readouterr()
    assert main(["drawing", "parts/bed.py", "--wiring", "--part", "psu"]) != 0
    assert "takes no part" in capsys.readouterr().out
