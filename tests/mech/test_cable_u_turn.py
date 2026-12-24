"""A junction's or a terminal's n pointed the wrong way makes the cable turn back on itself there (the W2 baseline cable
probe's stuck point 3): the failing rule names the U-turn first, with the n to give. The rig is test_cable_rules':
a 23HS22's stock lead to a junction on the carriage, a CF10_4X05C on from it through the chain to a ferrule on the
base."""
from dataclasses import replace

from aicad import Box, Datum, build, mm
from aicad.kits.wiring import FERRULE_05
from aicad.kits.wiring.cable_catalogue import cable
from tests.mech.test_cable_rules import Base, Carriage, Rig


def _carriage(n: str):
    class Flipped(Carriage):
        def build(self):
            self.body = Box(120 * mm, 80 * mm, 10 * mm).at(0 * mm, 0 * mm, 200 * mm)
            self.j_frame = Datum.frame(at=(-150 * mm, 0 * mm, 160 * mm), normal=n)
            self.port("j", self.j_frame, hardware=self.junction)
            self.k_frame = Datum.frame(at=(0 * mm, 100 * mm, 160 * mm), normal="+y")
            self.port("k", self.k_frame)

    return Flipped


def _rules(**attrs) -> dict:
    result = build(type("Rig", (Rig,), attrs)())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return {c.name.removeprefix("cables_ok(").replace("): ", ":"): c for c in result.checks}


LEAD_BACK = ("lead arrives at carriage.j along its n, back toward motor.lead, and turns back: a junction's n is the "
             "way the run goes on (n=+x)")
Z_BACK = "z leaves carriage.j along its n, away from chain.moving, and turns back: point n toward chain.moving (n=+x)"


def test_a_junction_pointed_back_names_the_u_turn_first_on_both_cables():
    """The junction's n points back at the motor: the lead arrives along it heading back the way it came, and the
    chain cable leaves along it, away from the chain."""
    rules = _rules(carriage_kind=_carriage("-x"))
    assert rules["lead:reaches"].message.startswith(LEAD_BACK + "; "), rules["lead:reaches"].message
    assert rules["lead:length"].message.startswith(LEAD_BACK + "; "), rules["lead:length"].message
    assert rules["lead:turn"].message.startswith(LEAD_BACK + "; "), rules["lead:turn"].message  # a warning
    assert not rules["z:turn"].passed and rules["z:turn"].message.startswith(Z_BACK + "; "), rules["z:turn"].message
    assert rules["z:length"].message.startswith(Z_BACK + "; "), rules["z:length"].message
    assert len(LEAD_BACK) <= 200 and len(Z_BACK) <= 200


class ShortLead(Rig):
    """A 23HS22 lead cut to 200mm: a U-turn it can make (motor_y 150mm, the junction's n back along -x) is too long."""

    motor_y = 150.0
    lead_spec = replace(cable("LEAD_23HS22"), stock=200 * mm)


def test_a_u_turn_that_turns_but_is_too_long_names_it_before_the_shortfall():
    result = build(type("ShortLead", (ShortLead,), {"carriage_kind": _carriage("-x")})())
    reaches = next(c for c in result.checks if c.name == "cables_ok(lead): reaches")
    assert not reaches.passed and reaches.message.startswith(LEAD_BACK + "; lead is too short"), reaches.message


class BackTerminal(Base):
    """The ferrule's n along -x: pointing at the wall behind it, away from the chain cable coming in."""

    def build(self):
        self.body = Box(700 * mm, 300 * mm, 20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.t_frame = Datum.frame(at=(self.t_x * mm, 0 * mm, 30 * mm), normal="-x")
        self.port("t", self.t_frame, hardware=FERRULE_05)
        self.k_frame = Datum.frame(at=(50 * mm, 140 * mm, 30 * mm), normal="+z")
        self.port("k", self.k_frame)


def test_a_terminal_pointed_away_names_the_u_turn_first():
    rules = _rules(base_kind=BackTerminal)
    turn = rules["z:turn"]
    assert not turn.passed and turn.message.startswith(
        "z arrives at base.t from behind it and turns back: a terminal's n points out toward its cable (n=+x); "), \
        turn.message


def test_ports_pointed_right_name_no_u_turn():
    rules = _rules()
    assert all("turns back" not in c.message for c in rules.values())


def test_a_turn_fix_turns_a_port_the_way_the_cable_meets_it():
    """`turn`'s fix names the way to turn the movable end's n: toward the other end where the cable leaves along it (any
    ends[0]) or arrives against it (a terminal), away from it where the cable arrives along it (a junction it arrives
    at: its n is the way the run goes on)."""
    rules = _rules(carriage_kind=_carriage("-x"))
    lead = rules["lead:turn"].message
    assert ("move carriage.j 37.1mm further from motor.lead, or turn its port away from it, the way the run goes on "
            "(a junction's n)") in lead, lead
    assert "turn its port toward" not in lead, lead
    z = rules["z:turn"].message
    assert z.startswith(Z_BACK + "; ") and z.endswith("turn carriage.j's port (its n) toward chain.moving"), z
    turn = _rules(base_kind=BackTerminal)["z:turn"].message
    assert turn.endswith("no distance along that line gives one: turn base.t's port (its n) toward chain.fixed"), turn
