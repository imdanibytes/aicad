"""An electrical junction box's base, 100 x 70 x 40mm, injection moulded in ABS: aicad's mould tooling example (a
parting surface that steps, a slide, a lifter, ribs, screw bosses cored through), and its mould, cut in the fab pack.

Intake:
- Purpose: the base of a small surface-mounted junction box (assumed: a 100 x 70mm box with a screwed lid, a cable
  entry in one end, a hinge lug at the other; the lid is not modelled). Its back is screwed to a wall through the four
  corner bosses, whose bores also take the lid's screws.
- Process: a two-plate injection mould in ABS (`project.toml`'s `[mould]`: Protolabs' and Fabcon's figures, 0.5%
  shrinkage). Modelled upside down from use: the open rim lies at z = 0, the back at z = 40, and the mould opens along
  +z: the half drawn along +z forms the outside, the half drawn against it (with its core) the inside.

Options considered:
1. A plain two-plate mould, the rim flat: the cable entry across the pull needs a slide either way, and the lid's catch
   a lifter; a flat rim would leave the hinge end's lug no room. Not chosen.
2. The rim stepped up 8mm at the hinge end (x < -30), the parting surface stepped with it (`Parting.stepped`): its
   risers are the shut-offs, drafted 3deg (`[mould] shutoff`, Protolabs), and the rim's step faces lean 3deg to
   match. Chosen.
3. A snap catch moulded by stripping (pushed off the core): ABS strips a small bump, but the 1.2mm catch here is a
   lifter's.

How it is made:
- The shell: a 100 x 70mm rectangle extruded 40mm from the rim with 1deg of draft, its back's edges rounded 4mm and its
  corners 6mm, shelled 3mm open at the rim.
- Four screw bosses (5.5mm at the rim, drafted 1deg, widening toward the back) grown from the rim to the back's inside,
  their roots rounded 1mm; each cored by two pins meeting inside it, both drafted 1deg: 3mm from the rim, 15mm deep,
  for the lid's screw, and 3.4mm from outside the back, 26.5mm deep, for the wall plug's. The boss's wall stays under
  0.6 of the box's (Fabcon: a thicker one sinks the face opposite).
- Two ribs across the back (`Rib`, 1.4mm at the free edge, 1deg a side, 6mm tall: under 3 x the wall), roots rounded
  1mm, stopping about 6mm short of the walls.
- The rim stepped 8mm up at the hinge end: a cut drafted 3deg, its root rounded 1mm.
- The cable entry: a 20mm hole through the +x end, drafted 1deg, formed by a slide drawn out along +x
  (`self.mould_slide(self.entry, toward="+x")`).
- The lid's catch: a 10 x 1.5mm bump standing 1.2mm proud of the -y wall inside, 3mm below the rim, its sides drafted
  3deg; formed by a lifter moving +y off it, 8deg off the pull (`self.mould_lifter(self.catch, toward="+y")`).

What it reports: the bosses' core pins are long for their 2.5mm: the rim's 14.8mm (6 x) and the back's 25.2mm (10 x),
over Envalior's 4 x for a pin held at both ends under 5mm (`mould-core-pin`, two warnings; the hinge end's rim pins,
6.8mm, pass). That is true of the design: a toolmaker supports such slender pins or the screws go in thread-forming
inserts, and it stays visible. The entry's cut stops at the first wall (an info: meant). Nothing else of the moulding:
no draft, undercut, sink, rib or corner findings. The fab pack's `mould/` holds the two halves, the slide and the
lifter cut round the part 0.5% over size, and the stepped parting surface; `mould.md` the pieces' volumes summed
against the block's, the slide's depth, the lifter's ejector stroke and the core pins. Not modelled: the lid, gates,
ejector pins, cooling."""
from aicad import Datum, Extrude, Fillet, Part, Shell, Sketch, deg, mm
from aicad.kits.formed import Mould, Parting
from aicad.kits.mould import Rib

L, W, H = 100.0, 70.0, 40.0  # the box's outside at the rim
WALL = 3.0
DRAFT = 1.0  # deg
STEP_X, STEP_UP = -30.0, 8.0  # the rim steps up 8mm at the hinge end, x < -30
SHUTOFF = 3.0  # deg: the step's faces, as its parting surface's risers
BOSSES = [(40.0, 25.0), (40.0, -25.0), (-40.0, 25.0), (-40.0, -25.0)]
RIBS = [-15.0, 15.0]  # x of the ribs across the back


def outline():
    """The box's outline at the rim, its corners rounded 6mm."""
    a, b = L / 2, W / 2
    return (Sketch.path(start=(-a * mm, -b * mm)).line_to((a * mm, -b * mm)).fillet(6 * mm)
            .line_to((a * mm, b * mm)).fillet(6 * mm).line_to((-a * mm, b * mm)).fillet(6 * mm).close(fillet=6 * mm))


class Base(Part):
    """The box's base (moulded ABS), its rim at z = 0, its back at z = 40."""

    mould = Mould.two_plate(pull="+z", parting=Parting.stepped(0 * mm, steps=[Parting.step(
        [(-80 * mm, -60 * mm), (STEP_X * mm, -60 * mm), (STEP_X * mm, 60 * mm), (-80 * mm, 60 * mm)],
        at=STEP_UP * mm)]))

    def build(self):
        self.body = Extrude(outline(), H * mm, taper=DRAFT * deg)
        self.back_round = Fillet(4 * mm, edges_between=(self.body.end, self.body.side))
        self.hollow = Shell(self.body.start, WALL * mm)
        back = self.hollow.inner(self.body.end)
        self.rim = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.bosses = Extrude(Sketch.circle(2.75 * mm).on(self.rim).at_each([(x * mm, y * mm) for x, y in BOSSES]),
                              until=back, taper=-DRAFT * deg)
        self.boss_root = Fillet(1 * mm, edges_between=(self.bosses.side, back))
        # the hinge end's rim, 8mm up: its step faces lean 3deg, as the parting surface's risers do
        self.mouth = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")  # u is -x on it
        self.step = Extrude(Sketch.rect(60 * mm, 120 * mm).on(self.mouth, offset=((-STEP_X + 30) * mm, 0 * mm)),
                            STEP_UP * mm, cut=True, taper=SHUTOFF * deg)
        self.step_root = Fillet(1 * mm, edges_between=(self.step.end, self.step.side))
        # each boss bored through by two pins meeting inside it: one from the rim, one from the back
        self.bores = Extrude(Sketch.circle(1.5 * mm).on(self.mouth).at_each([(-x * mm, y * mm) for x, y in BOSSES]),
                             15 * mm, cut=True, taper=DRAFT * deg)
        self.outside = Datum.frame(at=(0 * mm, 0 * mm, (H + 1) * mm), normal="+z")
        self.plugs = Extrude(Sketch.circle(1.7 * mm).on(self.outside).at_each([(x * mm, y * mm) for x, y in BOSSES]),
                             26.5 * mm, cut=True, taper=DRAFT * deg)
        free = H - WALL - 6.0  # the ribs' free edge, 6mm off the back's inside
        self.rib_plane = Datum.frame(at=(0 * mm, 0 * mm, free * mm), normal="+z")
        self.ribs = Rib(Sketch.stroke([(0 * mm, -26 * mm), (0 * mm, 26 * mm)], 1.4 * mm).on(self.rib_plane).at_each(
            [(x * mm, 0 * mm) for x in RIBS]), until=back, taper=-DRAFT * deg)
        self.rib_root = Fillet(1 * mm, edges_between=(self.ribs.side, back))
        # the cable entry: a slide drawn out along +x
        self.end = Datum.frame(at=((L / 2 + 2) * mm, 0 * mm, 20 * mm), normal="+x")  # u is +y, v +z
        self.entry = Extrude(Sketch.circle(10 * mm).on(self.end), cut=True,
                             taper=DRAFT * deg)
        self.mould_slide(self.entry, toward="+x")
        # the lid's catch inside the -y wall, 3mm below the rim: a lifter frees it
        self.wall_in = Datum.frame(at=(0 * mm, (-W / 2 + WALL - 0.5) * mm, 0 * mm), normal="+y")  # u is -x, v +z
        self.catch = Extrude(Sketch.rect(10 * mm, 1.5 * mm).on(self.wall_in, offset=(0 * mm, 3.75 * mm)), 1.7 * mm,
                             taper=SHUTOFF * deg)
        self.catch_root = Fillet(1 * mm, edges_between=(self.catch.side, self.hollow.inner(self.body.side)))
        self.mould_lifter(self.catch, self.catch_root, toward="+y", angle=8 * deg)


__main_part__ = Base
