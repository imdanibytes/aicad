"""The `thread-engagement` lint (W1, relations spec §5.2, #64.1-2): every thread relation of a build, a screw's, a
plug's `Thread`, a nut's, read for its engagement with no declaration: under 1·d in a tapped hole warns, as does a
thread running past a blind hole's thread (bottoming out, on the floor or into the drill below a `thread_length`)
and a screw whose end stops short of a pitch past its nut's far face; each finding names both parts and flags both.
A pair a `threads_mate` measures is left to it. Fuzzed: a plug in a blind tapped hole warns iff it engages less
than its least."""
from hypothesis import given
from hypothesis import strategies as st

from aicad import Assembly, Box, Cylinder, Holes, Part, Thread, build, hole, mm, thread, threads_mate, xyz
from aicad.kernel.evaluate import evaluate
from aicad.kernel.thread_engagement import CODE
from aicad.kernel.thread_engagement import lint as engagement
from aicad.parts.fastener_parts import Nut, Screw

M6 = thread.metric("M6")
TOP = 12.0  # the block's top


def _block(depth: float = 10.0, thread_length: float | None = None):
    class Block(Part):
        """A 12mm steel block, one M6 hole tapped `depth` deep in its top (its thread `thread_length`)."""

        process = "cnc"
        material = "steel"

        def build(self):
            self.body = Box(20 * mm, 20 * mm, TOP * mm)
            spec = hole.tapped(M6, thread_length=None if thread_length is None else thread_length * mm)
            self.tap = Holes(spec, depth * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)

    return Block()


class Plug(Part):
    """A screw plug: a head and an M6 `Thread` 8mm long along its +z."""

    process = "cnc"
    material = "steel"

    def build(self):
        self.head = Cylinder(5 * mm, 3 * mm).at(0 * mm, 0 * mm, -3 * mm)
        self.thread = Thread(M6, 8 * mm)


def _subject(make, checks=None):
    attrs = {"build": make}
    if checks is not None:
        attrs["checks"] = checks
    return type("Subject", (Assembly,), attrs)()


def _found(make, suppressed: bool = False) -> list:
    """The build's `thread-engagement` findings (allowed ones only with `suppressed`)."""
    return [d for d in build(_subject(make)).diagnostics if d.code == CODE and bool(d.suppressed_reason) == suppressed]


def _screw(length: float, above: float) -> Screw:
    """An M6 socket screw of `length`, its head's bearing face `above` the block's top, its shank down into it."""
    return Screw("ISO 4762 M6", length * mm).at(0 * mm, 0 * mm, (TOP + above) * mm, axis="-z")


def test_a_screw_engaged_0_6d_warns_naming_both():
    def make(self):
        self.block = _block()
        self.screw = _screw(10, 6.4)  # 3.6mm in

    [d] = _found(make)
    assert d.level == "warning" and d.path == "subject" and d.measured.value == 3.6
    assert {f.path for f in d.flags} == {"subject.screw", "subject.block"}
    assert d.message.startswith("subject.screw engages 3.60mm of M6x1 in subject.block.tap, under the "
                                "6.00mm it needs (1·d, Nord-Lock's least in steel): run it 2.40mm deeper"), d.message


def test_a_screw_engaged_1_2d_is_clean():
    def make(self):
        self.block = _block()
        self.screw = _screw(10, 2.8)  # 7.2mm in, its end 2.8mm above the floor

    assert _found(make) == []


def test_a_screw_bottoming_out_in_a_blind_hole_warns():
    def make(self):
        self.block = _block()
        self.screw = _screw(16, 0.0)  # 16mm into a 10mm hole

    [d] = _found(make)
    assert "subject.screw bottoms out in the blind subject.block.tap" in d.message, d.message
    assert "6.00mm past the hole's 10.00mm thread into its floor" in d.message, d.message


def test_a_depth_reaching_the_far_side_is_a_through_hole():
    """A tapped hole drilled to its plate's thickness runs through it: a screw standing out of the far side does not
    bottom out (the engine's filter hub)."""
    def make(self):
        self.block = _block(TOP)
        self.screw = _screw(16, 0.0)  # 16mm into the 12mm plate, 4mm out of its bottom

    assert _found(make) == []


def test_a_depth_a_hair_short_of_the_far_side_is_blind():
    def make(self):
        self.block = _block(TOP - 0.5)
        self.screw = _screw(16, 0.0)

    [d] = _found(make)
    assert "bottoms out in the blind subject.block.tap" in d.message, d.message


def test_a_screw_past_a_thread_length_into_the_drill_below_warns():
    def make(self):
        self.block = _block(10.0, thread_length=8.0)
        self.screw = _screw(10, 0.0)  # 10mm in: 2mm past the 8mm thread, in the drill

    [d] = _found(make)
    assert "2.00mm past the hole's 8.00mm thread into the unthreaded drill below it" in d.message, d.message


def test_a_nut_with_the_screw_end_short_of_its_far_face_warns():
    def make(self, at=25.0):
        self.screw = Screw("ISO 4762 M6", 30 * mm).at(0 * mm, 0 * mm, 0 * mm)
        self.nut = Nut("ISO 4032 M6").at(0 * mm, 0 * mm, at * mm)

    [d] = _found(make)
    m = 5.2  # ISO 4032 M6's m
    assert d.message.startswith(f"subject.screw in subject.nut: engages 5.00mm of the nut's {m:.2f}mm M6x1 thread; "
                                "its end stops 0.20mm short of the nut's far face"), d.message
    assert _found(lambda self: make(self, 20.0)) == []  # its end 4.8mm past the far face


def test_a_plug_engaged_short_warns_any_threaded_part():
    def make(self, above=4.4):
        self.block = _block()
        self.plug = Plug().at(0 * mm, 0 * mm, (TOP + above) * mm, axis="-z")

    [d] = _found(make)
    assert d.message.startswith("subject.plug engages 3.60mm of M6x1 in subject.block.tap"), d.message
    assert _found(lambda self: make(self, 0.0)) == []  # 8mm in a 10mm hole


def test_allowed_on_either_part():
    def make(self):
        self.block = _block()
        self.screw = _screw(10, 6.4)
        self.allow(CODE, on=self.screw, reason="a locating stub, not a fastening")

    assert _found(make) == [] and len(_found(make, suppressed=True)) == 1


def test_a_threads_mate_pair_is_its_checks():
    def make(self):
        self.block = _block()
        self.plug = Plug().at(0 * mm, 0 * mm, (TOP + 4.4) * mm, axis="-z")

    def checks(self):
        yield threads_mate(self.plug.thread, self.block.tap, engagement=3 * mm)

    result = build(_subject(make, checks))
    assert [d for d in result.diagnostics if d.code == CODE] == []
    assert len(engagement(evaluate(_subject(make, checks)))) == 1  # the lint alone, outside the checks, finds it


@given(raise_by=st.integers(0, 65), extra=st.integers(0, 60))
def test_fuzz_a_plug_warns_iff_engaged_under_its_least(raise_by, extra):
    """A plug's 8mm thread raised `raise_by`/10 mm above a hole tapped `extra`/10 mm deeper than its thread reaches:
    it never bottoms out, and warns iff it engages under min(1·d, the hole's thread)."""
    above = raise_by / 10
    engaged = 8.0 - above
    depth = min(engaged + extra / 10, 11.5)  # the block is 12mm
    depth = max(depth, engaged)

    def make(self):
        self.block = _block(depth)
        self.plug = Plug().at(0 * mm, 0 * mm, (TOP + above) * mm, axis="-z")

    got = [d for d in engagement(evaluate(_subject(make))) if d.code == CODE]
    least = min(6.0, depth)
    assert bool(got) == (engaged < least - 1e-6), (above, depth, [d.message for d in got])
    if got:
        assert abs(got[0].measured.value - engaged) < 1e-6


def test_a_nut_turned_over_reads_from_the_side_the_screw_enters():
    """The same nut, 24.8..30 on a screw whose tip is at 30, up or turned over: its end flush with the far face warns,
    asking for a pitch more either way up."""
    def make(self, z=24.8, axis=None):
        self.screw = Screw("ISO 4762 M6", 30 * mm).at(0 * mm, 0 * mm, 0 * mm)
        self.nut = Nut("ISO 4032 M6").at(0 * mm, 0 * mm, z * mm, **({} if axis is None else {"axis": axis}))

    for z, axis in ((24.8, None), (30.0, "-z")):
        [d] = _found(lambda self: make(self, z, axis))
        assert "its end stands 0.00mm past the nut's far face" in d.message or "stops 0.00mm short" in d.message, \
            d.message
        assert "a screw 1.0mm longer" in d.message, d.message
    assert _found(lambda self: make(self, 15.0, "-z")) == []  # turned over, 9.8..15: its end 15mm past


def test_a_screw_under_a_pitch_into_a_nut_warns():
    def make(self):
        self.screw = Screw("ISO 4762 M6", 30 * mm).at(0 * mm, 0 * mm, 0 * mm)
        self.nut = Nut("ISO 4032 M6").at(0 * mm, 0 * mm, 29.5 * mm)

    [d] = _found(make)
    assert "engages 0.50mm of the nut's 5.20mm M6x1 thread" in d.message, d.message
