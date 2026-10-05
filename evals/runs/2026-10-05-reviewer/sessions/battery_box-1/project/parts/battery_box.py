"""A printed battery box: four AA cells in series (about 6V), a lid that snaps on by hand, a hole for the two wires.

The user's words: "I need a box to hold four AA batteries for a little project, wired in series so it gives about 6
volts. The lid should snap on so I can change the batteries without tools, with a hole for the two wires to come out.
It'll be tucked inside something else, so nothing should rattle." (fdm, PETG)

Intake (each marked given or assumed):
- purpose: hold four AA cells wired in series, and let two wires out (given); 4 x 1.5V alkaline = 6V (given: "about
  6 volts"; NiMH cells would give 4.8V: assumed alkaline);
- what it holds: four AA cells (given), each IEC 60086-2 R6 at its largest, 14.5mm across and 50.5mm long, about 23g
  (assumed: the standard's maximum envelope, so any AA fits; aicad's catalog has no battery, so CELL_D and CELL_L
  carry the standard as named constants); no load but the cells' 92g resting on the floor: a free-standing box, no
  port states a load (assumed);
- how it is wired: the conventional holder: the cells side by side, alternate ways round, a contact strip across
  each pair of neighbouring ends and one terminal strip on each end of the chain; a spring tab on every cell's - end,
  a flat plate on its + end (assumed);
- lid: snaps on and off by hand, no tools (given); one hole for the two wires (given), round, 4mm for two 22 AWG
  hook-up wires of 1.7mm each (assumed, typical);
- rattle: nothing may move: each cell is held across by its cradle, along by its spring, up by the lid's ribs, and
  the lid by its snaps (given: "nothing should rattle");
- plain or fancy: plain (assumed); size: not given, the cells decide it: 61 x 68 x 20.2mm (derived, measured below);
- process: FDM, PETG, a 0.4mm nozzle (given), PETG for the snap arms.

Bill of materials (bought in, named, not machined):
- 4 x AA alkaline cells (the cells are modelled as envelopes, Cell, to check the fit);
- 5 x nickel-plated steel contact strips, 0.4mm, 4.4mm wide (Strip: three bridges and two terminals), each bent with
  a spring tab on the - end it touches (4 tabs, in the 3mm spring pockets; the tabs are not modelled);
- 2 x 22 AWG PVC hook-up wires, soldered one to each terminal strip's lug.

Options considered:
1. cells in a row, four cradles with 1.6mm dividers, a lid recessed into the walls (chosen): the series chain is a
   zig-zag of neighbours, both free ends come out at one end wall, and one hole serves both wires;
2. a 2 x 2 block: shorter, but the chain needs a strip across the block's middle and its two ends are at opposite
   corners (two holes or a long wire run): not modelled, the user's "a hole for the two wires" points to the row;
3. the lid held by (a) four in-plane snap arms with 45deg beads riding in V grooves (chosen) or (b) a rigid lid
   pressed in by four crush beads on a plain wall (a friction fit): both modelled, `aicad compare parts/battery_box.py
   --option "friction options/battery_box_friction.py"`: (a) 143.523g, 11 parts, 56 of 56 checks pass; (b) 144.294g
   (0.77g more plastic), 51 of 52 checks, and the one that fails is no_interference(lid, case): a pressed bead is an
   overlap the model reports and a printer's tolerance (+-0.2mm) cannot hold at 0.15mm, so it either rattles or
   cracks the walls; the arms give a stated 0.35mm of flex at 0.32% strain. Chosen (a). A sliding lid, a screwed
   lid and a hinged one are not "snap on, no tools", and are left out.

Pieces (each a Part with its process and material; BatteryBox places them):
- Case: FDM, PETG. Floor on the bed (print direction +z, the default): one large flat 61 x 68mm face with a 0.5mm
  chamfer (elephant's foot), nothing below it, all features open upward or sideways. It is one pocket from the top
  (the recess, then four cradles cut down, the floor 2mm solid under them), not a Shell. Walls 2mm, end walls 5mm so
  the spring pockets leave 2mm. Dividers 1.6mm, the lid resting on their tops and the end walls.
- Lid: FDM, PETG. Printed outside face down (z = 0 in its own pose), the 50.5 x 63.5mm flat face on the bed, 0.5mm
  chamfer round its outline (the slits' edges stay square: a chamfer there would pinch the 1.6mm arm tip). It is
  jointed to the case's Datum (the dividers' tops) and lands turned over, its lug at +x.
- Cell x 4: process "none", alkaline_aa (project.toml): resting in the cradles. Strip x 5: "none", steel.

How it joins: the lid recesses 2.4mm into the walls, flush with the rim, 0.25mm clear all round; four arms hold it.
Each arm is a strip of the lid's own plate between a slit and its edge: in the plane of the layers, so it bends along
them (designing-for-fdm: flex). It starts 3mm from the middle, is 20mm long, tapers from 2.4mm to 1.6mm, has a 1.2mm
root fillet (the slit's round end), and ends in a 45deg bead 0.6mm high, 6mm long, on its outer edge; the bead rides
into a V groove in the case's wall, 0.1mm of play, 45deg sides so nothing overhangs (the lid prints bead up). The
beads stand out 0.35mm past the wall as the lid goes in, which is how far each arm flexes: strain 1.5 t y / L^2 =
0.32%, under the 0.8% allowed. A 16mm lug on the lid's +x end lies over a notch in the end wall: a finger lifts it
and the beads ride out.

The wires: the two terminal strips (cell 1's + and cell 4's -) are both on the -x end wall, a vertical channel up
from each pocket to a V groove across the wall's inside, and one 4mm hole through the wall at the groove's apex,
under the lid's level. The hole is round, under 5mm, upright in the print: no teardrop needed.

Printing (designing-for-fdm): the four spring pockets' flat 8mm roofs are bridges, allowed one by one with their span
in the reason; every other roof is a 45deg slope (the 0.6mm strip recesses, the wire groove, the beads). The lid
prints its ribs up, the bead flanks at 45deg, its lug flat.

What is not modelled: the springs, the nub on a cell's + end, the solder, how a cell is rocked into its spring (the
cell's 0.5mm of end play and the 3mm pocket are what a hand has to work with), the arms' deflection while the lid goes
in (the strain check is a formula), the wires' route from a lug up the channel.

Review (reviewing-a-design, done before calling it finished):
1. intake: re-read against the user's words: four AA (four Cell parts), series (the chain check), about 6V (4 x 1.5),
   a lid that snaps on by hand without tools (four arms, a lug and a notch), a hole for the two wires (the 4mm hole
   at the -x end), nothing rattles (the gaps below). Assumed and said: alkaline cells, 22 AWG wire, a row of four.
   Cell sizes name IEC 60086-2 R6 (not in the catalog).
2. views: iso and front of the whole (out/battery_box-iso.png, -front.png); sections: xz:0 through the wire hole, the
   lid's seat and the lug over its notch (out/battery_box-iso-section-xz.png); xz:24.6 through cell 4's terminal
   (-xz-24.6mm); xz:-8.2 through cell 2 (-xz-m8.2mm); yz:20 through the beads in their grooves (-yz-20mm); yz:0
   through the dividers, cells and ribs (-yz); xy:19 through the lid's plane, the arms and the grooves
   (battery_box-top-section-xy-19mm.png); the lid as printed (lid-iso, lid-top, lid-bottom) and the case
   (case-iso, case-bottom).
3. sizes: bbox(battery_box.case) 61 x 68 x 20.2mm; four cells 14.5 x 50.5mm each in 14.8mm cradles, 0.15mm from each
   flat wall (distance(cell_0.side, case.wall_0p) = 0.15152mm); the wire hole 4mm across; walls measured between
   features: long walls 2mm (channel to outside), 1.55mm behind a groove's apex, end wall 2mm behind a spring pocket,
   4.4mm behind a strip recess, 3mm round the wire channel, the hole 2.4mm under the rim and 1.91mm over the strip
   recess below, the groove 1.34mm over that recess, dividers 1.6mm, the arm tip 1.6mm and the lid's end block 1.25mm.
4. evidence: designing-an-object: this docstring (intake, options, pieces), the loads below, 56 checks; designing-for-
   fdm: see the answer's item list (orientation, bed face and chamfers above; flex in the lid's checks; the bridges
   allowed by feature); reviewing-a-design: this list. Every check compares the model, not params, except the snap's
   strain, taper, fillet and length and the wire hole (what aicad cannot measure, each with its rule in its name).
   Loads: free-standing, none stated: a load on the cradle's curved face raised load-across-layers on all four
   though the floor under it is solid to the bed (measured 0deg), so the cradles are ports without a load.
5. break-checks: -o battery_box.lid.length=52mm fails no_interference(lid, case) (134.6mm3);
   -o battery_box.cell_0.d=15mm fails the cell's two interferences and rib 1's gap;
   -o battery_box.cell_0.d=13mm fails both cradle-wall gaps (0.90mm) and the rib gap;
   -o battery_box.lid.rib_h=2mm fails eight (four rib gaps, four interferences) and rib_h=0.5mm four
   rib gaps (0.8mm); -o battery_box.cell_1.l=49mm fails cell 2's + end gap (1.7mm); -o battery_box.cell_0.l=47mm fails
   cell 1's spring gap; -o battery_box.cell_0.l=51.5mm fails two interferences; -o battery_box.lid.catch=0.4mm fails
   all four bead gaps; -o battery_box.catch=1.2mm fails the strain; -o battery_box.lid.tip_t=2.2mm the taper;
   -o battery_box.lid.root_r=0.8mm the root fillet; -o battery_box.lid.root_x=14mm the length and the strain;
   -o battery_box.case.wall=0.8mm min_wall; -o battery_box.case.hole=3mm the two-wire hole; case.hole=5.6mm the round-
   top rule; -o battery_box.strip_b_l12.span=40mm the strip's interference; the chain check fails with a cell turned
   round (a scratch file, deleted).
6. objections: "Can the cells go in and come out?" Each cradle is open to the rim (bbox(battery_box.case.channel_0.side)
   runs to z = 18.8mm, over the dividers' tops at 17.8mm) and the cell is 14.5mm in a 14.8mm channel: dropped in -
   end first against the spring (the 0.5mm of end play and the 3mm pocket), then the other end down - and lifted out
   the same way. "Can the lid come off by hand?" The lug (bbox: x 24.85 to 28.25mm, z 17.8 to 20.2mm) stands over a
   16.4 x 3.1mm notch 5.4mm deep (x 25.5 to 28.6mm, z 14.8 to 20.2mm): a fingertip gets under it. "Will it pop off in
   a pocket?" The beads hook 0.07mm under their grooves' roofs (distance(lid.hook_pp, case.catch_0p)); 45deg
   flanks hold it by friction on a flank and let a pull release it, which is the snap asked for, not a latch.
   "Will the arms break?" PETG, strain 0.32% along the layers, 1.2mm root fillet, taper 2.4 to 1.6mm. "Does it rattle?"
   Cells: 0.15mm each side, 0.2mm along at the + end plate, the spring at the other end, 0.2mm under the lid's ribs;
   the lid: 0.25mm of play in its plane, held by 45deg beads and the 0.1mm of play in the grooves. A real 14.5mm
   cell prints into a 14.8mm channel that comes out about 0.2mm under (designing-for-fdm numbers): a test print is
   due, which is the one thing a model cannot do.
"""
from aicad import (Assembly, Box, Chamfer, Datum, Extrude, Length, Part, Sketch, check, fit, gap, joint, min_wall, mm,
                   no_interference)

# An AA (IEC 60086-2 R6) cell's largest envelope: 14.5mm across, 50.5mm long, nub included. The aicad catalog has
# no battery, so these two numbers are the standard's, written here.
CELL_D = 14.5 * mm
CELL_L = 50.5 * mm
CELL_V = 1.5  # volts, nominal alkaline
PLUS_LEFT = [True, False, True, False]  # which cells have their + end at the left (-x) wall: alternate, so the
# strips between neighbours join a + end to a - end (a series chain) and the two free ends are cell 1's + and cell 4's -
SPRING_POCKET = 3.0 * mm  # the pocket behind a cell's - end, for the strip's spring tab
PLATE_POCKET = 0.6 * mm  # the recess a flat contact strip lies in (a 0.4mm strip and 0.2mm clearance)
STRIP_T = 0.4 * mm
STRIP_H = 4.4 * mm
POCKET_W = 8 * mm
POCKET_H = 5 * mm
GROOVE_OVER = 0.1 * mm  # a groove's apex stands this far past its bead's apex: the bead sits snug, 0.1mm of play
DIVIDER = 1.6 * mm
LID_T = 2.4 * mm
FLOOR = 2 * mm
STACK = 1.0 * mm  # the lid's underside above the cells' tops


def layout(cell_d, cell_l):
    """The cavity from the cell: the channel's diameter (the cell with the project's clearance), the cavity's width
    and length, and the pitch of the channels."""
    ch = fit(cell_d, "clearance")
    return dict(ch=ch, cav_w=4 * ch + 3 * DIVIDER, lc=cell_l + 0.5 * mm, pitch=ch + DIVIDER)


def vee(u, v, depth, d=1):
    """A 45deg V pointing along d (+1 or -1) of u: its base on u, overshooting 0.5mm back, its apex depth beyond,
    half the base as high as the apex is deep."""
    half = depth + 0.5 * mm
    return (Sketch.path(start=(u - d * 0.5 * mm, v - half)).line_to((u + d * depth, v))
            .line_to((u - d * 0.5 * mm, v + half)).close())


class Cell(Part):
    """One AA cell, bought in, lying along +x: only its envelope."""

    process = "none"
    material = "alkaline_aa"  # project.toml
    d: Length = CELL_D
    l: Length = CELL_L

    def build(self):
        self.axis = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+x")
        self.body = Extrude(Sketch.circle(self.d / 2).on(self.axis), self.l)
        self.port("side", self.body.side)
        self.port("left_end", self.body.start)  # as placed: the cell's axis runs along +x
        self.port("right_end", self.body.end)


class Strip(Part):
    """A nickel-plated steel contact strip, 0.4mm: lies in its recess against an end wall (the spring tab bent from
    it on a cell's - end, into the deep pocket, is not modelled)."""

    process = "none"
    material = "steel"
    span: Length = 7 * mm

    def inner_face(self):
        return self.plate.right

    def build(self):
        self.plate = Box(STRIP_T, self.span, STRIP_H)
        self.port("inner", self.inner_face())  # the face a cell's end meets


class LeftStrip(Strip):
    def inner_face(self):
        return self.plate.right  # a strip on the left wall faces +x


class RightStrip(Strip):
    def inner_face(self):
        return self.plate.left


class Case(Part):
    grooves = True  # False: no grooves for the lid's beads (the friction option, parts/battery_box_friction.py)
    wall: Length = 2 * mm
    end: Length = 5 * mm  # the end walls, thick enough for the spring pockets
    cell_d: Length = CELL_D
    cell_l: Length = CELL_L
    catch: Length = 0.6 * mm  # how far a lid bead stands out of the lid's edge
    side_gap: Length = 0.25 * mm  # lid to wall, each side
    wire_od: Length = 1.7 * mm  # one hook-up wire: 22 AWG, PVC (typical)
    hole: Length = 4 * mm  # the wire hole: two wires side by side, 3.4mm, and 0.3mm to spare each side

    def build(self):
        g = layout(self.cell_d, self.cell_l)
        ch, cav_w, lc, pitch = g["ch"], g["cav_w"], g["lc"], g["pitch"]
        r = ch / 2
        zc = FLOOR + r  # the cells' axes
        seat_z = zc + r + STACK  # the dividers' tops, which the lid rests on
        h = seat_z + LID_T
        yw = cav_w / 2
        self.body = Box(lc + 2 * self.end, cav_w + 2 * self.wall, h)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.bottom)  # against the first layer's flare
        # the lid's recess: the whole cavity's top, down to the dividers
        self.recess = Extrude(Sketch.rect(lc, cav_w).on(self.body.top), LID_T, cut=True)
        # a cut runs along -n: this frame (n -x, u -y, v +z) at the left end wall's inside cuts toward +x
        self.cav = Datum.frame(at=(-lc / 2, 0 * mm, 0 * mm), normal="-x")
        ys = [(i - 1.5) * pitch for i in range(4)]
        for i, yc in enumerate(ys):
            top = seat_z + 1 * mm
            self.add(f"channel_{i}", Extrude(
                Sketch.path(start=(-yc - r, top)).line_to((-yc - r, zc)).arc_to((-yc + r, zc), through=(-yc, zc - r))
                .line_to((-yc + r, top)).close().on(self.cav), lc, cut=True))
        # the contact pockets in the end walls, profiles in the xz plane cut along -y from a frame at the pocket's
        # +y edge (n +y, u -x, v +z); s is the way into the wall along u
        pockets = []  # (name, wall side, y of cell a, y of cell b, depth)
        for name, s_, deep, slots, plates in (("l", 1, [1, 3], [(1, 2)], [0]),
                                              ("r", -1, [0, 2], [(0, 1), (2, 3)], [])):
            for k, i in enumerate(deep):  # the - ends: a spring pocket behind each
                pockets.append((f"spring_{name}{k}", s_, ys[i], ys[i], SPRING_POCKET))
            for k, (a_, b_) in enumerate(slots):  # a strip joining two cells lies in a shallow slot across both
                pockets.append((f"slot_{name}{k}", s_, ys[a_], ys[b_], PLATE_POCKET))
            for k, i in enumerate(plates):  # a terminal on a + end: a shallow recess
                pockets.append((f"plate_{name}{k}", s_, ys[i], ys[i], PLATE_POCKET))
        for name, s_, ya, yb, d in pockets:
            u_face = s_ * lc / 2
            zb, zt = zc - POCKET_H / 2, zc + POCKET_H / 2
            span = abs(yb - ya) + POCKET_W
            f = self.add(f"{name}_frame", Datum.frame(at=(0 * mm, (ya + yb) / 2 + span / 2, 0 * mm), normal="+y"))
            ov = 0.5 * mm
            if d > 1 * mm:  # a spring pocket: a rectangle, its flat roof a bridge POCKET_W across
                prof = (Sketch.path(start=(u_face - s_ * ov, zb)).line_to((u_face + s_ * d, zb))
                        .line_to((u_face + s_ * d, zt)).line_to((u_face - s_ * ov, zt)).close())
            else:  # a shallow recess: its roof slopes 45deg, so it prints without support
                prof = (Sketch.path(start=(u_face - s_ * ov, zb)).line_to((u_face + s_ * d, zb))
                        .line_to((u_face + s_ * d, zt + d)).line_to((u_face - s_ * ov, zt - ov)).close())
            node = self.add(name, Extrude(prof.on(f), span, cut=True))
            if d > 1 * mm:
                self.allow("potential-overhang", on=node,
                           reason=f"the spring pocket's flat roof is a {POCKET_W / mm:g}mm bridge, under the "
                                  "10mm typical")
        # the wires: a V groove across the left end wall's inside (45deg sides, so no flat roof) where the two
        # terminal strips' wires run to the middle, and one round hole, under 5mm, through the wall at its apex
        hole_d = self.hole
        gdepth = hole_d / 2
        hz = seat_z - hole_d / 2
        gf = self.add("wire_frame", Datum.frame(at=(0 * mm, cav_w / 2, 0 * mm), normal="+y"))
        self.wire_groove = Extrude(
            Sketch.path(start=(lc / 2 - 0.5 * mm, hz - gdepth - 0.5 * mm)).line_to((lc / 2 + gdepth, hz))
            .line_to((lc / 2 - 0.5 * mm, hz + gdepth + 0.5 * mm)).close().on(gf), cav_w, cut=True)
        self.groove_floor = Datum.frame(at=(-lc / 2 - gdepth, 0 * mm, 0 * mm), normal="+x")
        self.wire_hole = Extrude(Sketch.circle(hole_d / 2).on(self.groove_floor, offset=(0 * mm, hz)),
                                 self.end - gdepth + 0.5 * mm, cut=True)
        # a vertical channel from each terminal strip's pocket up into the groove: the wire's way (cut downward
        # from a frame at the groove's middle, n +z, u +x, v +y)
        up = self.add("wire_up", Datum.frame(at=(0 * mm, 0 * mm, hz), normal="+z"))
        for k, i in enumerate((0, 3)):
            self.add(f"wire_channel_{k}", Extrude(
                Sketch.rect(2.5 * mm, 3 * mm).on(up, offset=(-lc / 2 - 0.75 * mm, ys[i])), hz - (zc + 1 * mm),
                cut=True))
        # four V grooves in the long walls, for the lid's beads: each apex GROOVE_OVER past its bead's
        gz = seat_z + LID_T / 2
        for k, xs in enumerate((-lc / 2 + 1.5 * mm, lc / 2 - 9.5 * mm) if self.grooves else ()):
            frame = self.add(f"groove_frame_{k}", Datum.frame(at=(xs, 0 * mm, 0 * mm), normal="-x"))  # u is -y
            for sy in (1, -1):
                tag = f"{k}{'p' if sy > 0 else 'm'}"
                groove = self.add(f"groove_{tag}", Extrude(
                    vee(-sy * yw, gz, self.catch - self.side_gap + GROOVE_OVER, d=-sy).on(frame), 8 * mm, cut=True))
                self.port(f"catch_{tag}", groove.side[1])  # the groove's upper flank: the roof a bead hooks under
        # the thumb notch under the lid's lug, at the +x end: the lug's underside is open to a fingernail
        self.notch = Extrude(Sketch.rect(3.1 * mm, 16.4 * mm).on(self.body.top, offset=(lc / 2 + 1.55 * mm, 0 * mm)),
                             LID_T + 3 * mm, cut=True)
        self.lid_plane = Datum.offset(self.origin, seat_z)  # where the lid's underside rests (the dividers' tops)
        self.port("lid_seat", self.lid_plane)
        for i in range(4):  # the flat walls of each cradle (a U: side[0] at +y, side[2] at -y)
            self.port(f"wall_{i}p", getattr(self, f"channel_{i}").side[0])
            self.port(f"wall_{i}m", getattr(self, f"channel_{i}").side[2])

    def checks(self):
        yield min_wall()
        yield check("the wire hole passes two hook-up wires side by side (22 AWG, 1.7mm each, typical)",
                    self.hole >= 2 * self.wire_od + 0.3 * mm)
        yield check("the spring pockets' flat roofs are bridges of 10mm or less (typical)", POCKET_W <= 10 * mm)
        yield check("the wire hole stays a round top of 5mm or less (printable upright)",
                    self.hole <= 5 * mm)


class Lid(Part):
    """The lid, modelled outside face down on the bed, as it prints. Four in-plane snap arms are cut into its
    plate by slits; each arm's tip carries a 45deg bead on its outer edge."""

    arms = True  # False: a rigid lid whose beads are pressed in (the friction option, parts/battery_box_friction.py)
    length: Length = 50.5 * mm
    width: Length = 63.5 * mm
    pitch: Length = 16.4 * mm
    rib_h: Length = 1.1 * mm
    catch: Length = 0.6 * mm
    side_gap: Length = 0.25 * mm
    root_t: Length = 2.4 * mm  # an arm's width at its root, in the plane of the layers
    tip_t: Length = 1.6 * mm  # and at its tip
    root_r: Length = 1.2 * mm  # the root's fillet: the slit's rounded end
    root_x: Length = 3 * mm  # where the arms start, from the lid's middle
    tip_gap: Length = 1 * mm
    bead_len: Length = 6 * mm

    def tip_x(self):
        return self.length / 2 - self.tip_gap - 1.25 * mm

    def build(self):
        T = LID_T
        self.plate = Box(self.length, self.width, T)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.plate.bottom)
        lx, ly = self.length / 2, self.width / 2
        xr, xt = self.root_x, self.tip_x()
        yp = ly - self.root_t - 2 * self.root_r  # the slit's far edge
        for sx in (1, -1):
            for sy in (1, -1):
                tag = f"{'p' if sx > 0 else 'm'}{'p' if sy > 0 else 'm'}"
                if self.arms:
                    # the slit that frees an arm: its root end a half circle (the root fillet), its tip end open to
                    # the lid's edge; the arm is the strip between the slit and the edge, tapering to the tip
                    self.add(f"slit_{tag}", Extrude(
                        Sketch.path(start=(sx * xr, sy * yp))
                        .line_to((sx * (xt + self.tip_gap), sy * yp))
                        .line_to((sx * (xt + self.tip_gap), sy * (ly + 1 * mm)))
                        .line_to((sx * xt, sy * (ly + 1 * mm))).line_to((sx * xt, sy * (ly - self.tip_t)))
                        .line_to((sx * xr, sy * (ly - self.root_t)))
                        .arc_to((sx * xr, sy * yp),
                                through=(sx * (xr - self.root_r), sy * (ly - self.root_t - self.root_r)))
                        .close().on(self.plate.top), T + 1 * mm, cut=True))
                # the bead on the arm's outer edge at its tip: a 45deg V, mid-thickness, along x
                xs = xt - self.bead_len if sx > 0 else -xt
                fr = self.add(f"bead_frame_{tag}", Datum.frame(at=(xs, 0 * mm, 0 * mm), normal="+x"))  # u is +y
                bead = self.add(f"bead_{tag}", Extrude(vee(sy * ly, T / 2, self.catch, d=sy).on(fr), self.bead_len))
                self.port(f"hook_{tag}", bead.side[0])  # the bead's flank toward the lid's outside: hooks the groove
        self.lug = Box(3.4 * mm, 16 * mm, T).at(-lx - 1.3 * mm, 0 * mm)  # the finger lug, over the case's notch
        for i in range(4):  # a rib over each cell, a little clear of its top, so a cell cannot lift and rattle
            rib = self.add(f"rib_{i}", Box(40 * mm, 4 * mm, self.rib_h).on(
                self.plate.top, offset=(0 * mm, (i - 1.5) * self.pitch)))
            self.port(f"rib_face_{i}", rib.top)
        self.underside = Datum.offset(self.origin, T)  # the plate's top, the underside once fitted: ribs stand on it
        self.port("seat", self.underside)  # it rests on the dividers and end walls

    def checks(self):
        yield min_wall()
        arm_l = self.tip_x() - self.root_x
        defl = self.catch - self.side_gap  # how far a bead stands out past the wall: the arm flexes this far
        strain = 1.5 * (self.root_t / arm_l) * (defl / arm_l)
        yield check("snap arm root strain 1.5 t y / L^2 under 0.8% (PETG, typical)", strain < 0.008)
        yield check("snap arm tapers: its tip at most 3/4 of its root (typical)", self.tip_t <= 0.75 * self.root_t)
        yield check("snap arm root fillet at least half its thickness (typical)", self.root_r >= self.root_t / 2)
        yield check("snap arm at least 5 times as long as its root is thick (typical)", arm_l >= 5 * self.root_t)


class BatteryBox(Assembly):
    case_class = Case
    lid_class = Lid
    catch: Length = 0.6 * mm
    side_gap: Length = 0.25 * mm

    def build(self):
        g = layout(CELL_D, CELL_L)
        lc, pitch, ch = g["lc"], g["pitch"], g["ch"]
        self.case = self.case_class(catch=self.catch, side_gap=self.side_gap)
        self.lid = self.lid_class(length=lc - 0.5 * mm, width=g["cav_w"] - 2 * self.side_gap, pitch=pitch,
                                  catch=self.catch, side_gap=self.side_gap)
        joint(self.case.lid_seat, self.lid.seat)  # the lid turns over onto the dividers; its lug lands at +x
        zc = FLOOR + ch / 2
        ys = [(i - 1.5) * pitch for i in range(4)]
        for i in range(4):
            # a spring at the - end pushes the cell onto the flat plate at its + end
            x0 = -lc / 2 if PLUS_LEFT[i] else lc / 2 - CELL_L
            self.add(f"cell_{i}", Cell().at(x0, ys[i], zc - (ch - CELL_D) / 2))  # resting in its cradle
        # the contact strips: (name, kind, wall, the cells it touches)
        self.links = [("t_l0", LeftStrip, "l", (0,)), ("b_l12", LeftStrip, "l", (1, 2)),
                      ("t_l3", LeftStrip, "l", (3,)), ("b_r01", RightStrip, "r", (0, 1)),
                      ("b_r23", RightStrip, "r", (2, 3))]
        for name, kind, wall, cells in self.links:
            x = -lc / 2 - STRIP_T if wall == "l" else lc / 2 + STRIP_T
            ya, yb = ys[cells[0]], ys[cells[-1]]
            self.add(f"strip_{name}", kind(span=yb - ya + 7 * mm).at(x, (ya + yb) / 2, zc - STRIP_H / 2))

    def checks(self):
        yield no_interference(self.lid, self.case)
        for c in range(4):
            cell = getattr(self, f"cell_{c}")
            yield no_interference(cell, self.case)
            yield no_interference(cell, self.lid)
            for t in ("p", "m"):
                yield gap(cell.side, getattr(self.case, f"wall_{c}{t}"), at_most=0.3 * mm,
                          name=f"cell {c + 1} is within 0.3mm of its cradle's {'+' if t == 'p' else '-'}y wall "
                               "(it cannot rattle across)")
            yield gap(getattr(self.lid, f"rib_face_{c}"), cell.side, at_least=0.1 * mm, at_most=0.3 * mm,
                      name=f"lid rib {c + 1} stands 0.1 to 0.3mm over cell {c + 1} (it cannot lift and rattle)")
        for name, _, _, _ in self.links:
            strip = getattr(self, f"strip_{name}")
            yield no_interference(strip, self.case)
        # each cell's two ends: the + end on its flat plate, the - end on a spring in its pocket
        plate_of = {0: self.strip_t_l0, 1: self.strip_b_r01, 2: self.strip_b_l12, 3: self.strip_b_r23}
        spring_of = {0: self.strip_b_r01, 1: self.strip_b_l12, 2: self.strip_b_r23, 3: self.strip_t_l3}
        for c in range(4):
            cell = getattr(self, f"cell_{c}")
            plus_end, minus_end = (cell.left_end, cell.right_end) if PLUS_LEFT[c] else (cell.right_end, cell.left_end)
            yield no_interference(cell, plate_of[c])
            yield no_interference(cell, spring_of[c])
            yield gap(plus_end, plate_of[c].inner, at_most=0.3 * mm,
                      name=f"cell {c + 1}'s + end sits within 0.3mm of its plate (it cannot rattle along)")
            yield gap(minus_end, spring_of[c].inner, at_least=0.1 * mm, at_most=SPRING_POCKET,
                      name=f"cell {c + 1}'s - end is within its spring pocket's depth of the strip (the spring seats)")
        # the four lid beads hook under the four grooves' upper flanks
        for k, sx in ((0, 1), (1, -1)) if self.case_class.grooves else ():  # the lid turns over: +x beads land at -x
            for t in ("p", "m"):
                yield gap(getattr(self.lid, f"hook_{'p' if sx > 0 else 'm'}{t}"), getattr(self.case, f"catch_{k}{t}"),
                          at_most=0.15 * mm,
                          name=f"lid bead {k}{t} sits in its groove, 0.15mm or less under its roof (the lid is held)")
        # series wiring: every strip joins a + end to a - end; the two free ends are at the wall with the wire hole
        pol = lambda c, wall: (wall == "l") == PLUS_LEFT[c]  # True: cell c's + end is at that wall
        joins = [(wall, cells) for _, _, wall, cells in self.links]
        bridges_ok = all(pol(a, w) != pol(b, w) for w, cells in joins if len(cells) == 2 for a, b in [cells])
        terminals = [(w, cells[0]) for w, cells in joins if len(cells) == 1]
        touches_both_ends = all({w for w, cells in joins if c in cells} == {"l", "r"} for c in range(4))
        yield check(f"four cells in series: each strip joins a + end to a - end, so 4 x {CELL_V}V = "
                    f"{4 * CELL_V:g}V (about 6V)",
                    bridges_ok and touches_both_ends and sum(len(cells) == 2 for _, cells in joins) == 3
                    and sorted(pol(c, w) for w, c in terminals) == [False, True]
                    and all(w == "l" for w, _ in terminals))


__main_part__ = BatteryBox
