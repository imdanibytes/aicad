"""A radar head (the rf kit's example, analysis layer spec §4.1): two antennas on one plate, at X band.

- `Tracker`: 24 x 24 patches at λ/2 on RO4003C, a Taylor taper (-30 dB, n̄ 4) on both axes and 6-bit phase
  shifters: a pencil beam about 5° wide, steered to 20° for the check.
- `Search`: 8 x 2 patches, uniform: a fan beam about 13° along x and about 50° along y, for detection.

    uv run aicad analyse parts/radar.py --root examples/radar"""
from aicad import Assembly, Box, Length, Part, deg, mm
from aicad.kits import rf


class Tracker(rf.PatchArray):
    freq = 10 * rf.GHz
    band = (9.95 * rf.GHz, 10.05 * rf.GHz)  # a pulse's 100 MHz: the beam squints at its ends
    elements = (24, 24)
    substrate = "ro4003c"  # project.toml gives its density; the rf kit its εr and TCεr
    taper = rf.taylor(-30, nbar=4)
    phase_bits = 6
    feed = rf.feed_loss(0.3, 0.8)  # a transmit/receive module behind each patch: only its joint and the patch (assumed)


class Search(rf.PatchArray):
    freq = 10 * rf.GHz
    band = (9.95 * rf.GHz, 10.05 * rf.GHz)  # a pulse's 100 MHz: the beam squints at its ends
    elements = (8, 2)
    substrate = "ro4003c"
    feed = rf.printed_feed("tree", "tree", board="ro4003c", thickness=0.508 * mm)  # one connector, printed splitters


class Plate(Part):
    width: Length = 600 * mm
    depth: Length = 420 * mm
    thickness: Length = 6 * mm

    def build(self):
        self.body = Box(self.width, self.depth, self.thickness)


class Radar(Assembly):
    def build(self):
        self.plate = Plate()
        self.tracker = Tracker().at(-80 * mm, 0 * mm, 6 * mm + Tracker.thickness)
        self.search = Search().at(210 * mm, 0 * mm, 6 * mm + Search.thickness)

    def checks(self):
        yield rf.pattern(self.tracker, steer=(20 * deg, 0 * deg))
        yield rf.beam_ok(self.tracker, beamwidth=7 * deg, gain=30, sidelobes=-25, pointing=0.5 * deg)
        yield rf.pattern(self.search)
        yield rf.beam_ok(self.search, coverage=(10 * deg, 40 * deg), gain=15)
        yield rf.patch(self.tracker)
        yield rf.detune_ok(self.tracker, within=50 * rf.MHz)

__main_part__ = Radar
