"""`aicad inspect` and the tree of the M2b features (Task 7, spec §4.3, §6):
a split lists its pieces by source, a draft its faces each with its current
direction, a face ref split and partly drafted its face count then its
nominal frame, a revolve and a loft their roles as an extrude does (a full
revolve's on-axis side saying why it has no face), and each feature the
arguments that shape it (`args`, the tree's additive keys). The CLI text
lines, verbatim; the MCP text and structured content are the CLI's."""
import json
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from aicad.cli import main

SCENE = Path(__file__).parent / "fixtures" / "projects" / "m2b_scene"
SCENE_FILE = SCENE / "parts" / "scene.py"


def line(marker: str) -> str:
    """`parts/scene.py:N` of the first line holding `marker`."""
    for number, text in enumerate(SCENE_FILE.read_text().splitlines(), start=1):
        if marker in text:
            return f"parts/scene.py:{number}"
    raise LookupError(marker)


@pytest.fixture
def scene(tmp_path, monkeypatch) -> Path:
    root = Path(shutil.copytree(SCENE, tmp_path / "scene"))
    monkeypatch.chdir(root)
    return root


def inspect(capsys, cls: str, *path: str) -> list[str]:
    code = main(["inspect", f"parts/scene.py:{cls}", *path])
    out = capsys.readouterr().out
    assert code == 0, out
    return out.splitlines()


SPLIT = [
    f"feature post.split (Split)  {line('self.split =')}",
    "  roles  below, above",
    "  args  at=post.knee",
    "  face post.split.below  2 faces",
    "  face post.split.above  2 faces",
    "  face post.split.below[post.stock.side[+u]]  n (0.999, 0, -0.035)",
    "  face post.split.below[post.stock.side[+v]]  n (0, 0.999, -0.035)",
    "  face post.split.above[post.stock.side[+u]]  n +x",
    "  face post.split.above[post.stock.side[+v]]  n +y",
]


def test_a_split_lists_its_pieces_by_source(scene, capsys):
    assert inspect(capsys, "Post", "split") == SPLIT


def test_a_draft_lists_each_face_with_its_direction(scene, capsys):
    assert inspect(capsys, "Post", "post.draft") == [
        f"feature post.draft (Draft)  {line('self.draft =')}",
        "  roles  faces",
        "  args  angle=2deg neutral=post.knee",
        "  face post.draft.faces  2 faces",
        "    face post.split.below[post.stock.side[+u]]  n (0.999, 0, -0.035)",
        "    face post.split.below[post.stock.side[+v]]  n (0, 0.999, -0.035)",
    ]


def test_a_partly_drafted_side_keeps_its_nominal_frame(scene, capsys):
    assert inspect(capsys, "Post", "stock.side[+u]") == [
        "ref post.stock.side[+u]  (role side[+u] of post.stock)",
        "  2 faces",
        "  frame  origin (20, 0, 800)mm  n +x  u +y  v +z"]
    # a wholly drafted piece has no nominal frame: its centroid frame
    piece = inspect(capsys, "Post", "split.below[post.stock.side[+u]]")
    assert piece[0] == "ref post.split.below[post.stock.side[+u]]"
    assert piece[1].startswith("  frame  origin (17.4421, -1.27895, 76.7516)mm  n (0.999, 0, -0.035)")


def test_a_full_revolve_says_why_its_on_axis_side_has_no_face(scene, capsys):
    assert inspect(capsys, "Knob", "body") == [
        f"feature knob.body (Revolve)  {line('self.body = Revolve')}",
        "  roles  side; also side[0], side[1], side[2], side[3]",
        "  args  axis=v angle=360deg",
        "  face knob.body.side[0]  n -z",
        "  face knob.body.side[1]  curved",
        "  face knob.body.side[2]  n +z",
        "  face knob.body.side[3]  no face: never produced (edge 3 lies on the revolve axis, so it makes no face)"]


def test_a_keyed_loft_lists_its_roles_as_an_extrude_does(scene, capsys):
    lines = inspect(capsys, "Tray", "transition")
    assert lines[:3] == [f"feature tray.transition (Loft)  {line('self.transition = Loft(')}",
                         "  roles  start, end, side; also side[±u], side[±v]",
                         "  args  sections=2 ruled=true"]  # a two-section loft is built ruled
    assert "  face tray.transition.side[+u]  n (0.949, 0, 0.316)" in lines
    unkeyed = inspect(capsys, "Funnel", "transition")
    assert unkeyed[1:3] == ["  roles  start, end, side", "  args  sections=2 ruled=true"]
    assert unkeyed[-1] == "  face funnel.transition.side  4 faces  curved"


def test_a_tapered_extrude_shows_its_taper(scene, capsys):
    assert inspect(capsys, "Pin", "shank")[:3] == [
        f"feature pin.shank (Extrude)  {line('self.shank =')}",
        "  roles  start, end, side",
        "  args  taper=5deg"]
    # an untapered extrude has no args line
    assert inspect(capsys, "Post", "stock")[2].startswith("  face post.stock.start")


def test_the_part_lists_the_m2b_features(scene, capsys):
    lines = inspect(capsys, "Post")
    assert f"  feature post.split (Split)  {line('self.split =')}" in lines
    assert f"  feature post.draft (Draft)  {line('self.draft =')}" in lines


# --- the tree -------------------------------------------------------------------------------------------


def _features(name: str) -> dict:
    result = build_file(f"parts/scene.py:{name}", root=SCENE)
    assert result.ok, str(result)
    return {f["name"]: f for f in result.to_dict()["tree"]["features"]}


def test_the_tree_keys_of_the_m2b_features():
    post = _features("Post")
    assert post["split"]["type"] == "Split" and post["split"]["roles"] == ["below", "above"]
    assert post["split"]["at"] == "post.knee"
    assert post["draft"]["type"] == "Draft" and post["draft"]["roles"] == ["faces"]
    assert post["draft"]["angle"] == {"value": 2.0, "unit": "deg"} and post["draft"]["neutral"] == "post.knee"
    assert "taper" not in post["stock"]
    knob = _features("Knob")["body"]
    assert knob["type"] == "Revolve" and knob["roles"] == ["side[0]", "side[1]", "side[2]", "side[3]"]
    assert knob["axis"] == "v" and knob["angle"] == {"value": 360.0, "unit": "deg"} and "offset" not in knob
    tray = _features("Tray")["transition"]
    assert tray["type"] == "Loft" and tray["ruled"] is True and tray["sections"] == 2
    assert tray["roles"] == ["start", "end", "side[+u]", "side[-u]", "side[+v]", "side[-v]"]
    assert _features("Funnel")["transition"]["roles"] == ["start", "end", "side"]
    assert _features("Pin")["shank"]["taper"] == {"value": 5.0, "unit": "deg"}


def test_a_revolve_off_its_axis_records_the_offset():
    from aicad import Datum, Part, Revolve, Sketch, deg, mm
    from aicad.tree import part_tree

    class Ring(Part):
        def build(self):
            self.axial = Datum.frame(normal="-y")
            self.body = Revolve(Sketch.rect(4 * mm, 6 * mm).on(self.axial), angle=90 * deg, axis="u",
                                offset=-5 * mm)

    node = next(f for f in part_tree(Ring().record())["features"] if f["name"] == "body")
    assert node["axis"] == "u" and node["offset"] == {"value": -5.0, "unit": "mm"}
    assert node["angle"] == {"value": 90.0, "unit": "deg"}
    assert node["roles"] == ["start", "end", "side[+u]", "side[-u]", "side[+v]", "side[-v]"]
    json.dumps(node)  # plain data


# --- MCP ------------------------------------------------------------------------------------------------


def test_mcp_matches_the_cli(scene, capsys):
    pytest.importorskip("mcp")
    import anyio

    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    client = WorkerClient(timeout=120)
    try:
        tools = AicadTools(client)
        for cls, path in (("Post", "split"), ("Post", "draft"), ("Knob", "body")):
            result = anyio.run(lambda: tools.inspect(file=f"parts/scene.py:{cls}", path=path))
            assert not result.is_error
            assert result.content[0].text.splitlines() == inspect(capsys, cls, path)
            assert main(["inspect", f"parts/scene.py:{cls}", path, "--json"]) == 0
            assert result.structured_content == json.loads(capsys.readouterr().out)
    finally:
        client.close()


# --- render labels --------------------------------------------------------------------------------------


def test_a_render_label_names_a_piece_by_its_source():
    """A face's label prefers a tag naming its sources (spec §4.3's first
    rule): the drafted piece reads `post.split.below[post.stock.side[+u]]
    (+3)`, not `post.draft.faces (+3)`, and the two pieces above the knee
    get a label each, not one `post.split.above (+2)` for both."""
    from aicad.kernel.render import render

    result = build_file("parts/scene.py:Post", root=SCENE)
    (iso,) = render(result.built, views=("iso",), labels=True)
    texts = {entry.split("  ", 1)[-1].removeprefix("\u2013 ").removesuffix(" (not visible in this view)")
             .removesuffix(" (in view, no room for a label)")
             for entry in iso.legend}
    assert texts == {
        "post.stock.start", "post.stock.end", "post.stock.side[-u]", "post.stock.side[-v]",
        "post.split.below[post.stock.side[+u]] (+3)", "post.split.below[post.stock.side[+v]] (+3)",
        "post.split.above[post.stock.side[+u]] (+2)", "post.split.above[post.stock.side[+v]] (+2)"}
