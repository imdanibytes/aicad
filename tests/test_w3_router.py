"""W3 Task 11 (spec §8; Decisions 12, 15, 23, 25, 29, 30, 35): the router, switched on. The bay on the base (an
LRS-350-48 for the three DM556T drivers, an LRS-50-24 for the DLC32 and the router's PWM-to-0-10V converter, the
spindle's KIT_GOVERNOR_500W under two straps), every motor's cable to its driver, the supplies' feeds, the step and
limit cables, three limit switches each tripped by `mech.trips_ok`, and `electrics_ok(self, rated="list", margin=0.1)`.
One checked build for the module (a cold build: about 3 to 5 minutes)."""
import re
import shutil
from pathlib import Path

import pytest

from aicad import build_file

ROUTER = Path(__file__).parent.parent / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")
SOURCE = (ROUTER / "parts" / "router.py").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def router(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("r") / "router", ignore=IGNORE))
    return build_file("parts/router.py", root=root, level="heavy")  # the sweeps and reaches in full (check levels)


def _check(router, name):
    [c] = [c for c in router.checks if c.name == name]
    return c


# what the router's parts do not publish (rated="list"): each named, none fitted away (the model's comment)
GAPS = (
    "z_lead: conductor LEAD_23HS22: rated 3.91A, not by its maker",
    "x_lead: conductor LEAD_23HS22: rated 3.91A, not by its maker",
    "y_lead: conductor LEAD_23HS22: rated 3.91A, not by its maker",
    # fab gaps 2026-11-07: the governor's and converter's blocks take ferrules (DEVICE_BLOCK, unrated; the spindle
    # output's rated at its port), the board's barrel jack a 5.5 x 2.1mm plug (5A, typical)
    "y_feed: socket BLOCK_508_DEVICE at drv_y.dc_in: not rated (no rating for the block or the port)",
    "z_feed: socket BLOCK_508_DEVICE at drv_z.dc_in: not rated (no rating for the block or the port)",
    "x_feed: socket BLOCK_508_DEVICE at drv_x.dc_in: not rated (no rating for the block or the port)",
    "board_feed: socket DC_JACK_55_21 at board.dc_in: not rated (no rating for the block or the port)",
    "board_feed: terminal DC_PLUG_55_21: rated 5A, not by its maker",
    "conv_feed: socket DEVICE_BLOCK at converter.dc_in: not rated (no rating for the block or the port)",
    "governor.spindle: its derating is not read (no supply row)",
    "board.dc_in: its draw is not published",
    "converter.dc_in: its draw is not published",
    # W3 fix batch 16 (the final review's I3): the draws counted but not read from their makers, by their rows'
    # source kinds: the spindle's 500W (generic listings: typical). The three 23HS22s' 2.8A left the list on
    # 2026-10-27, read on StepperOnline's drawing (docs/superpowers/practice/2026-10-27-standards-check.md)
    "x.z.spindle.lead: 5A from its draw, typical, not its maker's",
    # W3 fix batch 17 (the re-review's I-a): Geckodrive's 0.67 is its own drivers' rule, applied to StepperOnline's
    # DM556T: a typical figure, not the maker's, so the three drivers' draws are listed too
    "drv_x.dc_in: 1.88A from its share of its feeds, typical, not its maker's",
    "drv_y.dc_in: 1.88A from its share of its feeds, typical, not its maker's",
    "drv_z.dc_in: 1.88A from its share of its feeds, typical, not its maker's",
    # W4 (the mains side): the box's eight H07V-K wires rated from VDE 0298-4, not their maker's; the Finder's screw
    # terminals unrated and the Harmony blocks' 10A a reseller's copy; the supplies' mains barriers unrated, the
    # governor's mains terminal not drawn; the inlet's derating unread; the contacts' and the coil's draws declared
)
GAPS += tuple(f"mains.{w}: conductor H07V_K_1: rated 13A, not by its maker" for w in (
    "w_in", "w_stop", "w_l2", "w_start", "w_hold", "w_coil", "w_coil2", "w_n", "w_a2")) + tuple(
    f"socket FINDER_TERMINAL at mains.k.{t}: not rated" for t in ("l1", "l2", "l3", "a1")) + tuple(
    f"socket XB5_TERMINAL at mains.{t}: rated 10A, not by its maker" for t in ("stop.line", "stop.load", "start.line",
                                                                           "start.load")) + (
    "c_psu: socket MW_BARRIER at psu.ac_in: not rated",
    "c_psu24: socket MW_BARRIER_5 at psu24.ac_in: not rated",
    "c_gov: socket DEVICE_BLOCK at governor.ac_in: not rated",
    "mains.inlet.line: its derating is not read (no supply row)",
    "governor.ac_in: 4.25A from its efficiency, typical, not its maker's",
    "mains.k.a1: 0.0087A from its draw, typical, not its maker's") + tuple(
    f"mains.{t}: " for t in ("stop.line", "start.line", "k.l1", "k.l2", "k.l3")) + (
    # fab gaps 2026-11-07: the neutral's splice (the 221-413's ratings, typical) and the bay fan (a typical 4010's
    # draw, its leads soldered: no terminal)
    "mains.w_n: socket WAGO_221_415 at mains.nbar.n: rated 32A, not by its maker",
    "mains.w_a2: socket WAGO_221_415 at mains.nbar.n: rated 32A, not by its maker",
    "fan_feed: socket DEVICE_BLOCK at converter.dc_in: not rated (no rating for the block or the port)",
    "fan_feed: terminal at fan.lead: no terminal, not checked",
    "fan.lead: 0.1A from its draw, typical, not its maker's")


def test_the_router_builds_clean_with_every_link_rated(router):
    """Every check passes; every link is rated or listed: `rated="all"` cannot pass honestly, so the router runs
    `rated="list"` (the docstring's recorded decision) and the record names each of these sixteen gaps and no other
    (9 links, 1 derating, 2 draws unpublished, and since W3 fix batch 16 a draw not its maker's: the spindle's watts,
    from a typical row (the motors' windings until 2026-10-27, now read on their drawing), and since batch 17 the 3 drivers' shares, Gecko's rule, typical), for three reasons (W3 fix batch 14, the Task 11 review: not all are unpublished):
    rated by VDE's table, not the maker, the three motors' stock leads (their AWG 22 read on the drawing, 2026-10-27); unpublished, the drivers' DC blocks
    (Leadshine rates no block), the board's and the converter's draws; not modelled, the governor's spindle terminal
    and the board's and the converter's input terminals (no drawing names them; the converter's is a GAPS.md line of
    its own, `not_checked`), and the governor's derating (no supply row to read)."""
    assert router.ok and all(c.passed for c in router.checks), [c.message for c in router.checks if not c.passed]
    assert 'electrics_ok(self, rated="list", margin=0.1)' in SOURCE
    rated = _check(router, "electrics_ok(rated, router)")
    # W4: 31, 2, 2 and 14 with the mains side (GAPS' W4 rows); 11 since the motors' drawing was read (2026-10-27);
    # fab gaps 2026-11-07: 38 and 12, the fan's feed and draw and the neutral's two wires
    assert rated.message.startswith("38 links not rated, 2 sources' deratings not read, 2 loads' draws not "
                                    "published, 12 loads' draws not their makers' (listed; rated=\"all\" fails "
                                    "while any remains)"), rated.message
    for gap in GAPS:
        assert gap in rated.message, gap


def test_the_supplies_draws_and_margins(router):
    """The LRS-350-48 gives 3 x 0.67 x 2.8A (each DM556T's share of its motor's current, Gecko's ceiling) = 5.63A of
    its 7.3A at 40°C, 77%; the governor its spindle's 500W / 100V = 5A of its 6A, 83% (the maker's own pairing, its
    derating not read); the LRS-50-24 counts nothing (the DLC32's and the converter's draws are unpublished: the rated
    rule lists both)."""
    psu = _check(router, "electrics_ok(supply, psu.dc_out)")
    assert psu.passed and psu.message.startswith("psu.dc_out gives 5.63A of its 7.3A (77%; derating curve at 40C"), \
        psu.message
    assert psu.message.count("draws 0.67 x drv_") == 3 and "margin of 10%" in psu.message, psu.message
    gov = _check(router, "electrics_ok(supply, governor.spindle)")
    assert gov.passed and gov.message.startswith("governor.spindle gives 5A of its 6A (83%; derating not read"), \
        gov.message
    assert "x.z.spindle.lead draws 500W / 100V = 5A" in gov.message
    small = _check(router, "electrics_ok(supply, psu24.dc_out)")
    assert small.passed and small.message.startswith("psu24.dc_out gives 0.1A of its 2.2A"), small.message
    assert "fan.lead draws 0.1A (its power=)" in small.message  # fab gaps 2026-11-07: the bay fan, typical
    assert "board.dc_in's draw is not found" in small.message and "converter.dc_in's draw is not found" in small.message
    for drv in ("drv_x", "drv_y", "drv_z"):  # the DM556T's window (20 to 50V) takes the 48V; the DM556's 45V did not
        volts = _check(router, f"electrics_ok(volts, {drv}.dc_in)")
        assert volts.passed and volts.message == f"{drv}.dc_in takes 20 to 50V, and psu.dc_out gives 48V", volts.message


TRIPS = {  # switch: (trip mm, t, d, room before the hard stop, its stop, pressed, limit)
    "x_switch": ("-151mm", "+/-0.5mm", "0.03mm", "1.6mm", "-153.51mm (x.nut against x.bf)", "1.82mm", "2.51mm"),
    "y_switch": ("151.5mm", "+/-0.5mm", "0.03mm", "0.1mm", "152.5mm (y.carriages[1] against y.mplate)", "1.82mm",
                 "2.51mm"),
    "x.z.switch": ("48.4mm", "+/-0.8mm", "0.4mm", "0.9mm", "50.5mm (x.z.nut against x.z.bk)", "3.4mm", "3.65mm"),
}


def test_each_switch_trips_with_room(router):
    """Each switch trips past its travel's end and stops before its hard stop, pressed within its limit. X and Y
    (D2HW_ROLLER on dogs) trip at the homing seek only (seek_only=True: at their rapid, 100mm/s at 1000mm/s², d is
    5mm and runs past the hard stop, so soft limits keep rapids off them); Z (D2HW_LONG_HINGE head-on, on a plate in
    a step of its motor plate) at its rapid. All three are adjusted=True: set at assembly, each on a plate or a post
    whose screws pass 3mm slots along its travel (W3 fix batch 14: trips reads them; the figures are unchanged)."""
    for sw, (at, t, d, room, stop, pressed, limit) in TRIPS.items():
        c = _check(router, f"trips({sw})")
        assert c.passed, c.message
        assert c.message.startswith(f"trips({sw}): trips at {at} (") and f"t {t})" in c.message, c.message
        assert f"stops within d {d} by " in c.message and f", {room} before the hard stop at {stop}" in c.message, \
            c.message
        assert f"pressed {pressed} of its {limit} limit" in c.message, c.message
        assert ("seek_only: only the homing seek reaches it" in c.message) == (sw != "x.z.switch"), c.message
    for sw in ("self.x_switch", "self.y_switch", "self.switch"):
        assert re.search(rf'{re.escape(sw)} = LimitSwitch\("D2HW_[A-Z_]+", adjusted=True\)', SOURCE), sw
    # W3 fix batch 14: adjusted=True is read: each mount is slotted along its travel, 1.5mm free each way
    for sw, words in (("x_switch", "its host x_sw_plate is set on slots along the travel (router.x_sw_plate.screws"),
                      ("y_switch", "its host y_sw_post is set on slots along the travel (router.y_sw_post.screws"),
                      ("x.z.switch", "its host x.z.sw_plate is set on slots along the travel "
                                     "(router.x.z.sw_plate.screws")):
        mount = next(i for i in _check(router, f"trips({sw})").inputs if i.name == "mount tolerance")
        assert mount.value.value == 0 and words in mount.source, mount.source
        assert "each screw 1.5mm free each way at least" in mount.source, mount.source


def test_the_spindle_current_is_the_circuits(router):
    """Decision 12: the spindle cable's `current=10.4*A` is gone; the circuit gives it, the governor's 100V output into
    the DC52's 500W: 5A."""
    c = _check(router, "cables_ok(sp_cable): current")
    assert c.passed and c.message.startswith("5A (the circuit from governor.spindle: x.z.spindle.lead draws "
                                             "500W / 100V = 5A): CF10_4G15C rated 14.6A at 40°C"), c.message
    [call] = re.findall(r"self\.sp_cable = Cable\(.*?\)\)", SOURCE, flags=re.DOTALL)
    assert "current=" not in call and "governor.spindle" in call, call


BAY = ("psu", "panel", "psu24", "drv_x", "drv_y", "drv_z", "governor", "strap_a", "strap_b", "converter", "x_switch",
       "x_sw_block", "x_sw_plate", "y_switch", "y_sw_post")


def test_no_part_left_the_base_footprint(router):
    """The bay and the switches' parts inside the base's 585 x 544mm, in the root's x and y: the base not widened, no
    fifth foot (feet_ok on five; W4's mains box, over the base's edge, took a sixth)."""
    from aicad.kernel.faces import bounds

    kids = router.built.children
    x0, y0, _, x1, y1, _ = bounds(kids["base"].shape)
    for name in BAY:
        a, b, _, c, d, _ = bounds(kids[name].shape)
        assert x0 - 1e-6 <= a and c <= x1 + 1e-6 and y0 - 1e-6 <= b and d <= y1 + 1e-6, (name, (a, b, c, d))
    feet = _check(router, "feet_ok")
    assert feet.passed and " on 6 feet" in feet.message, feet.message


def test_turns_names_each_switch_pressed_by_design(router):
    """Decision 24: turns over the three axes leaves each switch's actuator to its trips: each is pressed by its
    striker (the X and Y dogs, Z's plate) only along its own slide, past its travel's end, and turns names it pressed
    by design, the trips it owns; the switch's case is swept as any part (turns passes)."""
    [box] = [c for c in router.checks if c.name == "turns(x.plate, y.plate, x.z.plate)"]
    assert box.passed, box.message
    for sw in TRIPS:
        assert f"{sw}'s actuator pressed by design (trips({sw}))" in box.message, (sw, box.message[-600:])
        assert "past the travel's end at" in _check(router, f"trips({sw})").message
    assert "striker=self.x.dog" in SOURCE and "striker=self.y.dog" in SOURCE
