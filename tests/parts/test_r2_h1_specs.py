"""R2 fix H1 (the R2 after-probe's stuck point #4): a `BallScrewSpec` value with no source. The after-probe replaced
the SFU1204's `play` with a bare `0*mm` (a preloaded nut) and `drives(motor)` failed in the kernel with "'Quantity'
object has no attribute 'source'"; R2 reads `play` for the tip's play line. Now the spec refuses it at its line
(`bad-card`, naming `sourced(...)`), and a spec of your own with `source=` gives each plain value that source,
labelled typical, so nothing that reads a value's source meets a bare quantity."""
import dataclasses

import pytest

from aicad import mm
from aicad.cards._core import CardError, Source, Sourced, sourced
from aicad.kits.mech.catalogue.screw_data import SFU1204, BallScrewSpec


def test_a_bare_play_on_a_replaced_spec_is_a_bad_card_naming_sourced():
    with pytest.raises(CardError) as info:
        dataclasses.replace(SFU1204, play=0 * mm)
    err = info.value
    assert err.code == "bad-card" and err.source and "test_r2_h1_specs.py" in err.source, (err.code, err.source)
    assert "SFU1204" in err.message and "play" in err.message and "0mm" in err.message, err.message
    assert "sourced(0*mm, Source(" in err.message and "source=" in err.message, err.message


def test_a_sourced_play_is_taken_as_given():
    mine = Source("assumed: a preloaded (double) nut", "its listing", "typical")
    spec = dataclasses.replace(SFU1204, play=sourced(0 * mm, mine))
    assert spec.play.value == 0 and spec.play.source is mine


def test_a_spec_of_your_own_gives_its_plain_values_its_source():
    """The catalog's "your own" template: plain values and source="your screw's drawing"."""
    spec = BallScrewSpec(name="MY1204", d=12 * mm, lead=4 * mm, ball=2.5 * mm, pitch_d=12.25 * mm, root=9.7 * mm,
                         ca=SFU1204.ca, c0a=SFU1204.c0a, ca_alt=SFU1204.ca_alt, c0a_alt=SFU1204.c0a_alt,
                         nut_k=SFU1204.nut_k, play=0.05 * mm, lead_error=0.05 * mm, shaft_mass=SFU1204.shaft_mass,
                         nut="SFU1204", fixed="BK10", floating="BF10", source="your screw's drawing")
    assert isinstance(spec.play, Sourced) and spec.play.source.title == "your screw's drawing"
    assert spec.play.typical and spec.play == 0.05 * mm and spec.d == 12 * mm
    assert spec.ca is SFU1204.ca  # a sourced value keeps its own source
    assert dataclasses.replace(SFU1204, journal=36 * mm).journal == 36 * mm  # a setting, not a value: ball_screw(journal=)
