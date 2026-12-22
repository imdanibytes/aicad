"""`aicad compare` and the MCP `compare` tool (M2d Task 7, spec §6): the
wood kit's box (`m2d_wood/parts/kit_box.py`) against a rebated variant
given with `--option`. Each option is built and its iso view rendered;
the sheet is the renders side by side, labelled, with a table of key
numbers (the masses are `aicad measure`'s) and the differences (the kit
call). A failed option is a row; one option alone is `bad-request`."""
import base64
import contextlib
import io
import json
import shutil
from pathlib import Path

import pytest
from PIL import Image

from aicad import actions
from aicad.cli import main, parser

SCENE = Path(__file__).parent / "fixtures" / "projects" / "m2d_wood"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

# The kit box with rebated corners: the front and back run the full 120mm
# and are stepped at each end; the sides are shorter by 2 * (9mm - 4.5mm).
REBATED = '''"""The kit box with rebated corners instead of finger joints."""
from itertools import combinations

from aicad import Assembly, Box, Length, Part, deg, mm, no_interference
from aicad.kits import wood

LENGTH = 120 * mm
WIDTH = 80 * mm
HEIGHT = 60 * mm
T = 9 * mm
BOTTOM_T = 6 * mm
BOTTOM_UP = 6 * mm
DEPTH = wood.groove_depth(T)
SIDE = WIDTH - 2 * (T - wood.rebate_depth(T))  # 71mm


class Wall(Part):
    process = "none"
    material = "plywood"
    length: Length = LENGTH

    def build(self):
        self.board = Box(self.length, T, HEIGHT)


class Bottom(Part):
    process = "none"
    material = "plywood"

    def build(self):
        self.board = Box(LENGTH - 2 * T + 2 * DEPTH, WIDTH - 2 * T + 2 * DEPTH, BOTTOM_T)


class RebatedBox(Assembly):
    def build(self):
        self.front = Wall().at(0 * mm, -WIDTH / 2 + T / 2, 0 * mm)
        self.back = Wall().at(0 * mm, WIDTH / 2 - T / 2, 0 * mm, turn=180 * deg)
        self.left = Wall(length=SIDE).at(-LENGTH / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = Wall(length=SIDE).at(LENGTH / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        self.bottom = Bottom().at(0 * mm, 0 * mm, BOTTOM_UP)
        self.fl = wood.rebate(self.front, self.left, reason="a plywood corner")
        self.fr = wood.rebate(self.front, self.right, reason="a plywood corner")
        self.bl = wood.rebate(self.back, self.left, reason="a plywood corner")
        self.br = wood.rebate(self.back, self.right, reason="a plywood corner")
        self.gf = wood.groove(self.front, self.bottom, reason="the bottom floats in a groove")
        self.gb = wood.groove(self.back, self.bottom, reason="the bottom floats in a groove")
        self.gl = wood.groove(self.left, self.bottom, reason="the bottom floats in a groove")
        self.gr = wood.groove(self.right, self.bottom, reason="the bottom floats in a groove")

    def checks(self):
        parts = [self.front, self.back, self.left, self.right, self.bottom]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
'''

PLATE = '''from aicad import Box, Length, Part, mm


class Plate(Part):
    process = "none"
    material = "plywood"
    thickness: Length = 3 * mm

    def build(self):
        self.board = Box(40 * mm, 30 * mm, self.thickness)
'''

KIT = "parts/kit_box.py:KitBox"
REBATED_OPTION = "rebated parts/rebated_box.py:RebatedBox"


def project(base: Path) -> Path:
    root = Path(shutil.copytree(SCENE, base / "wood"))
    (root / "parts" / "rebated_box.py").write_text(REBATED)
    (root / "parts" / "plate.py").write_text(PLATE)
    return root


def run_cli(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


@pytest.fixture(scope="module")
def wood(tmp_path_factory) -> Path:
    return project(tmp_path_factory.mktemp("compare"))


@pytest.fixture(scope="module")
def compared(wood):
    """`aicad compare` of the kit box and the rebated box, text and JSON
    (the second run is all cache hits)."""
    text = run_cli("compare", KIT, "--option", REBATED_OPTION, "--root", str(wood))
    data = run_cli("compare", KIT, "--option", REBATED_OPTION, "--root", str(wood), "--json")
    return text, data


def test_compare_exits_0_with_a_row_per_option(compared, wood):
    (code, out, err), (json_code, json_out, _) = compared
    assert (code, json_code) == (0, 0), out + err
    reply = json.loads(json_out)
    assert set(reply) == {"schema", "options", "differences", "difference_kinds", "sheet"}  # kinds: M2d Task 8
    assert reply["schema"] == 1
    assert [o["name"] for o in reply["options"]] == ["kit_box", "rebated"]
    assert [o["status"] for o in reply["options"]] == ["ok", "ok"], reply["options"]
    assert [o["parts"] for o in reply["options"]] == [5, 5]
    assert all(o["checks"]["passed"] == o["checks"]["total"] == 10 for o in reply["options"])
    assert reply["sheet"] == str(wood / "out" / "compare" / "compare.png")
    lines = out.splitlines()
    assert lines[0].split() == ["option", "status", "size", "mass", "parts", "checks", "lints"]
    assert lines[1].startswith("kit_box  ok") and lines[2].startswith("rebated  ok")
    assert f"wrote {wood / 'out' / 'compare' / 'compare.png'}" in lines
    assert f"wrote {wood / 'out' / 'compare' / 'compare.md'}" in lines


def test_the_sheet_holds_both_renders_side_by_side_labelled(compared, wood):
    reply = json.loads(compared[1][1])
    sheet = Path(reply["sheet"])
    assert sheet.read_bytes().startswith(PNG_MAGIC)
    renders = [Path(o["render"]) for o in reply["options"]]
    assert [p.name for p in renders] == ["kit_box-iso.png", "rebated-iso.png"]
    with Image.open(renders[0]) as single, Image.open(sheet) as whole:
        width, height = single.size
        assert whole.width >= 2 * width and whole.height > height
        pixels = whole.convert("RGB")
        strip = whole.height - height  # the labels sit above the renders
        background = pixels.getpixel((0, 0))
        for left in (0, whole.width - width):  # a label's ink over each render's column
            inked = [pixels.getpixel((x, y)) != background for x in range(left, left + width) for y in range(strip)]
            assert any(inked), left
    markdown = (sheet.parent / "compare.md").read_text()
    assert "![the options side by side](compare.png)" in markdown and "## Differences" in markdown


def test_the_masses_are_aicad_measures(compared, wood):
    reply = json.loads(compared[1][1])
    text = compared[0][1]
    for option, (target, root) in zip(reply["options"], [(KIT, "kit_box"), ("parts/rebated_box.py:RebatedBox",
                                                                              "rebated_box")]):
        code, out, _ = run_cli("measure", target, f"mass({root})", "--root", str(wood), "--json")
        assert code == 0, out
        measured = json.loads(out)["value"]
        assert option["mass"] == measured
        code, out, _ = run_cli("measure", target, f"mass({root})", "--root", str(wood))
        value = out.split(" = ")[1].split()[0]  # `mass(kit_box) = 140.702g  at (...)`
        row = next(line for line in text.splitlines() if line.startswith(option["name"] + " "))
        assert f"  {value}  " in row, (row, value)


def test_the_differences_name_the_kit_call(compared):
    reply = json.loads(compared[1][1])
    assert "front+left: wood.finger_joint (kit_box) vs wood.rebate (rebated)" in reply["differences"]  # Task 8
    assert "left.length: 80mm (kit_box) vs 71mm (rebated)" in reply["differences"]
    text = compared[0][1]
    assert "differences:\n  " in text and "  front+left: wood.finger_joint (kit_box) vs wood.rebate (rebated)" in text


def test_a_failed_option_is_a_row_with_its_error(tmp_path):
    root = project(tmp_path)
    code, out, err = run_cli("compare", "parts/plate.py", "--option", "missing parts/missing.py",
                             "--option", "typo parts/plate.py -o thicknes=2mm", "--root", str(root), "--json")
    assert code == 0, out + err
    reply = json.loads(out)
    plate, missing, typo = reply["options"]
    assert plate["status"] == "ok" and plate["render"]
    assert missing["status"] == "FAILED" and missing["render"] is None and missing["parts"] is None
    assert [e["code"] for e in missing["errors"]] == ["bad-target"]
    assert typo["status"] == "FAILED" and [e["code"] for e in typo["errors"]] == ["unknown-param"]
    assert Path(reply["sheet"]).is_file()
    code, out, _ = run_cli("compare", "parts/plate.py", "--option", "missing parts/missing.py", "--root", str(root))
    assert code == 0
    assert "missing  FAILED  -" in out and "errors:\n  missing  bad-target  " in out


def test_one_file_under_different_overrides(tmp_path):
    root = project(tmp_path)
    code, out, err = run_cli("compare", "--option", "thin parts/plate.py -o thickness=2mm",
                             "--option", "thick parts/plate.py -o thickness=4mm", "--root", str(root), "--json")
    assert code == 0, out + err
    reply = json.loads(out)
    assert [o["overrides"] for o in reply["options"]] == [["thickness=2mm"], ["thickness=4mm"]]
    assert reply["differences"] == ["size: 40 x 30 x 2mm (thin) vs 40 x 30 x 4mm (thick)",  # Task 8: numbers first
                                    "mass: 1.44g (thin) vs 2.88g (thick)", "thickness: 2mm (thin) vs 4mm (thick)"]
    assert Path(reply["sheet"]).parent == root / "out" / "compare"


def test_out_puts_the_sheet_elsewhere(tmp_path):
    root = project(tmp_path)
    code, out, _ = run_cli("compare", "parts/plate.py", "--option", "thick parts/plate.py -o thickness=4mm",
                           "--root", str(root), "--out", str(tmp_path / "elsewhere"), "--json")
    assert code == 0
    assert json.loads(out)["sheet"] == str(tmp_path / "elsewhere" / "compare" / "compare.png")


def test_one_option_alone_is_bad_request(tmp_path):
    root = project(tmp_path)
    code, out, err = run_cli("compare", "parts/plate.py", "--root", str(root))
    assert code == 2
    assert out.startswith("error: bad-request: options: compare needs two or more options, got 1"), out
    code, out, err = run_cli("compare", "parts/plate.py", "--root", str(root), "--json")
    assert code == 2 and json.loads(out)["error"]["code"] == "bad-request"
    assert not (root / "out").exists()


def test_a_bad_option_is_a_usage_error(capsys):
    with pytest.raises(SystemExit) as caught:
        main(["compare", "parts/a.py", "--option", "lonely"])
    assert caught.value.code == 2
    assert "expected a name and a file" in capsys.readouterr().err


@pytest.mark.parametrize("argv", [["parts/a.py", "parts/b.py", "-o", "wall=3mm"], ["parts/a.py", "-owall=3mm"],
                                  ["parts/a.py", "parts/b.py", "--override", "wall=3mm"]])
def test_an_override_outside_an_option_says_where_it_goes(capsys, argv):
    # final review C5: argparse alone said only "unrecognized arguments"
    assert main(["compare", *argv]) == 2
    err = capsys.readouterr().err
    assert 'aicad compare: -o goes inside an option, in one quoted string: --option "NAME FILE -o K=V"' in err


def test_an_override_inside_an_option_is_not_refused():
    from aicad.cli import _compare_override_hint

    assert _compare_override_hint(["compare", "parts/a.py", "--option", "thick parts/a.py -o wall=3mm"]) is None


def test_compare_runs_under_the_time_limit_a_file_at_a_time(tmp_path):
    """The CLI supervises `compare` as it does `test`: the clock restarts as
    each option starts its build, and again its render
    (`actions.on_test_file`)."""
    assert parser().parse_args(["compare", "a.py", "b.py"]).limited
    root = project(tmp_path)
    started = []
    token = actions.on_test_file.set(started.append)
    try:
        out = actions.run(actions.ACTIONS["compare"], {
            "options": [{"name": None, "file": "parts/plate.py", "overrides": []},
                        {"name": "thick", "file": "parts/plate.py", "overrides": ["thickness=4mm"]}],
            "root": str(root), "out": None, "debug": False}, None)
    finally:
        actions.on_test_file.reset(token)
    assert "error" not in out, out
    assert started == ["parts/plate.py"] * 4
    assert out["png"] and base64.b64decode(out["png"]).startswith(PNG_MAGIC)


# --- the MCP tool ---------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def tools():
    pytest.importorskip("mcp")
    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    client = WorkerClient(timeout=120)
    yield AicadTools(client)
    client.close()


def call(tool, **params):
    import anyio

    return anyio.run(lambda: tool(**params))


def test_the_mcp_tool_returns_the_same_text_and_an_image(tools, compared, wood):
    result = call(tools.compare, options=[{"name": None, "file": KIT, "overrides": []},
                                          {"name": "rebated", "file": "parts/rebated_box.py:RebatedBox"}],
                  root=str(wood))
    assert not result.is_error, result.content[0].text
    assert result.content[0].text == compared[0][1].rstrip("\n")
    (image,) = [c for c in result.content if c.type == "image"]
    assert base64.b64decode(image.data).startswith(PNG_MAGIC)
    assert base64.b64decode(image.data) == (wood / "out" / "compare" / "compare.png").read_bytes()
    expected = json.loads(compared[1][1])
    assert result.structured_content == expected


def test_the_mcp_tool_refuses_one_option(tools, wood):
    result = call(tools.compare, options=[{"file": KIT}], root=str(wood))
    assert result.is_error
    assert result.content[0].text.startswith("error: bad-request: options: compare needs two or more options")
    assert result.structured_content["error"]["code"] == "bad-request"


def test_the_mcp_tool_scales_its_time_limit_by_the_option_count(tmp_path):
    """M2d Task 8: one request builds and renders every option, so its time
    limit is the server's per build, times two, times the options."""
    pytest.importorskip("mcp")
    from aicad.mcp_server import AicadTools

    seen = []

    class Client:
        timeout = 120

        def call(self, action, timeout_scale=1.0, **params):
            seen.append((action, timeout_scale))
            return {"schema": 1, "action": {"schema": 1, "error": {"code": "export-failed", "message": "x"}}}

    root = project(tmp_path)
    options = [{"name": f"o{i}", "file": "parts/plate.py", "overrides": []} for i in range(3)]
    call(AicadTools(Client()).compare, options=options, root=str(root))
    assert seen == [("compare", 6)]


def test_a_worker_client_request_takes_a_scaled_timeout():
    from aicad.client import WorkerClient

    client = WorkerClient(timeout=10)
    sent = {}
    def request(message, timeout=None):
        sent["timeout"] = timeout
        return {"x": 1}, None

    client._request = request
    assert client.call("ping", timeout_scale=3) == {"x": 1}
    assert sent["timeout"] == 30
