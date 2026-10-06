"""Finding cards (M2e Task 4): `aicad card` prints the index, `aicad card NAME` a card (its specs, their helpers,
values with their sources, roles, rules and conventions), `--json` the same as data; the MCP resources
`aicad://cards` and `aicad://cards/{name}` serve the same text; `aicad catalog QUERY` names the cards whose keywords
match."""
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
  helpers:
    size: int
    screw: str
    corners(inset: float = 0.0) -> list[tuple[Quantity, Quantity]]  The four holes' centres about the pad's middle, for `Holes(at=)`.
    count: int  How many holes the pattern has.
    half_pitch: Sourced  Half the pitch, a Sourced value of its own.
    limit: Sourced (= pad_max)  The pad's limit, `pad_max` by another name.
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
    face-down: the pad prints face down  (Toyco plate drawing, sheet 1)

spec Rail(length: int = 200) -> RailSpec
  The TOY rail of `length`.
  follow: self.follows(toy.Rail(...), rail=<part>)
  helpers:
    cut_length(kerf: float = 0.0) -> Quantity  The length to cut, `kerf` mm over the rail's.
  example toy R 200
    length = 200mm  (Toyco plate drawing, sheet 1)
  roles:
    rail  part  the rail the plates hang on
  conventions:
    deburr: the rail's cut ends are deburred  (Toyco plate drawing, sheet 1)"""


CUT_LENGTH = {"name": "cut_length", "signature": "cut_length(kerf: float = 0.0) -> Quantity",
              "doc": "The length to cut, `kerf` mm over the rail's."}


@pytest.fixture
def toy_only(toy, monkeypatch):
    """The toy card alone in the index: the real cards (`aicad.cards.vesa`, ...) are left out, so the index's text
    is the toy's whatever cards exist."""
    import aicad.cards._core as core

    monkeypatch.setattr(core, "CARD_MODULES", ("toy",))
    monkeypatch.setattr(core, "CARDS", {"toy": core.CARDS["toy"]})
    return toy


def cli(capsys, *argv) -> tuple[int, str, str]:
    code = main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_aicad_card_lists_the_cards(toy_only, capsys):
    code, out, err = cli(capsys, "card")
    assert code == 0 and err == ""
    assert out == INDEX + "\n"
    assert card_index_text() == INDEX


def test_aicad_card_name_prints_values_with_sources_roles_rules_and_conventions(toy, capsys):
    code, out, err = cli(capsys, "card", "toy")
    assert code == 0 and err == ""
    assert out == CARD + "\n"


def test_aicad_card_json_is_structured(toy_only, capsys):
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
    spec, rail = card["specs"]
    assert spec["name"] == "Plate" and spec["signature"] == "Plate(size: int = 100) -> PlateSpec"
    assert [e["spec"] for e in spec["examples"]] == ["toy T 100", "toy T 75"]
    assert spec["examples"][0]["values"][1] == {
        "name": "pad_max", "value": {"value": 115.0, "unit": "mm"}, "source": "Toy standard, table 1, the pad",
        "kind": "standard", "typical": False, "tolerance": None}
    assert spec["roles"][2] == {"name": "body", "kind": "part", "kinds": ["part"], "doc": "the part as a whole",
                                "optional": True}
    assert spec["rules"] == [{"id": "pad-size", "text": "the pad is at most its limit wide",
                              "source": "Toy standard, table 1, the pad", "needs": ["pad"]}]
    assert [c["id"] for c in spec["conventions"]] == ["stops", "face-down"]
    # the spec's helpers (M2e card gaps A1): no Sourced field (`pitch`, listed under the examples' values), no
    # `_hidden`, no `values()` or Spec machinery; a property giving a Sourced value is listed, naming the field it is
    # another name for (M2e final review: `MisD.pitch`, `spec.pad_max`)
    assert spec["helpers"] == [
        {"name": "size", "signature": "size: int", "doc": ""},
        {"name": "screw", "signature": "screw: str", "doc": ""},
        {"name": "corners", "signature": "corners(inset: float = 0.0) -> list[tuple[Quantity, Quantity]]",
         "doc": "The four holes' centres about the pad's middle, for `Holes(at=)`."},
        {"name": "count", "signature": "count: int", "doc": "How many holes the pattern has."},
        {"name": "half_pitch", "signature": "half_pitch: Sourced",
         "doc": "Half the pitch, a Sourced value of its own."},
        {"name": "limit", "signature": "limit: Sourced (= pad_max)",
         "doc": "The pad's limit, `pad_max` by another name."},
    ]
    assert spec["conventions"][0]["source"] == "Toyco plate drawing, sheet 1"
    assert rail == {
        "name": "Rail", "signature": "Rail(length: int = 200) -> RailSpec", "doc": "The TOY rail of `length`.",
        "follow": "self.follows(toy.Rail(...), rail=<part>)",
        "helpers": [CUT_LENGTH],
        "examples": [{"spec": "toy R 200", "values": [{
            "name": "length", "value": {"value": 200.0, "unit": "mm"}, "source": "Toyco plate drawing, sheet 1",
            "kind": "maker", "typical": False, "tolerance": None}]}],
        "roles": [{"name": "rail", "kind": "part", "kinds": ["part"], "doc": "the rail the plates hang on",
                   "optional": False}],
        "rules": [],
        "conventions": [{"id": "deburr", "text": "the rail's cut ends are deburred",
                         "source": "Toyco plate drawing, sheet 1"}],
    }


# --- examples sort under the constructor that makes them, or the card is refused ----------------------------------


def test_each_example_sorts_under_its_own_constructor(toy):
    from aicad.cards import get_card, spec_groups

    # EXAMPLES interleaves them: (Plate(100), Rail(200), Plate(75))
    groups = [(name, made.__name__, [str(e) for e in examples]) for name, _, made, examples in
              spec_groups(get_card("toy"))]
    assert groups == [("Plate", "PlateSpec", ["toy T 100", "toy T 75"]), ("Rail", "RailSpec", ["toy R 200"])]


def test_the_toy_card_passes_the_sources_meta_test(toy):
    from tests.test_cards_sources import check_constructors, check_helpers

    check_constructors("toy", toy)
    check_helpers("toy", toy)


def test_a_helper_without_a_docstring_fails_the_meta_test(toy, monkeypatch):
    from tests.test_cards_sources import check_helpers

    def outline(self, margin: float = 1.0):
        return margin

    monkeypatch.setattr(toy.PlateSpec, "outline", outline, raising=False)
    with pytest.raises(AssertionError, match="PlateSpec.outline"):
        check_helpers("toy", toy)
    monkeypatch.setattr(toy.PlateSpec, "outline", property(lambda self: 1), raising=False)
    with pytest.raises(AssertionError, match="PlateSpec.outline"):
        check_helpers("toy", toy)


def test_a_helper_inherited_from_a_base_spec_is_listed_once_under_each_constructor(toy, monkeypatch):
    from dataclasses import dataclass, replace

    from aicad.cards import CARDS, card_data, get_card

    @dataclass(frozen=True)
    class LongRail(toy.RailSpec):
        def ends(self) -> int:
            """How many ends the rail has."""
            return 2

    def Long(length: int = 900) -> LongRail:
        """A long TOY rail."""
        return LongRail(f"L {length}", length=toy.sourced(length * toy.mm, toy.TOY_MAKER))

    monkeypatch.setattr(toy, "Long", Long, raising=False)
    monkeypatch.setattr(toy, "EXAMPLES", (*toy.EXAMPLES, Long(900)))
    CARDS["toy"] = replace(get_card("toy"), specs=("Plate", "Rail", "Long"))  # the toy fixture restores the registry
    helpers = {s["name"]: s["helpers"] for s in card_data(get_card("toy"))["specs"]}
    assert helpers["Rail"] == [CUT_LENGTH]
    assert helpers["Long"] == [CUT_LENGTH, {"name": "ends", "signature": "ends() -> int",
                                            "doc": "How many ends the rail has."}]


@pytest.mark.parametrize("doc, first", [
    ("The holes. The rest.", "The holes."),
    ("Pads, e.g. VESA's. The rest.", "Pads, e.g. VESA's."),
    ("Pads, e.g. The display's own. The rest.", "Pads, e.g. The display's own."),
    ("The side, i.e. The display's, as Fig. A shows. The rest.", "The side, i.e. The display's, as Fig. A shows."),
    ("See fig. B of it.\n\nA second paragraph.", "See fig. B of it."),
    ("Wrapped over\n    two lines. Then more.", "Wrapped over two lines."),
    ("", ""),
])
def test_a_docstrings_first_sentence_never_ends_at_an_abbreviation(doc, first):
    from aicad.cards._describe import _summary

    def helper():
        pass

    helper.__doc__ = doc or None
    assert _summary(helper) == first


def test_spec_call_names_the_constructor_of_the_first_example(toy, monkeypatch):
    from aicad.cards import get_card, spec_call

    assert spec_call(get_card("toy")) == "toy.Plate(...)"
    monkeypatch.setattr(toy, "EXAMPLES", (toy.Rail(300), toy.Plate(100)))
    assert spec_call(get_card("toy")) == "toy.Rail(...)"
    monkeypatch.setattr(toy, "EXAMPLES", ())  # no example: the first constructor
    assert spec_call(get_card("toy")) == "toy.Plate(...)"


def bad_card(capsys, *names: str) -> str:
    """The `bad-card` message `aicad card toy` gives (exit 1), checked the same from `card_data` and `spec_call`."""
    from aicad.cards import CardError, card_data, get_card, spec_call

    for describe in (card_data, spec_call):
        with pytest.raises(CardError) as info:
            describe(get_card("toy"))
        assert info.value.code == "bad-card"
        for name in ("'toy'", *names):
            assert name in str(info.value), (describe.__name__, name)
    code, out, err = cli(capsys, "card", "toy")
    assert code == 1 and out == "" and "'toy'" in err
    return str(info.value)


def test_an_unannotated_constructor_is_a_bad_card(toy, monkeypatch, capsys):
    def Rail(length: int = 200):  # no return annotation: which Spec it makes is unknown
        return toy.RailSpec(f"R {length}", length=toy.sourced(length * toy.mm, toy.TOY_MAKER))

    monkeypatch.setattr(toy, "Rail", Rail)
    assert "annotate its return" in bad_card(capsys, "'Rail'")


def test_a_constructor_the_module_does_not_define_is_a_bad_card(toy, monkeypatch, capsys):
    monkeypatch.delattr(toy, "Rail")
    bad_card(capsys, "'Rail'")


def test_an_example_no_constructor_makes_is_a_bad_card(toy, monkeypatch, capsys):
    from dataclasses import dataclass
    from typing import ClassVar

    @dataclass(frozen=True)
    class Stray(toy.Spec):
        card: ClassVar[str] = "toy"

    monkeypatch.setattr(toy, "EXAMPLES", (*toy.EXAMPLES, Stray("S 1")))
    assert "Stray" in bad_card(capsys, "toy S 1")


def test_an_example_two_constructors_make_alike_is_a_bad_card(toy, monkeypatch, capsys):
    def Rail(length: int = 200) -> toy.PlateSpec:  # the same class as Plate: its examples cannot be told apart
        return toy.Plate(length)

    monkeypatch.setattr(toy, "Rail", Rail)
    monkeypatch.setattr(toy, "EXAMPLES", (toy.Plate(100),))
    assert "Plate and Rail" in bad_card(capsys, "toy T 100")


def test_a_subclass_example_sorts_under_the_most_derived_constructor(toy, monkeypatch):
    from dataclasses import dataclass, replace

    from aicad.cards import CARDS, get_card, spec_groups

    @dataclass(frozen=True)
    class LongRail(toy.RailSpec):
        pass

    def Long(length: int = 900) -> LongRail:
        """A long TOY rail."""
        return LongRail(f"L {length}", length=toy.sourced(length * toy.mm, toy.TOY_MAKER))

    monkeypatch.setattr(toy, "Long", Long, raising=False)
    monkeypatch.setattr(toy, "EXAMPLES", (toy.Rail(200), Long(900)))
    # (set by hand: the toy fixture clears the registry after the test)
    CARDS["toy"] = replace(get_card("toy"), specs=("Plate", "Rail", "Long"))
    groups = {name: [str(e) for e in examples] for name, _, _, examples in spec_groups(get_card("toy"))}
    assert groups == {"Plate": [], "Rail": ["toy R 200"], "Long": ["toy L 900"]}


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


def test_a_short_query_matches_whole_words_only(toy_only):
    from aicad.cards import find_cards

    assert [c.name for c in find_cards("tp")] == ["toy"]  # a keyword, whole
    assert find_cards("t") == [] and find_cards("oy") == []  # in "TOY", but no word of it
    assert [c.name for c in find_cards("toy 1")] == ["toy"]  # 3 characters and more: any part of a word


def test_a_bare_number_names_only_the_cards_that_have_it_as_a_word():
    from aicad.cards import find_cards

    # "6" is in "nema_wd6", "2x6", "M6" and "1/4-20 ... 3/8-16" too, but a word only of "WD 6" and "#6 screw"
    assert [c.name for c in find_cards("6")] == ["nema_wd6", "wood_screws"]
    assert [c.name for c in find_cards("#6")] == ["nema_wd6", "wood_screws"]


BROKEN = 'raise RuntimeError("a card module with a bug")\n'


def test_a_card_module_that_does_not_import_is_listed_as_broken_and_the_others_still_serve(more_cards, toy_only,
                                                                                            capsys):
    more_cards(broken=BROKEN)
    code, out, err = cli(capsys, "card")
    assert code == 0 and err == ""
    assert out.splitlines()[2:] == [
        "toy  Toy plates  keywords: TOY, TOY 100, TP, plate",
        "broken  broken: aicad.cards.broken does not load (RuntimeError: a card module with a bug)"]
    code, out, _ = cli(capsys, "card", "--json")
    assert code == 0 and json.loads(out)["broken"] == [
        {"name": "broken", "error": "RuntimeError: a card module with a bug"}]
    code, out, err = cli(capsys, "card", "broken")
    assert code == 1 and out == ""
    assert err == ("aicad card: card module aicad.cards.broken does not load: RuntimeError: a card module with a "
                   "bug\n")
    code, out, _ = cli(capsys, "card", "toy")
    assert code == 0 and out.startswith("toy: Toy plates\n")
    code, out, _ = cli(capsys, "catalog", "toy")
    assert code == 0 and out.splitlines()[-1] == "cards: toy (aicad card toy)"


def test_a_broken_card_module_leaves_the_mcp_resources_serving(more_cards, toy_only, server):
    from mcp.server.mcpserver.exceptions import ResourceError

    more_cards(broken=BROKEN)
    assert "broken: aicad.cards.broken does not load" in read(server, "aicad://cards").content
    assert read(server, "aicad://cards/toy").content.startswith("toy: Toy plates")
    import anyio

    with pytest.raises(ResourceError) as info:
        anyio.run(server.read_resource, "aicad://cards/broken")
    assert "does not load: RuntimeError" in str(info.value)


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
    # a card is indented plain text, as the CLI prints it: a Markdown renderer would join its lines
    assert read(server, "aicad://cards/toy").mime_type == "text/plain"
    resources = {str(r.uri): r for r in anyio.run(server.list_resources)}
    assert "aicad card" in resources[CARDS_URI].description
    templates = {t.uri_template: t for t in anyio.run(server.list_resource_templates)}
    assert templates[CARD_TEMPLATE].mime_type == "text/plain"
    assert "helpers" in templates[CARD_TEMPLATE].description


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
