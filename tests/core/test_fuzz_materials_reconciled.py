"""Roadmap 4.0, the materials reconciliation: one ultimate strength per metal, the core's `ultimate_strength`, read by
every kit that needs one (the fluid kit's fatigue Sut, the sheet kit's bend force, `mech.stands`' f_u, the weld kit's
parent S-N line), each paired with the yield the core gives; an elastomer read by its family."""
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import materials as registry
from aicad.kits.mech.stands import _ultimate
from aicad.kits.mould.mould_rules import elastomer
from aicad.kits.sheet.sheet_rules import uts
from aicad.kits.weld import weld_frame
from aicad.structure import fatigue

METALS = ("steel", "steel_4130", "steel_s355", "stainless_316", "aluminium_6061", "brass", "aluminium_a356")


def test_the_settled_values_and_their_sources():
    got = {m: registry.value(m, "ultimate_strength").number for m in METALS}
    assert got == {"steel": 400, "steel_4130": 670, "steel_s355": 490, "stainless_316": 515, "aluminium_6061": 310,
                   "brass": 330, "aluminium_a356": 230}
    assert "A36" in registry.value("steel", "ultimate_strength").source.title
    assert "A240" in registry.value("stainless_316", "ultimate_strength").source.title


@settings(max_examples=20)
@given(st.sampled_from(METALS))
def test_every_kit_reads_the_one_value(metal):
    ultimate = registry.value(metal, "ultimate_strength").number
    yield_ = registry.value(metal, "yield_strength").number
    assert yield_ < ultimate  # a pair: the yield under the ultimate
    assert uts(metal) == ultimate
    assert _ultimate(metal) == ultimate
    if (figures := fatigue.metal(metal)) is not None:
        assert figures.ultimate == ultimate
        assert figures.endurance < ultimate  # Se' under Sut
    if metal in weld_frame.TENSILE:
        parent, _ = weld_frame._allowable(metal, 1e6, False)
        assert parent < 2 * ultimate


def test_no_kit_keeps_its_own_copy():
    import aicad.kits.mech.catalogue.drive_data as drive_data
    import aicad.kits.mech.stands as stands

    assert not hasattr(stands, "F_U") and not hasattr(drive_data, "E_STEEL")
    assert set(__import__("aicad.kits.sheet.sheet_rules", fromlist=["UTS"]).UTS) == {"aluminium_5052"}


@settings(max_examples=20)
@given(st.sampled_from(registry.names()))
def test_an_elastomer_is_read_by_its_family(name):
    assert elastomer(name) == any(registry.material(m).family == "elastomer" for m in registry.chain(name))


def test_nbr_is_an_elastomer():
    assert elastomer("nbr") and elastomer("rubber") and not elastomer("abs") and not elastomer(None)
