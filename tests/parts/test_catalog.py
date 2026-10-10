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
