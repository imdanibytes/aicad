"""F1 Task 11's properties of the router's whole pack: any BOM row's file exists, its id is unique and what it is used
on is in the built tree; any hole row's mouth, mapped back by its part's frame (`bom.json`), lies on a hole axis of
the part's B-rep and of its own feature within 1e-6mm (the table's CSV is that row to 0.001mm); any build step's
screws are BOM fastener ids and each part it fits is fitted once in the whole order.

Heavy: the pack is built once per process (`functools.cache`, since Hypothesis cannot use a module fixture), about
6 minutes on the Mac and 7 on a 4-CPU cloud box. It runs in Task 12's fuzz run and in the suite, never beside
another heavy process."""
import atexit
import csv
import functools
import json
import math
import re
import shutil
import tempfile
from pathlib import Path

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

ROUTER = Path(__file__).parent.parent / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")
ON_AXIS = 1e-6  # mm


@functools.cache
def _pack():
    """`(fab dir, result, bom rows, {path: built node}, {first instance path: unrounded hole rows})`."""
    from aicad.kernel.export import export
    from aicad.hole.kernel.fab_holes import pack_hole_rows
    from aicad.project import build_file

    tmp = tempfile.mkdtemp(prefix="f1-router-")
    atexit.register(shutil.rmtree, tmp, True)  # the copy and its pack go with the process
    root = Path(shutil.copytree(ROUTER, Path(tmp) / "router", ignore=IGNORE))
    result = build_file("parts/router.py", root=root, level="heavy")
    assert result.ok, [c.message for c in result.checks if not c.passed]
    reply = export(result, "fab", out_dir=root / "out")
    assert "error" not in reply, reply
    out = root / "out" / "fab"
    rows = json.loads((out / "bom.json").read_text())["rows"]
    nodes = {}

    def walk(n):
        nodes[n.part.path] = n
        for c in n.children.values():
            walk(c)

    walk(result.built)
    rp = result.built.part.path
    firsts = {_instance(nodes, rp, _first(r)) for r in rows if r["kind"] == "made" and r["process"] == "cnc"}
    tables, _ = pack_hole_rows(result.built, result.profile, {}, only=firsts)
    return out, result, rows, nodes, tables


def _first(row) -> str:
    """The first label a made row covers (`used on`'s; a pattern's name for its instances)."""
    return row["used_on"].split(", ")[0]


def _instance(nodes, root_path: str, label: str) -> str:
    path = f"{root_path}.{label}"
    return path if path in nodes else f"{path}[0]"


def _leafy(nodes, root_path, label) -> bool:
    """A `used on` label names a part with a body of its own: itself, or each instance of its pattern."""
    path = f"{root_path}.{label}"
    if path in nodes:
        return nodes[path].local_body is not None and not nodes[path].children
    found = [n for p, n in nodes.items() if re.fullmatch(re.escape(path) + r"\[\d+\]", p)]
    return bool(found) and all(n.local_body is not None and not n.children for n in found)


@given(st.data())
def test_any_bom_row_has_its_file_a_unique_id_and_its_parts_in_the_tree(data):
    out, result, rows, nodes, _ = _pack()
    row = data.draw(st.sampled_from(rows))
    assert [r["id"] for r in rows].count(row["id"]) == 1, row
    if row["file"]:
        assert (out / row["file"]).is_file(), row
    rp = result.built.part.path
    labels = [x for x in row["used_on"].split(", ") if x]
    if row["kind"] == "fastener":  # joints: "a–b x n"
        for joint in labels:
            for part in joint.rsplit(" x ", 1)[0].split("–"):
                assert f"{rp}.{part}" in nodes, (row, part)
    elif row.get("group") == "wiring":  # W5 fix batch 4: link wires and twin ferrules name their pins, `port PIN`
        ports = [x.split(" ", 1)[0] for x in labels if " " in x]  # "a.port P to Q, R": R continues the bridge
        assert ports and all(f"{rp}.{p.rsplit('.', 1)[0]}" in nodes for p in ports), row
    elif row["source"] == "declared":  # a buy(...): the assembly that declares it
        assert all(f"{rp}.{x}" in nodes and nodes[f"{rp}.{x}"].children for x in labels) or labels == [], row
    else:
        assert labels and all(_leafy(nodes, rp, x) for x in labels), row


def _hole_cases():
    _, result, rows, nodes, tables = _pack()
    rp = result.built.part.path
    cases = []
    for r in rows:
        if r["kind"] != "made" or r["process"] != "cnc":
            continue
        path = _instance(nodes, rp, _first(r))
        for i in range(len(tables.get(path, ()))):
            cases.append((r["id"], path, i))
    return cases


@functools.cache
def _brep(path: str, whole: bool) -> list:
    """The B-rep holes of the part at `path` (`brep_holes`; `whole=False`: with the bores its cuts leave open)."""
    from aicad.hole.kernel.fab_holes import brep_holes

    return brep_holes(_pack()[3][path].local_body.shape, whole=whole)


def _check_hole_row(ident: str, path: str, i: int) -> None:
    """Hole row `i` of BOM row `ident` (the part at `path`), mapped back by the part's frame: on a hole axis of its
    B-rep and of its own feature within `ON_AXIS`, and written to the table's CSV to 0.001mm.

    O2 T1: a hole its cut leaves open is no whole hole of the B-rep (`brep_holes`, W4): a bore that breaks out of a
    face by design (the motor plates' key channel, the Z bed's nut pockets), a split clamp's half-bore, a slotted
    hole (its centre is on no cylinder's axis; its round ends are). Such a row must still be on a concave face of the
    B-rep of the row's own diameter, parallel to the row's face normal, its axis through the mouth, or for a slot
    through each round end (the mouth half the free length either way along the row's slot axis)."""
    from aicad.core.features import Holes
    from aicad.hole.kernel.hole_checks import hole_axes

    out, _, rows, nodes, tables = _pack()
    row = next(r for r in rows if r["id"] == ident)
    hole = tables[path][i]
    rot, shift = np.array(row["frame"]["rotation"]), np.array(row["frame"]["shift"])
    local = rot.T @ (np.array([hole.x, hole.y, hole.z]) - shift)  # the pack's frame, read back from bom.json
    node = nodes[path]

    def off(origin, d, p=local):
        w = p - np.asarray(origin, float)
        d = np.asarray(d, float) / np.linalg.norm(d)
        return math.sqrt(max(0.0, float(w @ w) - float(w @ d) ** 2))

    def shop_axis(name: str) -> np.ndarray:  # "+Y", "-Y" or "Y": that shop-frame axis in the part's own axes
        e = np.zeros(3)
        e["XYZ".index(name[-1])] = -1.0 if name[0] == "-" else 1.0
        return rot.T @ e

    if min(off(h.origin, h.dir) for h in _brep(path, True)) > ON_AXIS:  # an open hole
        call = hole.call
        if call.slot is not None:
            width, free, along = call.slot
            mouths, r = [local + k * free / 2 * shop_axis(along) for k in (-1, 1)], width / 2
        else:
            mouths, r = [local], call.d / 2
        normal = shop_axis(hole.face)
        for m in mouths:
            assert any(off(h.origin, h.dir, m) <= ON_AXIS and abs(abs(float(normal @ np.asarray(h.dir))) - 1) < 1e-6
                       and round(r, 3) in h.radii for h in _brep(path, False)), (path, hole, m)
    name = hole.feature.split("[")[0].split(" ")[0]
    feature = next((f for f in node.part.features if isinstance(f, Holes) and f.name == name), None)
    if feature is not None:  # a clip's mount is no feature: its B-rep hole above is its axis
        assert min(off(a.point, a.direction) for a in hole_axes(node, feature)) <= ON_AXIS, (path, hole)
    else:
        assert hole.feature.endswith(" mount"), hole
    written = list(csv.DictReader((out / "holes" / f"{Path(row['file']).stem}.csv").open()))[i]
    assert written["hole"] == hole.hole and written["feature"] == hole.feature
    assert all(abs(float(written[k]) - getattr(hole, k)) <= 5e-4 + 1e-9 for k in "xyz"), (written, hole)


@given(st.data())
def test_any_hole_rows_mouth_lies_on_an_axis_of_its_feature(data):
    _check_hole_row(*data.draw(st.sampled_from(_hole_cases())))


def test_every_hole_rows_mouth_lies_on_an_axis_of_its_feature():
    """O2 T1: every row, not a draw: the 12 open holes of the router's 504 rows hid behind the random draw."""
    for case in _hole_cases():
        _check_hole_row(*case)


def _steps():
    out = _pack()[0]
    text = (out / "build-order.md").read_text()
    steps, node = [], ""
    for line in text.splitlines():
        head = re.match(r"## (\S+) \(\d+ steps?\)", line)
        if head:
            node = head.group(1)
        elif re.match(r"\d+\. ", line):
            words = line.split()
            part = words[2] if re.fullmatch(r"[PBFC]\d+", words[1]) else words[1]
            steps.append((node, part, line))
    return steps


@given(st.data())
def test_any_build_step_names_bom_screws_and_fits_its_part_once(data):
    _, _, rows, _, _ = _pack()
    steps = _steps()
    node, part, line = data.draw(st.sampled_from(steps))
    fasteners = {r["id"] for r in rows if r["kind"] == "fastener"}
    said = re.search(r"; screws ([^;]+);", line)
    for item in (said.group(1).split(", ") if said else []):
        count, _, ids = item.partition(" x ")
        assert count.isdigit() and ids and all(i in fasteners for i in ids.split("/")), (item, line)
    assert sum(1 for n, p, _ in steps if (n, p) == (node, part)) == 1, (node, part)
