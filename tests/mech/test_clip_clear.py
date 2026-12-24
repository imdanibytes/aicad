"""cables_ok's clip rule `clear` (W2 fix E2, fix E's re-review Important 1): a catalogue clip's body clear of every part
but its host, of every other clip, and of every cable it doesn't hold, whether a user placed it or pasted a proposal;
a FAIL names what it runs into and how far to move it, as an `at=` that clears it.

The rig: a 12mm 6061 plate, a 5.5mm CF9_4X05 (p) at y 0 through an HT_MB4A (28 x 28mm) at x 0, screwed; optionally a
6mm wall standing on the plate beside the clip, a second cable (q) lying on the plate beside it, or a second clip."""
import re

import pytest

from aicad import Assembly, Box, Datum, Part, build, mm, xyz
from aicad.kits.wiring import FERRULE_05, JST_VH, Cable, Clip, cables_ok

AXIS = 4.7 + 5.5 / 2  # p's axis in an HT_MB4A: H + d/2


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(600 * mm, 200 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.pj_frame = Datum.frame(at=(200 * mm, 0 * mm, AXIS * mm), normal="-x")
        # W3 fix batch 7: a JST VH and a 0.5mm² ferrule hold the 0.5mm² cores (an XH and a 1.5mm² ferrule: cable-fit)
        self.port("pj", self.pj_frame, hardware=JST_VH)
        self.pt_frame = Datum.frame(at=(-200 * mm, 0 * mm, AXIS * mm), normal="+x")
        self.port("pt", self.pt_frame, hardware=FERRULE_05)
        for name, x, normal, hw in (("qj", 200, "-x", JST_VH), ("qt", -200, "+x", FERRULE_05)):
            setattr(self, f"{name}_frame", Datum.frame(at=(x * mm, 12 * mm, 2.75 * mm), normal=normal))
            self.port(name, getattr(self, f"{name}_frame"), hardware=hw)


class Wall(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(100 * mm, 6 * mm, 30 * mm)


class Hand(Assembly):
    """`clip_at` the clip's (x, y); `wall_y` a wall's centre across (None: none), `wall_x` along; `q` a second cable at
    y 12, lying on the plate, through no clip; `second` another HT_MB4A's (x, y) on the plate (None: none)."""

    clip_at = (0.0, 0.0)
    wall_y = None
    wall_x = 0.0
    q = False
    second = None
    row = "HT_MB4A"

    def build(self):
        self.base = Plate()
        if self.wall_y is not None:
            self.wall = Wall().at(self.wall_x * mm, self.wall_y * mm, 0 * mm)
        x, y = self.clip_at
        self.c = Clip(self.row, on=self.base, face="+z", at=xyz(x=x * mm, y=y * mm), along="x",
                      fix="screw" if self.row == "HT_MB4A" else None)
        self.p = Cable("CF9_4X05", ends=(self.base.pj, self.base.pt), via=[self.c])
        if self.second is not None:
            self.d = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=self.second[0] * mm, y=self.second[1] * mm),
                          along="x", fix="screw")
        if self.q:
            self.qc = Cable("CF9_4X05", ends=(self.base.qj, self.base.qt))

    def checks(self):
        yield from cables_ok(self, by=[])


def _checks(**attrs) -> dict:
    result = build(type("Hand", (Hand,), attrs)())
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    return {c.name: c for c in result.checks}


AT = re.compile(r"at=xyz\(x=([-\d.]+)\*mm, y=([-\d.]+)\*mm\)")


def test_a_clip_clear_of_its_neighbours_passes_saying_what_it_read():
    clear = _checks()["cables_ok(c): clear"]
    assert clear.passed and clear.warns is None, clear.message
    assert clear.message.startswith("HT_MB4A's body clear of every part but its host base, every other clip and every "
                                    "cable it doesn't hold"), clear.message


def test_a_clip_into_a_wall_fails_naming_it_and_how_far_to_move_it():
    """The wall's near face 4mm inside the clip's 14mm half-width: clear fails with the overlap and a move that clears
    it, 1mm past the boundary (W2 fix E3: `clip_rules.MOVE_MARGIN`); the clip placed at the printed at= passes clear
    (and every other rule)."""
    checks = _checks(wall_y=13.0)
    clear = checks["cables_ok(c): clear"]
    assert not clear.passed, clear.message
    assert clear.message.startswith("HT_MB4A's body runs into wall (") and "mm³" in clear.message, clear.message
    assert "move it 5mm along -y in base's axes (at=xyz(x=0*mm, y=-5*mm))" in clear.message, clear.message
    x, y = (float(v) for v in AT.search(clear.message).groups())
    moved = _checks(wall_y=13.0, clip_at=(x, y))
    assert all(c.passed for c in moved.values()), {k: c.message for k, c in moved.items() if not c.passed}


def test_a_clip_on_a_cable_it_doesnt_hold_fails_naming_its_span():
    """q lies on the plate 12mm from p, under the clip's 14mm half-width: the clip fails clear naming q's span (as q's
    own clear names the clip), and the move it prints clears q."""
    checks = _checks(q=True)
    clear = checks["cables_ok(c): clear"]
    assert not clear.passed, clear.message
    assert clear.message.startswith("HT_MB4A's body runs into qc's span 0 (base.qj to base.qt), which it doesn't "
                                    "hold ("), clear.message
    assert "passes into c" in checks["cables_ok(qc): clear"].message
    x, y = (float(v) for v in AT.search(clear.message).groups())
    assert y < 0, clear.message  # away from q
    moved = _checks(q=True, clip_at=(x, y))
    assert moved["cables_ok(c): clear"].passed, moved["cables_ok(c): clear"].message
    assert moved["cables_ok(qc): clear"].passed, moved["cables_ok(qc): clear"].message


def test_two_clips_into_each_other_both_fail():
    checks = _checks(second=(20.0, 0.0))
    for name, other in (("c", "d"), ("d", "c")):
        clear = checks[f"cables_ok({name}): clear"]
        assert not clear.passed and clear.message.startswith(f"HT_MB4A's body runs into {other} ("), clear.message


def test_a_printed_tie_slot_has_no_body_to_clear():
    class Printed(Plate):
        process = "fdm"
        material = "petg"

    class Slotted(Hand):
        def build(self):
            self.base = Printed()
            self.c = Clip("TIE_SLOT", on=self.base, face="+z", at=xyz(x=0 * mm, y=0 * mm), along="x")
            self.p = Cable("CF9_4X05", ends=(self.base.pj, self.base.pt), via=[self.c])

    result = build(Slotted())
    clear = {c.name: c for c in result.checks}["cables_ok(c): clear"]
    assert clear.passed and "TIE_SLOT is its host's own slots: no body of its own to clear" in clear.message, \
        clear.message


@pytest.mark.parametrize("attrs, at", [
    # it was moved 18mm across, p bent into an S it can't turn; along the run clears d with p straight
    ({"clip_at": (150.0, -3.0), "second": (160.0, 7.0)}, True),
    # it was moved 5.3mm across, 30mm from pj, where p can't turn; along the run the 100mm wall needs over 50mm
    ({"clip_at": (170.0, -3.0), "row": "HT_MB2", "wall_y": 5.0, "wall_x": 170.0}, False),
])
def test_clears_printed_move_keeps_its_own_cables_spans(attrs, at):
    """W2 fix E3 (E2's re-review minor 1, its clear sweep): the least move across the run, near the cable's terminal,
    bent p into spans it can't turn: pasted, turn failed. The move is sought along the run first, and one leaving a span
    of the clip's own cables unable to turn (or over a limit it kept) is never printed: pasted, clear passes and nothing
    fails that passed before; where no move keeps them, the line says so and to move the clip further from its
    cable's terminal."""
    checks = _checks(**attrs)
    clear = checks["cables_ok(c): clear"]
    assert not clear.passed, clear.message
    if not at:
        assert AT.search(clear.message) is None and "with its cables' spans still turning and within their limits" in \
            clear.message and "move it elsewhere on base (further from its cable's terminal, so the cable can turn to " \
            "it), or move wall" in clear.message, clear.message
        return
    x, y = (float(v) for v in AT.search(clear.message).groups())
    moved = _checks(**{**attrs, "clip_at": (x, y)})
    worse = {k: c.message for k, c in moved.items() if not c.passed and (k not in checks or checks[k].passed or
                                                                         k == "cables_ok(c): clear")}
    assert not worse, (clear.message, worse)
