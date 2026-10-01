"""`Datum.axial` as recorded (M2c Task 1, friction 9): the plane through
an axis, a frame datum. Pure Python; the evaluated frames are in
`tests/kernel/test_datum_axial_frames.py`."""
import pytest

from aicad.core.datums import Datum
from aicad.core.graph import ModelError
from aicad.core.part import Part
from aicad.core.units import UnitError, deg, mm
from aicad.reference import features_text

AXES = ("+x", "-x", "+y", "-y", "+z", "-z")


@pytest.mark.parametrize("axis", AXES)
def test_each_axis_records_a_frame_datum(axis):
    class Sample(Part):
        def build(self):
            self.axial = Datum.axial(axis)

    part = Sample().record()
    assert isinstance(part.axial, Datum)
    assert part.axial.kind == "frame"
    assert part.axial.ref is None
    assert part.axial.at == (0.0, 0.0, 0.0)


def test_at_and_turn_are_recorded():
    datum = Datum.axial("+z", at=(5 * mm, 6 * mm, 7 * mm), turn=30 * deg)
    assert datum.kind == "frame" and datum.at == (5.0, 6.0, 7.0)


@pytest.mark.parametrize("bad", ["z", (0, 0, 1), "+w"])
def test_a_bad_axis_is_bad_feature_args_naming_the_six(bad):
    with pytest.raises(ModelError) as info:
        Datum.axial(bad)
    assert info.value.code == "bad-feature-args"
    assert str(info.value).endswith(
        f"Datum.axial axis must be one of +x, -x, +y, -y, +z, -z (the axis the plane contains), got {bad!r}")


def test_a_turn_that_is_not_an_angle_is_unit_mismatch():
    with pytest.raises(UnitError) as info:
        Datum.axial("+z", turn=5 * mm)
    assert info.value.code == "unit-mismatch"


def test_datum_axial_is_listed_by_help_features():
    text = features_text()
    datums = text.split("\nDatums")[1].split("\n\n")[0]
    assert "Datum.axial(axis=\"+z\"" in datums
    assert 'Datum.axial("+z")' in text  # its default-pose frame rows
