"""`aicad inspect` of the M2a references (Task 11, spec §6): each node's
kind and placement, datums and their frames, patterns with their counts
and their instances on request, a port's kind (a pattern port's holes),
what a scoped selector resolves to, and a Box's alias faces with the
canonical name beside each. The CLI text lines, verbatim; the MCP text is
the same."""
import shutil
from pathlib import Path

import pytest

from aicad.cli import main

SCENE = Path(__file__).parent / "fixtures" / "projects" / "m2a_scene"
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


def test_a_datum_shows_its_frame(scene, capsys):
    assert inspect(capsys, "Bookshelf", "levels[3]") == [
        "datum bookshelf.levels[3]  frame  origin (0, 0, 612)mm  n +z  u +x  v +y"]
    assert inspect(capsys, "Bookshelf", "bookshelf.back_plane") == [
        f"feature bookshelf.back_plane (Datum)  {line('self.back_plane =')}",
        "  datum bookshelf.back_plane  frame  origin (0, 200, 0)mm  n +y  u -x  v +z"]
    assert inspect(capsys, "Bookshelf", "origin") == [
        "datum bookshelf.origin  frame  origin (0, 0, 0)mm  n +z  u +x  v +y"]


def test_a_datum_pattern_lists_each_datum(scene, capsys):
    assert inspect(capsys, "Bookshelf", "levels") == [
        f"feature bookshelf.levels (Datum x4)  {line('self.levels =')}",
        "  datum bookshelf.levels[0]  frame  origin (0, 0, 0)mm  n +z  u +x  v +y",
        "  datum bookshelf.levels[1]  frame  origin (0, 0, 204)mm  n +z  u +x  v +y",
        "  datum bookshelf.levels[2]  frame  origin (0, 0, 408)mm  n +z  u +x  v +y",
        "  datum bookshelf.levels[3]  frame  origin (0, 0, 612)mm  n +z  u +x  v +y"]


def test_a_pattern_is_listed_once_with_its_count(scene, capsys):
    lines = inspect(capsys, "Case", "standoffs")
    assert lines[0] == f"feature case.standoffs (Cylinder x4)  {line('self.standoffs =')}"
    assert lines[1] == "  roles  side, top, bottom; also start, end"
    assert "  face case.standoffs.top (end)  4 faces  n +z" in lines
    assert "  face case.standoffs.side  4 faces  curved" in lines
    whole = inspect(capsys, "Case")
    assert f"  feature case.standoffs (Cylinder x4)  {line('self.standoffs =')}" in whole
    assert f"  feature case.inserts (Holes x4)  {line('self.inserts =')}" in whole


def test_an_instance_on_request(scene, capsys):
    lines = inspect(capsys, "Case", "standoffs[2]")
    assert lines[0] == f"instance case.standoffs[2] (Cylinder, 2 of 0-3)  {line('self.standoffs =')}"
    assert "  face case.standoffs[2].top (end)  n +z" in lines
    assert "  face case.standoffs[2].side  curved" in lines
    assert not any("case.standoffs[1]" in text for text in lines)
    # the merged bottom suggests this instance's top, not the whole pattern's
    bottom = next(text for text in lines if text.startswith("  face case.standoffs[2].bottom"))
    assert bottom.endswith("did you mean case.standoffs[2].top?"), bottom


def test_a_pattern_port(scene, capsys):
    assert inspect(capsys, "Case", "board") == [
        f"port case.board -> case.inserts  pattern, 4 holes 43 x 23mm  {line('self.port(\"board\"')}",
        "  frame  origin (0, 0, 8)mm  n +z  u +x  v +y",
        "  points (-21.5, -11.5), (21.5, -11.5), (21.5, 11.5), (-21.5, 11.5)mm"]
    whole = inspect(capsys, "Case")
    assert f"  port case.board -> case.inserts  pattern, 4 holes  {line('self.port(\"board\"')}" in whole


def test_datum_and_frame_ports(scene, capsys):
    assert inspect(capsys, "Bookshelf", "mid") == [
        f"port bookshelf.mid -> bookshelf.levels[2]  datum  {line('self.port(\"mid\"')}",
        "  frame  origin (0, 0, 408)mm  n +z  u +x  v +y"]
    whole = inspect(capsys, "Bookshelf")
    assert f"  port bookshelf.back -> bookshelf.back_plane  frame  {line('self.port(\"back\"')}" in whole


def test_a_selector_shows_the_role_it_resolves_to(scene, capsys):
    assert inspect(capsys, "Bracket", "post.face(-z)") == [
        "ref bracket.post.face(-z) = bracket.post.start",
        "  frame  origin (0, 0, 0)mm  n -z  u -x  v +y"]
    consumed = inspect(capsys, "Bracket", "cap.face(-z)")
    assert consumed[0] == "ref bracket.cap.face(-z)"
    assert consumed[1] == ("  bracket.cap.face(-z): selects bracket.cap.bottom, which has no face in the result: it "
                           "was merged into bracket.base when the feature was placed; did you mean bracket.cap.top?")


def test_a_relative_path_out_of_range_keeps_the_reason_it_failed(scene, capsys):
    assert main(["inspect", "parts/scene.py:Bookshelf", "posts[4]"]) == 1
    shown = capsys.readouterr()
    assert "unknown-path" in shown.err + shown.out
    assert "bookshelf.posts has 4 instances (0-3)" in shown.err + shown.out


def test_each_part_shows_its_kind_and_placement(scene, capsys):
    lines = inspect(capsys, "Bookshelf")
    assert lines[1] == "  kind assembly"
    by_part = {lines[i].split()[1]: lines[i + 1] for i, text in enumerate(lines) if text.lstrip().startswith("part ")}
    assert by_part["bookshelf.side"] == "    kind part  placed at (600, 0, 0)mm turn 0deg"
    assert by_part["bookshelf.shelf"] == "    kind part  placed on bookshelf.levels[2]"
    assert by_part["bookshelf.pcb"] == "    kind part  joint bookshelf.case.board <- bookshelf.pcb.mount turn 0deg"
    assert by_part["bookshelf.spare"] == "    kind part  unplaced (on the owner's origin)"
    assert by_part["bookshelf.posts[2]"] == ("    kind part  instance 2 of bookshelf.posts  placed at (0, 170, 0)mm "
                                            "turn 0deg")


def test_a_box_lists_its_aliases_with_the_canonical_name_beside(scene, capsys):
    lines = inspect(capsys, "Bracket", "base")
    assert lines[1] == "  roles  top, bottom, front, back, left, right; also start, end, side[±u], side[±v]"
    assert "  face bracket.base.top (end)  n +z" in lines
    assert "  face bracket.base.right (side[+u])  n +x" in lines
    extrude = inspect(capsys, "Bracket", "post")
    assert extrude[1] == "  roles  start, end, side; also side[±u], side[±v]"  # as the unknown-role message
    assert "  face bracket.post.side[+u]  n +x" in extrude
    assert inspect(capsys, "Bracket", "base.end") == ["ref bracket.base.end  (role end of bracket.base)",
                                                      "  frame  origin (0, 0, 35)mm  n +z  u +x  v +y"]


def test_a_keyed_side_and_an_instance_role(scene, capsys):
    assert inspect(capsys, "Post", "stock.side[+u]") == [
        "ref post.stock.side[+u]  (role side[+u] of post.stock)",
        "  frame  origin (15, 0, 150)mm  n +x  u +y  v +z"]
    assert inspect(capsys, "Case", "standoffs[2].top")[0] == (
        "ref case.standoffs[2].top  (role top of case.standoffs[2])")


def test_mcp_matches_the_cli(scene, capsys):
    pytest.importorskip("mcp")
    import anyio

    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    client = WorkerClient(timeout=120)
    try:
        tools = AicadTools(client)
        for cls, path in (("Bookshelf", "levels[3]"), ("Case", "board"), ("Bookshelf", None)):
            params = {"file": f"parts/scene.py:{cls}", **({"path": path} if path else {})}
            result = anyio.run(lambda: tools.inspect(**params))
            assert not result.is_error
            assert result.content[0].text.splitlines() == inspect(capsys, cls, *([path] if path else []))
    finally:
        client.close()


def test_an_unevaluated_pattern_joint_reads_turn_auto(scene, capsys):
    code = main(["inspect", "parts/scene.py:Loose"])
    out = capsys.readouterr().out
    assert code == 1  # ambiguous-joint
    assert "    kind part  joint loose.case.board <- loose.pcb.mount turn auto" in out.splitlines()


def test_a_whole_part_pattern(scene, capsys):
    assert inspect(capsys, "Bookshelf", "posts") == [
        f"pattern bookshelf.posts (Post x4)  {line('self.posts =')}",
        "  part pattern of 4 instances, bookshelf.posts[0]…[3]"]


# --- probe FINDINGS quick fix 13: inspect takes several paths, as measure takes several expressions -------------------


def test_several_paths_inspect_from_one_build(scene, capsys):
    """Three probes passed inspect several paths ("unrecognized arguments"). Each path's lines, in order, from one
    build; a bad path is its own error line and the others still inspect (exit 1)."""
    both = inspect(capsys, "Bookshelf", "levels[3]", "origin")
    assert both == inspect(capsys, "Bookshelf", "levels[3]") + inspect(capsys, "Bookshelf", "origin")
    assert main(["inspect", "parts/scene.py:Bookshelf", "posts[4]", "origin"]) == 1
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("posts[4]: error: unknown-path: ") and "has 4 instances (0-3)" in out[0], out
    assert out[1] == "datum bookshelf.origin  frame  origin (0, 0, 0)mm  n +z  u +x  v +y", out


@pytest.mark.parametrize("argv", [["inspect", "parts/scene.py:Bookshelf", "origin"],
                                  ["measure", "parts/scene.py:Bookshelf", "bookshelf.volume"],
                                  ["catalog", "608"], ["help"], ["skill"], ["guide"], ["card"]])
def test_every_command_takes_no_skills(scene, capsys, argv):
    """The SCARA added --no-skills to inspect seven times in one loop ("unrecognized arguments: --no-skills"): every
    command takes it, a no-op where it prints no skills."""
    code = main([*argv, "--no-skills"])
    shown = capsys.readouterr()
    assert "unrecognized arguments" not in shown.err and code in (0, 1), shown.err
