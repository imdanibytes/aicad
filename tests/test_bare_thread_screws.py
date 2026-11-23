"""A screw driven into a tap of a bare thread (`hole.tapped(thread.metric("M3"))`, the form the fasteners milestone
writes) is the catalog screw its clearance hole names: the connection graph's `screw` was the tap's `ThreadSpec`,
which has no head, and the build order failed to measure (`'ThreadSpec' object has no attribute 'head'`: the engine's
oil pickup bolted to its pump housing). A clearance hole of another size, or one naming no screw, leaves the tap's
thread."""
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import (
    M3,
    M4,
    Assembly,
    Box,
    Datum,
    Holes,
    Part,
    build,
    build_order,
    hole,
    mm,
    thread,
    xyz,
)
from aicad.kernel.connections import _same_size


class Block(Part):
    """60 x 40 x 10, its top at z 0, tapped M3 (a bare thread) 8mm deep at x ±20."""

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.deck = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.taps = Holes(hole.tapped(thread.metric("M3")), 8 * mm,
                          at=[xyz(x=-20 * mm, y=0 * mm), xyz(x=20 * mm, y=0 * mm)]).through(self.deck)


class Cover(Part):
    """50 x 30 x 4 on the block, a clearance hole for an M3 catalog screw over each tap."""

    def build(self):
        self.plate = Box(50 * mm, 30 * mm, 4 * mm)
        self.holes = Holes(hole.clearance(M3), at=[xyz(x=-20 * mm, y=0 * mm), xyz(x=20 * mm, y=0 * mm)]
                           ).through(self.plate.top)


class Kit(Assembly):
    def build(self):
        self.block = Block()
        self.cover = Cover()

    def checks(self):
        yield build_order(self)


def test_the_build_order_drives_the_clearance_holes_screw_into_a_bare_tap():
    r = build(Kit(), deferred=True)
    [c] = [c for c in r.checks if c.name.startswith("build_order")]
    assert "failed to measure" not in c.message, c.message
    assert c.passed, c.message
    assert "cover: its 2 M3" in c.message, c.message


def test_the_screw_is_the_clearance_holes_only_at_the_taps_size():
    assert _same_size(M3, thread.metric("M3"))
    assert not _same_size(M4, thread.metric("M3"))
    assert not _same_size(M3, thread.metric("M3x0.35"))  # a fine thread: not the coarse catalog screw's
    assert not _same_size(None, thread.metric("M3"))


@settings(deadline=None)
@given(st.sampled_from(["M2", "M2.5", "M3", "M4", "M5", "M6", "M8", "M10", "M12"]),
       st.sampled_from(["M2", "M2.5", "M3", "M4", "M5", "M6", "M8", "M10", "M12"]))
def test_fuzz_a_screw_matches_a_coarse_bare_thread_exactly_when_its_size_is_the_same(screw, tap):
    """Over the catalog's metric screws and coarse bare threads: a match is the same nominal size, never another;
    and a match keeps the tap's own diameter and pitch."""
    import aicad

    bolt = getattr(aicad, screw.replace(".", "_"))
    bare = thread.metric(tap)
    same = _same_size(bolt, bare)
    assert same == (screw == tap)
    if same:
        assert abs(bolt.d.value - bare.d.value) < 1e-9 and abs(bolt.pitch.value - bare.pitch.value) < 1e-9
