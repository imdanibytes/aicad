"""GitHub #68: a build order's ways out. O1: a pin slid out of a plain bore clears the bore's far end, not the far end
of the whole part the bore is in. O2: a part of revolution is tried along its own axis (a tilted spring off the seal
inside it), and a coil spring is swept as the tube round its coils."""
from aicad import Assembly, Box, Cylinder, Part, build, build_order, mm, xyz
from aicad.checks import Reach
from aicad.core.features import Holes
from aicad.kernel import states as S
from aicad.kernel.envelope import _envelope
from aicad.kits import mech


class Bracket(Part):
    """A 40 x 40 x 10 flange (z 0..10), a 10mm hole through it at the origin, and a wall 150mm high at its +x edge."""

    def build(self):
        self.flange = Box(40 * mm, 40 * mm, 10 * mm)
        self.wall = Box(10 * mm, 40 * mm, 150 * mm).at(25 * mm, 0 * mm, 0 * mm)
        self.hole = Holes(10 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.flange.top)


class Pin(Part):
    def build(self):
        self.body = Cylinder(4.7 * mm, 30 * mm).at(0 * mm, 0 * mm, -10 * mm)


class Pinned(Assembly):
    def build(self):
        self.bracket = Bracket()
        self.pin = Pin()


def _scene(cls):
    node = build(cls(), checks=False).built
    decl = Reach(targets=(), at=None, desk=False, empty=(), name="t", source=None)
    flat = S.view(node)
    g = S.graph(flat)
    _, bodies = S._scene_bodies(node, decl, None, frozenset())
    return node, g, bodies


def test_a_pin_in_a_plain_bore_clears_the_bores_far_end():
    node, g, bodies = _scene(Pinned)
    ride = S.guides(node, g, frozenset({"pin"}), frozenset())
    assert [(gd.guide, gd.kind, gd.through) for gd in ride] == [("bracket", "rod", False)], ride
    mine = [b for b in bodies if b.key == "pin"]
    others = [b for b in bodies if b.key != "pin"]
    up = S.guides(node, g, frozenset({"pin"}), frozenset())[0].axis
    up = up if up[2] > 0 else tuple(-c for c in up)
    # its tip (z -10) up past the bore's top (z 10) is 20mm and CLEAR: not past the wall's top (z 150), 160mm
    assert abs(S._slide_length(mine, others, ride, up) - (20.0 + S.CLEAR)) < 0.5


class Seal(Part):
    """A ring round nothing, inside the spring's coils: a 6mm bore, 12mm across, 8mm high."""

    def build(self):
        self.body = Cylinder(6 * mm, 8 * mm)
        self.bore = Holes(6 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


SPRING = mech.CompressionSpring(2 * mm, 20 * mm, 5, 40 * mm, material="music_wire")


class Tilted(Assembly):
    """A spring and the seal inside it, half way up, both on an axis 20deg off z: no one of the six axes takes either
    off."""

    def build(self):
        axis = (0.0, -0.3420201433, 0.9396926208)
        self.spring = mech.CoilSpring(SPRING, 30 * mm).at(0 * mm, 0 * mm, 0 * mm, axis=axis)
        self.seal = Seal().at(0 * mm, axis[1] * 11 * mm, axis[2] * 11 * mm, axis=axis)  # 11mm up the spring

    def checks(self):
        yield build_order(self)


def test_a_tilted_spring_comes_off_along_its_own_axis_and_is_swept_as_its_tube():
    node, g, bodies = _scene(Tilted)
    spring = g.kids["spring"]
    axis = S._own_axis(spring)
    assert axis is not None and abs(abs(axis[2]) - 0.9396926208) < 1e-6, axis
    tube = _envelope(spring, spring.shape)
    from aicad.kernel.faces import volume_props

    r_in, r_out, length = spring.part.sweep_tube()
    assert abs(volume_props(tube).Mass() - 3.141592653589793 * (r_out ** 2 - r_in ** 2) * length) < 1.0
    r = build(Tilted(), deferred=True)
    [c] = [c for c in r.checks if c.name.startswith("build_order") and c.path == r.built.part.path]
    assert c.passed, c.message
    from aicad.kernel.build_order import orders_of

    [plan] = orders_of(r)
    seal = next(st for st in plan.steps if st.part == "seal")  # off along its own axis, not one of the six
    assert abs(seal.direction[1] + 0.3420201433) < 1e-6 and abs(seal.direction[2] - 0.9396926208) < 1e-6, seal
