"""Finding the gears (G1 Task 7, spec §3): the gears-available hint, routing
to working-to-a-standard, and aicad help gears equal over the CLI and MCP."""
import pytest

from aicad import build_file, deg, mm, skills
from aicad.cli import main
from aicad.kits import mech


@pytest.fixture(autouse=True)
def package_skills(monkeypatch):
    monkeypatch.setattr(skills, "SKILL_DIRS", [skills.PACKAGE_DIR])
    monkeypatch.setattr(skills, "REGISTERED", [])
    monkeypatch.setenv(skills.ENV, str(skills.PACKAGE_DIR))
    monkeypatch.setenv(skills.ENV_ONLY, "1")


def _project(tmp_path, code, **kw):
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "p.py").write_text(code)
    return build_file("parts/p.py", root=tmp_path, **kw)


def test_a_file_naming_a_gearbox_without_mech_gets_the_hint(tmp_path):
    result = _project(tmp_path, '"""A holder for a planetary gearbox."""\nfrom aicad import Box, Part, mm\n\n\n'
                                "class Holder(Part):\n    def build(self):\n"
                                "        self.body = Box(10 * mm, 10 * mm, 10 * mm)\n")
    [hint] = [d for d in result.diagnostics if d.code == "gears-available"]
    assert hint.level == "info" and hint.source.endswith("p.py:1")
    assert "names planetary gearbox" not in hint.message and "names planetary" in hint.message
    assert "aicad help gears" in hint.message
    assert "aicad://reference/gears" in hint.message  # final fix M2: an MCP-only agent reads the resource
    assert "working-to-a-standard" in [s["name"] for s in result.skills]


def test_a_file_using_mech_gets_no_hint_and_is_routed_by_its_kit(tmp_path):
    result = _project(tmp_path, '"""One spur gear."""\nfrom aicad import Extrude, Part, mm\nfrom aicad.kits import mech\n\n\n'
                                "class Gear(Part):\n    def build(self):\n"
                                "        self.teeth = Extrude(mech.gear_sketch(mech.GearSpec(20, 1.5 * mm)), 5 * mm)\n")
    assert result.ok, str(result)
    assert not [d for d in result.diagnostics if d.code == "gears-available"]
    [standard] = [s for s in result.skills if s["name"] == "working-to-a-standard"]
    assert "kit mech" in standard["why"]


def test_help_gears_is_the_text_the_mcp_resource_serves(capsys):
    assert main(["help", "gears"], supervise=False) == 0
    assert capsys.readouterr().out.rstrip("\n") == mech.gears_text()
    pytest.importorskip("mcp")
    import anyio

    from aicad.mcp_server import create_server
    GEARS_URI = "aicad://reference/gears"  # a kit's topic (the core names no kit's URI)

    assert GEARS_URI == "aicad://reference/gears"
    from aicad.mcp_server import INSTRUCTIONS

    assert GEARS_URI in INSTRUCTIONS and "Planetary.options" in INSTRUCTIONS  # final fix M2
    server = create_server()
    [content] = list(anyio.run(server.read_resource, GEARS_URI))
    assert content.content == mech.gears_text()


def test_help_gears_covers_the_layers_conventions_checks_and_fixes():
    text = mech.gears_text()
    for words in ("Planetary.options", "GearSpec", "gear_sketch", "ring_sketch", "Mesh", "pose_b", "SpurGear",
                  "RingGear", "a tooth on +u", "a tooth space on +u", "gear_backlash", "meshes", "turns",
                  "gear-mesh-gap", "gear-interference", "bad-gear", ".at(", "crank",
                  "a carrier of your own", "GB.carrier_pose(self.crank", "GB.planet_poses(0*deg) in its own frame",
                  "turns them twice", 'fit(pin_d, "clearance")'):
        assert words in text, words


BOX = "from aicad import Box, Part, mm\n\n\nclass Holder(Part):\n    def build(self):\n        self.body = Box(10 * mm, 10 * mm, 10 * mm)\n"


@pytest.mark.parametrize("prose", ["A wall hook for hanging climbing gear.", "A camping gear holder."])
def test_gear_alone_is_a_weak_word_and_gives_no_hint(tmp_path, prose):
    result = _project(tmp_path, f'"""{prose}"""\n{BOX}')
    assert result.ok, str(result)
    assert not [d for d in result.diagnostics if d.code == "gears-available"]
    assert "working-to-a-standard" not in [s["name"] for s in result.skills]


def test_a_gear_word_beside_gear_gives_the_hint(tmp_path):
    result = _project(tmp_path, f'"""A gear train for my clock."""\n{BOX}')
    [hint] = [d for d in result.diagnostics if d.code == "gears-available"]
    assert "names gear train:" in hint.message


def test_mech_imported_in_another_part_file_silences_the_hint(tmp_path):
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "drive.py").write_text(
        '"""The drive."""\nfrom aicad import Extrude, Part, mm\nfrom aicad.kits import mech\n\n\n'
        "class Drive(Part):\n    def build(self):\n"
        "        self.teeth = Extrude(mech.gear_sketch(mech.GearSpec(20, 1.5 * mm)), 5 * mm)\n")
    code = ('"""A housing for the gearbox."""\nfrom aicad import Assembly\nfrom parts.drive import Drive\n\n\n'
            "class Housing(Assembly):\n    def build(self):\n        self.drive = Drive()\n")
    (tmp_path / "project.toml").write_text('[project]\nprocess = "fdm"\n')
    (tmp_path / "parts" / "p.py").write_text(code)
    result = build_file("parts/p.py", root=tmp_path)
    assert result.ok, str(result)
    assert not [d for d in result.diagnostics if d.code == "gears-available"]
    # without the drive's file in the build, the same housing gets the hint
    (tmp_path / "parts" / "q.py").write_text(f'"""A housing for the gearbox."""\n{BOX}')
    other = build_file("parts/q.py", root=tmp_path)
    assert [d for d in other.diagnostics if d.code == "gears-available"]


# --- G2a Task 10: help gears' helical, worm, rack and train sections ---------------------------------------------

GEAR_SNIPPETS = ("mech.WormPair(module=1.5*mm, starts=1, wheel_teeth=30, worm_d=14*mm)", "DRIVE.worm_frame()",
                 "mech.Worm(DRIVE, 30*mm)", "mech.WormWheel(DRIVE, 8*mm)",
                 "mech.Mesh(PINION, mech.RackSpec.of(PINION))",
                 "mech.Train([(DRIVE, self.worm, self.wheel), (RACK, self.pinion, self.rack, -90*deg)], "
                 "same_shaft=[(self.wheel, self.pinion, 6*mm)], carried=[(self.carriage, self.rack)])",
                 "joint(self.rack.back, self.carriage.mount, offset=(30*mm, 0*mm, 0*mm))",
                 "train.poses(train.input_at(self.rack, self.x))", "mech.turns_ok(self, train)",
                 "mech.turns_ok(self, train, over=train.input_for(self.rack, 80*mm), steps=16, also=[(self.carriage, "
                 "self.rail)], name=\"stroke\")",
                 "mech.meshes_ok(self.worm, self.wheel, DRIVE)", 'helix_angle=20*deg, hand="right"',
                 "helix_angle=30*deg, herringbone=True")

GEAR_WORKED = '''"""A worm drive, a rack and the carriage on it (the snippets of aicad help gears, G2a)."""
from aicad import Assembly, Datum, Extrude, Length, Part, Sketch, deg, joint, mm
from aicad.kits import mech

DRIVE = mech.WormPair(module=1.5*mm, starts=1, wheel_teeth=30, worm_d=14*mm)
PINION = mech.GearSpec(24, 1.5*mm)
RACK = mech.Mesh(PINION, mech.RackSpec.of(PINION))
HELICAL = mech.GearSpec(20, 1.5*mm, helix_angle=20*deg, hand="right")
HERRINGBONE = mech.GearSpec(20, 1.5*mm, helix_angle=30*deg, herringbone=True)


class Carriage(Part):
    """A block on the rack's back: 60mm along it, 12mm deep, its mount on its +y face."""

    def build(self):
        self.body = Extrude(Sketch.rect(60*mm, 12*mm).at(30*mm, -6*mm), 8*mm)
        self.top = Datum.frame(normal="+y")
        self.port("mount", self.top)


class Rail(Part):
    """A fixed guide beside the carriage's path."""

    def build(self):
        self.body = Extrude(Sketch.rect(200*mm, 12*mm), 8*mm)


class Drive(Assembly):
    x: Length = -100*mm  # the rack's origin at the stroke's start: the pinion 100mm along the rack
    length: Length = 120*mm

    def build(self):
        self.worm_axis = DRIVE.worm_frame()
        self.worm = mech.Worm(DRIVE, 30*mm)
        self.wheel = mech.WormWheel(DRIVE, 8*mm)
        self.pinion = mech.SpurGear(PINION, 8*mm)
        self.rack = mech.Rack(PINION, self.length, 10*mm)
        self.carriage = Carriage()
        joint(self.rack.back, self.carriage.mount, offset=(30*mm, 0*mm, 0*mm))
        train = self.train()
        poses = train.poses(train.input_at(self.rack, self.x))
        self.worm.on(self.worm_axis, turn=poses[self.worm].turn)
        self.wheel.at(poses[self.wheel])
        self.pinion.at(poses[self.pinion])
        self.rack.at(poses[self.rack])
        self.rail = Rail().at(0*mm, -32.5*mm, 15*mm)  # beside the carriage (z 6 to 14mm), 1mm clear of it
        self.allow("potential-overhang", on=self.worm, reason="the worm prints on its end: its flanks overhang")
        self.helical = mech.SpurGear(HELICAL, 8*mm).at(-60*mm, 40*mm, 0*mm)
        self.herringbone = mech.SpurGear(HERRINGBONE, 8*mm).at(-60*mm, -80*mm, 0*mm)

    def train(self):
        return mech.Train([(DRIVE, self.worm, self.wheel), (RACK, self.pinion, self.rack, -90*deg)], same_shaft=[(self.wheel, self.pinion, 6*mm)], carried=[(self.carriage, self.rack)])

    def checks(self):
        train = self.train()
        yield from HELICAL.checks(part=self.helical)
        yield from HERRINGBONE.checks(part=self.herringbone)
        yield from DRIVE.checks(parts=(self.worm, self.wheel))
        yield mech.meshes_ok(self.worm, self.wheel, DRIVE)
        yield mech.meshes_ok(self.pinion, self.rack, RACK)
        yield mech.turns_ok(self, train)
        yield mech.turns_ok(self, train, over=train.input_for(self.rack, 80*mm), steps=16, also=[(self.carriage, self.rail)], name="stroke")


__main_part__ = Drive
'''

PINION = mech.GearSpec(24, 1.5 * mm)
RACK = mech.Mesh(PINION, mech.RackSpec.of(PINION))

RACK_WORKED = '''"""A rack pair placed by pose_b (the snippets of aicad help gears, G2a)."""
from aicad import Angle, Assembly, deg, mm
from aicad.kits import mech

PINION = mech.GearSpec(24, 1.5*mm)
RACK = mech.Mesh(PINION, mech.RackSpec.of(PINION))


class RackPair(Assembly):
    turn: Angle = -217*deg  # the pinion's turn: the rack's origin at x = 18mm·(turn + 90deg) = -39.9mm, its middle at it

    def build(self):
        self.pinion = mech.SpurGear(PINION, 8*mm).at(0*mm, 0*mm, 0*mm, turn=self.turn)
        self.rack = mech.Rack(PINION, 80*mm, 10*mm).at(RACK.pose_b(angle_a=self.turn, at=-90*deg))

    def checks(self):
        yield from RACK.checks(parts=(self.pinion, self.rack))
        yield mech.meshes_ok(self.pinion, self.rack, RACK)
        yield mech.turns_ok(self.pinion, self.rack, RACK)


__main_part__ = RackPair
'''


def test_help_gears_covers_g2a():
    text = mech.gears_text()
    for words in ("Helical and herringbone", "normal module", "transverse_pressure_angle", "b needs hand='left'",
                  "herringbone=True", "30deg", "45deg", "Worm and wheel", "axial module", "self_locking",
                  "never guaranteed", "not throated", "point contact", "pose_wheel", "worm_frame", "Racks",
                  "travel_per_turn", "pi·m·z", "segments=", "rack-longer-than-bed", "Trains", "same_shaft",
                  "input_for", "turns_ok(self, train)", "one period",
                  # the reviews' notes (G2a Tasks 6 to 9): what was built
                  "Extrude(..., twist=, herringbone=True)", "6% at 20deg, 13% at 30deg", "turn 0", "ZI",
                  "about 1 to 2s to build", "the hand opposite its pinion's", "back", "input_at", "train.period",
                  "gear-mesh-gap", "also="):
        assert words in text, words
    assert "teeth_top" not in text


def test_the_numbers_in_help_gears_are_the_kits():
    """Each G2a number help gears states is what the kit computes."""
    from aicad import deg, mm

    text = mech.gears_text()
    drive = mech.WormPair(module=1.5 * mm, starts=1, wheel_teeth=30, worm_d=14 * mm)
    assert (f"DRIVE.ratio {drive.ratio:g}, DRIVE.lead_angle {drive.lead_angle.value:.2f}deg, DRIVE.lead "
            f"{drive.lead.value:.3f}mm, DRIVE.centre_distance {drive.centre_distance.value:g}mm") in text
    assert drive.self_locking == "possible"
    pinion = mech.GearSpec(24, 1.5 * mm)
    rack = mech.Mesh(pinion, mech.RackSpec.of(pinion))
    assert f"24 teeth at m1.5: {rack.travel_per_turn.value:.0f}mm" in text
    helical = mech.GearSpec(20, 1.5 * mm, helix_angle=20 * deg, hand="right")
    assert f"({helical.transverse_pressure_angle.value:.2f}deg at 20deg, 20deg)" in text


def test_every_gear_snippet_is_in_the_text_and_the_worked_file_builds(tmp_path):
    text = mech.gears_text()
    for snippet in GEAR_SNIPPETS:
        assert snippet in text and snippet in GEAR_WORKED, snippet
    result = _project(tmp_path, GEAR_WORKED, level="heavy")  # the stroke swept in full: every sample read
    assert result.ok and all(c.passed for c in result.checks), str(result)
    stroke = next(c for c in result.checks if c.name == "stroke")
    assert "17 steps" in stroke.message and "(rack +80mm)" in stroke.message, stroke.message  # both ends sampled
    drive = result.built.part
    train = drive.train()
    assert f"train.per_turn(self.rack, of=self.wheel) {train.per_turn(drive.rack, of=drive.wheel).value:.0f}mm" in text


def test_the_stroke_check_fails_a_rack_30mm_short_at_its_far_end(tmp_path):
    """The same drive with a 90mm rack whose far 30mm is missing (its origin 30mm on): the period check passes at
    the start, the stroke check fails gear-mesh-gap where the pinion runs off, at the far end."""
    code = GEAR_WORKED.replace("x: Length = -100*mm", "x: Length = -70*mm").replace(
        "length: Length = 120*mm", "length: Length = 90*mm")
    result = _project(tmp_path, code)
    checks = {c.name: c for c in result.checks}
    assert checks["turns(worm, wheel, pinion, rack)"].status == "pass", checks["turns(worm, wheel, pinion, rack)"]
    stroke = checks["stroke"]
    assert stroke.status == "fail" and stroke.code == "gear-mesh-gap", stroke.message
    travel = float(stroke.message.split("(rack ")[1].split("mm)")[0])
    assert travel > 65, stroke.message  # the pinion leaves the rack past 70mm of the 80mm stroke


def test_the_rack_snippet_builds_at_pose_b(tmp_path):
    text = mech.gears_text()
    for snippet in ("mech.Rack(PINION, 80*mm, 10*mm).at(RACK.pose_b(angle_a=self.turn, at=-90*deg))",
                    "mech.turns_ok(self.pinion, self.rack, RACK)"):
        assert snippet in text and snippet in RACK_WORKED, snippet
    result = _project(tmp_path, RACK_WORKED)
    assert result.ok and all(c.passed for c in result.checks), str(result)
    assert RACK.pose_b(angle_a=-217 * deg, at=-90 * deg).u.value == pytest.approx(-39.9, abs=0.05)


def test_help_gears_names_a_racks_back_holes():
    """G2a final fixes P4: Rack(..., back_holes=) is in help gears."""
    text = mech.gears_text()
    assert 'back_holes=(hole.pilot(M3, kind="forming"), [20*mm, 60*mm])' in text and "less min_wall" in text


def test_the_frames_help_gears_states_are_the_built_ones():
    """G2a final fixes P5: the frames and envelope lines of help gears, built and read back."""
    from aicad import Assembly, Extrude, Part, Pose, Sketch
    from aicad.kernel.evaluate import evaluate

    text = mech.gears_text()
    for words in ("DRIVE.worm_tip_d 17mm, DRIVE.wheel_tip_d 47.98mm", "DRIVE.envelope(worm_length=30*mm, "
                  "wheel_width=8*mm)", "u -x (toward the wheel), v +z (the wheel's axis), n +y (the worm's axis)",
                  "u +x (its travel), v -z, n +y (toward the pinion)",
                  "(the back face, at -8.5mm for 10mm at m1.5), u +x, v +z, n -y",
                  "self.pinion.at(Pose(0*mm, 0*mm, 6*mm, turn)) puts its bottom face at z = 6mm",
                  ".on(self.worm_axis, turn=poses[self.worm].turn)"):
        assert words in text, words
    drive = mech.WormPair(module=1.5 * mm, starts=1, wheel_teeth=30, worm_d=14 * mm)
    assert f"{drive.worm_tip_d.value:g}mm" == "17mm" and f"{drive.wheel_tip_d.value:.2f}mm" == "47.98mm"
    assert drive.envelope(worm_length=30 * mm, wheel_width=8 * mm)["wheel"]["n"][1] == drive.wheel_tip_d / 2
    pinion = mech.GearSpec(24, 1.5 * mm)

    class Probe(Part):
        def build(self):
            self.b = Extrude(Sketch.rect(1 * mm, 1 * mm), 1 * mm)

    class Frames(Assembly):
        def build(self):
            self.worm_axis = drive.worm_frame()
            self.on_axis = Probe().on(self.worm_axis)
            self.rack = mech.Rack(pinion, 60 * mm, 10 * mm)
            self.on_pitch = Probe().on(self.rack.pitch)
            self.on_back = Probe().on(self.rack.back)
            self.pinion = mech.SpurGear(pinion, 8 * mm).at(Pose(0 * mm, 0 * mm, 6 * mm, 0 * deg))

    built = evaluate(Frames())

    def frame(name):
        c = built.children[name]
        o = c.to_world((0, 0, 0))
        return o, [tuple(round(x - y, 9) + 0.0 for x, y in zip(c.to_world(e), o)) for e in ((1, 0, 0), (0, 1, 0),
                                                                                            (0, 0, 1))]

    assert frame("on_axis") == (pytest.approx((29.5, 0, 0)), [(-1, 0, 0), (0, 0, 1), (0, 1, 0)])
    assert frame("on_pitch") == (pytest.approx((0, 0, 0)), [(1, 0, 0), (0, 0, -1), (0, 1, 0)])
    assert frame("on_back") == (pytest.approx((0, -8.5, 0)), [(1, 0, 0), (0, 0, 1), (0, -1, 0)])
    from aicad.kernel.faces import bounds
    assert bounds(built.children["pinion"].shape)[2] == pytest.approx(6.0, abs=1e-6)
