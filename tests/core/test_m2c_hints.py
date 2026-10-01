"""M2c Task 1: the duplicate-name hint when a parameter holds the name
(friction 16) and the length x length hint (friction 11)."""
import pytest

from aicad import Box, Length, Part, mm
from aicad.core.part import DuplicateNameError
from aicad.core.units import UnitError, deg


def test_a_feature_named_like_a_parameter_gets_the_rename_hint():
    class Flange(Part):
        hub: Length = 24 * mm

        def build(self):
            self.hub = Box(10 * mm, 10 * mm, 10 * mm)

    with pytest.raises(DuplicateNameError) as info:
        Flange().record()
    message = str(info.value)
    assert info.value.code == "duplicate-name"
    assert "'hub' is already a parameter (hub: Length = 24mm)" in message
    assert "is already a parameter" in message
    assert "hub_diameter" in message and "hub_count" in message
    assert message.endswith(
        "parameters, features, datums and child parts share one namespace: name the parameter for what it holds "
        "(hub_diameter, hub_count) or the feature for what it is"
    )


def test_the_hint_shows_the_overridden_value():
    class Flange(Part):
        hub: Length = 24 * mm

        def build(self):
            self.hub = Box(10 * mm, 10 * mm, 10 * mm)

    with pytest.raises(DuplicateNameError, match=r"\(hub: Length = 30mm\)"):
        Flange(hub=30 * mm).record()


def test_a_length_times_a_length_gets_the_area_hint():
    with pytest.raises(UnitError) as info:
        (3 * mm) * (4 * mm)
    assert info.value.code == "unit-mismatch"
    assert str(info.value).endswith(
        "cannot multiply 3mm by 4mm (only by plain numbers): aicad has no area quantities yet; divide one length "
        "by another first, as in x * (x / r) / 2, which is a length"
    )


def test_other_products_keep_their_message():
    assert ((3 * mm) * 2).value == 6
    with pytest.raises(UnitError) as info:
        (3 * mm) * (2 * deg)
    assert str(info.value).endswith("cannot multiply 3mm by 2deg (only by plain numbers)")
    with pytest.raises(UnitError) as info:
        (2 * deg) * (3 * mm)
    assert str(info.value).endswith("cannot multiply 2deg by 3mm (only by plain numbers)")
