"""Check levels T5 (spec `2026-11-22-aicad-check-levels-design.md` §2, §3): `fluid.passages_ok` graduated, and
`fluid.walls_ok` from medium up. Fast classifies each opening's probe against the placed bodies (in material:
blocked, a failure at every level) and says the chambers were not read; medium makes the chambers (today's check);
heavy adds a leak's trail as waypoints, each with the part it lies on, in the result's `measured` (GitHub #57 item 4).

The toy is `test_passages.py`'s: a brass tube plugged at the top by a piston with two O-rings in glands, a side port
through the wall; without its rings it leaks through the plug's 0.05mm gap, which only the chambers find."""
import json

from aicad import Assembly, Datum, Holes, Length, Part, Revolve, SignedLength, Sketch, build, mm
from aicad.kits import fluid
from aicad.kits.fluid.passages import Passages, Walls
from aicad.core.wording import and_list
from aicad.diagnostics import format_result
from aicad.levels import forms
from aicad.profile import Profile

GLAND = fluid.Gland(fluid.oring(17.4 * mm, 2 * mm), "piston", 20 * mm)


def section(points):
    return Sketch.polygon(points=[(r * mm, z * mm) for r, z in points])


class Tube(Part):
    """A tube Ø20 inside, z 0 to 50, 5mm wall; a Ø3 side port at z 20. Ports: `inlet` (its bottom, n -z), `side` (the
    port's mouth, n +x) and `blind` (on the outer wall at z 35, where no hole is: inside it is brass)."""

    process = "turn"
    material = "brass"

    def build(self):
        self.axial = Datum.axial("+z")
        self.body = Revolve(section([(10, 0), (15, 0), (15, 50), (10, 50)]).on(self.axial))
        self.side_at = Datum.frame(at=(15 * mm, 0 * mm, 20 * mm), normal="+x")
        self.side_hole = Holes(3 * mm).through(self.side_at)
        self.inlet_at = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.blind_at = Datum.frame(at=(15 * mm, 0 * mm, 35 * mm), normal="+x")
        self.port("inlet", self.inlet_at)
        self.port("side", self.side_at)
        self.port("blind", self.blind_at)
        self.allow("turn-off-axis", on=self.side_hole, reason="a test")


class Plug(Part):
    process = "turn"
    material = "brass"

    def build(self):
        self.axial = Datum.axial("+z")
        r = GLAND.part_d.value / 2
        self.body = Revolve(section([(0, 30), (r, 30), (r, 55), (0, 55)]).on(self.axial))
        self.groove = Revolve(GLAND.section(33 * mm).on(self.axial), cut=True)
        self.upper = Revolve(GLAND.section(40 * mm).on(self.axial), cut=True)


class Pipe(Assembly):
    ring: SignedLength = 1 * mm  # 0: no O-ring
    blind: Length = 0 * mm  # 1: the side opening declared at the blind port

    def build(self):
        self.tube = Tube()
        self.plug = Plug()
        if self.ring.value:
            self.o_ring = fluid.ORing(GLAND, 33 * mm)
            self.upper_ring = fluid.ORing(GLAND, 40 * mm)

    def checks(self):
        inlet = fluid.opening(self.tube.inlet, 24 * mm)
        side = fluid.opening(self.tube.blind if self.blind.value else self.tube.side, 6 * mm, name="side")
        yield fluid.passages_ok(inlet, side, name="passages")
        yield fluid.walls_ok(inlet, side, pressure=15 * fluid.bar, name="walls")


def levels(**params) -> dict:
    """Each level's build of `Pipe(**params)`: its checks by name."""
    out = {}
    for level in ("fast", "medium", "heavy"):
        result = build(Pipe(**params), Profile(process="turn"), level=level)
        out[level] = {c.name: c for c in result.checks}
    return out


def test_passages_has_three_forms_and_walls_runs_from_medium():
    assert [str(f) for f in forms(Passages)] == ["fast", "medium", "heavy"]
    assert [str(f) for f in forms(Walls)] == ["medium"]


def test_a_sealed_chamber_passes_every_level_fast_saying_what_it_did_not_read():
    got = levels()
    fast = got["fast"]["passages"]
    assert fast.status == "pass" and fast.level == "fast", fast.message
    assert fast.message == ("passages: openings clear (0.3mm inside each is no material); not sealed-checked (fast: "
                            "medium reads the chambers)")
    assert "walls" not in got["fast"]  # medium and up
    for level in ("medium", "heavy"):
        check = got[level]["passages"]
        assert check.status == "pass" and check.level == level and "sealed; inlet and side:" in check.message
        assert got[level]["walls"].status == "pass" and got[level]["walls"].level == "medium"


def _named_leak():
    """The leaking pipe's `passages` alone, at heavy (`--only passages`)."""
    return build(Pipe(ring=0 * mm), Profile(process="turn"), level="heavy", only="passages")


def test_no_invented_failure_a_leak_only_the_chambers_find():
    """Without its O-rings the plug's 0.05mm gap lets the water out: fast (the probes are clear) passes; medium and
    heavy fail. The heavy form waits for `walls`, which fails at medium; named, it gives the trail's waypoints, each on
    a part, out to the air."""
    got = levels(ring=0 * mm)
    assert got["heavy"]["passages"].level == "medium"  # held: the form of the level that failed
    assert got["fast"]["passages"].status == "pass", got["fast"]["passages"].message
    medium, heavy = got["medium"]["passages"], _named_leak().checks[0]
    for check in (medium, heavy):
        assert check.status == "fail" and "opening inlet's chamber reaches the outside air" in check.message
    assert medium.measured is None and "its trail:" not in medium.message
    assert heavy.trail and len(heavy.measured) == len(heavy.trail)
    for (point, part), at in zip(heavy.measured, heavy.trail):
        assert point == tuple(round(c, 6) for c in at)
        assert part in ("tube", "plug", "chamber", "outside air"), part
    assert heavy.measured[-1][1] == "outside air"
    assert {"tube", "plug"} & {part for _, part in heavy.measured}
    assert f"its trail: {len(heavy.measured)} waypoints (world mm, in measured), along tube" in heavy.message
    plain = json.loads(json.dumps(heavy.to_dict()))
    assert plain["level"] == "heavy" and plain["measured"][0][1] == heavy.measured[0][1]
    assert plain["measured"][0][0] == list(heavy.measured[0][0])


def test_the_text_form_summarises_a_heavy_trail_never_dumping_its_waypoints():
    """The failed row's detail line names the trail's waypoint count and what they lie on; the waypoints themselves
    stay in the JSON (`measured`)."""
    result = _named_leak()
    [heavy] = result.checks
    text = format_result(result)
    parts = list(dict.fromkeys(part for _, part in heavy.measured))
    assert f"trail: {len(heavy.measured)} waypoints through {and_list(parts)}" in text, text
    assert "measured ((" not in text and str(heavy.measured[0][0]) not in text, text


def test_an_opening_on_material_is_blocked_at_every_level():
    got = levels(blind=1 * mm)
    fast = got["fast"]["passages"]
    assert fast.status == "fail", fast.message
    assert fast.message == ("passages: opening side is blocked: 0.3mm inside it is material (tube), not a chamber "
                            "(fast)")
    for level in ("medium", "heavy"):
        check = got[level]["passages"]
        assert check.status == "fail" and "opening side is blocked" in check.message, check.message
