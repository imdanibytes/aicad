"""The vise example's build-order additions (`kernel.states`): a made screw with a modelled `Thread` in the tapped hole
of its thread unscrews along its axis (a `thread` guide), and a sweep reads a modelled thread as its major-diameter
cylinder (`_envelope`): the helical tooth is never cut step by step."""
from aicad import Assembly, Box, Cylinder, Datum, Holes, Part, Thread, build, build_order, hole, mm, thread
from aicad.kernel.faces import volume_props

M10 = thread.metric("M10")


class Nut(Part):
    process = "cnc"
    material = "steel"

    def build(self):
        self.block = Box(30 * mm, 30 * mm, 20 * mm)
        self.at_ = Datum.frame(at=(0 * mm, 0 * mm, 20 * mm), normal="+z")
        self.tapped = Holes(hole.tapped(M10)).through(self.at_)


class Rod(Part):
    process = "cnc"
    material = "steel"

    def build(self):
        self.head = Cylinder(8 * mm, 6 * mm).at(0 * mm, 0 * mm, -6 * mm)
        self.thread = Thread(M10, 30 * mm)


class Screwed(Assembly):
    offset = 0.0  # mm: the rod off the hole's axis

    def build(self):
        self.nut = Nut()
        self.rod = Rod().at(self.offset * mm, 0 * mm, 26 * mm, axis="-z")
        self.allow("parts-overlap", on=self.rod, reason="its thread in the nut's cosmetic tapped hole")

    def checks(self):
        yield build_order(self)


def _order(part):
    r = build(part, level="heavy")
    [c] = [c for c in r.checks if c.name.startswith("build_order")]
    return c


def test_a_screw_in_its_nut_unscrews_along_its_axis():
    c = _order(Screwed())
    assert c.passed, c.message


def _units(part):
    r = build(part)
    return r.built, [n for n in r.built.children.values() if n.part.__class__ is Rod][0], \
        [n for n in r.built.children.values() if n.part.__class__ is Nut][0]


def test_the_guide_is_the_threads_axis_and_none_off_it():
    """Coaxial, the guide runs along the rod's axis (either way round), the rod the threaded unit (a thread relation,
    `related.screwed`); 2mm off the hole's axis (past the relation's coaxial 0.2mm) the rod is not in the nut's
    thread: no guide."""
    from aicad.kernel.related import screwed

    node, rod, nut = _units(Screwed())
    got = screwed(node, rod, nut)
    assert got is not None and abs(abs(got[0].axis[2]) - 1) < 1e-9 and got[1] is rod
    assert screwed(node, nut, rod) == (got[0], rod)
    node, rod, nut = _units(type("Off", (Screwed,), {"offset": 2.0})())
    assert screwed(node, rod, nut) is None


def test_a_sweep_reads_a_thread_as_its_major_cylinder():
    from aicad.kernel.envelope import _envelope

    _, rod, _ = _units(Screwed())
    shape = _envelope(rod, rod.shape)
    assert _envelope(rod, rod.shape) is shape  # made once
    expected = 3.14159265 * (8 ** 2 * 6 + 5 ** 2 * 30)  # the head and the thread's cylinder, Ø10 x 30
    assert abs(volume_props(shape).Mass() - expected) < 0.5, volume_props(shape).Mass()
