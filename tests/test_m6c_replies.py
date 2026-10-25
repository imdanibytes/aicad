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
from aicad.replies import KINDS, TREE_BUDGET, inspect_text, short_tree

REPO = Path(__file__).resolve().parents[1]
GOLDEN = REPO / "tests" / "fixtures" / "golden" / "m6c"
SCALE = REPO / "examples" / "machine_scale"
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
    assert out.split("\nskills: ")[0] + "\n" == (GOLDEN / f"{example}.build.txt").read_text()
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
    assert "  machine_scale.screws" not in out
    assert "  machine_scale.base_screws[0-39]  0 ports  (x40)" in tree
    assert "    machine_scale.carriages[0-7].screws[0-3]  0 ports  (x4)" in tree


def test_the_fixtures_root_inspect_fits_the_budget_with_its_summary(capsys):
    code, out = _run(capsys, "inspect", SCALE_FILE, "--root", str(SCALE))
    assert code == 0
    lines = out.splitlines()
    assert _bytes(lines) <= TREE_BUDGET
    assert lines[-2] == "parts 300 (12 classes, 250 in patterns)  features 602  ports 0"
    assert lines[-1].startswith("tree: 300 parts, patterns collapsed, ")
    assert lines[-1].endswith("(9 KB budget): inspect PATH, --depth N, --kinds part,feature,port,param")
    assert "  part machine_scale.carriages[0-7] (Carriage x8)  parts/machine_scale.py:96" in lines
    assert "    part machine_scale.carriages[0-7].screws[0-3] (CapScrew x4)  parts/machine_scale.py:45" in lines


def test_a_collapsed_node_is_reachable_by_its_path(capsys):
    code, out = _run(capsys, "inspect", SCALE_FILE, "machine_scale.carriages[3].screws[2]", "--root", str(SCALE))
    assert code == 0
    lines = out.splitlines()
    assert lines[0] == "part machine_scale.carriages[3].screws[2] (CapScrew)  parts/machine_scale.py:45"
    assert lines[1] == "  kind part  instance 2 of machine_scale.carriages[3].screws  placed at (-20, 15, 8)mm turn 0deg"
    assert "  feature machine_scale.carriages[3].screws[2].shank (Cylinder)  parts/machine_scale.py:49" in lines


def test_depth_and_kinds_are_obeyed(capsys):
    _, out = _run(capsys, "inspect", SCALE_FILE, "--root", str(SCALE), "--depth", "0")
    assert out.splitlines() == [
        "part machine_scale (MachineScale)  parts/machine_scale.py:108  (+300 parts below: inspect machine_scale)",
        "  kind assembly",
        "  process none (project default)  material aluminium_6061 2.7g/cm³ (project default)",
        "parts 300 (12 classes, 250 in patterns)  features 602  ports 0"]
    _, out = _run(capsys, "inspect", SCALE_FILE, "carriages[5]", "--root", str(SCALE), "--depth", "0",
                  "--kinds", "part")
    assert out.splitlines() == [
        "part machine_scale.carriages[5] (Carriage)  parts/machine_scale.py:96  "
        "(+5 parts below: inspect machine_scale.carriages[5])",
        "parts 5 (2 classes, 5 in patterns)  features 10  ports 0"]
    _, out = _run(capsys, "inspect", SCALE_FILE, "--root", str(SCALE), "--depth", "1", "--kinds", "part,feature")
    lines = out.splitlines()
    assert _bytes(lines) > TREE_BUDGET  # an explicit depth and kinds are obeyed, over budget too (collapsed)
    assert not any(" kind " in line or "process " in line for line in lines)  # no param lines
    assert ("  part machine_scale.carriages[0-7] (Carriage x8)  parts/machine_scale.py:96  "
            "(+5 parts below: inspect machine_scale.carriages[0])") in lines
    assert "    feature machine_scale.base_screws[0-39].shank (Cylinder)  parts/machine_scale.py:49" in lines
    assert lines[-1].startswith("tree: 300 parts, patterns collapsed, kinds part,feature, depth 1 of 2 ")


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
    text = inspect_text({"kind": "part", "node": tree}, str(SCALE))
    assert _bytes(text) <= TREE_BUDGET


# --- diagnostics across a pattern -----------------------------------------------------------------------------------


def test_the_fixtures_sixteen_cnc_stock_rows_print_once(scale_build):
    text = format_result(scale_build, root=str(SCALE))
    rows = [line for line in text.splitlines() if "cnc-stock" in line]
    assert len(rows) == 2  # the base's, and the brackets' once
    assert re.match(r"parts/machine_scale.py:65  machine_scale.brackets\[0-15\]  info  cnc-stock  \(16 alike\)  "
                    r"machine_scale.brackets\[i\]: 40 x 40 x 40mm, ", rows[1])
    assert text.splitlines()[0] == "ok — 7 checks passed, 17 info"  # the counts still count every one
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
    assert text.endswith("(3 alike: a.p[i] and a.q[i], 5mm³ each; 3 alike: a.p[i] and a.q[j], 2mm³ each; "
                         "1 other; 51mm³ in all)")
    assert clash_text("; ".join(pieces[:3]) + " (15mm³ in all)") == "; ".join(pieces[:3]) + " (15mm³ in all)"
    allowed = "; ".join(pieces[:5]) + " (25mm³ in all), over the allowed 1mm³"
    assert clash_text(allowed).endswith("; and 2 more pairs alike (a.p[i] and a.q[i], 5mm³ each; 25mm³ in all), "
                                        "over the allowed 1mm³")
