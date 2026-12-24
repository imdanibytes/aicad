"""Catalogue misses that lead somewhere (probe FINDINGS quick fix 8): 31 catalogue lookups missed across the probes,
and every miss printed the template for a bolt of your own whatever was asked.

- `aicad catalog` alone lists the kinds, each with its count and a query to try (four runs hit its usage error).
- A kind's name as the catalogue prints it (`drag_chain`, `ball_screw`, `end_support`) finds that kind, as its
  spaced form does.
- A miss lists the nearest kinds and names, with their own-part lines, never the generic Bolt template; a common ask
  aicad has no part for (a KW12 microswitch, a hot end, a shaft collar, a tube, a D rod) says "not in the catalogue
  yet" and how to write your own.
- `aicad card nema` lists the cards `nema` names instead of suggesting the name it refused; a keyword of one card
  is that card."""
import json
from collections import Counter

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.library.catalogue_search import all_items, lookup
from aicad.library.lookup_kinds import KIND_QUERIES, KINDS as KIT_KINDS, kinds, nearest, not_yet, query_of
from aicad.cli import main
from aicad.replies import catalog_text

KINDS = Counter(item.kind for item in all_items())


def _run(capsys, *args) -> tuple[int, str, str]:
    code = main(list(args))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


# --- aicad catalog alone ----------------------------------------------------------------------------------------------

def test_the_catalogue_alone_lists_every_kind_with_its_count_and_a_query(capsys):
    code, out, err = _run(capsys, "catalog")
    assert code == 0 and not err
    lines = out.splitlines()
    assert lines[0] == (f"aicad catalog: {sum(KINDS.values())} items of {len(KINDS)} kinds; aicad catalog QUERY looks "
                        "one up by a size, a name or a kind (M3, 608, drag chain)")
    for kind, count in KINDS.items():
        [row] = [line for line in lines if line.split()[:1] == [kind]] or [None]
        assert row is not None, kind
        assert row.split()[1] == str(count) and f"aicad catalog {query_of(kind)}" in row, row
    assert max(len(line) for line in lines) <= 200


@pytest.mark.parametrize("kind", sorted(KINDS))
def test_each_kinds_query_finds_that_kind(kind):
    assert kind in KIND_QUERIES or kind in KIT_KINDS, (f"add a query to try for {kind} to aicad.library.lookup_kinds."
                                                        "KIND_QUERIES (a core kind) or its kit's Kit(kinds=...)")
    assert kind in {item.kind for item in lookup(query_of(kind))}


def test_the_kinds_json(capsys):
    code, out, _ = _run(capsys, "catalog", "--json")
    reply = json.loads(out)
    assert code == 0 and reply["query"] is None and reply["items"] == []
    assert [k["kind"] for k in reply["kinds"]] == list(KINDS)
    assert reply["kinds"] == kinds()


# --- kind names as printed --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("kind", sorted(k for k in KINDS if "_" in k))
def test_a_kind_as_printed_finds_that_kind(kind):
    found = lookup(kind)
    assert Counter(item.kind for item in found) == {kind: KINDS[kind]}, kind
    spaced = {id(item) for item in lookup(kind.replace("_", " "))}
    assert {id(item) for item in found} <= spaced


def test_a_kind_as_printed_with_a_size(capsys):
    assert [item.name for item in lookup("drag_chain r48")] == [i.name for i in lookup("drag chain r48")]
    assert lookup("drag_chain r48")


def test_several_words_still_match_as_one_query(capsys):
    code, out, _ = _run(capsys, "catalog", "drag", "chain")
    assert code == 0 and out.startswith("drag_chain IGUS_")


# --- misses -----------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("query, what", [
    ("hot end", "hot ends"), ("hotend", "hot ends"), ("collar", "shaft collars"), ("tube", "tubes"), ("d rod", "D-cut rods"),
    ("heated bed", "heated beds"),
])
def test_a_common_ask_aicad_lacks_says_not_yet_and_how_to_write_your_own(query, what, capsys):
    code, out, _ = _run(capsys, "catalog", *query.split())
    assert code == 0
    lines = out.splitlines()
    assert lines[0] == f"no catalog item matches '{query}'"
    assert lines[1].startswith("not in the catalogue yet: ") and what in lines[1], lines[1]
    assert lines[2].startswith("your own: ") and 'process = "none"' in out
    assert "your own: Bolt(" not in out


def test_a_miss_lists_the_nearest_names_and_their_kinds(capsys):
    code, out, _ = _run(capsys, "catalog", "sfu1206")
    assert code == 0
    assert "nearest names: SFU1204" in out
    assert "nearest kinds: ball_screw (4: aicad catalog sfu1204)" in out
    assert "your own: BallScrew(" in out and "your own: Bolt(" not in out


def test_a_typo_of_a_kind_names_the_kind(capsys):
    _, out, _ = _run(capsys, "catalog", "bering")
    assert "nearest kinds: bearing (22: aicad catalog 608)" in out


def test_a_bolt_size_aicad_lacks_lists_the_sizes_and_the_bolt_template(capsys):
    _, out, _ = _run(capsys, "catalog", "M7")
    assert "nearest kinds: bolt (" in out
    assert "your own: Bolt(" in out


def test_a_miss_near_nothing_lists_every_kind(capsys):
    _, out, _ = _run(capsys, "catalog", "zqxjv")
    lines = out.splitlines()
    assert lines[0] == "no catalog item matches 'zqxjv'"
    assert lines[1] == (f"nothing in the catalogue is near it; aicad catalog alone lists its {len(KINDS)} kinds with "
                        "a query to try each:")
    assert lines[2].startswith("  bolt (22), insert (4), ")  # hardware spec §5: and the six PT screws
    assert max(len(line) for line in lines) <= 200
    assert "your own: Bolt(" not in out


def test_the_miss_json_carries_the_nearest_and_not_yet(capsys):
    _, out, _ = _run(capsys, "catalog", "hot", "end", "--json")
    reply = json.loads(out)
    assert reply["items"] == [] and reply["not_yet"]["what"].startswith("printer parts")
    assert "nearest" in reply


@given(st.text(min_size=1, max_size=20))
def test_any_query_answers_without_raising(query):
    """Fuzz: lookup, nearest and not_yet take any text, and a miss's text never prints the bolt template unless a
    bolt is near."""
    found = lookup(query)
    if not found and query.strip():
        near = nearest(query)
        out = {"query": query, "items": [], "cards": [], "fits": None, "nearest": near, "not_yet": not_yet(query)}
        text = "\n".join(catalog_text(out))
        assert ("your own: Bolt(" in text) == any(k["kind"] in ("bolt", "insert") for k in near["kinds"])


# --- aicad card nema --------------------------------------------------------------------------------------------------

def test_card_nema_lists_the_cards_it_names_instead_of_suggesting_itself(capsys):
    code, out, err = _run(capsys, "card", "nema")
    assert code == 2 and not out
    assert "nema is a keyword of 2 cards: aicad card nema_motor (NEMA 17 and 23 stepper motor faces" in err
    assert " or aicad card nema_wd6 (US single-gang wall plates" in err
    assert "did you mean nema (" not in err


@pytest.mark.parametrize("keyword", ["stepper", "NEMA17", "nema 23"])
def test_a_keyword_of_one_card_is_that_card(keyword, capsys):
    code, out, _ = _run(capsys, "card", keyword)
    assert code == 0
    code2, card, _ = _run(capsys, "card", "nema_motor")
    assert out == card


def test_the_mcp_catalog_with_no_query_lists_the_kinds_as_the_cli_does(capsys):
    pytest.importorskip("mcp")
    import anyio

    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    client = WorkerClient(timeout=120)
    try:
        tools = AicadTools(client)
        result = anyio.run(lambda: tools.catalog())
        assert not result.is_error
        assert result.content[0].text == _run(capsys, "catalog")[1].rstrip("\n")
        miss = anyio.run(lambda: tools.catalog(query="hot end"))
        assert miss.content[0].text == _run(capsys, "catalog", "hot", "end")[1].rstrip("\n")
    finally:
        client.close()


# --- a kit's rows' rank (open core O5 T3: Kit(rank=)) -----------------------------------------------------------------

# each query's first names as aicad.parts listed them before the catalogue split (a6f1093): a kit's rows keep the place
# their rank gives them, a machine's parts before what wires it
RANKED = {
    "spindle": ["DC52_500W", "DC52_500W_48V", "VFD65_1500W", "VFD80_2200W", "MAKITA_RT0701C", "DEWALT_DWP611",
                "KRESS_800", "KIT_GOVERNOR_500W", "PWM_10_50V_40A"],
    "controller": ["arduino_uno", "eibotboard", "skr_mini_e3_v3", "mks_dlc32", "KIT_GOVERNOR_500W", "PWM_10_50V_40A"],
    "t8": ["T8", "LF218_T8A"],
    "fuse": ["LF218_T6A3", "LF218_T8A", "LF218_T10A"],
    "socket": ["USB_C", "KF301_508", "BLOCKMASTER_508"],
}


@pytest.mark.parametrize("query", sorted(RANKED))
def test_a_kits_rows_rank_where_its_rank_puts_them(query):
    names = [i.name for i in lookup(query)]
    assert names[:len(RANKED[query])] == RANKED[query], names


def test_the_wiring_and_devices_kits_rank_their_rows_as_wiring_and_a_bad_rank_is_refused():
    from aicad.kit import Kit, KitError, every_kit

    assert {k.name: k.rank for k in every_kit() if k.rows} == {"wiring": "wiring", "devices": "wiring", "mech": "parts", "cnc": "parts"}
    with pytest.raises(KitError, match="rank is where its rows rank in a search"):
        Kit(name="ranked", module="ranked", rows=("ranked:ITEMS",), rank="first")
