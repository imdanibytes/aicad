"""Test parts for the sealing pipe threads and the hose thread (ISO 7-1's R, Rc and Rp; NPT; NH)."""
from aicad import Assembly, Cylinder, Extrude, Holes, Part, Sketch, Thread, hole, mm, thread, threads_mate

R34 = thread.pipe("R3/4")
RC34 = thread.pipe("Rc3/4")
RP34 = thread.pipe("Rp3/4")
G34 = thread.pipe("G3/4")
NPT34 = thread.npt("3/4")
NH34 = thread.nh("3/4")


class Nipple(Part):
    """A turned fitting: a collar 0 to 8, and an external thread `length` long up from its top (its small end, the
    pipe's end, at the top)."""

    process = "cnc"

    def __init__(self, spec=R34, length=15 * mm, **params):
        super().__init__(**params)
        self.spec, self.length = spec, length

    def build(self):
        self.collar = Cylinder(20 * mm, 8 * mm)
        self.thread = Thread(self.spec, self.length).on(self.collar.top)


class Socket(Part):
    """A machined block 18mm thick, a hole tapped up through it from its bottom face."""

    process = "cnc"

    def __init__(self, spec=RC34, **params):
        super().__init__(**params)
        self.spec = spec

    def build(self):
        self.body = Extrude(Sketch.rect(50 * mm, 50 * mm), 18 * mm)
        self.tapped = Holes(hole.tapped(self.spec)).through(self.body.start)


class Joint(Assembly):
    """The nipple's thread (z 8 to 8 + length) `engaged` into the socket's port: the socket's bottom face at
    8 + length - engaged."""

    def __init__(self, screw=R34, nut=RC34, length=15 * mm, engaged=12 * mm, engagement=None, **params):
        super().__init__(**params)
        self.screw_spec, self.nut_spec, self.length, self.engaged = screw, nut, length, engaged
        self.engagement = engagement

    def build(self):
        self.nipple = Nipple(self.screw_spec, self.length)
        self.socket = Socket(self.nut_spec).at(0 * mm, 0 * mm, 8 * mm + self.length - self.engaged)

    def checks(self):
        yield threads_mate(self.nipple.thread, self.socket.tapped, engagement=self.engagement)
