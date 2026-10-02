"""The examples brought to the M2d skills (M2d Task 5): the wall bracket states
its load and is printed on its side; the enclosure's board declares its
USB-C socket and a `Plug` cuts the opening; the bookshelf houses its shelves
in dados and its back in rebates with the wood kit. Each builds clean, its
`no_interference` checks pass, and it lists the skills its tree implies.
Every project is copied to `tmp_path` first, so no build cache lands in the
repo. Oracles are written out here, from the catalog's published numbers."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file, skills
from aicad.kernel.measure_expr import measure

REPO = Path(__file__).parent.parent
EXAMPLES = REPO / "examples"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")
LINT_CODES = {"port-obstructed", "load-on-brace", "load-across-layers", "opening-too-small"}


@pytest.fixture(scope="module", autouse=True)
def package_skills():
    mp = pytest.MonkeyPatch()
    mp.setattr(skills, "SKILL_DIRS", [skills.PACKAGE_DIR])
    mp.setenv(skills.ENV, str(skills.PACKAGE_DIR))
    mp.setenv(skills.ENV_ONLY, "1")
    yield
    mp.undo()


def _project(tmp: Path, name: str) -> Path:
    return Path(shutil.copytree(EXAMPLES / name, tmp / name, ignore=IGNORE))


@pytest.fixture(scope="module")
def bracket(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("bracket")
    shutil.copy(EXAMPLES / "wall_bracket.py", tmp / "wall_bracket.py")
    result = build_file("wall_bracket.py", root=tmp)
    assert result.ok, str(result)
    return result


@pytest.fixture(scope="module")
def enclosure(tmp_path_factory):
    result = build_file("parts/enclosure.py", root=_project(tmp_path_factory.mktemp("enclosure"), "enclosure"))
    assert result.ok, str(result)
    return result


@pytest.fixture(scope="module")
def bookshelf(tmp_path_factory):
    result = build_file("parts/bookshelf.py", root=_project(tmp_path_factory.mktemp("bookshelf"), "bookshelf"))
    assert result.ok, str(result)
    return result


def _value(result, expr):
    out = measure(result, expr)
    assert "error" not in out, out
    return out["value"]


def _box(result, expr) -> tuple[list[float], list[float]]:
    v = _value(result, expr)
    return [q["value"] for q in v["min"]], [q["value"] for q in v["max"]]


def _clean(result):
    reply = result.to_dict()
    assert reply["ok"] is True
    rows = [(d["level"], d["code"], d["path"]) for d in reply["diagnostics"]]
    assert not [r for r in rows if r[0] in ("error", "warning")], rows
    assert reply["checks"] and all(c["status"] == "pass" for c in reply["checks"]), reply["checks"]
    return reply


def _ports(tree) -> dict:
    out = {}
    stack = [tree]
    while stack:
        node = stack.pop()
        stack.extend(node.get("children") or [])
        for port in node.get("ports") or []:
            out[port["path"]] = port
    return out


# --- all three build clean -------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["bracket", "enclosure", "bookshelf"])
def test_each_example_builds_clean_with_no_lint(request, name):
    result = request.getfixturevalue(name)
    reply = _clean(result)
    assert not [d for d in reply["diagnostics"] if d["code"] in LINT_CODES]


@pytest.mark.parametrize("name", ["enclosure", "bookshelf"])
def test_every_no_interference_check_passes(request, name):
    reply = request.getfixturevalue(name).to_dict()
    checks = [c for c in reply["checks"] if c["name"].startswith("no_interference(")]
    assert checks and all(c["status"] == "pass" for c in checks), checks


@pytest.mark.parametrize(("name", "wanted"), [
    ("bracket", {"designing-an-object", "mounting-and-bracing"}),
    ("enclosure", {"designing-an-object", "housing-electronics", "fitting-parts"}),
    ("bookshelf", {"designing-an-object", "making-joints"}),
])
def test_each_example_lists_the_skills_its_tree_implies(request, name, wanted):
    listed = {s["name"] for s in request.getfixturevalue(name).to_dict()["skills"]}
    assert wanted <= listed, listed


# --- the wall bracket: its load, printed on its side ------------------------------------------------------------


def test_the_bracket_states_the_load_on_its_shelf_port(bracket):
    ports = _ports(bracket.tree)
    assert ports["wall_bracket.shelf"]["load"] == pytest.approx([0, -1, 0])  # down in use is -y as printed
    assert ports["wall_bracket.wall"]["load"] == pytest.approx([0, 1, 0])


def test_the_bracket_lies_on_its_side_and_the_shelf_rests_on_the_arms_top(bracket):
    assert _value(bracket, "wall_bracket.shelf.normal") == pytest.approx([0, 1, 0], abs=1e-9)  # up in use
    lo, hi = _box(bracket, "bbox(wall_bracket)")
    width, arm, height = 30, 90, 70
    assert lo == pytest.approx([0, 0, 0], abs=1e-6)
    assert hi == pytest.approx([arm, height, width], abs=1e-6)  # its L in x-y, its width along z: on its side
    lo, hi = _box(bracket, "bbox(wall_bracket.gusset)")
    assert hi[1] == pytest.approx(height - 6, abs=1e-6)  # the gusset ends at the arm's underside: below the arm
    assert hi[0] - lo[0] >= arm / 2  # it meets the arm at half its length or more from the wall


# --- the enclosure: its USB-C socket, the opening cut by a Plug -------------------------------------------------


def test_the_board_declares_its_usb_c_socket(enclosure):
    port = _ports(enclosure.tree)["enclosure.pcb.usb"]
    assert port["hardware"] == "USB_C"
    tools = [c for c in enclosure.tree["children"] if c["kind"] == "tool"]
    assert [t["path"] for t in tools] == ["enclosure.plug"]


def test_the_opening_is_cut_by_the_plug_and_is_its_envelope_plus_clearance(enclosure):
    # USB-C's plug tip is 8.25 x 2.40mm (the catalog's typical values), grown by 0.3mm a side, with a full
    # 45deg point on top: half the grown width
    width, height, clear = 8.25, 2.40, 0.3
    w, point = width + 2 * clear, (width + 2 * clear) / 2
    lo, hi = _box(enclosure, "bbox(enclosure.case.cut_by[plug])")
    assert hi[1] - lo[1] == pytest.approx(w, abs=1e-6)  # across the left wall
    assert hi[2] - lo[2] == pytest.approx(height + 2 * clear + point, abs=1e-6)
    assert hi[0] - lo[0] == pytest.approx(1.2, abs=1e-6)  # through the 1.2mm web left in front of the socket
    lo_case, _ = _box(enclosure, "bbox(enclosure.case)")
    assert lo[0] == pytest.approx(lo_case[0], abs=1e-6)  # it opens on the outer face
    assert _value(enclosure, "enclosure.usb.removed")["value"] > 0


def test_the_sockets_mouth_is_within_about_a_millimetre_of_the_outside(enclosure):
    lo_case, _ = _box(enclosure, "bbox(enclosure.case)")
    lo_socket, _ = _box(enclosure, "bbox(enclosure.pcb.socket)")
    assert lo_socket[0] - lo_case[0] == pytest.approx(1.2, abs=1e-6)


# --- the bookshelf: shelves in dados, the back in rebates -------------------------------------------------------


def test_the_bookshelf_names_its_joints_with_the_wood_kit(bookshelf):
    calls = [c["call"] for c in bookshelf.tree["kit_calls"]]
    assert calls.count("wood.dado") == 8  # four shelves into two sides
    assert calls.count("wood.rebate") == 4  # the top and the back, into each side
    assert "wood.butt" not in calls


@pytest.mark.parametrize("cut", [f"dado_{i}{hand}_{side}" for i in range(4)
                                 for hand, side in (("l", "left"), ("r", "right"))])
def test_each_shelf_sits_in_a_dado_a_third_of_the_side_deep(bookshelf, cut):
    lo, hi = _box(bookshelf, f"bbox(bookshelf.{cut})")
    assert hi[0] - lo[0] == pytest.approx(18 / 3, abs=1e-6)  # dado_depth(18mm): 6mm into the 18mm side
    assert hi[2] - lo[2] == pytest.approx(18, abs=1e-6)  # as wide as the shelf is thick


@pytest.mark.parametrize("cut", ["back_l_left", "back_r_right"])
def test_the_back_sits_in_a_rebate_half_the_side_deep(bookshelf, cut):
    lo, hi = _box(bookshelf, f"bbox(bookshelf.{cut})")
    assert hi[0] - lo[0] == pytest.approx(9, abs=1e-6)  # rebate_depth(18mm)
    assert hi[1] - lo[1] == pytest.approx(6, abs=1e-6)  # the back's thickness, in from the back edge
    assert hi[1] == pytest.approx(150, abs=1e-6)
