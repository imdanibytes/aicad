"""Finding cards (M2e Task 4): `aicad card` prints the index, `aicad card NAME` a card (its specs, values with their
sources, roles, rules and conventions), `--json` the same as data; the MCP resources `aicad://cards` and
`aicad://cards/{name}` serve the same text; `aicad catalog QUERY` names the cards whose keywords match."""
import json

import pytest

from aicad.cli import main
from aicad.replies import card_index_text, card_text

INDEX = """aicad cards: aicad card NAME prints one (MCP: aicad://cards/NAME)

toy  Toy plates  keywords: TOY, TOY 100, TP, plate"""

CARD = """toy: Toy plates
A toy standard for aicad's tests: a square hole pattern on a pad.
keywords: TOY, TOY 100, TP, plate
module: aicad.cards.toy (from aicad.cards import toy)

spec Plate(size: int = 100) -> PlateSpec
  The TOY plate of `size` (75 or 100): its pattern pitch and pad limit.
  follow: self.follows(toy.Plate(...), pad=<face>, holes=<pattern>, body=<part, optional>)
  example toy T 100
    pitch = 100mm  (Toy standard, figure 2, the pattern)
    pad_max = 115mm  (Toy standard, table 1, the pad)
  example toy T 75
    pitch = 75mm  (Toy standard, figure 2, the pattern)
    pad_max = 90mm  (Toy standard, table 1, the pad)
  roles:
    pad  face  the face the pattern sits on
    holes  pattern  the four mounting holes
    body  part  the part as a whole (optional)
  rules:
    pad-size: the pad is at most its limit wide  (Toy standard, table 1, the pad)
  conventions:
    stops: a stop at each end of the pad  (Toyco plate drawing, sheet 1)
    face-down: the pad prints face down  (Toyco plate drawing, sheet 1)"""


def cli(capsys, *argv) -> tuple[int, str, str]:
    code = main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_aicad_card_lists_the_cards(toy, capsys):
    code, out, err = cli(capsys, "card")
    assert code == 0 and err == ""
    assert out == INDEX + "\n"
    assert card_index_text() == INDEX


def test_aicad_card_name_prints_values_with_sources_roles_rules_and_conventions(toy, capsys):
    code, out, err = cli(capsys, "card", "toy")
    assert code == 0 and err == ""
    assert out == CARD + "\n"


def test_aicad_card_json_is_structured(toy, capsys):
    code, out, _ = cli(capsys, "card", "--json")
    assert code == 0
    assert json.loads(out) == {"schema": 1, "cards": [{
        "name": "toy", "title": "Toy plates", "keywords": ["TOY", "TOY 100", "TP", "plate"],
        "summary": "A toy standard for aicad's tests: a square hole pattern on a pad."}]}
    code, out, _ = cli(capsys, "card", "toy", "--json")
    assert code == 0
    card = json.loads(out)["card"]
    assert (card["name"], card["module"], card["keywords"]) == ("toy", "aicad.cards.toy",
                                                                 ["TOY", "TOY 100", "TP", "plate"])
    [spec] = card["specs"]
    assert spec["name"] == "Plate" and spec["signature"] == "Plate(size: int = 100) -> PlateSpec"
    assert [e["spec"] for e in spec["examples"]] == ["toy T 100", "toy T 75"]
    assert spec["examples"][0]["values"][1] == {
        "name": "pad_max", "value": {"value": 115.0, "unit": "mm"}, "source": "Toy standard, table 1, the pad",
        "kind": "standard", "typical": False, "tolerance": None}
    assert spec["roles"][2] == {"name": "body", "kind": "part", "doc": "the part as a whole", "optional": True}
    assert spec["rules"] == [{"id": "pad-size", "text": "the pad is at most its limit wide",
                              "source": "Toy standard, table 1, the pad", "needs": ["pad"]}]
    assert [c["id"] for c in spec["conventions"]] == ["stops", "face-down"]
    assert spec["conventions"][0]["source"] == "Toyco plate drawing, sheet 1"


def test_an_unknown_card_exits_2_naming_close_matches(toy, capsys):
    code, out, err = cli(capsys, "card", "tyo")
    assert code == 2 and out == ""
    assert "no card named 'tyo'; did you mean toy?" in err
    code, out, err = cli(capsys, "card", "tyo", "--json")
    assert code == 2
    assert json.loads(out)["error"]["code"] == "unknown-card"


def test_with_no_cards_the_index_says_so(capsys, monkeypatch):
    import aicad.cards._core as core

    monkeypatch.setattr(core, "CARD_MODULES", ())
    monkeypatch.setattr(core, "CARDS", {})
    code, out, _ = cli(capsys, "card")
    assert code == 0 and out.splitlines()[-1] == "no cards yet"


def test_aicad_catalog_names_the_matching_cards(toy, capsys):
    code, out, _ = cli(capsys, "catalog", "toy")
    assert code == 0
    assert out.splitlines()[-1] == "cards: toy (aicad card toy)"
    code, out, _ = cli(capsys, "catalog", "toy", "--json")
    assert json.loads(out)["cards"] == [{"name": "toy", "title": "Toy plates"}]
    code, out, _ = cli(capsys, "catalog", "M3", "--json")
    assert json.loads(out)["cards"] == []
    code, out, _ = cli(capsys, "catalog", "M3")
    assert "cards:" not in out


def test_the_card_command_is_traced_with_the_card_name(toy, capsys, monkeypatch, tmp_path):
    path = tmp_path / "trace.jsonl"
    monkeypatch.setenv("AICAD_TRACE", str(path))
    cli(capsys, "card", "toy")
    cli(capsys, "card")
    records = [json.loads(line) for line in path.read_text().splitlines()]
    assert [(r["command"], r["target"], r["exit"]) for r in records] == [("card", "toy", 0), ("card", "", 0)]


# --- MCP ---------------------------------------------------------------------------------------------------------


@pytest.fixture
def server():
    pytest.importorskip("mcp")
    from aicad.mcp_server import create_server

    return create_server()


def read(server, uri: str):
    import anyio

    [content] = list(anyio.run(server.read_resource, uri))
    return content


def test_the_mcp_resources_serve_the_cli_text(toy, server, capsys):
    import anyio

    from aicad.cards import get_card
    from aicad.mcp_server import CARD_TEMPLATE, CARDS_URI

    assert (CARDS_URI, CARD_TEMPLATE) == ("aicad://cards", "aicad://cards/{name}")
    for argv, uri in ((["card"], CARDS_URI), (["card", "toy"], "aicad://cards/toy")):
        code, out, _ = cli(capsys, *argv)
        assert code == 0 and out == read(server, uri).content + "\n", argv
    assert read(server, "aicad://cards/toy").content == card_text(get_card("toy"))
    assert read(server, CARDS_URI).mime_type == "text/plain"
    assert read(server, "aicad://cards/toy").mime_type == "text/markdown"
    resources = {str(r.uri): r for r in anyio.run(server.list_resources)}
    assert "aicad card" in resources[CARDS_URI].description
    templates = {t.uri_template: t for t in anyio.run(server.list_resource_templates)}
    assert templates[CARD_TEMPLATE].mime_type == "text/markdown"


def test_an_unknown_card_resource_is_not_found_naming_close_matches(toy, server):
    import anyio
    from mcp.server.mcpserver.exceptions import ResourceNotFoundError

    with pytest.raises(ResourceNotFoundError) as info:
        anyio.run(server.read_resource, "aicad://cards/tyo")
    assert "did you mean toy?" in str(info.value)


def test_the_instructions_name_the_card_resources():
    pytest.importorskip("mcp")
    from aicad.mcp_server import INSTRUCTIONS

    text = " ".join(INSTRUCTIONS.split())
    assert "aicad://cards" in text and "aicad://cards/NAME" in text and "self.follows(" in text
