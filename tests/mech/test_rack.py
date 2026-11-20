"""The rack (G2a Task 8, spec §3.3): its profile (addendum 1·m, dedendum 1.25·m, pitch π·m, flanks at α, thinned
by the backlash), travel per pinion turn π·m·z, the exact pose_b, segments in phase, rack-longer-than-bed, a helical
rack, built pairs that mesh."""
import math

import pytest

from aicad import M3, Assembly, Extrude, Part, Sketch, build, deg, hole, joint, mm, no_interference
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import bounds, is_valid, solids_of, volume
from aicad.kits import mech
from aicad.kits.mech import GearError
from aicad.profile import Profile, using

PINION = mech.GearSpec(24, 1.5 * mm)
RACK = mech.RackSpec.of(PINION)
MESH = mech.Mesh(PINION, RACK)


def test_travel_per_turn_is_pi_m_z():
    """Spec §7.1: the rack's travel π·m·z (113mm per turn of a 24-tooth m1.5 pinion: the probe's slide)."""
    assert MESH.travel_per_turn.value == pytest.approx(math.pi * 1.5 * 24, rel=1e-12)
    assert MESH.travel(90 * deg).value == pytest.approx(math.pi * 1.5 * 24 / 4, rel=1e-12)
    assert MESH.centre_distance == 18 * mm  # m·z/2 above the pitch line, unshifted


def test_the_rack_profile():
    p = RACK.transverse_pitch.value
    assert p == pytest.approx(math.pi * 1.5)
    b = RACK.backlash.value
    assert RACK.half_width(0.0) == pytest.approx((p / 2 - b) / 2)
    assert RACK.half_width(1.5) == pytest.approx((p / 2 - b) / 2 - 1.5 * math.tan(math.radians(20)))
    pts = RACK.outline(0.0, 4 * p, 10.0)
    assert min(y for _, y in pts) == pytest.approx(1.5 - 10.0) and max(y for _, y in pts) == pytest.approx(1.5)
    assert sum(1 for _, y in pts if abs(y - 1.5) < 1e-9) == 2 * 4  # four teeth, two tip corners each


def test_pose_b_is_exact():
    pose = MESH.pose_b(angle_a=-90 * deg, at=-90 * deg)  # a tooth pointing at the rack: its space at x = 0
    assert (pose.u.value, pose.v.value, pose.turn.value) == (pytest.approx(0.0, abs=1e-12), pytest.approx(-18.0),
                                                             pytest.approx(0.0, abs=1e-12))
    moved = MESH.pose_b(angle_a=-90 * deg + 360 / 24 * deg, at=-90 * deg)  # one tooth on: one pitch of travel
    assert moved.u.value == pytest.approx(math.pi * 1.5, rel=1e-12) and moved.v.value == pytest.approx(-18.0)


def test_a_rack_spec_must_match_its_pinion():
    with pytest.raises(GearError) as exc:
        mech.Mesh(PINION, mech.RackSpec(2 * mm))
    assert "different modules" in exc.value.message
    helical = mech.GearSpec(24, 1.5 * mm, helix_angle=20 * deg)  # right-hand: its rack is left-hand (fix round 1)
    with pytest.raises(GearError) as exc:
        mech.Mesh(helical, mech.RackSpec(1.5 * mm, helix_angle=20 * deg, hand="right"))
    assert "the rack is for a left-hand pinion" in exc.value.message
    assert "give it hand='left', or RackSpec.of(pinion)" in exc.value.message
    assert mech.RackSpec.of(helical).hand == "left" and mech.RackSpec.of(PINION).hand == "right"
    assert mech.Mesh(helical, mech.RackSpec(1.5 * mm, helix_angle=20 * deg, hand="left")).rack
    with pytest.raises(GearError) as exc:
        mech.Mesh(RACK, PINION)
    assert "put the rack as b" in exc.value.message
    with pytest.raises(GearError) as exc:
        MESH.ratio
    assert "travel_per_turn" in exc.value.message


# the pinion turned so the rack's origin sits 30mm before the contact: the contact mid-rack
PHI = -90 * deg - math.degrees(30 / 18) * deg


class RackPair(Assembly):
    def build(self):
        self.pinion = mech.SpurGear(PINION, 8 * mm).at(0 * mm, 0 * mm, 0 * mm, turn=PHI)
        self.rack = mech.Rack(PINION, 60 * mm, 10 * mm).at(MESH.pose_b(angle_a=PHI, at=-90 * deg))

    def checks(self):
        yield from MESH.checks(parts=(self.pinion, self.rack))
        yield mech.meshes_ok(self.pinion, self.rack, MESH)
        yield no_interference(self.pinion, self.rack)


def test_a_built_rack_pair_meshes():
    """Spec §7.3: the rack pair passes meshes (turns: Task 9)."""
    result = build(RackPair())
    assert result.ok, str(result)
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks if c.status != "pass"]
    rack = result.tree["children"][1]
    assert [c["path"] for c in rack["children"]] == ["rack_pair.rack.piece_0"]  # the tree names a child by its path
    assert "pitch" in {p["name"] for p in rack["ports"]}


def test_segments_cut_at_space_centres_keep_the_teeth_in_phase():
    rack = mech.Rack(PINION, 200 * mm, 10 * mm, segments=2)
    cuts = RACK.cuts(200.0, 2)
    p = RACK.transverse_pitch.value
    assert len(cuts) == 2 and cuts[0][0] == 0 and cuts[-1][1] == 200
    assert cuts[0][1] == cuts[1][0] and (cuts[0][1] / p) == pytest.approx(round(cuts[0][1] / p), abs=1e-9)
    built = evaluate(rack)
    assert [n for n in built.children] == ["piece_0", "piece_1"]
    whole = volume(evaluate(mech.Rack(PINION, 200 * mm, 10 * mm)).children["piece_0"].body.shape)
    parts = sum(volume(c.body.shape) for c in built.children.values())
    assert parts == pytest.approx(whole, rel=1e-9)  # cut at a space centre: nothing lost, nothing doubled


def test_a_rack_longer_than_the_bed_warns_on_fdm():
    with using(Profile(process="fdm")):
        [check] = [c for c in mech.Rack(PINION, 300 * mm, 10 * mm).checks() if "bed" in c.label]
        assert check.ok and check.note.startswith("warning: rack-longer-than-bed: 300mm is longer than the bed's "
                                                  "220mm: Rack(..., segments=2)")
        [check] = [c for c in mech.Rack(PINION, 300 * mm, 10 * mm, segments=2).checks() if "bed" in c.label]
        assert check.note is None


def test_a_rack_too_low_is_bad_gear():
    with pytest.raises(GearError) as exc:
        mech.Rack(PINION, 60 * mm, 3 * mm)
    assert "height runs from its back to its tips" in exc.value.message


HELICAL = mech.GearSpec(24, 1.5 * mm, helix_angle=20 * deg, hand="right")


class HelicalRackPair(Assembly):
    def build(self):
        m = mech.Mesh(HELICAL, mech.RackSpec.of(HELICAL))
        phi = -90 * deg - math.degrees(30 / (HELICAL.pitch_d.value / 2)) * deg
        self.pinion = mech.SpurGear(HELICAL, 8 * mm).at(0 * mm, 0 * mm, 0 * mm, turn=phi)
        self.rack = mech.Rack(HELICAL, 60 * mm, 10 * mm).at(m.pose_b(angle_a=phi, at=-90 * deg))

    def checks(self):
        yield mech.meshes_ok(self.pinion, self.rack, mech.Mesh(HELICAL, mech.RackSpec.of(HELICAL)))


def test_a_helical_rack_is_a_shear_and_meshes():
    result = build(HelicalRackPair())
    assert result.ok, str(result)
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]
    piece = evaluate(HelicalRackPair()).children["rack"].children["piece_0"]
    assert is_valid(piece.body.shape) and len(solids_of(piece.body.shape)) == 1


class PhasedPair(Assembly):
    """A pinion at `phi` against a rack placed by the pair at it: one tooth of contact anywhere along the rack."""

    def __init__(self, pinion, length, phi, segments=1, **params):
        super().__init__(**params)
        self.pinion_spec, self.length, self.phi, self.segments = pinion, length, phi, segments

    def build(self):
        mesh = mech.Mesh(self.pinion_spec, mech.RackSpec.of(self.pinion_spec))
        self.mesh = mesh
        self.pinion = mech.SpurGear(self.pinion_spec, 8 * mm).at(0 * mm, 0 * mm, 0 * mm, turn=self.phi)
        self.rack = mech.Rack(self.pinion_spec, self.length, 10 * mm, segments=self.segments).at(
            mesh.pose_b(angle_a=self.phi, at=-90 * deg))

    def checks(self):
        yield mech.meshes_ok(self.pinion, self.rack, self.mesh)
        yield no_interference(self.pinion, self.rack)


def _contact_at(spec, x):
    """The pinion angle that puts the rack's x (mm, along it from its origin) at the contact below the pinion."""
    return -90 * deg - math.degrees(x / (spec.pitch_d.value / 2)) * deg


@pytest.mark.parametrize("spec", [PINION, HELICAL], ids=["spur", "helical"])
@pytest.mark.parametrize("x", [21.0, 30.0 + 4.712388980384 / 3, 30.0 + 4.712388980384 / 2, 37.3])
def test_the_pair_meshes_at_any_pinion_angle(spec, x):
    """The phase sign (G2a Task 8): the measured gap is the flank gap at pinion angles a whole tooth, a third and a
    half of one apart and at an odd one, so the rack's travel follows the pinion's turn exactly."""
    result = build(PhasedPair(spec, 60 * mm, _contact_at(spec, x)))
    assert result.ok, str(result)
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]


def test_a_segmented_rack_meshes_across_its_joint():
    """Two pieces cut at a space centre: the pinion's tooth sits in the joint's space, touching both pieces."""
    [(_, cut), _] = RACK.cuts(200.0, 2)
    result = build(PhasedPair(PINION, 200 * mm, _contact_at(PINION, cut), segments=2))
    assert result.ok, str(result)
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks]
    assert len(result.checks) == 3  # meshes, no_interference and the rack's own top land


def test_the_travel_direction_is_checked(monkeypatch):
    """A rack moved the wrong way along itself (the travel's sign flipped) fails meshes: the phase is tested."""
    good = mech.Mesh.pose_b

    def flipped(self, angle_a=0 * deg, at=0 * deg):
        return good(self, angle_a=2 * at - angle_a, at=at)

    monkeypatch.setattr(mech.Mesh, "pose_b", flipped)
    result = build(PhasedPair(PINION, 60 * mm, _contact_at(PINION, 30.0 + 4.712388980384 / 3)))
    assert any(c.status == "fail" for c in result.checks)


def test_the_rack_pairs_contact_ratio_and_flank_check():
    """Spec's formula: [sqrt(r_a^2 - r_b^2) - r sin a + (h_a - x) m / sin a] / (pi m cos a); a pinion whose flank the
    rack's tip line reaches below its base circle fails, naming the shift that clears it."""
    a = math.radians(20)
    s1 = math.sqrt(19.5 ** 2 - (18 * math.cos(a)) ** 2)
    expected = (s1 - 18 * math.sin(a) + 1.5 / math.sin(a)) / (math.pi * 1.5 * math.cos(a))
    assert MESH.contact_ratio == pytest.approx(expected, rel=1e-12)
    assert MESH.flank_gap.value == pytest.approx(RACK.backlash.value * math.cos(a), rel=1e-12)
    assert all(c.ok for c in MESH.checks(process="none"))
    low = mech.GearSpec(16, 1.5 * mm, shift=0)  # a slight undercut, accepted alone
    [flank] = [c for c in mech.Mesh(low, mech.RackSpec.of(low)).pair_checks(process="none") if "involute" in c.label]
    assert not flank.ok and "shift >= 0.07 on 16T m1.5mm" in flank.fix


def test_a_gear_pair_has_no_travel():
    with pytest.raises(GearError) as exc:
        mech.Mesh(PINION, PINION.with_shift(0)).travel_per_turn
    assert "is a gear pair" in exc.value.message



def test_a_mesh_takes_a_rack_part():
    rack = mech.Rack(PINION, 60 * mm, 10 * mm)
    mesh = mech.Mesh(PINION, rack)
    assert mesh.rack and mesh.b == RACK and mesh.travel_per_turn.value == pytest.approx(math.pi * 1.5 * 24)


def test_the_bed_check_measures_the_pieces_as_cut():
    """440mm in 2 pieces cuts at a space centre past the half: a 221.48mm piece, longer than a 220mm bed."""
    with using(Profile(process="fdm")):
        rack = mech.Rack(PINION, 440 * mm, 10 * mm, segments=2)
        assert max(b - a for a, b in RACK.cuts(440.0, 2)) == pytest.approx(47 * math.pi * 1.5)  # 221.48mm
        [check] = [c for c in rack.checks() if "bed" in c.label]
        assert check.measured.value == pytest.approx(221.482, abs=1e-3)
        assert check.note.startswith("warning: rack-longer-than-bed: its longest piece, 221.48mm, is longer than the "
                                     "bed's 220mm: Rack(..., segments=3)")
        [check] = [c for c in mech.Rack(PINION, 440 * mm, 10 * mm, segments=3).checks() if "bed" in c.label]
        assert check.note is None


def test_a_sliver_piece_or_a_bad_count_is_refused_at_the_line():
    with pytest.raises(GearError) as exc:
        mech.Rack(PINION, 5 * mm, 10 * mm, segments=2)
    assert "at least one pitch" in exc.value.message and "give length >= 9.42mm, or segments <= 1" in exc.value.message
    assert exc.value.source and "test_rack.py" in exc.value.source
    for bad in (0, True, 1.5):
        with pytest.raises(GearError) as exc:
            mech.Rack(PINION, 60 * mm, 10 * mm, segments=bad)
        assert "segments is a whole number" in exc.value.message


def test_tooth_depths_that_cross_are_refused():
    with pytest.raises(GearError) as exc:
        mech.RackSpec(1.5 * mm, 25 * deg, addendum=2.0, dedendum=2.25)
    assert "come to a point" in exc.value.message
    with pytest.raises(GearError) as exc:
        mech.RackSpec(1.5 * mm, 30 * deg, dedendum=1.6)
    assert "roots overlap" in exc.value.message


def test_the_pair_checks_tip_and_root_clearance():
    [ok] = [c for c in MESH.pair_checks(process="none") if "tips clear" in c.label]
    assert ok.ok and ok.measured.value == pytest.approx(0.25 * 1.5)
    deep = mech.RackSpec(1.5 * mm, addendum=1.25, dedendum=1.5)
    [bad] = [c for c in mech.Mesh(PINION, deep).pair_checks(process="none") if "tips clear" in c.label]
    assert not bad.ok and "RackSpec.of(pinion)" in bad.fix


class Carriage(Part):
    """A block from x = 0 to 20 in its own frame: where its +x end lands shows a mirror."""

    def build(self):
        self.block = Extrude(Sketch.rect(20 * mm, 6 * mm).at(10 * mm, 0 * mm), 4 * mm)
        self.port("mount", self.origin)


class Carried(Assembly):
    def __init__(self, port, flip, **params):
        super().__init__(**params)
        self.which, self.flip = port, flip

    def build(self):
        self.rack = mech.Rack(PINION, 60 * mm, 10 * mm)
        self.carriage = Carriage()
        joint(getattr(self.rack, self.which), self.carriage.mount, offset=(10 * mm, 0 * mm, 0 * mm), flip=self.flip)


def test_the_ports_run_along_the_travel():
    """`pitch` and `back` have u = +x, the rack's travel (mesh.travel), so a carriage jointed 10mm along u lands at
    x = +10mm, and with flip=True its own +x runs along +x: unmirrored."""
    built = evaluate(Carried("pitch", True))
    carriage = built.children["carriage"]
    assert carriage.to_world((0, 0, 0)) == pytest.approx((10.0, 0.0, 0.0), abs=1e-9)
    assert carriage.to_world((20, 0, 0)) == pytest.approx((30.0, 0.0, 0.0), abs=1e-9)
    assert carriage.to_world((0, 0, 1)) == pytest.approx((10.0, 1.0, 0.0), abs=1e-9)  # n +y, toward the pinion
    built = evaluate(Carried("back", False))  # facing the back face, as a carriage bolted on
    carriage = built.children["carriage"]
    assert carriage.to_world((0, 0, 0)) == pytest.approx((10.0, 1.5 - 10.0, 0.0), abs=1e-9)
    assert carriage.to_world((0, 0, 1)) == pytest.approx((10.0, 1.5 - 10.0 + 1.0, 0.0), abs=1e-9)  # into the rack


def test_the_tree_shows_segments():
    result = build(mech.Rack(PINION, 200 * mm, 10 * mm, segments=2))
    assert result.tree["params"]["segments"] == 2
    assert {p["name"] for p in result.tree["ports"]} == {"pitch", "back"}


# --- G2a final fixes P4: mounting holes in a rack's back (the after-probe's stuck point 10) ------------------------

PILOT = hole.pilot(M3, kind="forming")
BAR = 10 - (1 + 1.25) * 1.5  # a 10mm rack's bar under its tooth roots, m1.5: 6.625mm


class Drilled(Assembly):
    """A 120mm rack in two pieces (cut at 61.26mm, a space centre) with an M3 pilot pair at x = 40 and 80mm: one hole
    in each piece, across the joint."""

    def build(self):
        self.rack = mech.Rack(PINION, 120 * mm, 10 * mm, segments=2, back_holes=(PILOT, [40 * mm, 80 * mm]))


def test_back_holes_drill_each_piece_that_covers_them_and_stop_above_the_roots():
    profile = Profile(process="fdm")
    with using(profile):
        result = build(Drilled(), profile)
    assert result.ok, str(result)
    rack = result.built.children["rack"]
    limit = BAR - profile.settings("fdm").min_wall.value  # the bar keeps min_wall over the roots
    for piece, x in (("piece_0", 40.0), ("piece_1", 80.0)):
        built = rack.children[piece]
        walls = [bounds(k.face) for k in built.faces(built.part.back_holes.wall)]
        assert walls, piece
        x0, y0, _, x1, y1, _ = (min(b[i] for b in walls) if i < 3 else max(b[i] for b in walls) for i in range(6))
        assert (x0 + x1) / 2 == pytest.approx(x, abs=1e-6) and x1 - x0 == pytest.approx(0.8 * 3, abs=1e-3)
        assert y0 == pytest.approx(1.5 - 10, abs=1e-6)  # from the back face
        wall = profile.settings("fdm").min_wall.value
        assert y1 == pytest.approx(1.5 - 10 + limit, abs=1e-6) and y1 <= -1.875 - wall + 1e-6
    walls = [c for c in result.checks if c.name.endswith("pilot wall")]
    assert len(walls) == 2 and all(c.status == "pass" for c in walls), [c.message for c in walls]


SHAPE = "back_holes is (a hole spec or a diameter, [x positions along the rack])"


def test_back_holes_are_refused_at_the_line_where_they_cannot_go():
    limit = BAR - Profile().settings("fdm").min_wall.value
    for kwargs, words in (
            (dict(back_holes=(PILOT, [40 * mm], 6 * mm)),
             f"at most {limit:.2f}mm (the {BAR:g}mm of bar under the tooth roots less min_wall"),
            (dict(back_holes=(PILOT, [61.26 * mm]), segments=2), "crosses the joint between piece_0 and piece_1"),
            (dict(back_holes=(PILOT, [0.5 * mm])), "runs off the rack's end"),
            (dict(back_holes=(PILOT, 40 * mm)), SHAPE),
            (dict(back_holes=("M3", [40 * mm])), SHAPE)):
        with pytest.raises(GearError) as exc:
            mech.Rack(PINION, 120 * mm, 10 * mm, **kwargs)
        assert words in exc.value.message, exc.value.message
        assert exc.value.source.endswith(f"test_rack.py:{_RACK_LINE}"), exc.value.source


_RACK_LINE = next(i for i, line in enumerate(open(__file__, encoding="utf-8"), 1)
                  if "mech.Rack(PINION, 120 * mm, 10 * mm, **kwargs)" in line)
