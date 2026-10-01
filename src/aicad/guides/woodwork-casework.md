+++
name = "woodwork-casework"
title = "Woodwork: casework, furniture, frames and boxes"
summary = "How a woodworker structures and joins bookcases, cabinets, tables, frames and boxes in solid wood, plywood and MDF, and how to model each the same way in aicad."
processes = ["none", "cnc"]
materials = ["pine", "oak", "plywood", "mdf", "birch", "beech", "maple", "walnut", "ash"]
+++
# Woodwork: casework, furniture, frames and boxes

Model a piece of furniture the way it is made: one part per board, each
board running the way its grain runs, joined to its neighbours by a named
joint. If the model does not look like a cutting list, it is probably not
the conventional design. Every number below is a typical rule of thumb from
common workshop practice, not a standard: check it against your timber,
your loads and your tools.

## Structure

**Casework** (bookcases, cabinets, chests of drawers) is a box standing on
its end:

- two **sides** (or, in a framed piece, four continuous **posts**), running
  the full height from the floor to the top;
- **shelves**, a **bottom** and often a **top**, fixed *between* the sides
  at named heights;
- a **back** fixed into the sides, which stops the case racking (folding
  into a parallelogram). A case with no back needs another brace: a fixed
  shelf glued into its dados, a rail, or a diagonal.

The sides and posts run full height, and the shelves sit at levels you
name. Never build a tall piece as leg segments stacked between shelves, and
never set each shelf on the one below it: no woodworker makes it that way,
and the model then has no part that is "the side" to joint, check or cut.

**Grain.** Solid wood runs its grain along the long dimension of every
board: up a side or a post, along a shelf, along a rail. A board with its
grain across its length (short grain) snaps. Plywood and MDF have no
working grain direction for strength, but plywood's face veneer still runs
one way for looks.

**Frames and boxes.**

- A **picture or mirror frame** is four rails mitred at 45deg at the
  corners, with a **rebate** along the back inner edge that holds the
  glass, mount, picture and backing.
- A **box** is four walls joined at the corners (mitres, finger joints or
  dovetails), a bottom in a groove, and a lid: hinged, lift-off, or a
  **sliding lid** running in a groove cut along the inside of three walls.

**Tables.** Four legs, an **apron** (four rails) between them just under
the top, joined into the legs, and a top that overhangs the apron (25–50mm
is typical). Legs are usually square in section and often tapered, on
their two inside faces only, from just below the apron to the floor, so the
outside faces stay plumb.

## Joinery and fasteners

| joint | where | suits |
|---|---|---|
| dado (housing) | a shelf or fixed bottom into a side | solid wood, plywood; MDF with glue |
| rebate | a back into the sides; a top into the sides; a frame's glass | everything |
| groove | a panel into a frame, a box's bottom, a sliding lid | solid wood, plywood |
| mortise and tenon | an apron or rail into a leg or post | solid wood |
| mitre | the corners of a frame or a box | solid wood (glued with a spline or key for strength) |
| screws, confirmat screws, cam fittings | flat-pack and site-assembled casework | plywood, MDF, chipboard |
| buttons or figure-8 fasteners | a solid top to its apron | solid wood tops |

- A **dado** is a slot across the grain of the side, as wide as the shelf
  is thick, that the shelf's end drops into. A **stopped dado** stops short
  of the front edge so the joint is hidden; a through dado (as in the
  example below) runs edge to edge.
- **Solid wood** takes every joint above, but long-grain to end-grain glue
  joints (a mitre, a butt) are weak without a spline, key or tenon.
- **Plywood** takes dados, rebates and grooves well, and holds screws in its
  face. Its edges show the plies, so they are usually lipped or banded.
- **MDF** holds screws poorly in its edges: use confirmat screws, cam
  fittings or glued dados, and keep shelves short (below). It has no grain,
  so it moves much less than solid wood, mostly in its thickness, but it
  does move with the seasons: do not fit it tight between solid parts.

## Rules of thumb

All typical, for indoor furniture:

- **Shelf spans for books** (a loaded shelf, small visible sag):
  - 18–19mm softwood (pine): up to about 750mm between supports;
  - 18mm plywood: up to about 800mm;
  - 18mm MDF: up to about 600mm, because MDF creeps (it sags further
    under a load it carries for months).

  Longer spans need a thicker board, a hardwood or a front lipping set on
  edge, or a support in the middle. **aicad has no sag check yet** (spec
  §10 "Later"), so state the span rule as a `check()` (In aicad, below).
- **A dado** runs about a third of the side's thickness into the side: 6mm
  into an 18mm side. Further in weakens the side; less holds the shelf
  poorly.
- **A back** is 6–12mm plywood, set in a rebate that runs in from the
  side's back edge as far as the back is thick (6mm for a 6mm back), so it
  sits flush with the back edges, and about half the side's thickness into
  the side (9mm into an 18mm side). A 6mm back braces a bookcase; a cabinet
  that hangs on a wall or carries a heavy load takes 12mm.
- **Wood movement.** Solid wood moves across its grain with the seasons,
  about 1% of its width (a 500mm wide top moves about 5mm), and hardly at
  all along it. So a solid top is fixed to its apron with buttons or
  figure-8 fasteners that let it slide, never glued or screwed tight all
  round; a solid panel floats in its groove.
- **A frame's rebate** leaves the glass and backing 1–2mm of play overall.
  That is fitting play, so glass cut to a tolerance drops in, not room for
  wood movement (the frame's rails move across their narrow width, very
  little).
- **A tenon** is about a third of the stock's thickness: a 7–8mm tenon on
  a 22mm rail. Its shoulders hide the mortise.
- **A sliding lid.** Its groove runs about a third of the wall's thickness
  into the wall. For a snug slide the lid's tongue is about 0.2–0.4mm
  thinner than the groove is wide. Swelling is across the lid's width, so
  the tongue stops 1–2mm short of the groove's bottom on each side.
- **CNC in wood.** A router bit leaves its radius in every inside corner. A
  square tenon or panel will not seat in a pocket with round corners, so
  cut **dog-bones** (a hole of the bit's diameter at each inside corner, as
  `Holes` at the corners) or round the mating part's corners to match.
  aicad has no dog-bone feature yet.

## In aicad

- **One `Part` per board, an `Assembly` for the piece.** Each board has its
  own material, mass and cut size, and shows in the part tree as a line of
  the cutting list. An `Assembly` has children and no body of its own.
- **Levels from params.** Name the shelf heights once, in a function or
  from params, and place them with `Datum.offsets(self.origin, heights)`;
  a shelf goes `.on(self.levels[i])` (or a whole pattern of shelves
  `.on(self.levels)`), its underside on the level.
- **A joint cut in both parts reads the same numbers.** An `Assembly`
  cannot cut across its children (spec §3.1), so the side cuts its own
  dados, at levels from the same function the assembly uses, and the
  assembly reads the joint sizes back from the side's params
  (`self.left.dado`) rather than copying them.
- **The back** is its own part with `material = "plywood"`, `joint`ed to a
  datum on the back plane with an offset: `joint(self.back_plane,
  self.back.face, offset=(0*mm, h/2, 0*mm))`.
- **A mirror pair.** A turn about z cannot make a left side into a right
  side (turning it to face inward moves its back edge to the front), so the
  right side is the left's mirror image: a subclass that cuts its rebate on
  the other edge.
- **Faces and their u, v.** A cut is placed on a face, and its offset runs
  along that face's u and v. Read them in `aicad help frames` (MCP:
  `aicad://reference/frames`) before you place a dado: on an
  `Extrude(Sketch.rect(...))`, `side["+u"]` has n +x, u +y and v +z, with
  its origin at the face's centre.
- **A tapered leg** is `Extrude` + `Split` at the knee + `Draft` of the
  inside faces below it (spec §3.8); the table turns each leg so its
  tapered faces point inward:

```python fragment
class Leg(Part):
    material = "oak"
    height: Length = 720 * mm
    section: Length = 45 * mm
    apron: Length = 100 * mm  # the taper starts below the apron
    taper: Angle = 1.5 * deg

    def build(self):
        self.stock = Extrude(Sketch.rect(self.section, self.section), self.height)
        self.knee = Datum.offset(self.origin, self.height - self.apron)
        self.split = Split([self.stock.side["+u"], self.stock.side["+v"]], at=self.knee)
        self.draft = Draft(self.split.below, self.taper, neutral=self.knee)
```

- **Materials per part.** `material = "pine"` in `[project]`, or on the
  class (`material = "oak"`); a wood that is not built in (`mdf`, `birch`,
  `walnut`) is defined in `project.toml` as `[materials.walnut] density =
  "0.65g/cm3"` (typical).
- **No process lints.** Furniture is `process = "none"`, so no printing
  lint runs and `allow()` is never needed. Use `process = "cnc"` for parts
  you will cut on a router.

### A bookcase with housed shelves

Two 18mm pine sides running floor to top, three shelves housed in dados
6mm into the sides, a top in a rebate across the sides' ends, and a 6mm
plywood back in a rebate along each side's back edge (6mm in from the back
edge, 9mm into the side). The `gap` checks prove each shelf end
sits in its housing.

```toml project.toml
[project]
process = "none"
material = "pine"
```

```python
"""A pine bookcase: two sides floor to top, three shelves housed in dados in
the sides, a top in a rebate across the sides' ends, and a plywood back in a
rebate along each side's back edge."""
from aicad import Assembly, Box, Datum, Extrude, Length, Part, Sketch, check, deg, gap, joint, mm, no_interference


def shelf_levels(height, kick, board):  # the shelves' undersides, below the top: the sides and the case read them
    pitch = (height - kick - board) / 3
    return [kick + i * pitch for i in range(3)]


class Side(Part):
    """The left side, its inner face +x and its back edge +y. `RightSide` is its mirror image."""

    HAND = 1
    height: Length = 1000 * mm
    depth: Length = 280 * mm
    board: Length = 18 * mm
    kick: Length = 70 * mm  # floor to the bottom shelf
    dado: Length = 6 * mm  # into the side: a third of its thickness
    back: Length = 6 * mm  # the back rebate runs this far in from the back edge: the back's thickness
    rebate: Length = 9 * mm  # and the rebates run this far into the side: half its thickness

    def build(self):
        self.panel = Extrude(Sketch.rect(self.board, self.depth), self.height)
        inner = self.panel.side["+u"]  # n +x, u +y (to the back), v +z, at the face's centre
        # each cut overshoots the panel's edges by 2mm, so no face of the cut lies on a face of the panel
        u = self.HAND * (self.depth / 2 + 1 * mm - self.back / 2)
        strip = Sketch.rect(self.back + 2 * mm, self.height + 4 * mm).on(inner, offset=(u, 0 * mm))
        self.back_rebate = Extrude(strip, self.rebate, cut=True)
        end = (0 * mm, (self.height - self.board) / 2 + 1 * mm)  # the top's rebate, across the side's end
        strip = Sketch.rect(self.depth + 4 * mm, self.board + 2 * mm).on(inner, offset=end)
        self.top_rebate = Extrude(strip, self.rebate, cut=True)
        at = [(0 * mm, h + self.board / 2 - self.height / 2)
              for h in shelf_levels(self.height, self.kick, self.board)]
        self.dados = Extrude(Sketch.rect(self.depth + 4 * mm, self.board).on(inner).at_each(at), self.dado, cut=True)
        self.port("housings", self.dados.end)  # the three dado floors
        self.port("top_seat", self.top_rebate.end)


class RightSide(Side):
    HAND = -1  # the rebate on the other edge, so it is at the back once the side is turned to face in


class Shelf(Part):
    length: Length = 735 * mm
    depth: Length = 274 * mm
    thickness: Length = 18 * mm

    def build(self):
        self.board = Box(self.length, self.depth, self.thickness)  # the grain runs along x, the long way
        self.port("left_end", self.board.left)
        self.port("right_end", self.board.right)


class Back(Part):
    material = "plywood"
    width: Length = 740 * mm
    height: Length = 1000 * mm
    thickness: Length = 6 * mm

    def build(self):
        self.sheet = Box(self.width, self.height, self.thickness)  # modelled flat; its +y ends up vertical
        self.port("face", self.sheet.bottom)


class Bookcase(Assembly):
    width: Length = 760 * mm
    depth: Length = 280 * mm
    height: Length = 1000 * mm
    board: Length = 18 * mm
    play: Length = 0.25 * mm  # each shelf end to its dado floor, and the back to its rebates

    def build(self):
        x, span = self.width / 2 - self.board / 2, self.width - 2 * self.board
        sizes = dict(height=self.height, depth=self.depth, board=self.board)
        self.left = Side(**sizes).at(-x, 0 * mm)
        self.right = RightSide(**sizes).at(x, 0 * mm, turn=180 * deg)
        side = self.left  # the joinery's sizes are the side's: the case reads them, never copies them
        self.levels = Datum.offsets(self.origin, [*shelf_levels(self.height, side.kick, self.board),
                                                  self.height - self.board])  # three shelves, then the top
        boards = dict(depth=self.depth - side.back, thickness=self.board)
        in_front = (0 * mm, -side.back / 2)  # the boards stop at the back
        self.shelves = Shelf(length=span + 2 * (side.dado - self.play), **boards).on(self.levels[:3], offset=in_front)
        self.top = Shelf(length=span + 2 * (side.rebate - self.play), **boards).on(self.levels[3], offset=in_front)
        self.back_plane = Datum.frame(at=(0 * mm, self.depth / 2 - side.back, 0 * mm), normal="+y")  # u -x, v +z
        self.back = Back(width=span + 2 * (side.rebate - self.play), height=self.height, thickness=side.back)
        joint(self.back_plane, self.back.face, offset=(0 * mm, self.height / 2, 0 * mm))

    def checks(self):
        for side in (self.left, self.right):
            yield no_interference(self.shelves, side)
            yield no_interference(self.top, side)
            yield no_interference(self.back, side)
        for i in range(3):
            yield gap(self.shelves[i].left_end, self.left.housings, at_most=0.5 * mm)
            yield gap(self.shelves[i].right_end, self.right.housings, at_most=0.5 * mm)
        yield gap(self.top.left_end, self.left.top_seat, at_most=0.5 * mm)
        yield gap(self.top.right_end, self.right.top_seat, at_most=0.5 * mm)
        span = self.width - 2 * self.board
        yield check("shelf span for books: 18mm pine up to about 750mm (typical)", span <= 750 * mm)


__main_part__ = Bookcase
```

### A mitred frame

An oak frame for an A4 print: two part patterns of one `Rail`, a trapezoid
in plan with both ends at 45deg and a rebate along its back inner edge,
turned into place so the mitres meet.

```python
"""An oak frame for an A4 print: four rails mitred at the corners, each with
a rebate along its back inner edge for the glass, mount, print and backing."""
from aicad import Assembly, Extrude, Length, Part, Pose, Sketch, check, deg, mm, no_interference


class Rail(Part):
    """One rail, outer edge along +x at y = 0, inner edge at y = width; both
    ends cut at 45deg. It lies face down: its back, with the rebate, on z = 0."""

    material = "oak"
    length: Length = 300 * mm  # along the outer edge, mitre tip to mitre tip
    width: Length = 30 * mm
    thickness: Length = 20 * mm
    rebate_width: Length = 10 * mm  # in from the inner edge
    rebate_depth: Length = 8 * mm  # into the rail from its back

    def build(self):
        l, b = self.length, self.width
        self.body = Extrude(Sketch.polygon(points=[(-l / 2, 0 * mm), (l / 2, 0 * mm), (l / 2 - b, b), (-l / 2 + b, b)]),
                            self.thickness)
        # body.start is the back (n -z, u -x, v +y); the cut overshoots the inner edge and both tips by 2mm
        dv = self.rebate_width + 2 * mm
        self.rebate = Extrude(
            Sketch.rect(l + 4 * mm, dv).on(self.body.start, offset=(0 * mm, b - self.rebate_width + dv / 2)),
            self.rebate_depth, cut=True)

    def checks(self):
        yield check("the rebate leaves a lip in front", self.rebate_depth < self.thickness)


class Frame(Assembly):
    picture_width: Length = 210 * mm
    picture_height: Length = 297 * mm
    play: Length = 2 * mm  # glass to rebate walls, overall: fitting play so the glass drops in
    rail: Length = 30 * mm
    rebate: Length = 10 * mm

    def build(self):
        margin = 2 * (self.rail - self.rebate)  # the rails outside the rebate walls
        length, width = self.picture_height + self.play + margin, self.picture_width + self.play + margin
        self.long = Rail(length=length, width=self.rail, rebate_width=self.rebate).at_each([
            Pose(0 * mm, -width / 2), Pose(0 * mm, width / 2, turn=180 * deg)])
        self.short = Rail(length=width, width=self.rail, rebate_width=self.rebate).at_each([
            Pose(length / 2, 0 * mm, turn=90 * deg), Pose(-length / 2, 0 * mm, turn=270 * deg)])

    def checks(self):
        yield no_interference(self.long, self.short)
        yield check("the rebate is narrower than the rail", self.rebate < self.rail)


__main_part__ = Frame
```

## Checks

- `no_interference(self.shelves, side)`: no shelf runs into a side, and
  `no_interference(self.back, side)` for the back in its rebates. Touching
  faces are fine.
- `gap(shelf.end, side.dado.end, at_most=0.5*mm)`: a housing's fit. Give
  the shelf's end and the side's dado floors each a port (`self.port(
  "housings", self.dados.end)`) so the assembly can name them; one `gap`
  per shelf end.
- `check()` for a rule aicad cannot measure, with the rule and its source in
  its name: `check("shelf span for books: 18mm pine up to about 750mm
  (typical)", span <= 750*mm)`.
- `mass()` to sanity-check: `aicad measure parts/bookcase.py
  "mass(bookcase)"` (the example above is about 16kg, mostly the pine).
- Before you call it done, render it (`aicad render`, `--section xz:0` for
  the housings) and ask whether a woodworker would recognise the cutting
  list.
