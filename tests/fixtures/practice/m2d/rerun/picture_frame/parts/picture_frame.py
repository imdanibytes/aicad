"""An oak picture frame for a 5 x 7 in (127 x 177.8mm) print: four mitred rails
with a rebate along the back of each for the glass, the print and the backing,
the mitres held by splines, and a keyhole slot in the top rail's back to hang it by.

Intake (each marked given, from the task, or assumed, by the designer):
- purpose: frame and hang one 5 x 7 in photograph or print, portrait, on a wall
  (given: "picture frame, 5 x 7 in");
- what it carries: the glass, print and backing, about 0.3kg, hanging on one screw
  through the top rail's keyhole slot (assumed);
- plain or fancy: plain and conventional, four mitred rails, a rebate, a hanging slot
  (given); a square-edged rail, no moulding profile (assumed);
- constraints: woodwork in oak (given); 2mm picture glass, a 3mm plywood backing, held
  by turn buttons (assumed); a mitre saw and a spline jig (assumed);
- sizes: the print is 5 x 7 in, 127 x 177.8mm (given, 'conventional': the glass and the
  backing are the print's size).

Bill of materials (not modelled): 2mm picture glass 127 x 177.8mm, 1 print, 4 turn buttons
(or 8 glazing points), 1 hanging screw (a no.8 screw: a 10mm keyhole for its head, a 5mm slot
for its shank); PVA glue for the mitres and the splines. The grain runs along each rail;
a rail moves little across its 30mm width, so the glass has play for fitting, not for wood movement.

Options considered:
1. mitred rails, splined (chosen): the conventional picture frame; the mitre shows
   long grain on both sides of the joint, hides end grain, and a spline across it
   puts long grain across the joint's end grain;
2. rebated (lapped) corners with a plain butt of each rail's end: no cutting at 45deg, but the
   end grain of one rail shows on the face and the glue holds end grain;
3. a plain butt with corner brackets or V-nails only: weak, and a beginner's default.
Options 1 and 3 are both plausible structures, so both are modelled (`parts/picture_frame_butt.py`, the
same four rails and outside size with `wood.butt` corners) and compared: `aicad compare parts/picture_frame.py
parts/picture_frame_butt.py` gives the same 177 x 227.8mm outside, and the corner joint the one difference that
matters ("wood.mitre (picture_frame) vs wood.butt (picture_frame_butt)"). The butt frame is lighter
(279g of rails, against 428g for the whole mitred frame: 12 parts, with the rebate, the splines, the
stack and the screw, which the butt model leaves out), but its corners join end grain to a long edge, so it
is rejected; the rebated corner (option 2) is a lap that the kit would cut in `wood.rebate`, not modelled.

The stack, from the back (a frame modelled lying face up, its back at z = 0, the rails 18mm
thick): the backing 3mm, the print 0.5mm and the glass 2mm are 5.5mm; the rebate is 6.5mm
deep, 1mm more than the stack for the points and turn buttons. The rebate is 6mm wide beyond
the glass edge: the lip that the glass presses on (typical 6 to 10mm), and the opening is the
print's size and 2mm of play overall (a rebate opening 129 x 179.8mm), so the glass and the
backing are 1mm clear of the rebate's wall each side (the guide's 1 to 2mm of play).
The rails are 30mm wide, so the land outside the rebate is 24mm wide; the keyhole slot is in
the top rail's land, 8mm deep in an 18mm rail, the large hole low and the slot above it, so the
frame hung on its screw slides down onto the slot's top end (the `hanger` port, load +y in the
frame's axes, +y being up in use).

Each mitre is `wood.mitre`: the rails run the full outside length and overlap in a 30 x 30mm
square at each corner, which the kit splits on its diagonal. The rebate is cut in each rail over
its whole length, so it runs continuous round the corners. A spline of oak 3mm thick, 20mm
across the joint and 10mm deep from the back, in a kerf cut across each mitre (the spline
is the tool that cuts it), reinforces the corner and does not show on the front face.

Departures from a skill's convention: none. A rail's grain runs along it, which the model
does not show."""
from aicad import Assembly, Box, Cut, Cylinder, Datum, Extrude, Length, Part, Sketch, Tool, check, deg, gap, mm, no_interference
from aicad.kits import wood


class Rail(Part):
    """A rail, modelled along x, 30mm wide across y, its back on z = 0 and its front at z = thick; its
    inner (window) edge is its -y edge. The rebate is cut in the assembly, after the mitres, by one tool."""

    material = "oak"
    length: Length = 177 * mm
    width: Length = 30 * mm
    thick: Length = 18 * mm

    def build(self):
        self.board = Box(self.length, self.width, self.thick)
        self.keyhole()

    def keyhole(self):
        """Only the top rail has a keyhole slot."""


class Opening(Tool):
    """The rebate: the block behind the glass, the print and the backing, 6.5mm deep from the back; it cuts the
    four rails' inner back edges in one go, so the rebate runs continuous round the corners."""

    w: Length = 129 * mm
    h: Length = 179.8 * mm
    depth: Length = 6.5 * mm

    def build(self):
        self.block = Box(self.w, self.h, self.depth)


class TopRail(Rail):
    entry_d: Length = 10 * mm  # the keyhole's large hole, for the screw's head to enter by
    slot_w: Length = 5 * mm  # the slot the screw's shank slides up, at the back
    channel_w: Length = 9 * mm  # the channel behind the slot that holds the head (an undercut)
    slot_d: Length = 3 * mm  # the slot's depth at the back: the shank's bearing, a flat end face
    pocket_d: Length = 8 * mm  # the entry hole's and the channel's depth from the back, in an 18mm rail
    entry_in: Length = 17 * mm  # the entry hole's centre in from the rail's outer edge
    run: Length = 11 * mm  # the slot's length, entry hole's centre to its top end

    def keyhole(self):
        # the back, board.start: n -z, u -x, v +y; the rail's outer edge is at v = width/2
        entry = self.width / 2 - self.entry_in  # v of the entry hole's centre
        self.entry = Extrude(Sketch.circle(self.entry_d / 2).on(self.board.start, offset=(0 * mm, entry)),
                             self.pocket_d, cut=True)
        self.slot = Extrude(Sketch.rect(self.slot_w, self.run).on(
            self.board.start, offset=(0 * mm, entry + self.run / 2)), self.slot_d, cut=True)
        # the channel behind the slot, from z = slot_d to pocket_d: a datum at that depth, n -z so the cut runs +z
        self.behind = Datum.frame(at=(0 * mm, 0 * mm, self.slot_d), normal="-z")
        self.channel = Extrude(Sketch.rect(self.channel_w, self.run + 2.5 * mm).on(
            self.behind, offset=(0 * mm, entry + (self.run + 2.5 * mm) / 2)), self.pocket_d - self.slot_d, cut=True)
        # the slot's top end (its +v side, a flat face): the screw's shank bears on it, pressing up in use
        self.port("hanger", self.slot.side["+v"], load="+y")
        self.allow("load-unsupported", on=self.hanger,
                   reason="the screw's round 4mm shank bears on the slot's flat end along a line (it is tangent to "
                          "it, the screw is bought in), so the 0.01mm slab test finds no material area there")


class HangingScrew(Part):
    """A no. 8 round-head screw in the wall, bought in: 4mm shank, an 8mm head 3mm thick. Modelled head up,
    its shank from z = 0, to show where the frame hangs."""

    process = "none"
    material = "steel"

    def build(self):
        self.shank = Cylinder(2 * mm, 20 * mm)
        self.head = Cylinder(4 * mm, 3 * mm).on(self.shank.top)


class Spline(Part):
    """A spline across a mitre: 3mm of oak, 20mm across the joint, 10mm deep from the back."""

    material = "oak"
    across: Length = 20 * mm
    thin: Length = 3 * mm
    deep: Length = 10 * mm

    def build(self):
        self.blade = Box(self.across, self.thin, self.deep)


class Glass(Part):
    process = "none"
    material = "glass"
    w: Length = 127 * mm
    h: Length = 177.8 * mm
    t: Length = 2 * mm

    def build(self):
        self.sheet = Box(self.w, self.h, self.t)


class Print(Part):
    process = "none"
    material = "paper"
    w: Length = 127 * mm  # 5 in
    h: Length = 177.8 * mm  # 7 in
    t: Length = 0.5 * mm

    def build(self):
        self.sheet = Box(self.w, self.h, self.t)


class Backing(Part):
    material = "plywood"
    w: Length = 127 * mm
    h: Length = 177.8 * mm
    t: Length = 3 * mm

    def build(self):
        self.sheet = Box(self.w, self.h, self.t)


class PictureFrame(Assembly):
    pic_w: Length = 127 * mm  # 5 in (given)
    pic_h: Length = 177.8 * mm  # 7 in (given)
    play: Length = 2 * mm  # the rebate's opening over the print, overall
    lip: Length = 6 * mm
    rail_w: Length = 30 * mm
    rail_t: Length = 18 * mm
    glass_t: Length = 2 * mm
    print_t: Length = 0.5 * mm
    back_t: Length = 3 * mm
    points: Length = 1 * mm  # the rebate's depth over the stack, for the points or turn buttons

    def build(self):
        w, W, T, lip = self.pic_w + self.play, self.rail_w, self.rail_t, self.lip  # the rebate's opening: w wide
        h = self.pic_h + self.play
        depth = self.depth()  # the rebate's depth
        X, Y = w - 2 * lip + 2 * W, h - 2 * lip + 2 * W  # the frame's outside size
        kw = dict(width=W, thick=T)
        self.top = TopRail(length=X, **kw).at(0 * mm, Y / 2 - W / 2, 0 * mm)  # the inner edge (-y) toward the middle
        self.bottom = Rail(length=X, **kw).at(0 * mm, -(Y / 2 - W / 2), 0 * mm, turn=180 * deg)
        self.left = Rail(length=Y, **kw).at(-(X / 2 - W / 2), 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = Rail(length=Y, **kw).at(X / 2 - W / 2, 0 * mm, 0 * mm, turn=90 * deg)
        # the stack, from the front (the glass against the lip) back: the glass, the print, the backing
        top = depth  # the rebate's floor, the lip's underside
        self.glass = Glass(w=self.pic_w, h=self.pic_h, t=self.glass_t).at(0 * mm, 0 * mm, top - self.glass_t)
        self.print = Print(w=self.pic_w, h=self.pic_h, t=self.print_t).at(
            0 * mm, 0 * mm, top - self.glass_t - self.print_t)
        self.backing = Backing(w=self.pic_w, h=self.pic_h, t=self.back_t).at(
            0 * mm, 0 * mm, top - self.glass_t - self.print_t - self.back_t)
        self.opening = Opening(w=w, h=h, depth=depth).at(0 * mm, 0 * mm, 0 * mm)
        # the hanging screw: its shank in the slot's top end, its head in the channel, the frame hanging on it
        y_screw = Y / 2 - W / 2 + (W / 2 - self.top.entry_in) + self.top.run - 2 * mm
        self.screw = HangingScrew().at(0 * mm, y_screw, 3.2 * mm - 20 * mm)
        why = "a picture frame's corner: the long grain meets long grain, no end grain shows"
        self.m_tl = wood.mitre(self.top, self.left, reason=why)
        self.m_tr = wood.mitre(self.top, self.right, reason=why)
        self.m_bl = wood.mitre(self.bottom, self.left, reason=why)
        self.m_br = wood.mitre(self.bottom, self.right, reason=why)
        # a spline across each mitre, in a kerf it cuts, from the back, centred in the corner square
        cx, cy = X / 2 - W / 2, Y / 2 - W / 2
        self.s_tl = Spline().at(-cx, cy, 0 * mm, turn=45 * deg)
        self.s_tr = Spline().at(cx, cy, 0 * mm, turn=-45 * deg)
        self.s_bl = Spline().at(-cx, -cy, 0 * mm, turn=-45 * deg)
        self.s_br = Spline().at(cx, -cy, 0 * mm, turn=45 * deg)
        self.rebate_top = Cut(self.top, by=self.opening)
        self.rebate_bottom = Cut(self.bottom, by=self.opening)
        self.rebate_left = Cut(self.left, by=self.opening)
        self.rebate_right = Cut(self.right, by=self.opening)
        self.k_tl = Cut(self.top, by=self.s_tl)
        self.k_tl2 = Cut(self.left, by=self.s_tl)
        self.k_tr = Cut(self.top, by=self.s_tr)
        self.k_tr2 = Cut(self.right, by=self.s_tr)
        self.k_bl = Cut(self.bottom, by=self.s_bl)
        self.k_bl2 = Cut(self.left, by=self.s_bl)
        self.k_br = Cut(self.bottom, by=self.s_br)
        self.k_br2 = Cut(self.right, by=self.s_br)

    def depth(self):
        """The rebate's depth: the stack and the points' room."""
        return self.glass_t + self.print_t + self.back_t + self.points

    def checks(self):
        rails = [self.top, self.bottom, self.left, self.right]
        for rail in rails:
            for piece in (self.glass, self.print, self.backing):
                yield no_interference(piece, rail)
        yield check("the rebate is the stack plus about 1mm (the points)",
                    self.glass_t + self.print_t + self.back_t + 0.5 * mm <= self.depth()
                    <= self.glass_t + self.print_t + self.back_t + 1.5 * mm)
        yield no_interference(self.screw, self.top)
        yield check("the rebate's lip is 6 to 10mm (typical)", 6 * mm <= self.lip <= 10 * mm)
        yield check("the play over the print is 1 to 2mm overall (typical)", 1 * mm <= self.play <= 2 * mm)
        yield check("the rebate leaves the lip a third of the rail's thickness or more (the front stays strong)",
                    self.rail_t - self.depth() >= self.rail_t / 3)
        yield check("the land outside the rebate takes the keyhole: 20mm or more",
                    self.rail_w - self.lip >= 20 * mm)


__main_part__ = PictureFrame
