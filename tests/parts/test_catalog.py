"""The catalog finds the bought-in parts (D1 Task 1, spec §1, §9 criterion 3), says how to place each and where its
numbers come from, and prints a "your own:" line for every kind."""
import pytest

from aicad.catalog import lookup
from aicad.cli import main
from aicad.process import MATERIALS


@pytest.mark.parametrize("query, name", [("lm8uu", "LM8UU"), ("LM8UU", "LM8UU"), ("t8", "T8"), ("tr8", "Tr8x2"),
                                         ("lead screw", "Tr8x2"), ("rod", "ROD8"), ("coupler", "COUPLER_5X8"),
                                         ("608", "608"), ("mgn12", "MGN12C"), ("flange", "T8"), ("nema 17", "NEMA17"),
                                         ("sk8", "SK8"), ("sc8uu", "SC8UU"), ("kfl08", "KFL08"), ("hex key", "KEY2.5")])
def test_the_probes_queries_find_the_part(query, name):
    assert name in [item.name for item in lookup(query)], [item.name for item in lookup(query)]


def test_aicad_catalog_lm8uu_says_how_to_place_it(capsys):
    """Spec §9.3: `aicad catalog lm8uu` finds the part."""
    assert main(["catalog", "lm8uu"]) == 0
    out = capsys.readouterr().out
    line = next(line for line in out.splitlines() if line.startswith("linear_bearing LM8UU"))
    assert "(from aicad.parts import LM8UU)" in line and 'place it: LinearBearing("LM8UU")' in line
    assert "od=15mm" in line and "groove_pitch=17.5mm" in line and "source MYT" in line
    assert 'your own: LinearBearingSpec(name="LMK8UU"' in out


def test_a_typical_part_says_so(capsys):
    assert main(["catalog", "t8"]) == 0
    line = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("flange_nut T8"))
    assert "typical values: check your part" in line


@pytest.mark.parametrize("query, kind", [("608", "bearing"), ("rod", "rod"), ("nema 17", "motor"),
                                         ("coupler", "coupler"), ("mgn12", "rail"), ("kfl08", "pillow_block")])
def test_every_kind_has_a_your_own_line(capsys, query, kind):
    assert main(["catalog", query]) == 0
    assert any(line.startswith("your own: ") for line in capsys.readouterr().out.splitlines()), kind


def test_brass_and_fr4_are_built_in():
    assert MATERIALS["brass"] == 8.5 and MATERIALS["fr4"] == 1.85 and MATERIALS["steel"] == 7.85


@pytest.mark.parametrize("query, names", [
    ("bearing", {"LM8UU", "608", "F608", "SC8UU", "KFL08", "KP08"}),
    ("lead", {"Tr8x2", "Tr8x8(P2)"}),
    ("lead screw", {"Tr8x2", "Tr8x8(P2)"}),
    ("lm8uu bearing", {"LM8UU"}),
    ("608 bearing", {"608", "F608"}),
    ("mgn12 rail", {"MGN12"}),
    ("nema 17 motor", {"NEMA17"}),
    ("hex key 2.5", {"KEY2.5"}),
    ("scs8uu", {"SC8UU"}),
    ("linear", {"LM8UU", "MGN12"}),
    ("t8 lead screw", {"T8"}),
])
def test_a_kind_word_with_a_size_finds_the_bought_in_part(query, names):
    found = {item.name for item in lookup(query)}
    assert names <= found, (query, sorted(found))


def test_whole_words_only_for_the_kind_so_screw_is_not_a_screwdriver():
    assert not {i.name for i in lookup("screw")} & {"PH1", "PH2"}
    assert {"PH1", "PH2"} <= {i.name for i in lookup("screwdriver")}


def test_a_catalog_line_says_the_screws_it_takes_and_typical_once(capsys):
    assert main(["catalog", "tr8"]) == 0
    out = capsys.readouterr().out
    line = next(line for line in out.splitlines() if line.startswith("lead_screw Tr8x8(P2)"))
    assert "starts=4" in line and "lead=8mm" in line and line.count("check your part") == 1, line
    assert main(["catalog", "nema 17"]) == 0
    assert "screw=M3" in next(line for line in capsys.readouterr().out.splitlines() if line.startswith("motor NEMA17"))
    assert main(["catalog", "coupler"]) == 0
    lines = {line.split()[1]: line for line in capsys.readouterr().out.splitlines() if line.startswith("coupler ")}
    assert "set_screw=M3" in lines["COUPLER_5X8"] and "set_screw=M4" in lines["COUPLER_6_35X8"]
