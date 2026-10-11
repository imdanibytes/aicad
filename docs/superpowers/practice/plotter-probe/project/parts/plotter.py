"""A 3D-printed 2-axis pen plotter for an A4 sheet (PETG, 0.4mm nozzle, 220 x 220 x 250mm bed), two NEMA 17 on GT2 belts.

Intake (given unless marked assumed)
  purpose     draw on A4 paper; drawing area at least 200 x 280mm (given); built here as 210 x 290mm, the pen's travel (x, y).
  fabrication FDM in PETG, 0.4mm nozzle, 220 x 220 x 250mm bed (given), so no printed piece is over 220mm: the frame's crossbars
              are halves with a lap joint, the Y rods are bought-in; a desk machine on rubber feet (given).
  motion      two NEMA 17, GT2 belts, 20-tooth pulleys (given); 8mm rods + LM8UU chosen for the guides (see Options).
  pen         8 to 12mm across (given); lifted 3 to 5mm off the paper by an SG90 micro servo (given).
  electronics a 60 x 55mm controller board under a printed cover (given); its hole pattern and parts height assumed.
  access      every screw reachable with a screwdriver or hex key once assembled (given): aicad reach() on every screw.
  speed, accel 200mm/s and 2m/s2 assumed (a modest pen plotter), 1/16 microstepping assumed.

World axes: x across (+x right), y front to back (the paper's long side), z up from the desk; the pen tip at z = 0.
  Y axis   the gantry (two end blocks, two X rods, the pen carriage, X motor and idler) moves along y on two 8mm rods at
           x = +-156mm, z = 28mm, 408mm long, one pressed into the front-left tower (fixed), the others in slide bores (floating).
  X axis   the pen carriage rides two 8mm rods 304mm long at z = 60mm, y = +-20mm from the gantry's middle, on four LM8UU.
  Belts    GT2 closed loops, 6mm: X 800mm (motor on the left block's plate, idler on the right block's), Y 856mm (motor on the
           front-right tower's plate, idler on the rear-right tower's). Each idler is two F623 on an M3 bolt hanging from a plate
           with a slot; an M3 insert slider on the plate holds the bolt, an M4 pull screw through the plate's lug slides it.
  Pen lift an SG90 in a pod on the carriage, its horn lifting the collar of a sleeve (the pen's holder) 4.3mm.
  Frame    four printed corners (a tower for a rod's end and half a crossbar each; two lap joints with two M4 each), eight
           bumper feet, and the controller tray bolted across the rear lap joint.

Options (compared with aicad compare: out/compare-guides, out/compare-kinematics; the options/ sketches are not designs)
  guides      rods + LM8UU (chosen) or MGN12 rails. options/y_rods.py vs options/y_rails.py, the Y axis only, same 312mm spacing:
              579g and 8 parts (rods, 4 LM8UU, 2 printed blocks) against 740g and 6 parts (2 rails, 2 carriages, 2 plate sketches
              that still need their screw holes and a stiff mount): the rods weigh 160g less, cost a fraction (aicad has no
              prices: assumed), and one fixed rod with the other floating takes up the parallelism error without a precise
              rail bed (guide-rods). Rails would be stiffer and smoother; at a 1.1kg gantry and 2m/s2 they are not needed.
  kinematics  moving gantry (chosen) or moving bed. options/moving_bed.py (a sketch of rods, towers, a 230 x 310mm bed and a
              fixed portal): 338 x 672mm against the plotter's 434 x 534mm, and the bed alone is 230 x 310 > 220mm: it would
              need to be tiled and joined, and the paper rides a moving plate (543g as a 6mm PETG sheet in the sketch). The
              moving gantry keeps the paper still on the desk and the machine 138mm shorter, but moves 1.13kg: the torque
              check below shows the NEMA 17 (assumed 0.4N*m) has about 28x the torque needed at 2m/s2.

Bill of materials (bought-in; sizes in hw.py, each with its source; the screws are listed, not modelled as bodies)
  2 NEMA 17 40mm (aicad.parts.Nema, MOONS/Trinamic), 2 GT2 20T 5mm-bore pulleys (memory), 2 closed GT2 belts 6mm, 800 and 856mm
  (assumed lengths), 4 F623 flanged bearings + 2 M3x30 + 2 8mm spacers + washers (idlers), 8 LM8UU, 4 8mm rods (2 x 408mm, 2 x
  304mm), 1 SG90 + horn + 2 M2x8 (memory), 1 pen 8-12mm, 1 controller 60 x 55mm (given) + 4 M3x8, 10 rubber bumpers 16 x 5mm
  (assumed); screws: 4 M4x20 (lap joints), 16 M4 countersunk 14-16mm (the four plates), 8 M3 countersunk 12mm (motors), 4 M3x12
  (belt clamps), 2 M4x18 (pull screws), 2 M4x14 (tray), 4 M3 countersunk 10mm (cover), 2 M3x10 grub screws (pen clamp);
  heat-set inserts: 20 M4 (plates 16, tray 2, slider pulls 2), 14 M3 (belt clamps 4, slider bolts 2, standoffs 4, cover posts 4).

building-mechanisms
  bought-in       rods, LM8UU, F623, NEMA 17 are aicad.parts parts; the GT2 pulleys, belts, SG90 and horn, board, pen and feet are
                  hw.py parts with their sizes labelled memory/assumed (aicad has none); a typical value is labelled in each.
  guide-rods      Y: the left rod pressed at the front (fixed), its rear end and the right rod in slide bores (floating). X: the
                  front rod pressed in the left block, its right end and the back rod in slide bores.
  bearing-retention every LM8UU in a hole.bore(LM8UU, fit="press", shoulder=True) pocket from each end, a lip between (gantry blocks
                  and carriage); the under-seat checks pass; the bed-side pocket's lip ring is allowed on that feature alone.
  lead-screw      not applicable (belts).
  motor-mount     both plates follow nema_motor (self.follows); M3 countersunk screws through the plate into the motor's 4.5mm
                  threads pass screw_fits; PETG.
  stroke          mech.turns over the whole travel: Y 0..290mm (the gantry carries its blocks, bearings, X rods, carriage, sleeve, pen,
                  servo, plates, motor, idler and clamps), X -105..105mm (carriage with its bearings, sleeve, pen, servo, clamp), the
                  sleeve's 120mm lift-out and the cover's 60mm lift; also built at the corners (-o x=+-105mm, y=290mm).
  reach           every screw has reach(), with at=yslide.to(0) or xslide.to(0) where the gantry or the carriage must be at the
                  front or the middle; the board's four screws with the cover lifted off (cover.to(60mm)).
  nut-traps       the lap joints' M4 nut traps open at the lap interface and print flat; screw_fits into them.
  load-path       not applicable (no flange nut, no lead screw).
designing-an-object
  pieces          one Part per physical piece (printed in PETG, bought-in with process none); an Assembly places them.
  loads           ports with load= where something carries: the corners' undersides (feet push up), the block and tower tops (the
                  plates and their motors push down); the board's underside rests on the standoffs.
  measured        see REPORT.md (aicad measure of travel, pen lift 4.3mm by distance(), the bore, masses).
designing-for-fdm
  orientation     each part's class says how it prints (print_direction) and why: the frame's corners and the plates flat on their
                  undersides; the gantry blocks standing on their front face (both bearing pockets upright); the pen carriage on its
                  pod end (x up: its four pockets and the pod's servo pocket open upward); the sleeve and the cover upside down
                  (their collar and roof on the bed); the sliders upside down (their insert holes open upward).
  overhangs       none except the bearing pockets' 1.7mm lip rings (allowed on those features alone); no bridge over 10mm.
  bed-chamfer     not modelled: the bed faces are flat faces that mate (the corners' undersides take rubber feet, the plates sit on
                  tops) or the slicer's elephant-foot compensation (assumed) is used.
  corners         inside corners on the load path (tower to crossbar, the lugs, the pods) are not filleted: a stuck point.
working-to-a-standard / nema_motor: the plates use nema_motor.face(17) for the pilot (22mm), the screw square (31mm) and M3.
housing-electronics: the board is its own part (process none, fr4), jointed to the tray's standoff inserts (joint(tray.board,
  board.mount, turn=0)); a vent grid of six 2mm slots in the roof; two 20mm cable holes in the sides; no connector is declared
  (the board's connectors are not given).
Departures from a convention: the pen sleeve guides itself in a printed bore (no linear bearing: 0.2mm a side, a stroke of 4.3mm);
the Y drive is one-sided (one belt, on the right); the belt clamps press the belt flat against a face (teeth not modelled).
"""
import math

from aicad import (M2, M3, M3_FLAT, M4, M4_FLAT, Angle, Assembly, Datum, Length, Pose, check, deg, gap, mm,
                   joint, no_interference, reach, screw_fits, xyz)
from aicad.kits import mech
from aicad.parts import BallBearing, LinearBearing, Nema, Rod
from hw import (PULLEY_PD, BeltRun, ControllerBoard, Gt2Pulley, Pen, RubberFoot, Screw, ServoHorn, Sg90, Spacer)
from layout import *
from parts.belt_clamp import BeltClamp
from parts.controller import ControllerCover, ControllerTray
from parts.corner import CornerFL, CornerFR, CornerRL, CornerRR
from parts.gantry_block import GantryBlockL, GantryBlockR
from parts.pen_carriage import PenCarriage
from parts.pen_sleeve import PenSleeve
from parts.plates import IDLER_T, LUG_GAP, SLIDER_BOLT_X, IdlerSlider, XIdlerPlate, XMotorPlate, YIdlerPlate, YMotorPlate


class Plotter(Assembly):
    x: Length = 0 * mm       # the pen's x (the pen carriage), -105..105
    y: Length = 0 * mm       # the pen's y (the gantry), 0..290
    lift: Length = 0 * mm    # the pen sleeve's rise (0 down, 4.4mm up)
    horn: Angle = -25 * deg  # the servo horn: -25 down, +5.5 up
    tx: Length = 0 * mm      # the X idler's slide along its slot (belt tension), -6..6
    ty: Length = 0 * mm      # the Y idler's slide
    cover_z: Length = 0.1 * mm  # the controller cover: 0.1mm clear of the tray and posts when on, lifted off to 60mm

    def build(self):
        # ---- the frame: four corners, rubber feet under them
        self.fl, self.fr, self.rl, self.rr = CornerFL(), CornerFR(), CornerRL(), CornerRR()
        yf, yr = Y_F_IN - TOWER_D / 2, Y_R_IN + TOWER_D / 2   # the towers' middles (the feet's)
        ym = Y_MOTOR_Y
        feet = [Pose(sx * RY, y, 0 * mm) for sx in (-1, 1) for y in (yf, yr)]
        feet += [Pose(sx * 75 * mm, y, 0 * mm) for sx in (-1, 1) for y in (yf, yr)]
        feet += [Pose(sx * 38 * mm, CTRL_Y0 + CTRL_D - 8 * mm, 0 * mm) for sx in (-1, 1)]
        self.feet = RubberFoot().at_each(feet)
        # ---- Y guides
        y0 = Y_F_IN - SEAT + 2 * mm
        self.yrod_fl = Datum.frame(at=(-RY, y0, ZY), normal="+y")
        self.yrod_fr = Datum.frame(at=(RY, y0, ZY), normal="+y")
        self.yrod_l = Rod(8 * mm, length=YROD_LEN).on(self.yrod_fl)
        self.yrod_r = Rod(8 * mm, length=YROD_LEN).on(self.yrod_fr)
        self.blk_l = GantryBlockL().at(0 * mm, self.y, 0 * mm)
        self.blk_r = GantryBlockR().at(0 * mm, self.y, 0 * mm)
        self.gf_front = Datum.frame(at=(0 * mm, self.y - 28 * mm, 0 * mm), normal="+y")
        self.gf_back = Datum.frame(at=(0 * mm, self.y + 4 * mm, 0 * mm), normal="+y")
        pts = [xyz(x=-RY, z=ZY), xyz(x=RY, z=ZY)]
        self.ybear_front = LinearBearing("LM8UU").on(self.gf_front).at_each(pts)
        self.ybear_back = LinearBearing("LM8UU").on(self.gf_back).at_each(pts)
        # ---- X guides on the gantry
        xs = -(BLK_IN + XROD_SEAT) + 1 * mm
        self.xrod_ff = Datum.frame(at=(xs, self.y - XR_DY, ZX), normal="+x")
        self.xrod_fb = Datum.frame(at=(xs, self.y + XR_DY, ZX), normal="+x")
        self.xrod_f = Rod(8 * mm, length=XROD_LEN - 2 * mm).on(self.xrod_ff)
        self.xrod_b = Rod(8 * mm, length=XROD_LEN - 2 * mm).on(self.xrod_fb)
        # ---- the pen carriage and what it carries
        self.car = PenCarriage().at(self.x, self.y, 0 * mm)
        self.xf_a = Datum.frame(at=(self.x - 34 * mm, self.y, ZX), normal="+x")
        self.xf_b = Datum.frame(at=(self.x + 2 * mm, self.y, ZX), normal="+x")
        xp = [xyz(y=self.y - XR_DY, z=ZX), xyz(y=self.y + XR_DY, z=ZX)]
        self.xbear_a = LinearBearing("LM8UU").on(self.xf_a).at_each(xp)
        self.xbear_b = LinearBearing("LM8UU").on(self.xf_b).at_each(xp)
        self.sleeve = PenSleeve().at(self.x, self.y, self.lift)
        self.pen = Pen().at(self.x, self.y, self.lift)
        # the servo: flange against the pod's +x face, body lower part in the pocket (toward -x), shaft toward +x, the
        # shaft at y = SERVO_Y; its local x runs toward -y after the half turn, so the shaft side faces the sleeve
        self.servo_frame = Datum.frame(at=(self.x + POD_XF - 16 * mm, self.y + SERVO_Y + 5.5 * mm, SERVO_Z), normal="+x",
                                       turn=180 * deg)
        self.servo = Sg90().on(self.servo_frame)
        self.horn_frame = Datum.frame(at=(self.x + POD_XF - 16 * mm + 26.9 * mm, self.y + SERVO_Y, SERVO_Z), normal="+x",
                                      turn=180 * deg - self.horn)
        self.servo_horn = ServoHorn().on(self.horn_frame)
        # ---- the X belt drive: the left plate carries the motor (above it) and its pulley (below), the right plate
        # the idler (a hanging stack of two F623 on an M3 bolt, 8mm spacer up to the plate, a slider on the plate)
        yb = self.y + X_BELT_Y
        self.xplate_l = XMotorPlate().at(0 * mm, self.y, 0 * mm)
        self.xplate_r = XIdlerPlate().at(0 * mm, self.y, 0 * mm)
        self.xm_frame = Datum.frame(at=(-X_PULLEY_X, yb, X_PLATE_Z + PLATE_T), normal="-z")
        self.xmotor = Nema(17, length=40 * mm).on(self.xm_frame)
        self.xp_frame = Datum.frame(at=(-X_PULLEY_X, yb, X_PLATE_Z - 1 * mm), normal="-z")
        self.xpulley = Gt2Pulley().on(self.xp_frame)
        xi = X_PULLEY_X + self.tx
        self.xi_a = Datum.frame(at=(xi, yb, X_PLATE_Z - 17 * mm), normal="+z")
        self.xi_b = Datum.frame(at=(xi, yb, X_PLATE_Z - 8 * mm), normal="-z")
        self.xidler_a = BallBearing("F623").on(self.xi_a)
        self.xidler_b = BallBearing("F623").on(self.xi_b)
        self.xidler_bolt = Screw(d=3 * mm, length=30 * mm).at(xi, yb, X_PLATE_Z - 18 * mm)
        self.xidler_spacer = Spacer(length=8 * mm).at(xi, yb, X_PLATE_Z - 8 * mm)
        self.xslider = IdlerSlider().at(xi + SLIDER_BOLT_X, yb, X_PLATE_Z + IDLER_T)
        self.xrun_near = BeltRun(length=2 * (X_PULLEY_X - 3 * mm)).at(0 * mm, self.y + X_BELT_YN, X_BELT_Z - 3 * mm)
        self.xrun_far = BeltRun(length=2 * (X_PULLEY_X - 3 * mm)).at(0 * mm, self.y + X_BELT_YN + 2 * RUN, X_BELT_Z - 3 * mm)
        self.xclamp_frame = Datum.frame(at=(self.x, self.y + CAR_Y1 + 0.9 * mm + BELT_T / 2 + 0.1 * mm, X_BELT_Z), normal="+y")
        self.xclamp = BeltClamp().on(self.xclamp_frame)
        # ---- the Y belt drive: the motor on the front-right tower's plate, the idler on the rear-right tower's
        self.yplate_f = YMotorPlate()
        self.yplate_r = YIdlerPlate()
        self.ym_frame = Datum.frame(at=(Y_BELT_X, ym, TOWER_Z1 + PLATE_T), normal="-z")
        self.ymotor = Nema(17, length=40 * mm).on(self.ym_frame)
        self.yp_frame = Datum.frame(at=(Y_BELT_X, ym, TOWER_Z1 - 1 * mm), normal="-z")
        self.ypulley = Gt2Pulley().on(self.yp_frame)
        yi = yr - 4 * mm + self.ty
        self.yi_a = Datum.frame(at=(Y_BELT_X, yi, TOWER_Z1 - 17 * mm), normal="+z")
        self.yi_b = Datum.frame(at=(Y_BELT_X, yi, TOWER_Z1 - 8 * mm), normal="-z")
        self.yidler_a = BallBearing("F623").on(self.yi_a)
        self.yidler_b = BallBearing("F623").on(self.yi_b)
        self.yidler_bolt = Screw(d=3 * mm, length=30 * mm).at(Y_BELT_X, yi, TOWER_Z1 - 18 * mm)
        self.yidler_spacer = Spacer(length=8 * mm).at(Y_BELT_X, yi, TOWER_Z1 - 8 * mm)
        self.yslider = IdlerSlider().at(Y_BELT_X, yi + SLIDER_BOLT_X, TOWER_Z1 + IDLER_T, turn=90 * deg)
        run_len = (yi - ym) - 6 * mm
        run_y = (yi + ym) / 2
        self.yrun_near = BeltRun(length=run_len).at(Y_BELT_X - RUN + 0.05 * mm, run_y, Y_BELT_Z - 3 * mm, turn=90 * deg)
        self.yrun_far = BeltRun(length=run_len).at(Y_BELT_X + RUN, run_y, Y_BELT_Z - 3 * mm, turn=90 * deg)
        self.yclamp_frame = Datum.frame(at=(Y_POST_X1 + BELT_T + 0.1 * mm, self.y, Y_BELT_Z), normal="+x")
        self.yclamp = BeltClamp().on(self.yclamp_frame)
        # ---- the controller behind the rear crossbar
        self.tray = ControllerTray()
        self.cover = ControllerCover().at(0 * mm, 0 * mm, self.cover_z)
        self.board = ControllerBoard()
        joint(self.tray.board, self.board.mount, turn=0 * deg)   # the 53 x 48mm pattern fits at 0 or 180deg: say which

    def checks(self):
        yslide = mech.Slide(self.blk_r, along="+y", range=(0 * mm, Y_TRAVEL), at=self.y,
                           carried=[self.blk_l, self.ybear_front, self.ybear_back, self.xrod_f, self.xrod_b, self.car,
                                    self.xbear_a, self.xbear_b, self.sleeve, self.pen, self.servo, self.servo_horn,
                                    self.xplate_l, self.xplate_r, self.xmotor, self.xpulley, self.xidler_a, self.xidler_b,
                                    self.xidler_bolt, self.xidler_spacer, self.xslider, self.xrun_near, self.xrun_far,
                                    self.xclamp, self.yclamp],
                           rides=[self.yrod_l, self.yrod_r])
        yield mech.turns(self, yslide)
        xslide = mech.Slide(self.car, along="+x", range=(-X_TRAVEL / 2, X_TRAVEL / 2), at=self.x,
                            carried=[self.xbear_a, self.xbear_b, self.sleeve, self.pen, self.servo, self.servo_horn, self.xclamp],
                            rides=[self.xrod_f, self.xrod_b])
        yield mech.turns(self, xslide)
        # the sleeve lifts out of its bore: its full 120mm, the pen with it (also the pose that clears the pen from the
        # servo's rear tab screw)
        lift = mech.Slide(self.sleeve, along="+z", range=(0 * mm, 120 * mm), at=self.lift, carried=[self.pen])
        yield mech.turns(self, lift)
        # ---- every screw the build puts in a hole
        yield screw_fits(M4, 20 * mm, through=self.fr.lap_screws, into=self.fl.lap_traps)
        yield screw_fits(M4, 20 * mm, through=self.rr.lap_screws, into=self.rl.lap_traps)
        yield screw_fits(M3_FLAT, 12 * mm, through=self.xplate_l.motor_screws, into=self.xmotor.screw_holes)
        yield screw_fits(M3_FLAT, 12 * mm, through=self.yplate_f.motor_screws, into=self.ymotor.screw_holes)
        yield screw_fits(M4_FLAT, 16 * mm, through=self.xplate_l.fix_screws, into=self.blk_l.plate_inserts)
        yield screw_fits(M4_FLAT, 14 * mm, through=self.xplate_r.fix_screws, into=self.blk_r.plate_inserts)
        yield screw_fits(M4_FLAT, 16 * mm, through=self.yplate_f.fix_screws, into=self.fr.plate_inserts)
        yield screw_fits(M4_FLAT, 14 * mm, through=self.yplate_r.fix_screws, into=self.rr.plate_inserts)
        yield screw_fits(M3, 12 * mm, through=self.xclamp.screws, into=self.car.belt_inserts)
        yield screw_fits(M3, 12 * mm, through=self.yclamp.screws, into=self.blk_r.belt_inserts)
        yield screw_fits(M2, 8 * mm, through=self.servo.tab_holes, into=self.car.servo_pilots)
        yield screw_fits(M4, 18 * mm, through=self.xplate_r.pull, into=self.xslider.pull)
        yield screw_fits(M4, 18 * mm, through=self.yplate_r.pull, into=self.yslider.pull)
        yield screw_fits(M3, 8 * mm, through=self.board.mounting, into=self.tray.standoff_inserts)
        yield screw_fits(M3_FLAT, 10 * mm, through=self.cover.screws, into=self.tray.post_inserts)
        yield screw_fits(M4, 14 * mm, through=self.tray.bar_screw_l, into=self.rl.tray_inserts)
        yield screw_fits(M4, 14 * mm, through=self.tray.bar_screw_r, into=self.rr.tray_inserts)

        # ---- every screw reachable once assembled (the gantry at the front, the pen carriage at the middle)
        yield reach(self.fr.lap_screws)
        yield reach(self.rr.lap_screws, at=yslide.to(0 * mm))
        yield reach(self.xplate_l.motor_screws, at=yslide.to(0 * mm))
        yield reach(self.yplate_f.motor_screws)
        yield reach(self.xplate_l.fix_screws)
        yield reach(self.xplate_r.fix_screws)
        yield reach(self.yplate_f.fix_screws)
        yield reach(self.yplate_r.fix_screws, at=yslide.to(0 * mm))
        yield reach(self.xclamp.screws, at=yslide.to(0 * mm))
        yield reach(self.yclamp.screws)
        yield reach(self.servo.tab_holes, at=xslide.to(0 * mm))
        yield reach(self.xplate_r.pull)
        yield reach(self.yplate_r.pull)
        # the cover comes off straight up (its four M3 are reachable above); the board's own screws are under it
        cover = mech.Slide(self.cover, along="+z", range=(0.1 * mm, 60 * mm), at=self.cover_z)
        yield mech.turns(self, cover)
        yield reach(self.board.mounting, at=cover.to(60 * mm))
        yield reach(self.cover.screws)
        yield reach(self.tray.bar_screw_l)
        yield reach(self.tray.bar_screw_r)


        # ---- the fits that are press or slide: nothing overlaps, the sleeve and the horn clear
        for a, b in [(self.car, self.sleeve), (self.car, self.servo), (self.car, self.xbear_a[0]), (self.car, self.xbear_b[1]),
                     (self.blk_r, self.ybear_front[1]), (self.blk_l, self.ybear_back[0]),
                     (self.xplate_l, self.xmotor), (self.xplate_l, self.xpulley), (self.yplate_f, self.ymotor),
                     (self.yplate_f, self.ypulley), (self.xplate_r, self.xslider), (self.yplate_r, self.yslider),
                     (self.tray, self.board), (self.cover, self.board), (self.cover, self.tray), (self.sleeve, self.pen),
                     (self.sleeve, self.servo_horn), (self.car, self.servo_horn)]:
            yield no_interference(a, b)
        yield gap(self.sleeve.tube_wall, self.car.sleeve_wall, at_least=0.1 * mm, name="the pen sleeve slides in its bore: clearance")
        yield reach([self.sleeve.grub_x, self.sleeve.grub_y])
        # the board under its cover: from the layout's numbers (the cavity's inner faces against the board and its parts)
        roof = COVER_Z1 - COVER_ROOF
        board_top = FOOT_H + TRAY_T + STANDOFF_H + BOARD_T + 14 * mm
        side_x = (CTRL_W - 2 * COVER_WALL) / 2 - 30 * mm
        side_y = (CTRL_D - 0.4 * mm - 2 * COVER_WALL) / 2 - 27.5 * mm
        room = min(roof - board_top, side_x, side_y)
        yield check("the board keeps 0.5mm or more from the cover's inner faces (roof, sides)", room >= 0.5 * mm,
                    measured=f"{room / mm:.1f}mm", expected=">= 0.5mm")
        # ---- numbers aicad cannot read off the model: each from its source, the masses from `aicad measure mass()`
        # at this build (a check() cannot read a mass: a stuck point)
        g = 1.0
        gantry_g = 1128 * g          # blocks 198, Y bearings 60, X rods 240, carriage 131, X bearings 60, sleeve 18, pen 13,
                                     # servo 7, X plates 93, X motor 280, pulley 6, idler 13, belts 7, clamps 5
        carriage_g = 230 * g         # carriage 131, X bearings 60, sleeve 18, pen 13, servo 7, clamp 2, share of belt
        a_max = 2000.0               # mm/s^2, a modest pen-plotter acceleration (assumed)
        r_pulley = PULLEY_PD / mm / 2   # mm
        t_y = gantry_g / 1000 * a_max / 1000 * r_pulley / 1000     # N*m = kg * m/s^2 * m
        t_x = carriage_g / 1000 * a_max / 1000 * r_pulley / 1000
        t_motor = 0.4                # N*m holding torque of a typical NEMA 17 (assumed: a 17HS4401-class datasheet, not looked up)
        yield check("Y motor torque for 2m/s2 on 1.13kg is under a quarter of a NEMA 17's typical holding torque (0.4N*m, assumed)",
                    t_y < t_motor / 4, measured=f"{t_y * 1000:.1f} mN*m", expected=f"< {t_motor / 4 * 1000:.0f} mN*m")
        yield check("X motor torque for 2m/s2 on the 230g carriage is under a quarter of the typical holding torque",
                    t_x < t_motor / 4, measured=f"{t_x * 1000:.1f} mN*m", expected=f"< {t_motor / 4 * 1000:.0f} mN*m")
        # belts: the loop's length at the idler's slot middle, and the range the slider spans
        cd_x = 2 * X_PULLEY_X / mm
        cd_y = (Y_R_IN + TOWER_D / 2 - 4 * mm - Y_MOTOR_Y) / mm
        slot = 4.0                   # the slider's travel either side of the slot's middle, mm
        for name, cd in (("X", cd_x), ("Y", cd_y)):
            loop = 2 * cd + math.pi * PULLEY_PD / mm
            off = abs(loop - 2 * round(loop / 2))
            yield check(f"{name} belt: the loop at the slot's middle ({loop:.1f}mm = 2 x {cd:.0f}mm + pi x {PULLEY_PD / mm:.2f}mm) is a stock length "
                        f"(2mm steps: assumed) to 0.5mm; the slider's slot spans {loop - 2 * slot:.0f} to {loop + 2 * slot:.0f}mm",
                        off < 0.5, measured=f"{off:.2f}mm off a multiple of 2mm", expected="< 0.5mm")
        # the pull screw's travel: M4x18 engages 7.5mm at the nominal gap (insert 9.1 deep, aicad wants >= 7.1)
        lug_gap = LUG_GAP / mm
        travel = min(lug_gap, 9.1 - (18 - 8 - lug_gap))   # mm the slider can move toward the lug before it touches or the screw bottoms out
        yield check("belt tensioning: the pull screw moves the idler 1.6mm or more toward the lug (3mm of belt), the slot allows 4",
                    1.5 <= travel <= slot, measured=f"{travel:.1f}mm", expected="1.5 to 4mm")
        # rods: simply supported, one load at mid span, E = 200 GPa (steel, typical), I = pi d^4 / 64
        e_mpa, i_mm4 = 200000.0, math.pi * 8 ** 4 / 64
        span_y = (Y_R_IN - Y_F_IN) / mm
        defl_y = (gantry_g / 1000 * 9.81 / 2) * span_y ** 3 / (48 * e_mpa * i_mm4)
        span_x = 2 * BLK_IN / mm
        defl_x = (carriage_g / 1000 * 9.81 / 2) * span_x ** 3 / (48 * e_mpa * i_mm4)
        yield check("Y rods: sag at mid span under the gantry's weight is under 0.2mm", defl_y < 0.2, measured=f"{defl_y:.3f}mm", expected="< 0.2mm")
        yield check("X rods: sag at mid span under the carriage's weight is under 0.05mm", defl_x < 0.05, measured=f"{defl_x:.3f}mm", expected="< 0.05mm")
        # the one-sided Y belt: its force on the gantry makes a yaw couple the two blocks' bearings must carry
        f_belt = gantry_g / 1000 * a_max / 1000
        arm = (Y_BELT_X / mm) - 0.0   # mm from the machine's middle line to the belt, an upper bound on the arm to the centre of mass
        yaw = f_belt * arm / 1000     # N*m
        side = yaw / (2 * RY / mm / 1000)  # N at each block, the rods 2*RY apart
        yield check("one-sided Y belt: the yaw couple's side force at each block under 3N (an LM8UU pair is rated for hundreds)",
                    side < 3, measured=f"{side:.2f}N (couple {yaw * 1000:.0f} mN*m)", expected="< 3N")
        # the pen: holder range and lift
        up = 5.5 * math.pi / 180
        lift = (SERVO_Z / mm) + (HORN_ARM / mm) * math.sin(up) + 2.1 * math.cos(up) - (COLLAR_Z0 / mm)
        yield check("pen lift: the horn's arm tip (12mm arm, 4.2mm wide) at +5.5deg lifts the collar 3 to 5mm", 3 <= lift <= 5,
                    measured=f"{lift:.2f}mm (aicad measure at lift=4.3mm: gap 0.06mm)", expected="3 to 5mm")
        pen_min, pen_max, bore = 8.0, 12.0, 12.4
        reach_in = 10 - (13 - pen_min / 2)   # an M3x10 through the 13mm-radius ring: how far its tip passes the 8mm pen's surface
        yield check("pen holder: a 12.4mm bore takes pens up to 12mm; the M3x10 clamp screws still touch an 8mm pen", pen_max <= bore and reach_in >= 0,
                    measured=f"bore {bore}mm, screw tip {reach_in:.1f}mm past an 8mm pen's surface", expected="bore >= 12mm, tip >= 0")
        yield check("drawing area: the pen travels 210 x 290mm (needs 200 x 280), set by the rods' length and the stops",
                    X_TRAVEL >= 200 * mm and Y_TRAVEL >= 280 * mm, measured=f"{X_TRAVEL / mm:.0f} x {Y_TRAVEL / mm:.0f}mm", expected=">= 200 x 280mm")



__main_part__ = Plotter