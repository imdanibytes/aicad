"""The cabinet kit (`aicad.kits.cabinet`, the 2026-11-16 enclosure spec, §3): its specs refused at the user's line, its shell
built and its door turning clear, and its three checks on a small cabinet, each failing on a seeded fault (a missing
gasket, one out of its range, a gland with no cable, a vent with no filter, open corners; a cable through a bare
hole, through the door or a gland it does not fit; a fan with no outlet) and passing on the sound one."""
import pytest

from aicad import Angle, Assembly, Box, Datum, Part, build, deg, mm, no_interference
from aicad.analysis import kits
from aicad.kits import cabinet
from aicad.parts import Cable
from aicad.profile import Profile

SHEET = Profile(process="sheet")
SIZE = (300 * mm, 220 * mm, 260 * mm)
D = 220.0


def _spec(door=None, openings=None, **more):
    door = door if door is not None else cabinet.door()
    if openings is None:
        openings = [cabinet.entry("back", (60 * mm, -40 * mm), cabinet.GLAND_M16, name="feed"),
                    cabinet.vent("right", (20 * mm, 0 * mm), cabinet.FAN_120, name="fan"),
                    cabinet.vent("left", (-20 * mm, 40 * mm), cabinet.GRILLE_120, name="outlet")]
    return cabinet.shell(SIZE, door=door, openings=openings, **more)


class Box_(Part):
    """A device inside, its port on its back face (+y), or a box outside facing the cabinet (-y)."""

    process = "none"
    material = "abs"
    facing = "+y"

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 30 * mm).at(0 * mm, (-15 if self.facing == "+y" else 15) * mm, -15 * mm)
        self.p_at = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal=self.facing)
        self.port("p", self.p_at)


class Outside(Box_):
    facing = "-y"


def _cabinet(spec, *, cable="through", od_spec="H05VV_F_3G1"):
    """A cabinet of `spec` with a device inside and a cord to a box behind it: `cable` "through" the feed gland,
    "bare" straight out through the back beside it, or None."""

    class Cab(Assembly):
        door_angle: Angle = 0 * deg

        def build(self):
            self.shell = cabinet.Enclosure(spec=spec, door_angle=self.door_angle)
            x, z = -60.0, 260 / 2 - 40  # the feed gland: the back's u 60 is x -60
            if cable is not None:
                dx = 0.0 if cable == "through" else 50.0
                self.dev = Box_().at((x + dx) * mm, (D / 2 - 70) * mm, z * mm)
                self.box = Outside().at((x + dx) * mm, (D / 2 + 120) * mm, z * mm)
                via = [self.shell.feed_in, self.shell.feed_out] if cable == "through" else []
                self.cord = Cable(od_spec, ends=(self.dev.p, self.box.p), via=via)

        def checks(self):
            yield cabinet.sealed_ok(self.shell)
            yield cabinet.entries_ok(self.shell)
            yield cabinet.vents_ok(self.shell)

    return Cab


def _checks(spec, **kw) -> dict:
    over = kw.pop("overrides", {})
    r = build(_cabinet(spec, **kw)(**over), SHEET)
    return {c.name.split()[-1]: c for c in r.checks if c.name.startswith("shell ")}


def test_the_kit_is_registered_with_its_topic_and_codes():
    kit = next(k for k in kits.kits() if k.name == "cabinet")
    assert kit.module == "aicad.kits.cabinet" and kit.topic.name == "cabinet" and not kit.facets
    assert {c.code for c in kit.codes} >= {"cabinet-open", "cabinet-entry", "cabinet-vent"}
    assert all(not c.analysis_only for c in kit.codes)
    from aicad.diagnostics import allowable

    assert "cabinet-open" in allowable()


def test_the_sound_cabinet_passes():
    got = _checks(_spec())
    assert all(c.status == "pass" for c in got.values()), {k: c.message for k, c in got.items()}
    assert "compressed 37.5% to 37.5%" in got["sealed"].message
    assert "feed holds cord: Ø6.6mm within 4 to 10mm" in got["entries"].message


@pytest.mark.parametrize("change, words", [
    ({"door": cabinet.door(gasket=None)}, "the door: no gasket on its frame: a chip passes the 3mm reveal"),
    ({"door": cabinet.door(gap=8 * mm)}, "compressed only 20.0%"),  # 8 of 10mm: under 25%
    ({"door": cabinet.door(gap=4 * mm)}, "compressed 60.0%"),  # over 50%
    ({"door": cabinet.door(gap=12 * mm)}, "a 2.00mm gap over its gasket"),
    ({"door": cabinet.door(window=cabinet.window((100 * mm, 80 * mm), gasket=None))}, "the window: no gasket"),
    ({"corners": "open"}, "the body's corners: open"),
    ({"openings": [cabinet.entry("back", (60 * mm, -40 * mm), cabinet.GLAND_M16, name="feed"),
                   cabinet.vent("right", (20 * mm, 0 * mm), cabinet.FAN_120, name="fan", filter=False),
                   cabinet.vent("left", (-20 * mm, 40 * mm), cabinet.GRILLE_120, name="outlet")]},
     "fan: no filter mat: chips are drawn in"),
])
def test_sealed_fails_on_each_seeded_fault(change, words):
    got = _checks(_spec(**change))["sealed"]
    assert got.status == "fail" and words in got.message, got.message
    assert got.code == "cabinet-open"


def test_a_gland_with_no_cable_is_open_unless_plugged():
    spec = _spec()
    got = _checks(spec, cable=None)
    assert got["sealed"].status == "fail" and "feed: its gland holds no cable" in got["sealed"].message
    assert got["entries"].status == "pass" and "no cable crosses" in got["entries"].message
    plugged = _spec(openings=[cabinet.entry("back", (60 * mm, -40 * mm), cabinet.GLAND_M16, name="feed",
                                            plugged=True),
                              cabinet.vent("right", (20 * mm, 0 * mm), cabinet.FAN_120, name="fan"),
                              cabinet.vent("left", (-20 * mm, 40 * mm), cabinet.GRILLE_120, name="outlet")])
    assert _checks(plugged, cable=None)["sealed"].status == "pass"


def test_a_cable_through_a_bare_hole_fails_entries():
    got = _checks(_spec(), cable="bare")["entries"]
    assert got.status == "fail" and got.code == "cabinet-entry"
    assert "cord crosses the back at" in got.message and "through the bare panel" in got.message


def test_a_cable_the_gland_does_not_hold_fails_entries():
    got = _checks(_spec(), od_spec="H07V_K_1")["entries"]  # a 2.9mm single core in a 4 to 10mm gland
    assert got.status == "fail" and "Ø2.9mm is under its 4mm" in got.message, got.message


def test_a_fan_without_an_outlet_fails_vents():
    spec = _spec(openings=[cabinet.entry("back", (60 * mm, -40 * mm), cabinet.GLAND_M16, name="feed"),
                           cabinet.vent("right", (20 * mm, 0 * mm), cabinet.FAN_120, name="fan")])
    got = _checks(spec)["vents"]
    assert got.status == "fail" and got.code == "cabinet-vent"
    assert "fan blows in with no outlet" in got.message


def test_the_door_turns_clear_and_reads_shut_open():
    """At 95deg the door clears the body and its frame (the shell's own checks), and sealed_ok reads it shut."""
    r = build(_cabinet(_spec(door=cabinet.door(hinge="right")))(door_angle=95 * deg), SHEET)
    assert r.ok, [(c.name, c.message) for c in r.checks if c.status != "pass"]
    sealed = next(c for c in r.checks if c.name == "shell sealed")
    assert "compressed 37.5% to 37.5%" in sealed.message


@pytest.mark.parametrize("call, words", [
    (lambda: cabinet.shell((300 * mm, 220 * mm)), "width, depth, height"),
    (lambda: cabinet.door(hinge="top"), "\"left\" or \"right\""),
    (lambda: cabinet.entry("front", (0 * mm, 0 * mm), cabinet.GLAND_M16, name="x"), "the front is the door's"),
    (lambda: cabinet.entry("back", (0 * mm, 0 * mm), cabinet.GLAND_M16, name="x", lanes=2), "a gland takes one"),
    (lambda: cabinet.vent("left", (0 * mm, 0 * mm), cabinet.GLAND_M16, name="x"), "catalogue row"),
    (lambda: cabinet.window((100 * mm, 80 * mm), material="glass"), "polycarbonate"),
    (lambda: _spec(openings=[cabinet.vent("right", (100 * mm, 0 * mm), cabinet.FAN_120, name="fan")]),
     "runs off the panel's flat field"),
    (lambda: _spec(openings=[cabinet.vent("right", (20 * mm, 0 * mm), cabinet.FAN_120, name="a"),
                             cabinet.vent("right", (20 * mm, 30 * mm), cabinet.GRILLE_120, name="b")]), "overlaps a"),
    (lambda: _spec(openings=[cabinet.vent("right", (20 * mm, 0 * mm), cabinet.FAN_120, name="door")]), "taken"),
    (lambda: _spec(door=cabinet.door(window=cabinet.window((260 * mm, 80 * mm)))), "does not clear"),
])
def test_specs_are_refused_at_the_line(call, words):
    with pytest.raises(cabinet.CabinetError, match=words) as err:
        call()
    assert err.value.code == "bad-cabinet"


def test_sealed_ok_takes_a_shell():
    class Bad(Assembly):
        def build(self):
            self.dev = Box_()

        def checks(self):
            yield cabinet.sealed_ok(self.dev)

    r = build(Bad(), SHEET)
    assert not r.ok and any("takes a cabinet.Enclosure" in c.message for c in r.checks), r.checks


def test_help_page_and_listing():
    """`aicad help cabinet` and its line in `aicad help`, with no edit to the help modules (the kit's topic)."""
    from aicad.help_pages import help_index_text, topic_names, topic_text

    page = topic_text("cabinet")
    assert "cabinet.sealed_ok(shell)" in page and "EPDM sponge D-profile" in page
    assert "cabinet" in topic_names() and "  cabinet " in help_index_text()


def test_the_shells_own_checks_hold_the_door_clear():
    class Clear(Assembly):
        def build(self):
            self.shell = cabinet.Enclosure(spec=_spec(door=cabinet.door(window=cabinet.window((100 * mm, 80 * mm)))))
            self.dev = Box_().at(0 * mm, 0 * mm, 100 * mm)

        def checks(self):
            yield no_interference(self.shell, self.dev)

    r = build(Clear(), SHEET)
    names = {c.name for c in r.checks}
    assert {"no_interference(door, body)", "no_interference(door, frame)"} <= names
    assert all(c.status == "pass" for c in r.checks), [(c.name, c.message) for c in r.checks]
