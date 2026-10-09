"""The drive train's printed gears: a single-start worm, the wheel-and-pinion cluster and the rack.

Intake (given by the user: a 30:1 worm drive from a stepper's 5mm D-shaft to a rack-and-pinion slide; assumed: PETG
on a 0.4mm nozzle, module 1.5mm, hand-turned light loads, no torque rating).
Options: (a) a straight-tooth wheel, as for a spur gear: its 8mm face would cut across the worm's 6.1deg helix and
bind; (b) a wheel whose teeth are twisted by the worm's lead angle (a Loft of the kit's gear_sketch turned -1.09deg,
0, +1.09deg): chosen. The pinion is a plain spur gear of the kit; the rack a hand-drawn tooth outline (aicad has no
rack).
Printing: the worm stands on its neck (its D-bore opens on the bed) and the thread's flanks are 20deg off the bed,
the worm's only real overhang (allowed on each turn); the cluster prints wheel-face down; the rack prints flat."""
import math

from aicad import M3, Extrude, Holes, Loft, Part, Sketch, deg, hole, mm, xyz
from aicad.kits import mech
from parts import dims as D
from parts.helix import helix_turns, rib_section

D_SHAFT = 5.0
D_FLAT = 4.5


class Worm(Part):
    """Single-start right-handed worm, axial module 1.5mm, on the motor's D-shaft. Own frame: z along the axis, z = 0
    at the neck's end (the motor side); the thread's section turns +360deg per lead."""

    material = "petg"

    def build(self):
        self.core = Extrude(Sketch.circle(D.WORM_ROOT * mm), D.WORM_LEN * mm)
        z0 = D.THREAD_Y0 - D.WORM_Y0
        helix_turns(self, "thread", lambda: rib_section(D.WORM_ROOT - 0.3, D.WORM_TIP, D.WORM_T_ROOT, D.WORM_T_TIP,
                                                        D.LEAD), D.LEAD, D.THREAD_LEN, per_turn=8, z0=z0)
        for k in range(D.THREAD_TURNS):
            self.allow("potential-overhang", on=getattr(self, f"thread_{k}"),
                       reason="a 20deg pressure-angle thread's flank is 20deg off the bed: printed standing it is "
                              "the worm's one overhang (an ordinary printed screw does the same)")
        bore_d = D_SHAFT + 0.25
        self.bore = Extrude(Sketch.d_shape(bore_d * mm, (D_FLAT + 0.25) * mm).on(self.core.start), 19.0 * mm, cut=True)
        self.allow("potential-overhang", on=self.bore,
                   reason="the D-bore's blind end is a 5.4mm flat roof, a bridge under the 10mm limit")




class Cluster(Part):
    """The worm wheel (30 teeth, module 1.5mm, teeth twisted by the worm's lead angle) and, above a hub, the 24-tooth
    pinion, one piece turning on an 8mm steel axle. Own frame: z along the axle, z = 0 the wheel's bed face, wheel
    tooth 0 on +x. The pinion is turned DELTA about the axle so that, with the wheel at its meshing phase, the pinion
    has a space on +y where the rack's tooth enters."""

    material = "petg"
    DELTA = 1.5  # degrees: see dims (hand: 7.5deg pinion phase when the wheel is at 6deg)

    def build(self):
        twist = math.degrees(D.WHEEL_W * math.tan(D.LEAD_ANGLE) / D.WHEEL_R)  # 2.18deg end to end (hand)
        w = D.WHEEL_W
        self.wheel = Loft([
            mech.gear_sketch(D.WHEEL).at(0 * mm, 0 * mm, 0 * mm, turn=-twist / 2 * deg),
            mech.gear_sketch(D.WHEEL).at(0 * mm, 0 * mm, w / 2 * mm),
            mech.gear_sketch(D.WHEEL).at(0 * mm, 0 * mm, w * mm, turn=twist / 2 * deg)])
        hub_h = D.PINION_Z0 - D.WHEEL_Z1
        r_top = D.PINION.root_d.value / 2 - 0.1  # the cone widens at 45deg to just under the pinion's root circle: the
        # rack's teeth run over the hub's top, so it stops short of their tips (y = 16.5) and the teeth overhang it
        self.hub = Loft([Sketch.circle((r_top - hub_h) * mm).at(0 * mm, 0 * mm, w * mm),
                         Sketch.circle(r_top * mm).at(0 * mm, 0 * mm, (w + hub_h) * mm)])
        self.pinion = Extrude(mech.gear_sketch(D.PINION).at(0 * mm, 0 * mm, (w + hub_h) * mm, turn=self.DELTA * deg),
                              D.PINION_W * mm)
        self.bore = Holes(hole.bore(D.AXLE_D * mm, fit="slide")).through(self.wheel.start)
        self.allow("potential-overhang", on=self.pinion,
                   reason="the pinion's teeth stand 3.4mm over a hub that stops at their root (the rack runs over the "
                          "hub, so it cannot reach the tips): the first layers of the teeth sag a little; the cone "
                          "under the root circle is 45deg")




class Rack(Part):
    """The rack: a 10 x 10mm bar with module 1.5mm teeth on its -y face, screwed on the carriage's top by its front
    16mm. Own frame = the assembly's, shifted: x = 0 at the bar's front end (which sits at RACK_X0 at slide = 0),
    y as in the assembly, z = 0 the bed face; teeth point -y."""

    material = "petg"

    def build(self):
        pitch = D.PITCH
        t_d = pitch / 2 - D.BACKLASH  # tooth thickness on the datum line (hand: as the worm's thread at its pitch line)
        h_tip = t_d / 2 - 1.0 * D.M * math.tan(D.ALPHA)
        h_root = t_d / 2 + 1.25 * D.M * math.tan(D.ALPHA)
        p = Sketch.path(start=(0 * mm, D.RACK_ROOT_Y * mm))
        for k in range(D.RACK_K_FIRST, D.RACK_K_LAST + 1):
            xc = D.U_C0 + k * pitch
            p = p.line_to(((xc - h_root) * mm, D.RACK_ROOT_Y * mm))
            p = p.line_to(((xc - h_tip) * mm, D.RACK_TIP_Y * mm))
            p = p.line_to(((xc + h_tip) * mm, D.RACK_TIP_Y * mm))
            p = p.line_to(((xc + h_root) * mm, D.RACK_ROOT_Y * mm))
        p = p.line_to((D.RACK_LEN * mm, D.RACK_ROOT_Y * mm))
        p = p.line_to((D.RACK_LEN * mm, D.RACK_BACK_Y * mm))
        p = p.line_to((0 * mm, D.RACK_BACK_Y * mm))
        self.bar = Extrude(p.close(), D.PINION_W * mm)
        ys = D.RACK_ROOT_Y + D.RACK_BAR_T + (D.RACK_BAR_T - 6.0) / 2
        self.screws = Holes(hole.clearance(M3, seat="counterbore"),
                            at=[xyz(x=4 * mm, y=(D.RACK_ROOT_Y + 5) * mm), xyz(x=12 * mm, y=(D.RACK_ROOT_Y + 5) * mm)]
                            ).through(self.bar.end)


__main_part__ = Rack
