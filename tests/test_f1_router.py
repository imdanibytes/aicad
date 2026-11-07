"""F1 Task 11 (spec §8, §10.3): the router's whole pack against the baseline probe's hand work: the fasteners its
hand count gives, the hole tables its hand CSVs give (after the frame), the XCAF tree the feasibility study read,
and a build order that verifies with X's carriages on before either upright. One pack per module (about 6 minutes
on the Mac, 7 on a 4-CPU cloud box: a deferred build and the pack)."""
import csv
import itertools
import json
import re
import shutil
from pathlib import Path

import pytest

from aicad.kernel.export import export
from aicad.project import build_file

ROUTER = Path(__file__).parent.parent / "examples" / "router"
PROBE = Path(__file__).parent.parent / "docs" / "superpowers" / "practice" / "fab-probe-baseline" / "project" / "fab"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

HAND = {  # the probe's hand count (fab-probe-baseline/project/fab/bom.csv), by designation: qty
    "ISO 4762 M3x10": 96, "ISO 4762 M3x12": 48, "ISO 4762 M3x8": 4, "ISO 4762 M4x10": 4, "ISO 4762 M4x16": 14,
    "ISO 4762 M4x20": 20, "ISO 4762 M5x12": 8, "ISO 4762 M5x16": 20, "ISO 4762 M5x20": 16, "ISO 10642 M5x20": 4,
    "ISO 4762 M5x40": 4, "ISO 4762 M6x40": 18,
}
W3 = {  # W3 Task 11's screws over the probe's count (the bay, the switches and their dogs): designation: qty
    "ISO 4762 M3x8": 4,     # the two dogs, two each into their plates
    "ISO 4762 M3x10": 14,   # the three DM556T, four each into the base; the LRS-50-24's two from under the base (W3
    #                         fix batch 14: M3x12 before, its maker's 3mm thread with the length tolerance kept)
    "ISO 4762 M3x12": 5,    # each switch's one, Z's switch plate's two (W3 fix batch 14)
    "ISO 4762 M3x16": 2,    # X's switch plate's two through its slots into the block (W3 fix batch 14)
    "ISO 4762 M4x10": 4,    # the LRS-350-48's four through its panel (Mean Well's 3mm thread)
    "ISO 4762 M4x16": 6,    # Y's switch post's two, the governor's straps' two each (sheaths: Z's cable bridge's two
    #                         more, gone with it in crossings)
    "ISO 4762 M4x40": 2,    # X's switch block into the left upright
    "ISO 4762 M5x20": 2,    # the LRS-350's panel from under the base
}
W4 = {  # W4's screws over W3's (the mains box): designation: qty
    "ISO 4762 M3x10": 6,    # the inlet's two into the case's rear wall, the cover's four into its rim
    "ISO 4762 M5x16": 4,    # the case's four into the panel (fab gaps 2026-11-07: a reach(empty=) hid them)
}
SHEET2 = {  # sheet metal round two's over W4's (the bay's cover and Z's sheet motor bracket): designation: qty
    "ISO 4762 M4x10": 8,    # the cover's four into its posts; Z's motor's four into the bracket's clinch nuts
    "ISO 4762 M4x16": 0,    # the posts' four up through the base, Z's motor's four (M4x16 into the 12mm plate) gone
    "ISO 4762 M5x20": -4,   # Z's bracket's four into the bed's end: M5x16 now (the 2mm bracket for the 12mm plate)
    "ISO 4762 M5x16": 4,
    "ISO 4762 M3x12": -2,   # Z's switch plate's two: M3x8 into the shelf's clinch nuts
    "ISO 4762 M3x8": 2,
}
DECLARED = {  # the docstring's bought-not-modelled lines, now buy(...) in the checks: designation -> (qty, used on)
    "Stabilus LIFT-O-MAT 6449IM (4915DY), 50N, 80mm stroke, 235.5mm, M8 ends": (1, "x.z"), "igus 08.30.048 chain's mounting bracket": (2, "x"),
    "edge grommet strip, for 1mm sheet": (0.1, ""),  # sheet metal round two: the bay cover's notch, in metres
}  # W3 Task 11: the "48V stepper driver" buy is gone: the three DM556T are modelled (bought rows)
TOL = 0.01  # mm: spec §8's "same positions to 0.01mm"


@pytest.fixture(scope="module")
def pack(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("r") / "router", ignore=IGNORE))
    result = build_file("parts/router.py", root=root, deferred=True)
    assert result.ok, [c.message for c in result.checks if not c.passed]
    reply = export(result, "fab", out_dir=root / "out")
    assert "error" not in reply, reply
    return root / "out" / "fab", reply, result


def _rows(pack):
    return json.loads((pack[0] / "bom.json").read_text())["rows"]


def test_the_fasteners_match_the_probes_hand_count(pack):
    """The probe's hand count, plus W3 Task 11's screws (each named in `W3`), W4's (`W4`) and sheet metal round
    two's (`SHEET2`)."""
    got = {r["designation"]: r["qty"] for r in _rows(pack) if r["kind"] == "fastener" and not r.get("comes_with")}
    want = {k: HAND.get(k, 0) + W3.get(k, 0) + W4.get(k, 0) + SHEET2.get(k, 0) for k in {*HAND, *W3, *W4, *SHEET2}}
    assert {k: got.get(k) for k in want} == want, {k: (got.get(k), v) for k, v in want.items() if got.get(k) != v}


def test_the_screws_the_graph_cannot_see_come_with_their_parts_or_are_gaps(pack):
    rows = _rows(pack)
    comes = [r for r in rows if r.get("comes_with")]
    assert sum(r["qty"] for r in comes if "M3" in r["designation"]) == 6  # the couplers' clamp screws
    assert sum(r["qty"] for r in comes if "M6" in r["designation"]) == 6  # the feet's studs (W4: six feet)
    gaps = (pack[0] / "GAPS.md").read_text()
    # Decision 8; hardware-fits spec §6: HT_MB4A's base is in its row, so its screws have a length (no "to suit")
    # and only their reach is by hand
    assert "length to suit" not in gaps and "ClipSpec(base=" not in gaps
    assert "reach and build_order do not see clip screws yet" not in gaps  # fab gaps 2026-11-07: each reached
    order = (pack[0] / "build-order.md").read_text()
    assert "its clips' M3 screws" in order and "at the bench, before the machine stands on its feet" in order
    assert [r["qty"] for r in rows if r["designation"] == "ISO 4762 M3x6"] == [21], rows
    assert not [r for r in rows if r["designation"].startswith("ISO 4762 M6x20")]  # the clamp grid: not screws


def test_the_docstrings_bought_lines_are_buy_rows(pack):
    """Spec §1.2, §8: each docstring BOM line the model draws no body for is a buy(...), its row `source: declared`,
    summed over the three stages where each stage declares its own."""
    got = {r["designation"]: (r["qty"], r["used_on"]) for r in _rows(pack) if r["source"] == "declared"}
    assert got == DECLARED, got
    assert all(r["note"] for r in _rows(pack) if r["source"] == "declared")  # each says what it is for
    doc = " ".join((ROUTER / "parts" / "router.py").read_text().split())
    assert "Bought: 3 SFU1204" not in doc and "Bought: the fab pack's BOM" in doc


def test_alike_parts_share_a_row(pack):
    made = {r["used_on"]: r["qty"] for r in _rows(pack) if r["kind"] == "made"}
    assert any("cap_a" in k and "cap_b" in k for k in made), made
    assert any("brackets_l" in k and "brackets_r" in k and v == 4 for k, v in made.items()), made


def test_the_machined_parts_are_thirty_one_with_their_files(pack):
    """F1's twenty, and W3 Task 11's seven: the LRS-350's panel, the governor's two straps, X's switch block, Y's
    switch post and the two dogs; W3 fix batch 14's two, the X and Z switches' slotted plates; and W4's two, the mains
    box's case and cover. Sheet metal round two: the bay cover's four posts, and Z's motor plate gone (a sheet
    bracket now, `sheet/`)."""
    made = [r for r in _rows(pack) if r["kind"] == "made" and r["process"] in ("cnc", "self")]
    assert sum(r["qty"] for r in made) == 34  # sheaths: 30, Z's cable bridge; crossings: 29, the bridge gone; W4: 31;
    # sheet metal round two: 34
    assert all((pack[0] / r["file"]).is_file() for r in made)


def _table_of(pack, path: str) -> Path:
    """The pack's hole table for the instance (or pattern) `path`: alike instances share their row's one table."""
    [row] = [r for r in _rows(pack) if r["kind"] == "made" and path in r["used_on"].split(", ")]
    return pack[0] / "holes" / f"{Path(row['file']).stem}.csv"


# W3 Task 11's changes to the probe's plates: part -> (the probe rows W3 moved or removed, the pack's rows it added)
W3_HOLES = {
    # H1 the foot clip's tap (y 140 to 170: the west lane's room), H2 x_left's (an adhesive HT_MB3A now, no tap), H4
    # and H5 x_corner's and x_drop's (X's cable along the front edge to its driver), H6 to H9 the tray's (12mm to the
    # front, for the governor behind it), H28 the back middle foot's (x 0 to 160: the bay's mass); added: the bay's
    # taps and holes, the switch post's, the new clips' and the moved ones
    # sheaths: H3 x_cable_c1's tap (an adhesive HT_MB3A now, 5mm further out); added: the bridge's two taps, less zc's
    # (35); crossings: 34, the bridge's two gone, zc's back (a screwed HT_MB4A on the base again); W4: 44, the sixth
    # foot's tap and the nine taps of the cords' clips under the base (the cords' three slots are cut-outs, no holes);
    # sheet metal round two: 48, the bay cover's four posts' holes
    "base": ({"H1", "H2", "H3", "H4", "H5", "H6", "H7", "H8", "H9", "H28"}, 48),
    "left": (set(), 3),        # X's switch block's two M4 taps, the zv clip's
    "x.plate": (set(), 2),     # X's dog's two M3 taps
    "y.plate": (set(), 2),     # Y's dog's two M3 taps
    "x.z.bed": (set(), 2),     # sheet metal round two: the pockets for Z's bracket's two lower clinch nuts' heads
}


def test_every_probe_hole_table_lines_up(pack):
    """Each of the probe's hand tables (router.<path>.holes.csv: u, v from the part's min corner, on its axis) is
    the pack's table for that part under one of the 48 signed axis permutations, every hole within 0.01mm and of the
    same diameter, on the same axis, but for W3 Task 11's changes (`W3_HOLES`: the rows it moved, the count it added).
    Two probe tables (cap_b, brackets_r) are instances whose alike twin's table the pack shares: each lines up with
    that one table."""
    tables = sorted((PROBE / "holes").glob("router.*.holes.csv"))
    assert len(tables) == 18, tables
    # sheet metal round two: Z's motor plate is a sheet bracket now, its holes on its flat (`sheet/`), no table
    tables = [p for p in tables if p.name != "router.x.z.mplate.holes.csv"]
    got = {}
    for probe in tables:
        path = probe.name[len("router."):-len(".holes.csv")]
        mine = _table_of(pack, path)
        theirs = list(csv.DictReader(probe.open()))
        ours = list(csv.DictReader(mine.open()))
        missing, extra = _aligned(theirs, ours, _box(pack[0] / "parts" / f"{mine.stem}.step"))
        if missing or extra:
            got[path] = (set(missing), len(extra))
    assert got == W3_HOLES, got
    assert len({_table_of(pack, p.name[len("router."):-len(".holes.csv")]) for p in tables}) == 15


def test_the_assembly_step_reads_back_as_the_study_found(pack):
    """The study's 47 products (43 parts, 4 assemblies) and 85 instances, and W3 Task 11's: 78 products (the bay's
    parts, the dogs, the switches' blocks, three LimitSwitch assemblies of a case and its actuator, the thirteen new
    cables, the new clips) and 129 instances. Products are counted in the file: two products may share a BOM name
    (X's and Y's CF9_4X05 cables are one stock row, two bodies; the three motor leads likewise), so the read-back
    names alone count 63 (44 before W3)."""
    from aicad.kernel.xcaf import read_back
    text = (pack[0] / "router.step").read_text(encoding="latin-1")
    products = re.findall(r"[=,(]\s*PRODUCT\s*\(\s*'([^']*)'", text)
    # W3 fix batch 14: 80 products and 131 instances, 65 names: the two switch plates
    # sheaths: 100, the 19 sheaths and Z's cable bridge; crossings: 99, the bridge gone
    # W4: 123, the mains box (its case, cover, inlet, buttons and their heads, contactor, rail, stud, glands and
    # nuts, its wires) and the three cords; sheet metal round two: 128, the bay's cover, its posts and fan, Z's six
    # clinch nuts (one product each kind) and Z's sheet bracket for its plate
    # fab gaps 2026-11-07: 132, the fan's feed, the neutral's splice and its two wires
    assert len(products) == 132 and sum(n.startswith(("Router", "YStage", "XStage", "ZStage")) for n in products) == 4
    assert sum(n.startswith("LimitSwitch ") for n in products) == 3  # W3 Task 11
    tree = read_back(pack[0] / "router.step")
    nodes = list(tree.walk())
    got = (len(nodes) - 1, len({n.product for n in nodes}))
    assert got == (205, 104), got  # fab gaps 2026-11-07: four more instances (the fan's feed, the splice and its
    # two wires), the splice a new product. Sheaths: 21 more instances (the 19 sheaths, the bridge, Y's panel
    # clip); crossings: the bridge gone; W4: the mains box's parts and wires, the three cords, their nine clips and the sixth foot;
    # sheet metal round two: the cover, its four posts and fan, Z's six clinch nuts
    assert len([n for n in nodes if n.product.endswith(" MGN12H")]) == 12


def _steps(text: str) -> list[tuple[str, str]]:
    """`(full path below the root, line)` for each numbered step of `build-order.md`: a step's part is named under
    its section (`## x.z (18 steps)`), after its BOM id where it has one (`41. B02 carriages[0] (...)`)."""
    out, node = [], ""
    text = re.split(r"^## \S+: cables \(", text, flags=re.MULTILINE)[0]  # the cable steps after: routed, not states
    for line in text.splitlines():
        head = re.match(r"## (\S+) \(\d+ steps?\)", line)
        if head:
            node = "" if head.group(1) == "router" else head.group(1) + "."
            continue
        if re.match(r"\d+\. ", line):  # a numbered step (not the head's "68 steps in 4 assemblies")
            words = line.split()
            name = words[2] if re.fullmatch(r"[PBFC]\d+", words[1]) else words[1]
            out.append((node + name, line))
    return out


def test_the_build_order_verifies_with_xs_carriages_before_the_uprights(pack):
    text = (pack[0] / "build-order.md").read_text()
    steps = _steps(text)
    assert steps and all(x.rstrip().endswith("verified") for _, x in steps)
    # the four are declared: the root's and each Stage's. W3 Task 11: the three switches are the library's
    # LimitSwitch assemblies (its case, then its actuator's envelope, which comes with it), which declare none
    heads = [h for h in re.findall(r"^## (\S+)", text, re.MULTILINE) if not h.endswith(":")]  # not the cables'
    assert re.findall(r"^## (\S+): cables", text, re.MULTILINE) == ["mains", "router"], text
    # W4: the mains box, whose wires and screws follow it (its own, a Default order like the switches')
    assert heads == ["y", "x.z.switch", "x.z", "x", "x_switch", "y_switch", "mains", "router"], text
    sections = re.split(r"^## ", text, flags=re.MULTILINE)[1:]
    assert sorted(x.split()[0] for x in sections if "Default order" in x) == ["mains", "x.z.switch", "x_switch", "y_switch"]
    names = [n for n, _ in steps]
    first_car = min(i for i, n in enumerate(names) if n.startswith("x.carriages"))
    assert first_car < names.index("x.mplate") and first_car < names.index("left"), names
    assert names.index("y.bed") < names.index("y.rails[0]") and names.index("base") < names.index("y"), names
    for note in ("heat-set inserts", "on its square", "first job"):
        assert note in text, note
    notes = {n: [x for x in text.split(line, 1)[1].split("\n")[1:3] if x.strip().startswith("- note:")]
             for n, line in steps}
    assert "heat-set inserts" in " ".join(notes["tray"]) and "first job" in " ".join(notes["y.spoil"])
    assert all("on its square" in " ".join(notes[f"{s}motor"]) for s in ("y.", "x.", "x.z.")), notes


def test_no_unlisted_hole_and_every_hole_listed(pack):
    """The probe's 417 rows by hand cover one of each pair of brackets and each cap: per instance, 425 holes, the
    B-rep's 425 (Measured 5: 417 from features and the 8 clip taps). W3 Task 11: 481 per instance in 464 rows on 22
    plates (the bay's taps and holes in the base, the panel's, the straps', the switches' block and post, the dogs
    and their taps, Z's switch's tap and post hole, the new clips' taps; the clips W3 moved off the base, gone)."""
    out, reply, _ = pack
    assert reply["warnings"] == 0, reply["warnings"]  # an unlisted-hole would be a warning, and a GAPS line
    assert not [g for g in reply["gaps"] if "is in no Holes feature" in g["what"]]
    assert "unlisted-hole" not in (out / "GAPS.md").read_text()
    # W3 fix batch 14: 489 in 472 rows on 24 plates, the two switch plates' four each (two slots, a tap, a post's);
    # sheaths: 475 on 25, Z's cable bridge (its two M4, and the base's two taps for them), Y's clip's tap in the
    # supply's panel, less zc's tap in the base (on the bridge now) and x_cable_c1's (adhesive now); crossings: 472 on
    # 24, the bridge's two M4 and the base's two taps gone, zc's tap back in the base; W4: 508 on 26, the mains case's
    # 18 and its cover's 4, the panel's four taps for the case, the base's ten (`W3_HOLES`); sheet metal round two:
    # 504 on 26, Z's motor plate's gone (a sheet bracket), the posts' two taps, the base's four holes for them and
    # Z's bed's two pockets
    assert (reply["counts"]["holes"], reply["counts"]["plates"]) == (504, 26), reply["counts"]
    per_instance = 0
    for r in _rows(pack):
        table = out / "holes" / f"{Path(r['file']).stem}.csv"
        if r["kind"] == "made" and table.is_file():
            per_instance += len(list(csv.DictReader(table.open()))) * r["qty"]
    assert per_instance == 527  # sheet metal round two: the four posts' two each; sheaths: 492, the three more (above); crossings: 489; W4: the 36 more
    assert sum(len(list(csv.DictReader(p.open()))) for p in (out / "holes").glob("*.csv")) == 504  # 26 tables (sheaths: 25, the bridge's; crossings: gone; W4: the case's, the cover's)
    assert not [p.name for p in out.rglob("*") if "[" in p.name or "]" in p.name]  # the after-probe's stuck point 6


def _box(step: Path) -> tuple[float, float, float]:
    """The shop-frame part's extent (its least corner is the origin, Decision 14), read from its own STEP."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_Reader

    reader = STEPControl_Reader()
    assert reader.ReadFile(str(step)) == IFSelect_RetDone, step
    reader.TransferRoots()
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(reader.OneShape(), box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()  # Get() is unbound in OCP 8.0.1 (OCCT-069)
    assert max(abs(lo.X()), abs(lo.Y()), abs(lo.Z())) < 1e-6, (step, lo.X(), lo.Y(), lo.Z())
    return hi.X(), hi.Y(), hi.Z()


def _dia(text: str) -> float:
    """A drill Ø: the probe's leading number ("2.5 tap drill", "5.5 thru + cbore ..."), the pack's `Ø` figure
    ("M3x0.5, tap drill Ø2.5", "Ø5.5, normal fit for M5")."""
    m = re.search(r"Ø([\d.]+)", text) or re.match(r"\s*([\d.]+)", text)
    return float(m.group(1))


def _aligned(theirs, ours, size) -> tuple:
    """`(missing, extra)` for the signed axis permutation of the pack's table that matches the most probe rows (axis,
    u, v from the min corner, Ø) one to one onto pack rows (face axis, mouth, drill Ø) within 0.01mm: the probe rows
    it leaves unmatched, by id, and the pack rows left over, by hole; `([], [])` when it maps every row both ways."""
    axes = "xyz"
    best = None
    for perm in itertools.permutations(range(3)):
        for signs in itertools.product((1, -1), repeat=3):
            def mapped(row, k, perm=perm, signs=signs):  # the probe frame's axis k from the pack's shop frame
                v = float(row["xyz"[perm[k]]])
                return v if signs[k] > 0 else size[perm[k]] - v
            free = list(ours)
            missing = []
            for t in theirs:
                a, u, v = axes.index(t["axis"]), axes.index(t["u_name"]), axes.index(t["v_name"])
                want = (float(t["u_rel_min_corner"]), float(t["v_rel_min_corner"]), _dia(t["dia_mm"]))
                hit = next((o for o in free if "XYZ".index(o["face"][1]) == perm[a]
                            and abs(mapped(o, u) - want[0]) <= TOL and abs(mapped(o, v) - want[1]) <= TOL
                            and abs(_dia(o["size"]) - want[2]) <= TOL), None)
                if hit is None:
                    missing.append(t["id"])
                else:
                    free.remove(hit)
            found = (missing, [o["hole"] for o in free])
            if not missing and not free:
                return found
            if best is None or (len(missing), len(free)) < (len(best[0]), len(best[1])):
                best = found
    return best
