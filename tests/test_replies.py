"""M6c Task 2 (spec 2026-10-24-aicad-m6c-scale-design.md §2): replies at scale. A tree over `TREE_BUDGET` pages
(patterns collapsed, then depth-limited, its last line saying how), every hidden node stays reachable, `inspect`
takes `depth` and `kinds`, diagnostics alike but for a pattern index print once, a `no_interference` over patterns
names three pairs and counts the rest; the JSON keeps everything; and a small model's `build` and `inspect` text is
byte-identical to master's (the golden files in `tests/fixtures/golden/m6c`, captured from master before M6c)."""
import json
import re
from pathlib import Path

import pytest

from aicad.cli import main
from aicad.diagnostics import Diagnostic, alike_groups, alike_row, clash_text, format_result
from aicad.replies import KINDS, TREE_BUDGET, class_counts, inspect_text, short_tree

REPO = Path(__file__).resolve().parents[1]
GOLDEN = REPO / "tests" / "fixtures" / "golden" / "m6c"
SCALE = REPO / "tests" / "fixtures" / "machine_scale"
SCALE_FILE = str(SCALE / "parts" / "machine_scale.py")


def _run(capsys, *argv) -> tuple[int, str]:
    code = main(list(argv))
    return code, capsys.readouterr().out


def _bytes(lines) -> int:
    return len("\n".join(lines).encode())


# --- small models: byte-identical to master ----------------------------------------------------------------------


@pytest.mark.parametrize("example", ["bookshelf", "enclosure"])
def test_a_small_models_build_and_inspect_text_is_as_on_master(capsys, example):
    root = REPO / "examples" / example
    target = str(root / "parts" / f"{example}.py")
    code, out = _run(capsys, "build", target, "--root", str(root))
    assert code == 0
    # check levels: the line under the counts says what heavy would still check (the default build_order); its state
    # (never run, out of date, current) is the project's own last-result index, so it is read apart from the golden;
    # its command is the project's verify task where that builds this file (jobs: the bookshelf's one part file)
    text = out.split("\nskills: ")[0]
    command = "aicad run verify --async" if example == "bookshelf" else "aicad build --level heavy"
    above = re.search(r"\nheavy: 1 (never run|out of date|current)[^\n]*\(build_order[^\n]*\n  "
                      + re.escape(command) + r"(?=\n|$)", text)
    assert above is not None, text
    assert text[:above.start()] + text[above.end():] + "\n" == (GOLDEN / f"{example}.build.txt").read_text()
    code, out = _run(capsys, "inspect", target, "--root", str(root))
    assert code == 0
    assert out == (GOLDEN / f"{example}.inspect.txt").read_text()
    code, out = _run(capsys, "inspect", target, "--root", str(root), "--json")
    assert '"collapsed"' not in out and '"below"' not in out  # a tree that fits: its JSON as before too


# --- the fixture: 300 parts ---------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def scale_build():
    from aicad import build_file

    return build_file(SCALE_FILE, root=str(SCALE))


def test_the_fixtures_build_tree_fits_the_budget_and_names_the_paging_calls(capsys):
    code, out = _run(capsys, "build", SCALE_FILE, "--root", str(SCALE))
    assert code == 0
    tree = out.split("\nok — ")[0].splitlines()
    assert _bytes(tree) <= TREE_BUDGET
    assert tree[-1] == ("tree: 300 parts, patterns collapsed (9 KB budget): inspect PATH, --depth N, "
                        "--kinds part,feature,port,param")
    assert tree[-2].startswith("classes: Screw x152, Washer x40, ") and tree[-2].endswith(", BasePlate x1")
    assert "  machine_scale.screws" not in out
    assert "  machine_scale.base_screws[0-39]  spec=M5 length=16mm  2 ports  (x40)" in tree
    assert "    machine_scale.carriages[0-7].screws[0-3]  spec=M5 length=16mm  2 ports  (x4)" in tree


def test_the_fixtures_root_inspect_fits_the_budget_with_its_summary(capsys):
    code, out = _run(capsys, "inspect", SCALE_FILE, "--root", str(SCALE))
    assert code == 0
    lines = out.splitlines()
    assert _bytes(lines) <= TREE_BUDGET
    assert lines[-3] == "parts 300 (12 classes, 250 in patterns)  features 1362  ports 384"
    assert lines[-2] == ("classes: Screw x152, Washer x40, Spacer x32, TNut x32, Bracket x16, Block x8, Foot x6, "
                         "Beam x4, Panel x4, Motor x3, Rail x2, BasePlate x1")  # each class's count, most first
    assert lines[-1].startswith("tree: 300 parts, patterns collapsed, ")
    assert lines[-1].endswith("(9 KB budget): inspect PATH, --depth N, --kinds part,feature,port,param")
    assert "  part machine_scale.carriages[0-7] (Carriage x8)  parts/machine_scale.py:94" in lines
    assert "    part machine_scale.carriages[0-7].screws[0-3] (Screw x4)  parts/machine_scale.py:60" in lines


def test_a_collapsed_node_is_reachable_by_its_path(capsys):
    code, out = _run(capsys, "inspect", SCALE_FILE, "machine_scale.carriages[3].screws[2]", "--root", str(SCALE))
    assert code == 0
    lines = out.splitlines()
    assert lines[0] == "part machine_scale.carriages[3].screws[2] (Screw)  parts/machine_scale.py:60"
    assert lines[1] == "  kind part  instance 2 of machine_scale.carriages[3].screws  placed at (-20, 15, 24)mm axis -z turn 0deg"
    assert "  feature machine_scale.carriages[3].screws[2].body (Revolve)  parts/machine_scale.py:60" in lines


def test_depth_and_kinds_are_obeyed(capsys):
    _, out = _run(capsys, "inspect", SCALE_FILE, "--root", str(SCALE), "--depth", "0")
    assert out.splitlines() == [
        "part machine_scale (MachineScale)  parts/machine_scale.py:106  (+300 parts below: --depth 1)",
        "  kind assembly",
        "  process none (project default)  material aluminium_6061 2.7g/cm³ (project default)",
        "parts 300 (12 classes, 250 in patterns)  features 1362  ports 384"]
    _, out = _run(capsys, "inspect", SCALE_FILE, "carriages[5]", "--root", str(SCALE), "--depth", "0",
                  "--kinds", "part")
    assert out.splitlines() == [
        "part machine_scale.carriages[5] (Carriage)  parts/machine_scale.py:94  "
        "(+5 parts below: --depth 1)",
        "parts 5 (2 classes, 5 in patterns)  features 30  ports 8"]
    _, out = _run(capsys, "inspect", SCALE_FILE, "--root", str(SCALE), "--depth", "1", "--kinds", "part,feature")
    lines = out.splitlines()
    assert _bytes(lines) > TREE_BUDGET  # an explicit depth and kinds are obeyed, over budget too (collapsed)
    assert not any(" kind " in line or "process " in line for line in lines)  # no param lines
    assert ("  part machine_scale.carriages[0-7] (Carriage x8)  parts/machine_scale.py:94  "
            "(+40 parts below: inspect machine_scale.carriages[0], one of 8)") in lines
    assert "    feature machine_scale.base_screws[0-39].body (Revolve)  parts/machine_scale.py:60" in lines
    assert lines[-1].startswith("tree: 300 parts, patterns collapsed, kinds part,feature, depth 1 of 2 ")


def test_a_tree_that_fits_has_no_class_counts_and_a_long_class_list_is_cut():
    from aicad.replies import CLASSES_BUDGET

    def leaf(i, cls):
        return {"path": f"m.p{i}", "class": cls, "children": [], "features": [], "ports": []}

    tree = {"path": "m", "class": "M", "children": [leaf(i, f"VeryLongClassName{i % 90:02d}") for i in range(200)],
            "features": [], "ports": []}
    line = class_counts(tree)
    assert len(line.encode()) <= CLASSES_BUDGET and line.endswith(" more")
    shown = line.removeprefix("classes: ").split(", ")
    assert int(shown[-1].split()[0].lstrip("+")) + len(shown) - 1 == 90  # the cut ones counted
    assert shown[0] == "VeryLongClassName00 x3"  # most first: 200 = 90 x2 + 20 more, 00..19 have 3


def test_bad_depth_and_kinds_are_refused(capsys):
    with pytest.raises(SystemExit):
        main(["inspect", SCALE_FILE, "--kinds", "parts"])
    assert "has 'parts'" in capsys.readouterr().err
    with pytest.raises(SystemExit):
        main(["inspect", SCALE_FILE, "--depth", "-1"])


def test_the_json_is_never_cut_and_marks_the_ranges(capsys):
    _, out = _run(capsys, "inspect", SCALE_FILE, "--root", str(SCALE), "--json")
    node = json.loads(out)["node"]
    assert node["below"] == 300
    assert node["classes"]["Screw"] == 152 and sum(node["classes"].values()) == 300 and len(node["classes"]) == 12
    carriages = [c for c in node["children"] if c["path"].startswith("machine_scale.carriages[")]
    assert len(carriages) == 8 and {c["collapsed"] for c in carriages} == {"machine_scale.carriages[0-7]"}
    assert carriages[3]["below"] == 5
    assert [c["collapsed"] for c in carriages[3]["children"][1:]] == [
        "machine_scale.carriages[3].screws[0-3]"] * 4
    assert all("collapsed" not in c for c in node["children"] if c["path"] == "machine_scale.base")
    count = 0

    def walk(n):
        nonlocal count
        count += not n["children"]
        for c in n["children"]:
            walk(c)

    walk(node)
    assert count == 300


def test_the_mcp_tool_takes_depth_and_kinds():
    from aicad.actions import ACTIONS, validate

    params = validate("inspect", ACTIONS["inspect"], {"target": "x.py", "depth": 1, "kinds": ["part", "port"]})
    assert params["depth"] == 1 and params["kinds"] == ["part", "port"]
    from aicad.client import WorkerError

    for bad in ({"depth": -1}, {"depth": True}, {"kinds": []}, {"kinds": ["parts"]}, {"kinds": "part"}):
        with pytest.raises(WorkerError):
            validate("inspect", ACTIONS["inspect"], {"target": "x.py", **bad})
    import inspect

    from aicad.mcp_server import AicadTools

    tool = inspect.signature(AicadTools.inspect)
    assert {"depth", "kinds"} <= set(tool.parameters)


def test_the_kinds_are_the_specs():
    assert KINDS == ("part", "feature", "port", "param")


def test_short_tree_and_inspect_text_of_the_built_fixture_agree_with_the_cli(scale_build):
    tree = scale_build.to_dict()["tree"]
    lines = short_tree(tree)
    assert _bytes(lines) <= TREE_BUDGET and lines[-1].startswith("tree: 300 parts, patterns collapsed")
    assert lines[-2] == class_counts(tree)
    text = inspect_text({"kind": "part", "node": tree}, str(SCALE))
    assert _bytes(text) <= TREE_BUDGET


# --- diagnostics across a pattern -----------------------------------------------------------------------------------


def test_the_fixtures_sixteen_cnc_stock_rows_print_once(scale_build):
    text = format_result(scale_build, root=str(SCALE))
    rows = [line for line in text.splitlines() if "cnc-stock" in line]
    assert len(rows) == 2  # the base's, and the brackets' once
    assert re.match(r"parts/machine_scale.py:63  machine_scale.brackets\[0-15\]  info  cnc-stock  \(16 alike\)  "
                    r"machine_scale.brackets\[i\]: 40 x 40 x 40mm, ", rows[1])
    assert text.splitlines()[0] == "ok — 7 checks passed at fast, 17 info"  # the counts still count every one
    assert sum(d.code == "cnc-stock" for d in scale_build.diagnostics) == 17  # and the JSON keeps them


def _diag(path, message, level="warning", code="thin-wall", source="p.py:3"):
    return Diagnostic(level, code, path, message, source=source)


def test_alike_diagnostics_collapse_to_exact_products():
    entries = [(_diag(f"a.c[{i}].s[{j}]", f"a.c[{i}].s[{j}] is thin"), 1) for i in range(3) for j in range(4)]
    entries.append((_diag("a.c[3].s[0]", "a.c[3].s[0] is thin"), 1))  # not in the product: its own row
    entries.append((_diag("a.c[0].s[9]", "a.c[0].s[9] is thinner"), 1))  # another message: its own row
    groups = alike_groups(entries)
    assert [len(g) for g in groups] == [12, 1, 1]
    assert alike_row(groups[0]) == ("a.c[0-2].s[0-3]", "(12 alike)  a.c[i].s[j] is thin")
    assert alike_row(groups[1]) == ("a.c[3].s[0]", "a.c[3].s[0] is thin")


def test_alike_diagnostics_keep_a_fixed_index_and_split_on_level_or_allowance():
    entries = [(_diag(f"a.c[2].s[{j}]", f"a.c[2].s[{j}] is thin"), 1) for j in (0, 1, 3)]
    entries += [(Diagnostic("warning", "thin-wall", "a.c[2].s[4]", "a.c[2].s[4] is thin", source="p.py:3",
                            suppressed_reason="ok"), 1)]
    entries += [(_diag("a.c[2].s[5]", "a.c[2].s[5] is thin", level="info"), 1)]
    groups = alike_groups(entries)
    assert [len(g) for g in groups] == [3, 1, 1]
    assert alike_row(groups[0]) == ("a.c[2].s[0-1,3]", "(3 alike)  a.c[2].s[i] is thin")


# --- a failing no_interference across two 40-part patterns ------------------------------------------------------------

RACK = '''
from aicad import Assembly, Cylinder, Part, mm, no_interference


class Pin(Part):
    def build(self):
        self.shank = Cylinder(5 * mm, 16 * mm)


class Ring(Part):
    def build(self):
        self.ring = Cylinder(5 * mm, 1 * mm)


class Rack(Assembly):
    def build(self):
        points = [(20 * i * mm, 0 * mm, 0 * mm) for i in range(40)]
        self.pins = Pin().at_each(points)
        self.rings = Ring().at_each(points)

    def checks(self):
        yield no_interference(self.pins, self.rings)


__main_part__ = Rack
'''


def test_a_failing_check_over_40_pairs_names_three_and_counts_the_rest(tmp_path, capsys):
    (tmp_path / "project.toml").write_text("")
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "rack.py").write_text(RACK)
    target = str(tmp_path / "parts" / "rack.py")
    code, out = _run(capsys, "build", target, "--root", str(tmp_path))
    assert code == 1
    row = next(line for line in out.splitlines() if "  FAIL  " in line)
    assert len(row.encode()) < 2000
    assert row.count(" overlap by ") == 3
    assert re.search(r"; and 37 more pairs alike \(rack\.pins\[i\] and rack\.rings\[i\], (\S+) each; (\S+) in all\)$",
                     row)
    code, out = _run(capsys, "build", target, "--root", str(tmp_path), "--json")
    check = next(c for c in json.loads(out)["checks"] if c["status"] != "pass")
    assert check["message"].count(" overlap by ") == 40  # the JSON keeps every pair


def test_clash_text_groups_the_rest_when_they_differ():
    clash = "a.p[{0}] and a.q[{1}] overlap by {2}mm³ in box (centre (0, 0, 0)mm), bounded by a.p[{0}]: x; a.q[{1}]: y"
    pieces = [clash.format(i, i, 5) for i in range(6)] + [clash.format(i, i + 1, 2) for i in range(3)]
    pieces.append(clash.format(9, 9, 7))
    message = "; ".join(pieces) + " (51mm³ in all)"
    text = clash_text(message)
    assert text.startswith("; ".join(pieces[:3]) + "; and 7 more pairs (")
    assert text.endswith("(3 alike: a.p[i] and a.q[i], 5mm³ each; 3 alike: a.p[i] and a.q[i+1], 2mm³ each; "
                         "1 other; 51mm³ in all)")
    assert clash_text("; ".join(pieces[:3]) + " (15mm³ in all)") == "; ".join(pieces[:3]) + " (15mm³ in all)"
    allowed = "; ".join(pieces[:5]) + " (25mm³ in all), over the allowed 1mm³"
    assert clash_text(allowed).endswith("; and 2 more pairs alike (a.p[i] and a.q[i], 5mm³ each; 25mm³ in all), "
                                        "over the allowed 1mm³")


# --- fix batch 1: cuts, the inspected node, small models, clash format, hints ----------------------------------------

CUT_PROBE = '''
from aicad import Assembly, Box, Cylinder, Holes, Part, mm
from aicad.core.boolean import Cut


class Plate(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 5 * mm)
        self.holes = Holes(3 * mm, at=[(-5 * mm, 0 * mm), (5 * mm, 0 * mm)]).through(self.body.top)


class Drill(Part):
    def build(self):
        self.rod = Cylinder(2 * mm, 30 * mm)


class CutProbe(Assembly):
    def build(self):
        self.plates = Plate().at_each([(i * 30 * mm, 0 * mm, 0 * mm) for i in range(120)])
        self.drill = Drill().at(157 * mm, 7 * mm, -10 * mm)
        self.bore = Cut(self.plates[5], by=self.drill)


__main_part__ = CutProbe
'''


def _project(tmp_path, name, source) -> str:
    (tmp_path / "project.toml").write_text("")
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / f"{name}.py").write_text(source)
    return str(tmp_path / "parts" / f"{name}.py")


def test_an_instance_a_cut_changed_prints_on_its_own(tmp_path, capsys):
    target = _project(tmp_path, "cut_probe", CUT_PROBE)
    code, out = _run(capsys, "inspect", target, "--root", str(tmp_path))
    assert code == 0
    lines = out.splitlines()
    assert "  part cut_probe.plates[0-4,6-119] (Plate x119)  parts/cut_probe.py:6" in lines
    assert "  part cut_probe.plates[5] (Plate)  parts/cut_probe.py:6" in lines
    _, out = _run(capsys, "inspect", target, "--root", str(tmp_path), "--json")
    plates = json.loads(out)["node"]["children"]
    assert "collapsed" not in plates[5] and plates[4]["collapsed"] == "cut_probe.plates[0-4,6-119]"


def _leaf(path="m", features=200, params=None):
    return {"path": path, "class": "Leaf", "source": "/p/x.py:3", "params": params or {}, "ports": [],
            "features": [{"path": f"{path}.f{i}", "type": "Box", "source": "/p/x.py:4"} for i in range(features)],
            "children": [], "kind": "part", "placement": None}


def test_a_part_with_nothing_below_prints_whole_however_long():
    from aicad.replies import _part_lines

    leaf = _leaf(features=400, params={"width": {"value": 20, "unit": "mm"}})
    lines = inspect_text({"kind": "part", "node": leaf}, "/p")
    assert lines == _part_lines(leaf, "/p") and _bytes(lines) > TREE_BUDGET
    assert not any(line.startswith("tree: ") for line in lines)


def test_the_inspected_nodes_own_lines_stay_whole_and_collapsed_is_said_only_when_it_was():
    from aicad.replies import _own_lines

    root = {**_leaf("r", 3, {"w": {"value": 1, "unit": "mm"}}), "kind": "assembly",
            "children": [_leaf(f"r.s{i}", 3, {"w": {"value": i, "unit": "mm"}}) for i in range(150)]}
    lines = inspect_text({"kind": "part", "node": root}, "/p")
    assert _bytes(lines) <= TREE_BUDGET
    own = _own_lines(root, "/p", 0)
    assert lines[:len(own)] == own and "  params  w=1mm" in own  # the root's params kept, its parts' shed
    assert lines[-1].startswith("tree: 150 parts, ") and "patterns collapsed" not in lines[-1]  # none was


def test_a_small_models_patterned_diagnostics_and_10_pair_failure_print_as_on_master(tmp_path, capsys):
    import shutil

    shutil.copytree(GOLDEN / "small", tmp_path / "small")
    root = tmp_path / "small"
    code, out = _run(capsys, "build", str(root / "parts" / "small.py"), "--root", str(root))
    assert code == 1
    assert out.split("\nskills: ")[0] + "\n" == (GOLDEN / "small.build.txt").read_text()


def test_no_interference_writes_the_format_clash_text_reads(tmp_path):
    from aicad import build_file

    target = _project(tmp_path, "rack", RACK)
    check = next(c for c in build_file(target, root=str(tmp_path)).checks if not c.passed)
    body, _, total = check.message.rpartition(" (")
    assert re.fullmatch(r"\S+mm³ in all\)", total)
    pieces = re.split(r"; (?=rack\.pins\[)", body)
    assert len(pieces) == 40
    for piece in pieces:  # kernel.measure._no_interference: "A and B overlap by V in BOX (centre P), bounded by ..."
        assert re.fullmatch(r"rack\.pins\[(\d+)\] and rack\.rings\[\1\] overlap by \S+mm³ in x \S+, y \S+, z \S+mm "
                            r"\(centre \([^)]*\)mm\), bounded by pins\[\1\]: .+; rings\[\1\]: .+", piece), piece


def test_clash_text_letters_by_position_and_is_only_for_a_long_no_interference():
    from aicad.checks import CheckResult
    from aicad.diagnostics import CLASH_BUDGET, _check_message

    pad = "x" * 300
    clash = "a.c[{0}].s[{1}] and a.d[{0}].s[{2}] overlap by 5mm³ in box, bounded by c: " + pad + "; d: y"
    pieces = [clash.format(i, j, j) for i in range(4) for j in range(10)]
    message = "; ".join(pieces) + " (200mm³ in all)"
    assert len(message.encode()) > CLASH_BUDGET
    assert clash_text(message).endswith("and 37 more pairs alike (a.c[i].s[j] and a.d[i].s[j], 5mm³ each; "
                                        "200mm³ in all)")
    failed = CheckResult("no_interference(c, d)", "a", "fail", message)
    assert _check_message(failed) == clash_text(message)
    assert _check_message(CheckResult("fits(c, d)", "a", "fail", message)) == message  # another check: as it is
    short = "; ".join(pieces[:10]) + " (50mm³ in all)"
    assert _check_message(CheckResult("no_interference(c, d)", "a", "fail", short)) == short  # under budget
    offsets = [clash.format(0, j, j + k) for j in range(4) for k in (1, 2)]
    text = clash_text("; ".join(offsets) + " (40mm³ in all)")
    assert text.endswith("and 5 more pairs (3 alike: a.c[i].s[j] and a.d[i].s[j+2], 5mm³ each; 2 alike: "
                         "a.c[i].s[j] and a.d[i].s[j+1], 5mm³ each; 40mm³ in all)")  # an offset of 1 is not of 2


def test_the_hints_name_a_call_that_shows_what_is_hidden(capsys):
    _, out = _run(capsys, "inspect", SCALE_FILE, "--root", str(SCALE), "--kinds", "port", "--depth", "2")
    assert out.splitlines()[0] == ("part machine_scale (MachineScale)  parts/machine_scale.py:106  "
                                   "(+300 parts below: --kinds part,port)")
    _, default = _run(capsys, "inspect", SCALE_FILE, "--root", str(SCALE))
    _, every = _run(capsys, "inspect", SCALE_FILE, "--root", str(SCALE), "--kinds", "param,port,feature,part")
    assert every == default
