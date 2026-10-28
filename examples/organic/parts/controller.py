"""A game controller's shell, 150 x 100 x 45mm, printed in PA12 (SLS): aicad's implicit-blend example. Its whole
form is a smooth union of an ellipsoid and two capsules (`Skin.blob`): a body and two grips that flow into it with a
neck, no fillet chased round a seam.

Intake:
- Purpose: a two-handed controller shell to hold, about the size of a common console pad (assumed: 150mm across
  the grips, 100mm front to back, 45mm thick at the grips).
- Process: SLS nylon (PA12), printed as one closed form and split into a top and a bottom shell (assumed: a design
  model for grip trials, not a moulding).
- Plain: the board, buttons and sticks are not modelled; only their openings in the top shell are cut.

Options considered:
1. An implicit blend of an ellipsoid and two capsules (`Skin.blob`), hollowed by `wall=` and cut at its split:
   the grips flow into the body with no seam, from three primitives and one blend radius. Chosen.
2. A loft through hand-drawn cross-sections (`Skin` of `Spine.spline` rings): any shape, but each section's points
   by hand, and the grips' necks only as smooth as the sections are close.
3. Boxes and cylinders fused and filleted: the boxy model this example is the answer to; the fillets where three
   bodies meet are where OCCT's fillets fail.

How it is made:
- The field is the ellipsoid of the body (60 x 35 x 16mm semi-axes) and two capsules for the grips, each from
  under the body's side back and down toward the palm, 15mm in radius, all blended over 14mm (`smooth`). It is
  sliced into rings across x (left to right), every slice one star-shaped piece, and skinned: one B-spline solid
  closing to a point at each grip's end.
- Built hollow, a 2mm wall all round (`wall=`: the inner rings inset from the outer ones, no offset of the
  solid), then cut at z 0 into the top and the bottom. The top takes the sticks' two holes. Slices that cross
  where a grip leaves the body change fastest: the shoulders show a slight ripple between rings (more `along`
  smooths it).
"""
from aicad import Assembly, Extrude, Part, Sketch, Skin, mm, no_interference

WALL = 2.0
SMOOTH = 14.0


def P(x, y, z):
    return (x * mm, y * mm, z * mm)


def form(wall=None) -> Skin:
    return Skin.blob([Skin.ellipsoid(P(0, 0, 0), (60 * mm, 35 * mm, 16 * mm)),
                      Skin.capsule(P(-42, -8, -3), P(-58, -52, -10), 15 * mm),
                      Skin.capsule(P(42, -8, -3), P(58, -52, -10), 15 * mm)],
                     smooth=SMOOTH * mm, axis="x", along=48, around=64, wall=wall)


class Top(Part):
    """The top shell: the hollow form above z 0, and the sticks' holes."""

    def build(self):
        self.body = form(WALL * mm)
        self.trim = Extrude(Sketch.rect(220 * mm, 160 * mm).at(0 * mm, -20 * mm, 0 * mm), 40 * mm, cut=True)
        self.sticks = Extrude(Sketch.circle(11 * mm).at_each([(x * mm, -10 * mm, 30 * mm) for x in (-24, 24)]),
                              30 * mm, cut=True)


class Bottom(Part):
    """The bottom shell: the hollow form below z 0."""

    def build(self):
        self.body = form(WALL * mm)
        self.trim = Extrude(Sketch.rect(220 * mm, 160 * mm).at(0 * mm, -20 * mm, 40 * mm), 40 * mm, cut=True)


class Controller(Assembly):
    """The two shells, closed on their split."""

    def build(self):
        self.top = Top()
        self.bottom = Bottom()

    def checks(self):
        yield no_interference(self.top, self.bottom)


__main_part__ = Controller
