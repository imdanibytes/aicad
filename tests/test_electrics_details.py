"""W3 fix batch 5: Task 4's review (I1, I2, M1 to M4, M6 to M10) and the minors of fix 1's and fix 2's re-reviews.

- I1: the D2F's holes are the maker's 2mm, not widened to pass a check: `hole.clearance(M2, d=2*mm, named=True)` (the
  drawing names M2 for its hole), and `screw_fits` says the screw goes in at no clearance.
- I2: the D2HW is its -C mount: one M3 hole and a Ø3 post 13 from it, its own solid and port.
- M1: a driver's screws grip its ears (3mm, assumed), not its 34mm height.
- M2: a switch's every DC row is kept; `rating_for(volts)` picks a circuit's.
- M3: a switch's family is its row's origin, never its name. M4: the assumed values are named in the catalogue.
- M6 to M10: a controller's analog input by a field, the supplies' blocks by series, the lead's current's own source,
  a board port's name and place checked at the spec's line."""
from dataclasses import replace

import pytest

from aicad import M2, M2_5, M3, A, Assembly, Box, Holes, Part, Power, V, build, hole, mm, screw_fits, xyz
from aicad.core.graph import ModelError
from aicad.errors import AicadError
from aicad.hole import HoleError
from aicad.hole.make import NAMED_HOLE
from aicad.kernel.evaluate import evaluate, port_frame
from aicad.kernel.faces import bounds, is_valid, solids_of, volume
from aicad.kits.devices import LimitSwitch, PowerSupply, SpeedController, StepperDriver
from aicad.kits.mech import Nema
from aicad.parts.bought import PartError
from aicad.kits.cnc.board_data import MKS_DLC32, BoardPort
from aicad.kits.devices.devices import SwitchCase, switch_geometry
from aicad.kits.devices.device_catalogue import (
    BOX_MASS, D2F_MOUNT, DRIVER_EARS, OWN_CASE, ControllerSpec, DriverSpec, SwitchSpec, case_top, controller, driver,
    switch,
)
from aicad.kits.wiring.device_sockets import SOCKETS, socket


def _frame(built, name):
    return port_frame(built, built.part.ports[name])


# --- I1: the D2F's 2mm holes, named for M2 ---------------------------------------------------------------------------


def test_the_d2f_holes_are_the_makers_2mm_named_for_m2():
    assert switch_geometry(switch("D2F-L")).hole_d == 2.0  # never the 2.12 of the tolerance's top
    case = SwitchCase(spec=switch("D2F-L"))
    case.record()
    spec = case.holes.spec
    assert spec.bore_d == 2 * mm and spec.named and spec.item is M2
    assert str(spec) == "hole.clearance(M2, d=2*mm, named=True)"
    assert NAMED_HOLE in spec.sources and "no clearance" in spec.explain(process="none")


def test_a_named_hole_passes_its_screw_and_refuses_a_smaller_hole():
    assert hole.clearance(M2, d=2 * mm, named=True).bore_d == 2 * mm
    assert not hole.clearance(M2, d=2.4 * mm).named  # a wider maker's hole stays as R1 made it
    with pytest.raises(HoleError, match="named=True"):  # the hint, where the hole equals the screw
        hole.clearance(M2, d=2 * mm)
    with pytest.raises(HoleError, match="a 1.9mm hole does not pass M2"):
        hole.clearance(M2, d=1.9 * mm, named=True)
    with pytest.raises(HoleError, match="named= is True"):
        hole.clearance(M2, d=2 * mm, named="yes")
    with pytest.raises(HoleError, match="give its diameter"):
        hole.clearance(M2, named=True)


class _Plate(Part):
    process = "cnc"
    material = "aluminium_6061"
    pitch = 6.5
    tap = M2

    def build(self):
        self.slab = Box(150 * mm, 100 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        h = self.pitch / 2
        self.taps = Holes(hole.tapped(self.tap), 10 * mm, at=[xyz(x=-h * mm, y=0 * mm), xyz(x=h * mm, y=0 * mm)]
                          ).through(self.slab.top)


class _SwitchOnPlate(Assembly):
    screw = M2

    def build(self):
        self.plate = _Plate()
        # the mounting face on the plate's top, the case above it: an M2 from the case's back into the taps
        self.sw = SwitchCase(spec=switch("D2F-L")).at(0 * mm, 0 * mm, 0 * mm, axis="-y")

    def checks(self):
        yield screw_fits(self.screw, 10 * mm, through=self.sw.holes, into=self.plate.taps)


def test_screw_fits_through_the_d2f_says_the_m2_has_no_clearance():
    r = build(_SwitchOnPlate())
    [check] = r.checks
    assert check.passed, check.message
    assert "engages 4.2mm" in check.message  # 10 less the case's 5.8: the head on its back (drilled from it)
    assert "the maker's 2mm hole named for M2: no clearance" in check.message
    with pytest.raises(ModelError, match="does not pass through"):  # nothing thicker than the named screw
        screw_fits(M2_5, 10 * mm, through=SwitchCase(spec=switch("D2F-L")).record().holes,
                   into=_Plate().record().taps)


# --- I2: the D2HW's -C mount: one M3 hole and a 3mm post -------------------------------------------------------------


def test_the_d2hw_is_one_m3_hole_and_a_3mm_post():
    built = evaluate(SwitchCase(spec=switch("D2HW_ROLLER")))
    mount = _frame(built, "mount")
    assert len(mount.points) == 1 and mount.origin[0] == pytest.approx(6.5)
    assert built.part.ports["mount"].hardware is M3 and built.part.holes.spec.bore_d == 3.3 * mm
    post = _frame(built, "post")
    assert post.origin[0] == pytest.approx(-6.5) and tuple(post.n) == pytest.approx((0, -1, 0))
    assert built.part.ports["post"].hardware is None  # a plain 3mm hole takes it, never a screw
    shape = built.body.shape
    assert is_valid(shape) and len(solids_of(shape)) == 1
    assert bounds(shape)[1] == pytest.approx(-1.5)  # the post stands 1.5 (assumed) out of the mounting face
    s = LimitSwitch("D2HW_ROLLER")
    s.record()
    assert "post" in s.ports and "assumed" in switch("D2HW_ROLLER").extra()["post"]


def test_other_families_keep_two_holes_and_no_post():
    for name in ("SS-5GL", "D2F-L", "V-156-1C25"):
        g = switch_geometry(switch(name))
        assert len(g.holes) == 2 and g.post is None, name


# --- M3: the family by origin, never by name ---------------------------------------------------------------------


def test_a_switch_of_your_own_never_takes_a_family_by_name():
    mine = SwitchSpec(name="D2F-MINE", family="lever", op=8, op_tol=0.5, ot=1, md=0.5, fp=10, body=(12.7, 5.8, 6.5),
                      hole_d=2.4, hole_pitch=6.5, source="my drawing")
    assert case_top(mine)[2] is OWN_CASE and switch_geometry(mine).case_source is OWN_CASE
    kept = replace(switch("D2F-L"), name="MY_D2F")  # replaced from the row: its origin, its family
    assert case_top(kept)[2] is D2F_MOUNT


# --- M4: the assumed values are named where a user reads them -------------------------------------------------------


def test_the_assumed_values_are_in_the_catalogue_and_on_the_ports():
    assert "assumed" in switch("SS-5GL").extra()["case"] and "5mm" in switch("D2F-L").extra()["case"]
    assert BOX_MASS.note.removeprefix("assumed: ") in PowerSupply("LRS-350-48").spec.extra()["assumed"]
    assert "its ears" in driver("DM556").extra()["assumed"] and "its mass" not in driver("DM556").extra()["assumed"]
    assert "its mass" in driver("DM542T").extra()["assumed"]  # no mass in its row
    assert "its terminals' places" in controller("KIT_GOVERNOR_500W").extra()["assumed"]
    p = PowerSupply("LRS-350-48")
    p.record()
    assert "assumed" in p.ports["dc_out"].power.source and "assumed" in p.ports["ac_in"].power.source


# --- M1: a driver's screws grip its ears ---------------------------------------------------------------------------


class _DriverOnPlate(Assembly):
    def build(self):
        self.plate = _DriverPlate()
        self.drv = StepperDriver("DM556")

    def checks(self):
        yield screw_fits(M3, 8 * mm, through=self.drv.mount_holes, into=self.plate.taps)


class _DriverPlate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.slab = Box(150 * mm, 100 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        pts = [xyz(x=x * mm, y=y * mm) for x in (-56, 56) for y in (25.3 - 37.75, 47.8 - 37.75)]
        self.taps = Holes(hole.tapped(M3), 10 * mm, at=pts).through(self.slab.top)


def test_a_drivers_screws_grip_its_3mm_ears():
    r = build(_DriverOnPlate())
    [check] = r.checks
    assert check.passed and "engages 5.0mm" in check.message, check.message  # 8 less the 3mm ear (DRIVER_EARS)
    built = evaluate(StepperDriver("DM556"))
    x0, y0, z0, x1, y1, z1 = bounds(built.body.shape)
    assert (x1 - x0, y1 - y0, z1 - z0) == pytest.approx((118, 75.5, 34), abs=0.01)  # the outline is unchanged
    density = built.part.own_density(built.part.material).value
    assert density * volume(built.body.shape) / 1000 == pytest.approx(280, rel=0.01)  # it still weighs its 280g
    assert "assumed" in DRIVER_EARS.note


def test_a_driver_of_your_own_keeps_its_holes_through_its_box():
    mine = DriverSpec(name="MINE", volts=(20, 50), amps=(1, 4), size=(100, 60, 30), holes=(80, 40), source="s")
    assert not mine.ears
    body = evaluate(StepperDriver(spec=mine)).body.shape
    assert bounds(body)[5] - bounds(body)[2] == pytest.approx(30)


# --- M2: every DC row of a switch's contacts ---------------------------------------------------------------------


def test_power_signal_keeps_every_rating_row():
    p = Power.signal("out", ratings=((1 * A, 24 * V), (2 * A, 12 * V)))
    assert p.ratings == ((2 * A, 12 * V), (1 * A, 24 * V)) and p.rating == (1 * A, 24 * V)
    assert p.rating_for(24 * V) == (1 * A, 24 * V) and p.rating_for(30 * V) is None
    one = Power.signal("out", rating=(5 * A, 30 * V))
    assert one.ratings == ((5 * A, 30 * V),) and one.rating_for(12 * V) == (5 * A, 30 * V)
    with pytest.raises(ModelError, match="not both"):
        Power.signal("out", rating=(5 * A, 30 * V), ratings=((5 * A, 30 * V),))
    with pytest.raises(ModelError, match="ratings"):
        Power.signal("out", ratings=((30 * V, 5 * A),))
    with pytest.raises(ModelError, match="ratings"):
        Power.signal("out", ratings=())
    with pytest.raises(ModelError, match="rating_for takes"):
        one.rating_for(12)


def test_a_switch_with_one_dc_row_and_one_with_none():
    d2f = SwitchCase(spec=switch("D2F-L"))
    d2f.record()
    assert d2f.ports["contacts"].power.ratings == ((2 * A, 30 * V),)
    ss = SwitchCase(spec=switch("SS-5GL"))
    ss.record()
    assert ss.ports["contacts"].power.rating is None and ss.ports["contacts"].power.ratings == ()


# --- M6: a controller's analog input, by its field ---------------------------------------------------------------


def test_a_controllers_control_is_checked_and_its_input_is_a_field():
    with pytest.raises(PartError, match="control is how its speed is set"):
        ControllerSpec(name="X", volts_in=(10, 50), volts_out=(0, 50), amps=1, control=None, source="s")
    with pytest.raises(PartError, match="control_volts"):
        ControllerSpec(name="X", volts_in=(10, 50), volts_out=(0, 50), amps=1, control_volts=-10, source="s")
    words = ControllerSpec(name="X", volts_in=(10, 50), volts_out=(0, 50), amps=1, control="0 to 10V input",
                           control_volts=10, size=(100, 60, 30), source="s")
    c = SpeedController(spec=words)
    c.record()
    assert c.ports["control"].power.volts == 10 * V
    text_only = replace(words, control="0-10V input", control_volts=None)
    k = SpeedController(spec=text_only)
    k.record()
    assert "control" not in k.ports  # its text is never read for an input


# --- M7: the supplies' terminal blocks by series --------------------------------------------------------------------


@pytest.mark.parametrize("name, ac, dc", [("LRS-350-48", "MW_BARRIER", "MW_BARRIER"),
                                          ("LRS-600-48", "MW_BARRIER", "MW_BARRIER"),
                                          ("LRS-50-24", "MW_BARRIER_5", "MW_BARRIER_5"),
                                          ("RSP-500-48", "MW_BARRIER_3", "MW_BARRIER_6"),
                                          ("SE-600-48", "MW_BARRIER_3", "MW_BARRIER_6")])
def test_each_supply_has_its_series_blocks(name, ac, dc):
    p = PowerSupply(name)
    p.record()
    assert p.ports["ac_in"].hardware.name == ac and p.ports["dc_out"].hardware.name == dc
    poles = {"MW_BARRIER": 9, "MW_BARRIER_5": 5, "MW_BARRIER_3": 3, "MW_BARRIER_6": 6}
    assert SOCKETS[dc].poles == poles[dc] and SOCKETS[dc].device


def test_the_se600s_blocks_are_at_its_two_ends_and_the_lrs50s_strip_is_five():
    built = evaluate(PowerSupply("SE-600-48"))
    assert _frame(built, "ac_in").origin[0] < 0 < _frame(built, "dc_out").origin[0]
    lrs = evaluate(PowerSupply("LRS-50-24"))
    ac, dc = _frame(lrs, "ac_in"), _frame(lrs, "dc_out")
    assert dc.origin[1] - ac.origin[1] == pytest.approx(2.5 * 9.5)  # positions 4.5 and 2 of five, 9.5 apart


# --- M8: the lead's current names its own source -----------------------------------------------------------------


def test_a_motors_lead_names_its_currents_source():
    m = Nema(23, model="23HS22-2804S")
    m.record()
    src = m.ports["lead"].power.source
    assert "StepperOnline" in src and "2.8A" in src and "Novanta" not in src and "no curve" not in src
    n17 = Nema(17)
    n17.record()
    assert "MOONS" in n17.ports["lead"].power.source


# --- M9, M10: a board's ports, checked at its spec's line ----------------------------------------------------------


@pytest.mark.parametrize("names, words", [(("slab",), "a Board names slab"), (("wells",), "a Board names wells"),
                                          (("mass",), "a Board names mass"),
                                          (("x", "x_at"), "a Board names x_at")])
def test_a_board_port_name_that_a_board_holds_is_refused(names, words):
    src = MKS_DLC32.ports[0].source
    ports = tuple(BoardPort(n, (10 * mm, 10 * mm), "+z", None, None, src) for n in names)
    with pytest.raises(PartError, match=words):
        replace(MKS_DLC32, ports=ports)


@pytest.mark.parametrize("at", [(-1, 10), (10, -1), (91, 10), (10, 71)])
def test_a_board_port_off_the_board_is_refused(at):
    src = MKS_DLC32.ports[0].source
    port = BoardPort("probe2", (at[0] * mm, at[1] * mm), "+z", None, None, src)
    with pytest.raises(PartError, match="is off the board"):
        replace(MKS_DLC32, ports=(port,))


def test_every_dlc32_port_lies_on_its_board():
    for p in MKS_DLC32.ports:
        assert 0 <= p.at[0].value <= MKS_DLC32.length.value and 0 <= p.at[1].value <= MKS_DLC32.width.value


# --- fix 2's re-review n1 to n6 ----------------------------------------------------------------------------------


def test_the_48v_spindle_cites_nothing_of_the_100v_kits_text():
    from aicad.kits.cnc.tool_data import spindle
    s = spindle("DC52_500W_48V")
    for f in ("power_out", "rpm_min", "rpm_max"):
        src = getattr(s, f).source
        text = " ".join(str(x) for x in (src.title, src.where, src.note))
        assert "Tindie" not in text and "work Voltage:100V" not in text and "0.55" not in text, (f, text)
    assert s.rpm_min.source.note.startswith("assumed")


def test_a_pretravel_within_op_tol_is_refused():
    with pytest.raises(PartError, match="within op_tol"):
        SwitchSpec(name="X", family="lever", op=8, op_tol=0.5, ot=1, md=0.5, fp=8.2, source="s")
    with pytest.raises(PartError, match="within op_tol"):
        SwitchSpec(name="X", family="lever", op=8, op_tol=0.5, ot=1, md=0.5, fp=8.5, source="s")
    assert SwitchSpec(name="X", family="lever", op=8, op_tol=0.5, ot=1, md=0.5, fp=8.6, source="s").op_window()[0] > 0


@pytest.mark.parametrize("bad", [[1], {}, 5, None])
def test_a_drivers_socket_of_the_wrong_type_is_refused_cleanly(bad):
    with pytest.raises(PartError, match="socket is the catalogue socket"):
        DriverSpec(name="X", volts=(20, 50), amps=(1, 4), socket=bad, source="s")


def test_a_sensor_ask_lists_its_own_family_first():
    from aicad.library.catalogue_search import lookup
    assert [i.family for i in lookup("inductive sensor")][:2] == ["inductive", "inductive"]
    assert [i.family for i in lookup("optical endstop")][:2] == ["slot", "slot"]
    assert [i.family for i in lookup("proximity sensor")][:2] == ["inductive", "inductive"]


def test_only_a_wiring_code_gets_a_slashed_phrase():
    assert not [p for p in switch("SS-5GL").phrases if "/" in p]
    assert not [p for p in switch("V-15-1C25").phrases if "/" in p]
    assert "lj12a3-4-z/bx" in switch("LJ12A3-4-Z-BX").phrases


# --- fix 1's re-review minors -----------------------------------------------------------------------------------------


def test_the_housing_hint_offers_only_what_the_socket_takes():
    kf = socket("KF301_508").holds("GX16", 1.5)
    assert "crimp a ferrule on the core instead" in kf and "ring" not in kf.split(";")[0]
    wago = socket("WAGO_221_413").holds("GX16", 1.5)
    assert "crimp a ferrule on the core instead, or leave it bare" in wago
    mw = socket("MW_BARRIER").holds("GX16", 1.5)
    assert "crimp a ferrule or ring lug on the core instead" in mw


def test_screw_terminal_asks_find_the_screw_blocks_only():
    from aicad.library.catalogue_search import lookup
    for q in ("screw terminal", "screw terminal block", "screw terminals"):
        names = {i.name for i in lookup(q)}
        assert {"KF301_508", "BLOCKMASTER_508", "UT_25"} <= names, q
        assert not names & {"JST_XH_HEADER", "MINIFIT_JR_HEADER", "WAGO_221_413", "PT_25"}, q


def test_a_terminals_catalogue_line_names_its_form():
    from aicad.kits.wiring.cable_catalogue import TERMINALS
    assert TERMINALS["FERRULE_15"].extra()["form"] == "ferrule" and TERMINALS["JST_XH"].extra()["form"] == "housing"


def test_a_board_port_refusal_names_its_field():
    src = MKS_DLC32.ports[0].source
    for args in (("1x", (1 * mm, 1 * mm), "+z", None, None, src), ("x", (1, 1), "+z", None, None, src),
                 ("x", (1 * mm, 1 * mm), "+z", 5, None, src), ("x", (1 * mm, 1 * mm), "+z", None, 5, src),
                 ("x", (1 * mm, 1 * mm), "+z", None, None, "text")):
        with pytest.raises(AicadError) as exc:
            BoardPort(*args)
        assert "=" in str(exc.value), str(exc.value)
