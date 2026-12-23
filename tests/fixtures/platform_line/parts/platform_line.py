"""The large-assembly fixture: a line of stations, each a frame with a six-legged moving platform in it.

Each leg stands in a socket on the base, slides, and ends in a ball under the platform, so the platform has six
freedoms and the legs six drives: no plane, chain or formula describes it, and the frame, screws and nuts round it
are what a real machine carries. `moves()` says what the joints are; what drives them is a run's.

50 stations are 11,000 bodies of 26 definitions (parts and sub-assemblies that differ)."""
import math

from aicad import Assembly, Box, Datum, Extrude, Holes, Part, Revolve, Sketch, hole, mm
from aicad.core.units import Length
from aicad.mechanism.joints import moves
from aicad.parts import Nut, Screw, Washer

BALL, CAVITY, NECK = 15.0, 15.3, 6.0  # radii
SOCKET, FLANGE, BOLTS = 28.0, 10.0, 34.0  # a socket's depth below its ball's centre, its flange, its bolts' radius
BASE_R, TOP_R, HALF = 450.0, 260.0, 12.0  # the joint circles' radii, and half the angle between a pair (deg)
BASE_Z, BASE_T, PLATE_T = 60.0, 20.0, 16.0  # the base plate's underside, its and the platform's thickness
FOOT_Z = BASE_Z + BASE_T + SOCKET
RISE = 550.0  # from the lower ball centres to the upper
TUBE = (40.0, 340.0)  # the barrel's tube, along the leg from the lower ball
GLAND = 12.0
ROD_IN = 100.0  # how far the rod stands in the tube as built


def round_the(radius, first):
    """The six joint centres of one ring: pairs 120 degrees apart, the first pair about `first` (deg)."""
    return [(radius * math.cos(math.radians(a)), radius * math.sin(math.radians(a)))
            for k in range(3) for a in (first + 120 * k - HALF, first + 120 * k + HALF)]


LOWER = round_the(BASE_R, 0.0)
UPPER = [round_the(TOP_R, 60.0)[(i - 1) % 6] for i in range(6)]  # leg i's upper end: the pair it leans towards
ALONG = [(u[0] - l[0], u[1] - l[1], RISE) for l, u in zip(LOWER, UPPER)]
LENGTH = math.hypot(*ALONG[0])


def turned_section(part, points):
    """The section (radius, height) `points` make, on the part's xz plane."""
    part.section = Datum.frame(normal="-y")
    path = Sketch.path(start=tuple(c * mm for c in points[0]))
    for p in points[1:]:
        path = path.line_to((p[0] * mm, p[1] * mm))
    return path.close().on(part.section)


def bolts(radius=BOLTS, turn=45.0):
    return [(radius * math.cos(math.radians(turn + 90 * k)), radius * math.sin(math.radians(turn + 90 * k)))
            for k in range(4)]


def at_all(points, z=0.0):
    return [(x * mm, y * mm, z * mm) for x, y in points]


class Stud(Part):
    """A ball on a neck: its centre the origin, its neck along +z for `reach`."""

    reach: Length = TUBE[0] * mm

    def build(self):
        self.section = Datum.frame(normal="-y")
        top = math.sqrt(BALL ** 2 - NECK ** 2)
        profile = (Sketch.path(start=(0 * mm, -BALL * mm))
                   .arc_to((NECK * mm, top * mm), center=(0 * mm, 0 * mm))
                   .line_to((NECK * mm, self.reach)).line_to((0 * mm, self.reach)).close())
        self.body = Revolve(profile.on(self.section))


class Socket(Part):
    """A cup under a ball whose centre is the origin, on a bolted flange."""

    process = "cnc"

    def build(self):
        self.cup = Revolve(turned_section(self, [
            (0, -SOCKET), (42, -SOCKET), (42, FLANGE - SOCKET), (26, FLANGE - SOCKET), (26, 2), (0, 2)]))
        self.cavity = Revolve(Sketch.path(start=(0 * mm, -CAVITY * mm))
                              .arc_to((0 * mm, CAVITY * mm), center=(0 * mm, 0 * mm)).close().on(self.section),
                              cut=True)
        self.holes = Holes(6.6 * mm, at=[(x * mm, y * mm) for x, y in bolts()]).through(self.cup.side[2])


class Tube(Part):
    process = "cnc"

    def build(self):
        self.body = Revolve(turned_section(self, [
            (0, TUBE[0]), (22, TUBE[0]), (22, TUBE[1]), (12.5, TUBE[1]), (12.5, TUBE[0] + 25), (0, TUBE[0] + 25)]))


class Gland(Part):
    process = "cnc"

    def build(self):
        self.ring = Extrude(Sketch.circle(22 * mm), GLAND * mm)
        self.bore = Holes(25 * mm).through(self.ring.end)
        self.holes = Holes(3.4 * mm, at=[(x * mm, y * mm) for x, y in bolts(17.0)]).through(self.ring.end)


class Motor(Part):
    def build(self):
        self.can = Box(42 * mm, 42 * mm, 70 * mm)


class Rod(Part):
    process = "cnc"

    def build(self):
        self.bar = Extrude(Sketch.circle(12 * mm), (LENGTH - TUBE[0] - TUBE[1] + ROD_IN) * mm)


class Barrel(Assembly):
    """A leg's lower half: its ball's centre the origin, the leg along +z."""

    def build(self):
        self.stud = Stud()
        self.tube = Tube()
        self.gland = Gland().at(0 * mm, 0 * mm, TUBE[1] * mm)
        self.motor = Motor().at(43 * mm, 0 * mm, 70 * mm)


class RodEnd(Assembly):
    """A leg's upper half: its ball's centre the origin, the rod down along -z."""

    def build(self):
        self.stud = Stud().at(0 * mm, 0 * mm, 0 * mm, axis="-z")
        self.rod = Rod().at(0 * mm, 0 * mm, -TUBE[0] * mm, axis="-z")


class Bolted(Assembly):
    """A screw through `grip` of plates from the origin up, its head on a washer at the top, a nut under."""

    grip: Length = 30 * mm
    screw_length = 45

    def build(self):
        self.washer = Washer("ISO 7089 6").at(0 * mm, 0 * mm, self.grip)
        self.screw = Screw(f"ISO 4762 M6x{self.screw_length}").at(0 * mm, 0 * mm, self.grip + 1.6 * mm, axis="-z")
        self.nut = Nut("ISO 4032 M6").at(0 * mm, 0 * mm, 0 * mm, axis="-z")


class BoltedTop(Bolted):
    grip: Length = (FLANGE + PLATE_T) * mm
    screw_length = 40


class Plate(Part):
    """A round plate with a socket's bolt holes at each joint."""

    process = "cnc"
    radius: Length = 520 * mm
    thick: Length = BASE_T * mm
    ring = LOWER

    def build(self):
        self.disc = Extrude(Sketch.circle(self.radius), self.thick)
        at = [(x + dx, y + dy) for x, y in self.ring for dx, dy in bolts()]
        self.holes = Holes(6.6 * mm, at=[(x * mm, y * mm) for x, y in at]).through(self.disc.end)


class Top(Plate):
    radius: Length = 320 * mm
    thick: Length = PLATE_T * mm
    ring = UPPER


class Dog(Part):
    """A clamp for what is tested, on the platform."""

    height: Length = 30 * mm

    def build(self):
        self.block = Box(24 * mm, 24 * mm, self.height)


class Platform(Assembly):
    """The moving plate: its origin the middle of the upper balls' circle, six sockets hung under it."""

    def build(self):
        self.plate = Top().at(0 * mm, 0 * mm, SOCKET * mm)
        for i, (x, y) in enumerate(UPPER):
            setattr(self, f"socket_{i}", Socket().at(x * mm, y * mm, 0 * mm, axis="-z"))
        self.bolted = BoltedTop().at_each(
            at_all([(x + dx, y + dy) for x, y in UPPER for dx, dy in bolts()], SOCKET - FLANGE))
        self.dogs = Dog().at_each(at_all(
            [(150 * math.cos(math.radians(30 * k)), 150 * math.sin(math.radians(30 * k))) for k in range(12)],
            SOCKET + PLATE_T))


class Post(Part):
    height: Length = 1300 * mm

    def build(self):
        self.bar = Box(60 * mm, 60 * mm, self.height)


class Rail(Part):
    def build(self):
        self.bar = Box(1240 * mm, 60 * mm, 60 * mm)


class Bracket(Part):
    def build(self):
        self.block = Box(40 * mm, 40 * mm, 40 * mm)


class Frame(Assembly):
    def build(self):
        self.floor = Floor()
        corners = [(x, y) for x in (-650, 650) for y in (-650, 650)]
        self.posts = Post().at_each(at_all(corners))
        self.rails = Rail().at_each(at_all([(0, -650), (0, 650)], 1240))
        self.brackets = Bracket().at_each(at_all([(x - math.copysign(50, x), y) for x, y in corners], 1200))
        self.pads = Post(height=BASE_Z * mm).at_each(at_all([(-250, 0), (125, 217), (125, -217)]))


class Floor(Part):
    def build(self):
        self.sheet = Extrude(Sketch.rect(1400 * mm, 1400 * mm).at(0 * mm, 0 * mm, -20 * mm), 20 * mm)


class Station(Assembly):
    def build(self):
        self.frame = Frame()
        self.base = Plate().at(0 * mm, 0 * mm, BASE_Z * mm)
        self.bolted = Bolted().at_each(at_all([(x + dx, y + dy) for x, y in LOWER for dx, dy in bolts()], BASE_Z))
        self.platform = Platform().at(0 * mm, 0 * mm, (FOOT_Z + RISE) * mm)
        for i, (low, up, along) in enumerate(zip(LOWER, UPPER, ALONG)):
            foot, ball = (*(c * mm for c in low), FOOT_Z * mm), (*(c * mm for c in up), (FOOT_Z + RISE) * mm)
            setattr(self, f"socket_{i}", Socket().at(*foot))
            barrel, rod = Barrel().at(*foot, axis=along), RodEnd().at(*ball, axis=along)
            setattr(self, f"barrel_{i}", barrel)
            setattr(self, f"rod_{i}", rod)
            lower, upper = Datum.frame(at=foot, normal=along), Datum.frame(at=ball, normal=along)
            setattr(self, f"lower_{i}", lower)
            setattr(self, f"upper_{i}", upper)
            moves("universal", self, barrel, at=lower, name=f"foot {i}")
            moves("prismatic", barrel, rod, at=lower, name=f"leg {i}")
            moves("spherical", rod, self.platform, at=upper, name=f"ball {i}")


class PlatformLine(Assembly):
    stations = 50

    def build(self):
        wide = max(1, int(self.stations ** 0.5))
        self.station = Station().at_each([(i % wide * 1500 * mm, i // wide * 1500 * mm) for i in range(self.stations)])


__main_part__ = PlatformLine
