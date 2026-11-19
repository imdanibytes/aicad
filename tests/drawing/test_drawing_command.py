"""M9 Task 6 (spec §6): `aicad drawing` on the F1 kit (a drawing per made row, or one part with a section and a
detail), the `drawing` action's refusals, the `--section` and `--detail` forms, the MCP tool's schema and a call, and
`aicad help drawing` with its resource."""
import base64
import json
import shutil
from pathlib import Path

import anyio
import pytest

from aicad.actions import ACTIONS, run, validate
from aicad.cli import main
from aicad.drawing.decl import detail_of, parse_detail, parse_section, section_of
from aicad.errors import AicadError
from aicad.project import build_file

KIT = Path(__file__).parents[1] / "fixtures" / "f1_kit"
PNG = b"\x89PNG\r\n\x1a\n"


@pytest.fixture
def kit(tmp_path, monkeypatch):
    root = Path(shutil.copytree(KIT, tmp_path / "kit"))
    monkeypatch.chdir(root)
    return root


def test_the_cli_draws_every_made_part(kit, capsys):
    assert main(["drawing", "parts/kit.py"]) == 0
    out = capsys.readouterr().out.splitlines()
    folder = kit / "out" / "drawings"
    assert sorted(p.name for p in folder.iterdir()) == sorted(
        f"{stem}.{ext}" for stem in ("P01-plate", "P02-bracket", "P03-cap") for ext in ("svg", "pdf", "png"))
    heads = [line for line in out if not line.startswith("  ")]
    assert [h.split("  ")[0] for h in heads] == ["P01 plate", "P02 bracket", "P03 cap"]
    assert heads[0].endswith(str(folder / "P01-plate.svg"))
    assert f"  {folder / 'P01-plate.pdf'}" in out and f"  {folder / 'P01-plate.png'}" in out
    assert (folder / "P01-plate.png").read_bytes().startswith(PNG)
    assert (folder / "P01-plate.pdf").read_bytes().startswith(b"%PDF-1.4")


def test_the_cli_draws_one_part_with_a_section_and_a_detail(kit, capsys, tmp_path):
    from pypdf import PdfReader

    out_dir = tmp_path / "elsewhere"
    argv = ["drawing", "parts/kit.py", "--part", "plate", "--section", "A:x=30:top", "--detail", "B:30,40:10:5",
            "--format", "pdf,png", "--out", str(out_dir), "--json"]
    assert main(argv) == 0
    reply = json.loads(capsys.readouterr().out)
    (d,) = reply["drawings"]
    assert d["id"] == "P01" and d["part"] == "kit.plate" and d["number"] == "kit-P01" and "png" not in d
    assert d["files"] == [str(out_dir / "drawings" / "P01-plate.pdf"), str(out_dir / "drawings" / "P01-plate.png")]
    first = [Path(f).read_bytes() for f in d["files"]]
    text = PdfReader(d["files"][0]).pages[0].extract_text()
    assert "A–A" in text and "B (5:1)" in text and "kit-P01" in text
    assert PdfReader(d["files"][0]).metadata.title == "kit-P01 plate"
    assert main(argv) == 0  # byte-identical twice
    capsys.readouterr()
    assert [Path(f).read_bytes() for f in d["files"]] == first


def test_the_cli_refuses_a_malformed_section(kit, capsys):
    with pytest.raises(SystemExit) as e:
        main(["drawing", "parts/kit.py", "--part", "plate", "--section", "A:w=30"])
    assert e.value.code == 2 and "LABEL:PLANE=AT[:VIEW]" in capsys.readouterr().err


@pytest.fixture(scope="module")
def built():
    return build_file("parts/kit.py", root=KIT, checks=False)


def _act(result, **params):
    request = {"target": "parts/kit.py", **params}
    return run(ACTIONS["drawing"], result, validate("drawing", ACTIONS["drawing"], request))


@pytest.mark.parametrize("part, what", [("rail", "not a made part"), ("kit", "not a made part"),
                                        ("nothing", "no part of this model")])
def test_the_action_refuses_a_part_that_is_not_made(built, tmp_path, part, what):
    out = _act(built, part=part, out_dir=str(tmp_path))
    assert out["error"]["code"] == "bad-drawing-args" and what in out["error"]["message"]
    assert "the made parts: P01 kit.plate, P02 kit.bracket, P03 kit.cap" in out["error"]["message"]
    assert not (tmp_path / "drawings").exists()


@pytest.mark.parametrize("params, words", [
    ({"sections": [{"label": "A", "plane": "x", "at": 30}]}, "sections and details are of one part"),
    ({"part": "plate", "sections": [{"label": "A", "plane": "w", "at": 30}]}, "a section is"),
    ({"part": "plate", "details": [{"label": "B", "around": [1], "radius": 2, "scale": 5}]}, "a detail is"),
    ({"part": "plate", "formats": ["jpg"]}, "formats are svg, pdf, png, dxf"),
    ({"part": "plate", "scale": "1:3"}, "ISO 5455"),
])
def test_the_action_refuses_bad_arguments(built, tmp_path, params, words):
    out = _act(built, out_dir=str(tmp_path), **params)
    assert out["error"]["code"] == "bad-drawing-args" and words in out["error"]["message"], out


def test_the_action_returns_the_first_png(built, tmp_path):
    out = _act(built, part="cap", out_dir=str(tmp_path), formats=["png"], width=400)
    (d,) = out["drawings"]
    data = base64.b64decode(d["png"])
    assert data.startswith(PNG) and data == (tmp_path / "drawings" / "P03-cap.png").read_bytes()


def test_the_section_and_detail_forms():
    assert parse_section("A:x=80") == {"label": "A", "plane": "x", "at": 80.0}
    assert parse_section("B:Y=12.5mm:top") == {"label": "B", "plane": "y", "at": 12.5, "view": "top"}
    for bad in ("A", "A:x", "A:x=", "A:w=3", ":x=3", "A:x=3:top:more", "A:x=ten"):
        assert parse_section(bad) is None, bad
    assert parse_detail("B:30,40:8:5") == {"label": "B", "around": [30.0, 40.0], "radius": 8.0, "scale": 5.0}
    assert parse_detail("C:-1,2.5:3mm:2:front")["view"] == "front"
    for bad in ("B:30:8:5", "B:30,40:8", "B:a,b:8:5", "B:30,40:8:5:top:x"):
        assert parse_detail(bad) is None, bad
    s = section_of(parse_section("A:y=40:top"))
    assert (s.label, s.plane, s.at, s.view) == ("A", "y", 40.0, "top")
    d = detail_of(parse_detail("B:30,40:8:5"))
    assert (d.around, d.radius, d.scale, d.view) == ((30.0, 40.0), 8.0, 5.0, "top")
    with pytest.raises(AicadError) as e:
        section_of({"label": "A", "plane": "x", "at": True})
    assert e.value.code == "bad-drawing-args"


# --- MCP and help --------------------------------------------------------------------------------------------------


def test_the_mcp_tool_schema_and_a_call(kit):
    pytest.importorskip("mcp")
    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools, create_server

    listed = {t.name: t for t in anyio.run(create_server(AicadTools(WorkerClient())).list_tools)}
    schema = listed["drawing"].input_schema["properties"]
    assert {"file", "part", "sheet", "scale", "views", "sections", "details", "formats", "width", "out",
            "checks"} <= set(schema)
    assert not listed["drawing"].annotations.read_only_hint
    client = WorkerClient(timeout=120)
    try:
        tools = AicadTools(client)
        result = anyio.run(lambda: tools.drawing(file="parts/kit.py", part="plate", sections=["A:x=30:top"]))
        assert not result.is_error, result.content[0].text
        (image,) = [c for c in result.content if c.type == "image"]
        data = base64.b64decode(image.data)
        assert data == (kit / "out" / "drawings" / "P01-plate.png").read_bytes()
        assert result.content[0].text.startswith("P01 plate  A")
        assert result.structured_content["drawings"][0]["files"][0].endswith("P01-plate.svg")
        bad = anyio.run(lambda: tools.drawing(file="parts/kit.py", part="rail"))
        assert bad.is_error and "bad-drawing-args" in bad.content[0].text
        bad = anyio.run(lambda: tools.drawing(file="parts/kit.py", sections=["A:q"]))
        assert bad.is_error and "LABEL:PLANE=AT" in bad.content[0].text
    finally:
        client.close()


def test_help_drawing_and_its_resource(capsys):
    from aicad.drawing.help import drawing_text
    from aicad.drawing.sheet import SCALES
    from aicad.drawing.kernel.drawing_views import HEAVY

    assert main(["help", "drawing"]) == 0
    assert capsys.readouterr().out == drawing_text() + "\n"
    text = drawing_text()
    assert f"over {HEAVY} faces" in text and all(f"{a}:{b}" in text for a, b in SCALES)
    assert "--section LABEL:PLANE=AT[:VIEW]" in text and "--assembly [PATH]" in text and "drawing-tolerance" in text
    assert "  m           ±0.1      ±0.1      ±0.2      ±0.3" in text  # ISO 2768-1's class m, from the catalog
    pytest.importorskip("mcp")
    from aicad.mcp_server import DRAWING_URI, INSTRUCTIONS, create_server

    [served] = list(anyio.run(create_server().read_resource, DRAWING_URI))
    assert served.content == text and DRAWING_URI in INSTRUCTIONS


def test_each_drawing_names_its_part_to_the_progress_hook(built, tmp_path):
    from aicad.client import _activity
    from aicad.core.part import on_stage

    seen = []
    token = on_stage.set(lambda stage, part: seen.append((stage, part.path)))
    try:
        _act(built, out_dir=str(tmp_path), formats=["svg"])
    finally:
        on_stage.reset(token)
    assert [s for s in seen if s[0] == "drawing"] == [("drawing", p) for p in ("kit.plate", "kit.bracket", "kit.cap")]
    assert _activity({"stage": "drawing", "part": "kit.cap"}, "parts/kit.py") == ("drawing", "drawing kit.cap")
