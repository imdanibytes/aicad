"""A printed desk tray with a divider that lifts out.

The user's words: "a tray for my desk, 180 by 100mm and 40mm tall, for pens
and a pad of sticky notes, with a divider I can take out so it is one tray
or two; pens on the left; printed in PETG."

Intake (each marked given or assumed):
- purpose: hold pens on the left and a notes pad on the right; the divider
  lifts out to make one tray (given);
- what it carries: pens and a pad, light (given); the pad is 76 x 76mm
  (3 x 3in, the common size: assumed, to confirm against the user's pad);
- plain or fancy: plain, rounded inside corners for cleaning (assumed);
- constraints: 180 x 100 x 40mm outside, PETG, a 0.4mm nozzle (given).

Options considered (each one the user's words leave open; a fixed divider
is not, since they asked to take it out):
1. a plate that drops into a groove in each long wall, the full height;
2. a plate on two pins in holes in the floor: pens leaning on it tip it,
   and the holes collect dust.
Chosen: 1, held along its whole height, nothing in the floor.

Pieces: the tray, printed floor down, one pocket cut from the top; the
divider, printed flat on its face, so it is modelled lying down and jointed
upright. Each groove is sized from the divider: its thickness plus `slide`
each side; the divider's ends stop `slide` short of the grooves' backs. Its
foot rests on the floor (`load="+y"`, its own axes; the floor `"down"`).

Review (reviewing-a-design, done before calling it finished):
1. intake: re-read against the user's words: 180, 100 and 40mm, PETG, pens
   on the left, a divider that lifts out: all in the model. The pad's size
   is the one assumption, and is said.
2. views: `aicad render parts/tray.py --views iso,front` (the tray and the
   divider standing in it) and `--views top --section xy:20` (the joint: the
   divider's ends in both grooves, clear on every side).
3. sizes: `aicad measure parts/tray.py "bbox(desk_tray.tray)"` gives size
   (180mm, 100mm, 40mm). The pens' side, `"distance(desk_tray.divider.body.top,
   desk_tray.tray.pocket.side[-u])"`: 50mm; the pad's side, from the divider's
   other face to `pocket.side[+u]`: 120mm, over the pad's 76mm.
4. evidence: designing-an-object: this docstring (intake, options, pieces),
   the loads on `bottom` and `foot` (inspect), the build ok with 8 checks;
   designing-for-fdm: both parts flat face down, no lint warning,
   `min_wall()` passes, the pocket cut from the top, 0.5mm bed chamfers, the
   upright inside corners rounded 4mm; the other fdm items not applicable
   (nothing bends, flexes or follows a standard). Measured, not read: the web
   behind the back groove, `"distance(desk_tray.tray.groove_back.side[+v],
   desk_tray.tray.body.back)"`: 1.5mm, and the front one's by its gap(): 1.5mm.
   No fastener; no bought part; no departure from a skill's convention.
5. break-checks: `aicad build parts/tray.py -o desk_tray.slide=0.1mm` fails
   all four gaps, both sides and both ends (0.1mm, expected >= 0.2mm);
   `-o desk_tray.divider.thickness=3.4mm` fails both side gaps;
   `-o desk_tray.tray.groove_depth=3mm` fails both webs (0.5mm) and
   `min_wall`. `-o desk_tray.divider.length=97.4mm` fails `no_interference`
   while both end gaps pass at 0.2mm: a gap() is a distance, blind to which
   side it is on, so the two guard the length together.
6. objections: "Can you get it out?" Its life, walked: printed, lowered
   straight down (each groove is open from the floor to the rim:
   `"bbox(desk_tray.tray.groove_back)"`, z 2.5 to 40mm), used, lifted out by a
   24mm finger notch whose bottom is 15mm under the rim
   (`"bbox(desk_tray.divider.finger)"`, z 25 to 37mm). "Will pens push it out
   of its grooves?" Each end sits 1.7mm in a groove; pushed hard one way, the
   other end keeps 1.4mm. "Is a 3mm PETG plate stiff enough?" It carries no
   load but pens leaning on it: yes, typical. "Does the pad fit?" On the
   assumed size: 120mm against 76mm; the user is asked to confirm it."""
from aicad import (Assembly, Box, Chamfer, Datum, Extrude, Length, Part, Sketch, deg, gap, joint, min_wall,
                   mm, no_interference)


def rounded(w, d, r):
    """A w x d rectangle about the origin, its corners rounded r."""
    return (Sketch.path(start=(-w / 2, -d / 2)).line_to((w / 2, -d / 2), key="-v").fillet(r)
            .line_to((w / 2, d / 2), key="+u").fillet(r).line_to((-w / 2, d / 2), key="+v").fillet(r)
            .close(key="-u", fillet=r))


class Tray(Part):
    """An open tray printed floor down: one pocket cut from the top, and a groove in each long wall for the
    divider."""

    width: Length = 180 * mm
    depth: Length = 100 * mm
    height: Length = 40 * mm
    wall: Length = 3.5 * mm
    floor: Length = 2.5 * mm
    corner: Length = 4 * mm  # the pocket's upright inside corners
    groove_w: Length = 3.6 * mm
    groove_depth: Length = 2 * mm  # into each long wall
    divider_at: Length = -35 * mm  # the grooves' middle along x

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        inner_w, inner_d = self.width - 2 * self.wall, self.depth - 2 * self.wall
        self.pocket = Extrude(rounded(inner_w, inner_d, self.corner).on(self.body.top), self.height - self.floor,
                              cut=True)
        over = 0.5 * mm  # each groove starts inside the pocket: no face flush with the wall
        y = inner_d / 2 + (self.groove_depth - over) / 2
        self.groove_back = Extrude(Sketch.rect(self.groove_w, self.groove_depth + over).on(
            self.body.top, offset=(self.divider_at, y)), self.height - self.floor, cut=True)
        self.groove_front = Extrude(Sketch.rect(self.groove_w, self.groove_depth + over).on(
            self.body.top, offset=(self.divider_at, -y)), self.height - self.floor, cut=True)
        self.bed = Chamfer(0.5 * mm, edges_of=self.body.bottom)
        self.slot_at = Datum.frame(at=(self.divider_at, 0 * mm, self.floor))
        self.port("slot", self.slot_at)
        self.port("bottom", self.pocket.end, load="down")  # the divider and what the tray holds
        self.port("wall_minus", self.groove_back.side["-u"])  # the back groove's walls, each side of the divider
        self.port("wall_plus", self.groove_back.side["+u"])
        self.port("front_end", self.groove_front.side["-v"])  # each groove's back, past the divider's ends
        self.port("back_end", self.groove_back.side["+v"])

    def checks(self):
        yield min_wall()
        yield gap(self.groove_back.side["+v"], self.body.back, at_least=1.2 * mm,
                  name="the web behind the back groove is at least min_wall (1.2mm)")
        yield gap(self.groove_front.side["-v"], self.body.front, at_least=1.2 * mm,
                  name="the web behind the front groove is at least min_wall (1.2mm)")


class Divider(Part):
    """A plate printed flat on its face, a finger notch in its top edge."""

    length: Length = 96.4 * mm
    height: Length = 34.5 * mm
    thickness: Length = 3 * mm
    notch: Length = 24 * mm  # across: a finger

    def build(self):
        self.body = Box(self.length, self.height, self.thickness)
        self.finger = Extrude(Sketch.circle(self.notch / 2).on(self.body.top, offset=(0 * mm, self.height / 2)),
                              None, cut=True)
        self.bed = Chamfer(0.5 * mm, edges_of=self.body.bottom)
        self.port("foot", self.body.front, load="+y")
        # stood up across the tray: its top face looks along -x, its bottom +x, its right end -y, its left +y
        self.port("face_minus", self.body.top)
        self.port("face_plus", self.body.bottom)
        self.port("end_front", self.body.right)
        self.port("end_back", self.body.left)


class DeskTray(Assembly):
    divider_t: Length = 3 * mm
    slide: Length = 0.3 * mm  # the divider's clearance in its grooves, each side and each end

    def build(self):
        self.tray = Tray(groove_w=self.divider_t + 2 * self.slide)  # each groove sized from the divider
        inner_d = self.tray.depth - 2 * self.tray.wall
        self.divider = Divider(thickness=self.divider_t, length=inner_d + 2 * (self.tray.groove_depth - self.slide),
                               height=self.tray.height - self.tray.floor - 3 * mm)  # 3mm under the rim
        joint(self.tray.slot, self.divider.foot, turn=90 * deg)  # stood on its foot, across the tray

    def checks(self):
        yield no_interference(self.tray, self.divider)
        # a gap() is a distance, blind to the side it is on: no_interference above guards the overlap
        # each face against the wall it slides past (the front groove is the back one's mirror), each end
        # against the groove's back it stops short of
        fit = dict(at_least=0.2 * mm, at_most=0.5 * mm)
        yield gap(self.divider.face_minus, self.tray.wall_minus, **fit,
                  name="the divider 0.2 to 0.5mm clear of the back groove's -x wall (a sliding fit, typical)")
        yield gap(self.divider.face_plus, self.tray.wall_plus, **fit,
                  name="the divider 0.2 to 0.5mm clear of the back groove's +x wall (a sliding fit, typical)")
        yield gap(self.divider.end_front, self.tray.front_end, **fit,
                  name="the divider's front end 0.2 to 0.5mm short of the front groove's back (typical)")
        yield gap(self.divider.end_back, self.tray.back_end, **fit,
                  name="the divider's back end 0.2 to 0.5mm short of the back groove's back (typical)")


__main_part__ = DeskTray
