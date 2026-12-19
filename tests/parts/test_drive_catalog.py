"""The catalog finds the drive's parts (G2b Task 2, spec §1, §9.3) and says how to place each."""
import pytest

from aicad.library.catalogue_search import lookup
from aicad.cli import main
from aicad.materials import density


@pytest.mark.parametrize("query, name", [("gt2", "GT2_20T_6"), ("pulley", "GT2_20T_6"), ("idler", "GT2_IDLER_20T_6"),
                                         ("belt", "GT2_6"), ("servo", "SG90"), ("sg90", "SG90"), ("mg90s", "MG90S"),
                                         ("foot", "SJ5003"), ("bumper", "SJ5027"), ("board", "eibotboard"),
                                         ("arduino", "arduino_uno"), ("ebb", "eibotboard"), ("f695", "F695")])
def test_the_probes_queries_find_the_part(query, name):
    assert name in [item.name for item in lookup(query)], [item.name for item in lookup(query)]


def test_aicad_catalog_gt2_and_sg90(capsys):
    """Spec §9.3: `aicad catalog gt2` and `sg90` find the parts, with "place it:" lines."""
    assert main(["catalog", "gt2"]) == 0
    out = capsys.readouterr().out
    line = next(line for line in out.splitlines() if line.startswith("pulley GT2_20T_6"))
    assert "(from aicad.kits.mech import PULLEY_20T)" in line and "place it: Pulley(20, bore=5*mm, belt=6*mm)" in line
    assert "your own: Pulley(spec=PulleySpec(" in out
    assert main(["catalog", "sg90"]) == 0
    out = capsys.readouterr().out
    line = next(line for line in out.splitlines() if line.startswith("servo SG90"))
    assert 'place it: Servo("SG90")' in line and "hole_pitch=27.1mm" in line and "TowerPro" in line


def test_the_new_materials():
    assert density("gt2_belt") == 1.33 and density("rubber") == 1.10
