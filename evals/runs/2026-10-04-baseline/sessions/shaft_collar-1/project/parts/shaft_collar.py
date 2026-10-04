"""A one-piece clamp shaft collar, machined from aluminium bar: it stops a
pulley sliding along a 12mm steel shaft, grips by clamping (no screw point
on the shaft), and comes off again by loosening one screw.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: stop a pulley sliding along a 12mm steel shaft on a small machine
  (given);
- what it carries: the pulley's axial push on one end face, 300N at most:
  belt side load and the pulley's drift (assumed);
- grip: it has to grip hard, come off again, and not chew up the shaft
  (given): so a clamp, not a set screw, whose point digs a dimple;
- plain or fancy: plain, a functional machined part (assumed);
- constraints: machined (CNC) in aluminium (given); 6061 (assumed); a 12mm
  steel shaft, h6 (diameter given, h6 assumed); one clamp screw, an M4, from
  the shop's usual hex key set (assumed); free to slide onto the shaft's end
  (assumed: the pulley is on the shaft already, so the end is reachable).

Bill of materials:
- 1 x low-head socket cap screw, DIN 7984 M4 x 14, steel 8.8: the clamp
  screw. aicad's catalog has no low-head M4, so it is a custom Bolt below,
  modelled as its holes, and as a context part in parts/collar_on_shaft.py;
- stock for the collar: a 13mm length of 30mm 6061 aluminium round bar.

Options considered:
1. a one-piece clamp collar: a bore, one slit sawn from the OD to the bore,
   one M4 screw across the slit (chosen). The whole circumference grips the
   shaft: no point load, no dimple. It slides on from the shaft's end;
2. a set-screw collar: the same ring with no slit and one radial M4 grub
   screw. The cheapest and the commonest, but the screw's point digs into
   the shaft (the user ruled that out) and grips at one spot, so it works
   loose under vibration. Modelled in options/setscrew_collar.py and
   compared: `aicad compare parts/shaft_collar.py --option "setscrew
   options/setscrew_collar.py"` gives 15.01g (clamp) against 16.03g
   (set-screw), one piece each, no lints on either; the diff is the slit,
   the counterbore and the clearance and tapped holes (clamp) against one
   radial hole (set-screw). The clamp's holes cost a little more machining
   and 1g less metal, and it is the one that does not mark the shaft;
3. a two-piece (split) clamp collar: two halves, two screws, put on without
   the shaft's end. Considered, not modelled: it doubles the parts and
   screws, and nothing says the shaft's end is out of reach; it is the
   alternative if that changes.

The design for machining (machining-parts), rule by rule:
- stock: 30mm 6061 round bar. The collar is 28mm across, 1mm a side to turn
  off (typical), parted from the bar at 12mm wide; a check() keeps the sizes
  within the bar;
- setups: 2. **1, lathe**: the bar is held in the chuck by its OD; the bore
  is drilled and bored to 12 H7 (the one fit), the OD turned to 28mm, the
  end faced and chamfered, and the part parted off at 12mm with a
  chamfering parting blade, which breaks the parted edge. Datum: the faced
  end, z=0 as modelled. Nothing is cut through the chucked OD (it is turned
  off or parted away after). **2, mill**: the collar sits on an expanding
  arbor in its bore, its z=0 end face on the arbor's shoulder (the datum:
  every z is measured from it, the screw at 6mm, mid-width), the arbor
  relieved under the slit; the cutter reaches the slit from +x (a 1.5mm
  slitting saw), the counterbore and clearance hole from -y, and the tapped
  hole from +y (the arbor's indexer turns the collar 90 and 180deg). The
  vice holds only the arbor: no feature is cut through a gripped face. The
  holes break into the bore, and the burrs come out by hand;
- the counterbore is a round pocket: its corner is its own 4mm radius, over
  1.3 times a 6mm end mill's radius (3.9mm) and a third of its depth;
- the pockets and holes are shallow: the counterbore 8mm wide and 3 to 6mm
  deep, the holes under 3 times their diameter, far under 4 times;
- the M4 screw's clearance hole is ISO 273's 4.5mm (clearance()); the tapped
  hole is the tap drill, the diameter less the 0.7mm pitch (ISO 261): 3.3mm,
  tapped M4 x 0.7, 7mm deep from the slit's face (1.75 times the diameter;
  1.5 to 2 in aluminium), drilled through the rest of the ear so the chips
  fall out, its entry chamfered 0.5mm. aicad has no threads: the thread is
  named here and on the `tapped` port's hardware=;
- the head is counterbored, 8mm across (the head's 7mm plus 1mm; DIN 974-1's
  M4 value), its seat 6.3mm from the slit's plane, with 3mm or more of
  aluminium under the counterbore's corner. The low head (2.8mm) sits at or
  below the surface at the screw's axis (0.16mm under it); at the head's
  outer rim the collar's curve falls away, so the rim stands out past the
  OD there;
- the outside edges are broken 0.5mm (both ends of the OD), the bore's mouths
  and the slit's and counterbore's edges 0.3mm;
- tolerances: only the bore is a fit, H7 on the shaft (12.000 to 12.018mm,
  so [fits] close = +0.010mm); the shaft is 12mm h6 (0 to -11um), so the
  bore slides on with 0 to 29um to spare, and the screw closes the slit onto
  it. Everything else is the shop's default, about +-0.1mm (typical).

The load: the pulley pushes on the collar's end face along the shaft (the
`thrust` port, `load="down"` on the face at z=12 as modelled). The collar
holds it by friction at the bore: the screw's clamp presses the bore on the
shaft. The screw's head presses on the counterbore's floor (the
`clamp_floor` port, `load="+y"`, into the floor); the `clamp` and `tapped`
hole-pattern ports carry the thread's hardware.

Departures from a skill's convention, and why:
- machining-parts' heads: a counterbore to DIN 974-1 for an ISO 4762 cap
  screw (8mm for M4, which would stand 1mm proud here); this collar uses
  a DIN 7984 low head (7mm across, 2.8mm tall) in the same 8mm counterbore
  (the head's diameter plus 1mm), so its top is at the surface;
- machining-parts' setups: "one or two setups" is met (a lathe and a mill),
  but the mill setup cuts from three directions of one clamping (indexed),
  not one;
- mounting-and-bracing is listed because the thrust port carries a load,
  but a collar is no bracket: none of its items applies."""
import math

from aicad import (Bolt, Chamfer, Datum, Extrude, Holes, Length, Part, Revolve, Sketch, check, clearance, fit,
                   min_wall, mm)

# DIN 7984 low-head socket cap screw, M4: aicad's catalog has no low head, so a custom Bolt. The nut size is
# unused (no nut). Clearances: ISO 273 medium, 4.5mm (clearance() adds [fits] clearance = 0mm).
M4_LOW = Bolt(name="M4_LOW", d=4 * mm, head_d=7 * mm, head_h=2.8 * mm, nut_af=7 * mm, nut_h=3.2 * mm,
              clearances={"close": 4.4 * mm, "normal": 4.5 * mm, "loose": 4.8 * mm})


class ShaftCollar(Part):
    process = "cnc"
    material = "aluminium_6061"
    shaft: Length = 12 * mm  # the steel shaft's diameter (given)
    od: Length = 28 * mm  # 2.33 times the bore (machining-parts: 2 to 2.4)
    width: Length = 12 * mm  # 1.0 times the bore (0.6 to 1.2)
    bar: Length = 30 * mm  # the round bar it is turned from
    skin: Length = 1 * mm  # turned off the bar a side
    slit: Length = 1.5 * mm  # the slitting saw's width
    screw_x: Length = 10.5 * mm  # the screw's axis off the shaft's axis, along +x
    cbore_floor: Length = 6.3 * mm  # the counterbore's floor, from the slit's plane, along -y
    cutter: Length = 6 * mm  # the end mill that cuts the counterbore
    thread: Length = 7 * mm  # tapped depth from the slit's face
    screw_len: Length = 14 * mm  # the screw's length under its head (DIN 7984 M4 x 14)
    pitch: Length = 0.7 * mm  # M4's coarse pitch (ISO 261)
    edge: Length = 0.5 * mm  # the outside edges
    bore_edge: Length = 0.3 * mm  # the bore's mouths and the cut edges
    screw: Bolt = M4_LOW
    # the grip estimate (assumed, typical): the screw's tightening torque, the nut factor K of a dry steel screw in
    # aluminium (F = T / (K d)), the friction of steel on aluminium, and the pulley's push on the collar
    TORQUE = 2.5  # N m, an M4 8.8 screw (typical)
    K = 0.2
    MU = 0.15
    PUSH = 300  # N (assumed)

    def build(self):
        bore_d = fit(self.shaft, "close")  # H7 on the shaft: 12.010mm (project [fits] close)
        rb, ro, w = bore_d / 2, self.od / 2, self.width
        # the half-section on the axial plane (u radius, v the axis): the bottom, the OD, the top, the bore
        self.axial = Datum.axial("+z")
        section = (Sketch.path(start=(rb, 0 * mm)).line_to((ro, 0 * mm), key="bottom").line_to((ro, w), key="od")
                   .line_to((rb, w), key="top").close(key="bore"))
        self.body = Revolve(section.on(self.axial))
        self.edges_od = Chamfer(self.edge, edges_between=(self.body.side["od"], self.body.side["bottom"]))
        self.edges_od_top = Chamfer(self.edge, edges_between=(self.body.side["od"], self.body.side["top"]))
        self.mouth_bottom = Chamfer(self.bore_edge, edges_between=(self.body.side["bore"], self.body.side["bottom"]))
        self.mouth_top = Chamfer(self.bore_edge, edges_between=(self.body.side["bore"], self.body.side["top"]))
        # the slit: a 1.5mm saw cut from +x into the bore, through the width, on the xz plane
        self.cut_plane = Datum.frame(at=(0 * mm, 0 * mm, w), normal="+z")
        self.slit_cut = Extrude(Sketch.rect(ro + 2 * mm, self.slit)
                                .on(self.cut_plane, offset=((ro + 2 * mm) / 2, 0 * mm)), w, cut=True)
        # the counterbore, from outside on -y, to the floor; the clearance hole on from the floor to the slit
        self.cb_plane = Datum.frame(at=(self.screw_x, -ro - 1 * mm, w / 2), normal="-y")
        self.cbore = Extrude(Sketch.circle((self.screw.head_d + 1 * mm) / 2).on(self.cb_plane),
                             ro + 1 * mm - self.cbore_floor, cut=True)
        self.clear_hole = Holes(clearance(self.screw), self.cbore_floor, at=[(0 * mm, 0 * mm)]).through(self.cbore.end)
        # the tapped hole: the tap drill, from the slit's far wall through the ear
        # drilled as an Extrude cut on a datum at the screw's axis: Holes(...).through(the slit's wall) lands on the
        # wall's centre, which the curved bore moves off the axis, and Holes takes no datum
        self.tap_plane = Datum.frame(at=(self.screw_x, self.slit / 2, w / 2), normal="-y")
        self.tapped_hole = Extrude(Sketch.circle((self.screw.d - self.pitch) / 2).on(self.tap_plane), ro, cut=True)
        # the breaks: the tapped hole's entry, and every edge the slit and the counterbore leave
        self.tap_entry = Chamfer(0.5 * mm, edges_between=(self.slit_cut.side["+v"], self.tapped_hole.side))
        for wall in ("+v", "-v"):  # both walls of the slit, where they meet the OD and both end faces
            for face in ("od", "top", "bottom"):
                self.add(f"slit_edge_{'p' if wall == '+v' else 'm'}_{face}", Chamfer(
                    self.bore_edge, edges_between=(self.slit_cut.side[wall], self.body.side[face])))
        self.cbore_mouth = Chamfer(self.bore_edge, edges_between=(self.cbore.side, self.body.side["od"]))
        self.port("thrust", self.body.side["top"], load="down")  # the pulley pushes down on the top face as modelled
        self.port("bore", self.body.side["bore"])  # the face the shaft's surface is measured to
        self.port("clamp_floor", self.cbore.end, load="+y")
        self.port("clamp", self.clear_hole, hardware=self.screw)
        self.port("tapped", self.tap_plane, hardware=self.screw)  # M4 x 0.7, tapped 7mm from the slit's face
        self.port("slit_wall", self.slit_cut.side["+v"])  # the slit's far wall, where the thread starts
        # 'tapped' names the thread for the bill of materials; the screw is joined at the counterbore's floor, so
        # nothing joins it: the unused-port info in an assembly is left as it is (the lint exempts a hole pattern
        # with hardware=, not a datum)

    def checks(self):
        # plain millimetres: a Quantity has no ** or sqrt
        def mmv(q):
            return float(q / mm)
        d, bore, w = mmv(self.screw.d), mmv(fit(self.shaft, "close")), mmv(self.width)
        ro, rb, xs, od, slit = mmv(self.od) / 2, bore / 2, mmv(self.screw_x), mmv(self.od), mmv(self.slit)
        floor, head_h, pitch, thread = mmv(self.cbore_floor), mmv(self.screw.head_h), mmv(self.pitch), mmv(self.thread)
        cb = mmv(self.screw.head_d + 1 * mm)  # the counterbore: the head's diameter plus 1mm (DIN 974-1's 8mm for M4)
        ear = math.sqrt(ro ** 2 - xs ** 2)  # the OD's distance from the slit's plane, at the screw's axis
        tip = mmv(self.screw_len) - floor  # the tip's y: the head's seat is at y = -floor
        under = math.hypot(xs - cb / 2, floor) - rb  # aluminium between the counterbore's corner and the bore
        cb_depth = math.sqrt(ro ** 2 - (xs - cb / 2) ** 2) - floor  # the counterbore's deepest, at its inner edge
        preload = self.TORQUE / (self.K * d / 1000)  # N: T = K F d
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("stock: a 30mm round bar, the OD 1mm a side under it, the width parted from it",
                    od + 2 * mmv(self.skin) <= mmv(self.bar))
        yield check("hub: 2 to 2.4 times the bore across, 0.6 to 1.2 times it long (steel hub, typical)",
                    2 * 12 <= od <= 2.4 * 12 and 0.6 * 12 <= w <= 1.2 * 12)
        yield check("bore: H7 on the 12mm shaft, 12.000 to 12.018mm (ISO 286-2, 10 to 18mm), the only fit",
                    12.000 <= bore <= 12.018)
        yield check("slide-on: the bore over a 12mm h6 shaft (11.989 to 12.000mm) clears it by 0 to 29um, and the "
                    "1.5mm slit is far wider, so the screw closes it to grip",
                    0 <= bore - 11.989 <= 12.018 - 11.989 + 1e-9 and slit > 0.029)
        yield check("clearance hole: ISO 273 medium, 4.5mm for an M4 screw", abs(mmv(clearance(self.screw)) - 4.5) < 1e-6)
        yield check("tapped hole: the tap drill, the screw's diameter less its pitch, 3.3mm for M4 x 0.7 (ISO 261)",
                    abs(d - pitch - 3.3) < 1e-6)
        yield check("thread: 1.5 to 2 times the diameter deep in aluminium (6 to 8mm for M4), from the slit's face, "
                    "inside the ear", 1.5 * d <= thread <= 2 * d and thread <= ear - slit / 2)
        yield check("the screw (M4 x 14): its tip engages the thread's whole depth and stops short of the OD",
                    abs((tip - slit / 2) - thread) < 0.1 and tip < ear)
        yield check("counterbore: round, the head plus 1mm across, its corner at least 1.3 times the 6mm end mill's "
                    "radius and a third of its depth", cb / 2 >= 1.3 * mmv(self.cutter) / 2 and cb / 2 >= cb_depth / 3)
        yield check("the head (low DIN 7984, 2.8mm) sits at or below the surface at the screw's axis",
                    floor + head_h <= ear)
        yield check("3mm or more of aluminium under the counterbore, to the bore", under >= 3)
        yield check("depths: the counterbore under 4 times its width, the clearance hole under 4 times its diameter, "
                    "the tapped hole through the ear under 4 times its diameter (3.3mm)",
                    cb_depth <= 4 * cb and floor - slit / 2 <= 4 * mmv(clearance(self.screw))
                    and ear - slit / 2 <= 4 * (d - pitch))
        yield check("the outside edges are broken 0.2 to 0.5mm (OD 0.5, bore mouths and cut edges 0.3)",
                    0.2 <= mmv(self.bore_edge) <= mmv(self.edge) <= 0.5)
        yield check("grip: the screw's preload (T = K F d: 2.5N m, K 0.2) times steel on aluminium's friction (0.15) "
                    "holds the pulley's 300N push, ignoring the clamp's lever gain", self.MU * preload >= self.PUSH)


__main_part__ = ShaftCollar
