"""`air[part]`, the air round a part (#285): `thermal.network` writes the room's or an enclosure's, and `electrics_ok`
derates a supply and a contact in it, never in cooler air than its own `ambient=`."""
import pytest

from aicad import Assembly, Box, Datum, Part, Power, A, V, W, build, mm
from aicad.kits.wiring import cables_ok, electrics_ok
from aicad.kits import thermal
from aicad.kits.devices import PowerSupply
from aicad.kits.wiring import Cable


class Load(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.b = Box(40 * mm, 40 * mm, 20 * mm)
        self.at_ = Datum.frame(at=(-20 * mm, 0 * mm, 10 * mm), normal="-x")
        self.port("dc_in", self.at_, hardware="MW_BARRIER", power=Power.into(48 * V, amps=5 * A, source="test"))


class Rig(Assembly):
    """An LRS-350-48 (7.3A; x0.7 at 65°C, 5.1A) feeding 5A."""
    room = 65
    bay = None  # the flow through a box round the supply, m³/h

    def build(self):
        self.psu = PowerSupply("LRS-350-48")
        self.load = Load().at(400 * mm, 0 * mm, 0 * mm)
        self.w = Cable("CF9_4X05", ends=(self.psu.dc_out, self.load.dc_in))

    def checks(self):
        yield thermal.source(self.load, 1 * W)
        yield thermal.network(ambient=self.room, enclosure=() if self.bay is None else
                              thermal.enclosure(self.psu, flow=self.bay, name="bay"))
        yield from electrics_ok(self)
        yield from cables_ok(self)


def _lines(only=("thermal", "electrics_ok", "cables_ok"), **over) -> dict:
    return {c.name: c for c in build(type("Rig", (Rig,), over)(), only=list(only)).checks}


SUPPLY = "electrics_ok(supply, psu.dc_out)"


def test_a_supply_is_derated_in_the_air_the_network_has_round_it():
    alone = _lines(only=["electrics_ok"])[SUPPLY]
    assert alone.passed and "at 40C" in alone.message, alone.message
    hot = _lines()[SUPPLY]
    assert not hot.passed and "derated to 5.11A at 65°C" in hot.message, hot.message
    assert "as thermal.network on rig has it, over electrics_ok(ambient=40)" in hot.message
    assert next(i.value for i in hot.inputs if i.name == "ambient") == 65


def test_a_cool_room_never_rates_a_supply_over_its_own_ambient():
    cool = _lines(room=20)[SUPPLY]
    assert cool.passed and next(i.value for i in cool.inputs if i.name == "ambient") == 40, cool.message


def test_a_supply_in_a_box_is_derated_in_the_boxs_air():
    lines = _lines(room=30, bay=2.0)
    supply = lines[SUPPLY]
    [inside] = [i for i in lines["thermal.network"].inputs if i.name == "inside air bay"]
    top = float(inside.value.split(" to ")[1].rstrip(")"))
    used = next(i.value for i in supply.inputs if i.name == "ambient")
    assert top > 40 and used == pytest.approx(top, abs=0.11) and "its band's high end" in supply.message, supply.message
    windy = next(i.value for i in _lines(room=30, bay=500.0)[SUPPLY].inputs if i.name == "ambient")
    assert windy == 40


def test_the_rated_rule_reads_each_cable_at_its_solved_temperature():
    rated = next(c for n, c in _lines().items() if n.startswith("electrics_ok(rated"))
    assert "not rated: past Kollmorgen's table (60°C)" in rated.message, rated.message


def test_the_power_table_reads_the_air_the_check_used():
    from aicad.kits.wiring.kernel.harness import electrics_records

    result = build(Rig(), only=["thermal", "electrics_ok"])
    assert float(electrics_records(result)["psu.dc_out"]["ambient"].value) == 65
