"""A desktop CNC router, R1's showcase: one ball-screw axis (lib/stage.py's `Stage`) built once and placed three
times. A moving table on Y under a fixed gantry, X on the gantry's beam, Z on X's plate (Z nested in X: X exports
Z's travel, cutter and spindle). The plates are machined 6061 (`process = "cnc"`); every drive part is bought from
`aicad.parts`: MGN12 rails and MGN12H carriages, SFU1204 ball screws on a BK10 (fixed, at the motor) and a BF10,
Misumi 25mm slit couplers, NEMA 23 motors (StepperOnline 23HS22-2804S) on 48V drivers, a 52mm 500W DC spindle with
its ERM11 collet and a Carbide 3D #201 (1/4in, three flutes), an MDF spoilboard, an igus series 08 drag chain on X,
five Newport rated feet. W1: its seven cables, declared and cut to length: Z's motor and the spindle through X's chain,
X's and Y's motors along the frame, all to the controller's board. W2: held by nine catalogue clips with their mounts
cut (eight HT_MB4A screwed into tapped M3, one adhesive HT_MB3A), the chain cables sharing three of them as a bundle,
no still span over its 250mm (two placed by span's proposals: the docstring's Layout).

    aicad build parts/router.py                    about a minute cold, a second cached (lib/stage.py builds one axis)
    aicad build parts/router.py -o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm      the axes moved (±150, ±150, ±40)
    aicad export parts/router.py --format cables   the cut list and the harness (out/cables/router.cuts.tsv)

Intake. Given (R1 spec §5, after the router probe): 300 x 300 x 80mm of travel, a moving table, 6061 plates, MGN12H,
SFU1204 on BK10/BF10, NEMA 23 at 48V, a 52mm ER spindle with a catalogue cutter, a spoilboard, a drag chain on X,
rated feet; wood, MDF and plastics. Stated (nothing published decides them): the spindle's nose, 45mm from its clamp
band to its collet nut's face (`NOSE`: no maker publishes it, measure yours); the cut, 30N (below); Z's
counterbalance, 35N; rapids of 100mm/s at 1000mm/s² on X and Y, 20mm/s at 500mm/s² on Z. Assumed: the controller's
100 x 75mm board (the MKS DLC32's holes, kept). W1, the cables (spec §8): each motor's stock 300mm lead (LEAD_23HS22)
to a JST_XH junction by it, a chainflex cable from there; the spindle's own cable, CF10_4G15C (the research's VFD
spindle cable: running a 48V DC spindle on it is this example's choice, no datasheet covers DC spindle leads), its
10.4A derived (500W in at 48V); every cable ending at the board in ferrules (FERRULE_05, FERRULE_15) on screw
terminals at its edges (no drawing places a board's terminals: their places are this example's, Decision 18), unrated,
so current says the ferrules are not checked. X's chain carries two cables side by side with a separator between,
and series 08 publishes no separator: its 12mm bound holds any, so the chain-separator warning is allowed, saying so.

The cut. cutting_force("hardwood", EndMill("C3D_201"), fz=0.04*mm, ap=2.5*mm, ae=6.35*mm) estimates 26N: a full-width
slot 2.5mm deep in maple at 0.04mm a tooth (kc 273N/mm² by unit power, ±40%). The design point is 30N, the research's
25 to 30N for wood roughing with a 1/4in cutter (aicad help cutting). Every axis is driven against all of it,
drives(..., force=30*N): along the slide, the conservative reading.

Options. (1) Kinematics: a moving table (chosen: one central Y screw, no racking, the gantry never moves, Z's cables the
only moving ones; its price the footprint) or a moving gantry (two Y screws or a cross-shaft, a lighter Y). (2) Guides:
MGN12H (chosen) or MGN15 or HGR15 (stiffer: R2's stiffness check says whether the cut needs them). (3) Drive: a ball
screw (chosen: η 0.91, a 4mm lead, 0.05mm of play the firmware takes out) or a belt (too soft to cut aluminium). (4)
The axes as one class placed three times (chosen: one design, checked once in its own frame, its travel and parts
exported) or three copies. (5) Z held when unpowered by a counterbalance (chosen: a 35N gas strut, bought, not
modelled) or a braked motor (the PKP268D28M-L: its 2.26N·m stalled on a 1204 pushes 3.2kN into a BK10 rated 3.1kN,
and drives warns stall-thrust). (6) The spindle's cable across Z: a free span from the spindle's top to a clip on a
mast over it, then X's chain (chosen: the span only lengthens and shortens with Z, 76.2mm of slack at its shortest) or a
chain of its own (no room near Z for an R48 chain's 115mm bend: W1 Decision 29). (7) Each motor turned on its shaft
(its square of screws allows any quarter turn) so its lead leaves toward its junction: Z's half round (toward the
riser behind the chain's moving bracket), X's a quarter (toward the front, down the right upright's front face), Y's
half round (toward -x, behind its motor plate); as built each lead left away from any place a junction fits.

Pieces. Per axis (lib/stage.py): the bed (a floor and two ribs, the screw's trench between them), the moving plate with
its nut's boss, the motor's plate. Y's plate is the table (340 x 340, an M6 grid) under the spoilboard; X's bed is the
gantry's beam and its motor plate the right upright; Z's plate carries the spindle's cradle and two caps. The router's
own: the base (585 x 544 x 12), the left upright, four foot brackets, the controller's printed tray and its board;
W1: the chain's riser (a 6061 L, 124g: a shelf under the chain's moving bracket on a leg down X's plate's back face,
two M4, a pad for Z's junction) and the cable mast (6061, 362g: a post up the plate's back face, two M4, a shelf over
Z's motor with the spindle cable's clip under it, W2's: 40mm off the spindle's axis, as far as the shelf takes its
footprint, for straight over it the span on to the chain can't turn its R49.5). Bought: 3 SFU1204 (cut 428, 410 and
198mm) and their nuts, 3 BK10 and 3 BF10, 3 slit couplers 6.35 to 8mm, 3 23HS22-2804S, 6 MGN12 rails (2 x 500, 2 x
450, 2 x 240) and 12 MGN12H, the DC52 spindle and a #201, an igus 08.30.048 chain (18 links, 360mm) and its two
mounting brackets (bought, not modelled: on the riser's shelf and the beam), 5 Newport M-SA2-FT-70, a 35N gas strut,
M3 to M6 screws, M3 heat-set inserts; W2: 8 HT_MB4A and 1 HT_MB3A cable tie mounts, 8 HT_T50R and 1 HT_T18R ties, 8 M3
screws for the mounts, length to suit (each HT_MB4A's base + 3 to 6mm: tapped 6mm blind, and no maker gives the base
at its hole; the cut list's to-buy block). The cables (export's cut list, each cut plus its A-620 band, never short):
the spindle's CF10_4G15C cut 1630mm (+102), Z's CF10_4X05C 1280mm, X's CF9_4X05 1040mm and Y's 430mm (+51 each), the
three motors' leads as they come (300mm; 172.8, 171.2 and 123.6mm used, the path and its housing's 10mm, the rest a
coil to stow); to buy 1.73m of CF10_4G15C, 1.33m of CF10_4X05C and 1.57m of CF9_4X05, 6 JST_XH housings (a pair at
each junction), 12 FERRULE_05 and 4 FERRULE_15.

Layout (mm; the base's top at z 0, the axes built mid-travel, the spindle's axis on x 0, y 0). The Y bed's floor on
the base, its travel along +y; the table's top at z 78, the spoilboard's at 90. The gantry's beam (X's bed) along x
between the left upright (x -250 to -235) and the right (X's motor plate, 229.7 to 244.7), its rails' plane at y 134
facing -y, their centre at z 272.5; Z's bed on X's plate, its travel along +z. The cutter's tip is at z 129, from 89
(1mm into the spoilboard) to 169 over Z's travel; Z's bed ends at z 152.5, so work up to about 60mm thick passes
under it. The machine is 596 x 590 x 585mm on its feet (Y's motor stands 46mm past the base at the back, the cable
mast's shelf is its top) and 49.5kg. X's drag chain lies on the beam's top, its fixed end at mid-stroke, drawn whole
(its lower run on the beam, its bend, its upper run back to its moving bracket on the riser, 33.5mm over X's plate).
The cables (W2: each clip a catalogue clip, the cable at its axis: H + D/2 over its face, straight across it): Z's lead
from its motor's side over to the junction on the riser's pad, 60mm behind the moving bracket, Z's cable straight on
into the chain on its slot; the spindle's up from its top to its HT_MB4A under the mast's shelf, back down into the
chain. Both leave the fixed bracket along the beam's top into one HT_MB4A screwed to it (X's `beam_clip`, 100mm
toward the left upright), over its back edge, down the left upright's inner face behind the beam into another (`drop`,
at z 285, y 205), onto the base into a third (`foot`), a 16mm bundle (Glenair) all the way, and apart to the board's
back edge. span's proposals placed two of these: as W2 first wired it, the chain cables ran 251 and 264.3mm from the
chain's fixed end to the upright, over 250mm (IET, d ≤ 9mm) with no face under the span's middle (it left the beam
over its back edge), so the beam clip went on the beam's top and the drop 15mm lower (z 285 from 300: the span from the
beam clip down to the drop must clear the beam, which it does not at 300 or at 270); and X's run along the base's
front edge ran 424.5mm between its corner and left clips, for which span offered an HT_MB4A at x 46.2, pasted as
offered (`x_cable_c1`; W2 fix E2: there it ran 1105mm³ into Y's bed, which no rule read then: it sits 11.4mm further
out now, on a 40 x 12mm tab of the base's front edge, 3mm clear of the bed). Y's lead leaves its motor toward -x to a
junction on the base behind the motor plate, its cable along the base's back edge on an adhesive HT_MB3A and on into
the chain cables' foot clip, then to the board's back edge; X's lead leaves its motor toward the front to a junction on the right
upright's front face, its cable down that face onto four HT_MB4A along the base's right side and front edge (the base
10mm wider at the front for them), in front of Y's bed, and back up to the board's front edge.

The cutter and the floors. Z's cradle sits for the cutter chosen (`end_mill`, C3D_201 here): the cutter's stickout in
the ERM11 less the #201's 45.5mm moves the cradle along Z's plate (lib/router_parts.py's `cradle_x`), so a #102
(Router(end_mill=C3D_102): 20.1mm out, the cradle 25.4mm down the plate, 3.4mm past its end) ends 1mm into the
spoilboard at Z's low end as the #201 does. Y's and Z's beds bolt down with M5x12 under a 7.5mm counterbore: 5.5mm
into the base's taps or X's plate's, and the same screw takes a 6mm T-nut in a 20-series slot (5.8mm of thread) if a
copy stands its beds on extrusions.

What it passes (318 checks; one warning, chain-separator, allowed). turns over the three axes, each pair along each
slide in turn, the cutter allowed 2mm into the spoilboard (closest: X's plate to its bed 2mm, Y's table over its
motor 1.8mm; the cutter goes 1mm into the board), X's drag chain re-solved at every step, its lower run resting on the
beam (its tray) and the riser holding its moving bracket (its mount: each proved clear of the chain's whole sweep
once), the cables re-solved with it, the spindle's (which X and Z both move) proved apart over their whole box,
nearest the riser at 5.15mm. covers on the 300 x 300 working area (0mm to spare: the travel is the area). drives on
each axis, four results each: the torque (Y 155mN·m needed at 1500rpm against 169 available at 48V, x1.1; X 162,
x1.0 (1.04), its 10.8kg moving mass carrying Z, the riser, the mast and the cables' ends; Z 93.1 against 894 at
300rpm), the speed (critical speeds 9,556 to 56,157rpm and the DN limit 4,082rpm: x2.7),
the thrust (a stalled 1.2N·m motor pushes 1.72kN into a BK10 rated 3.1kN, x1.8; under the coupler's 2N·m, x1.7) and
the holding (Z's 34.9N weight, the strut's 35N within the guides' 2.4N friction of it: 32.5 to 37.2N holds it).
screw_fits and reach on every bought part's screws (rails, carriages, nuts, BK10s, BF10s, motors, the couplers'
clamp screws, the board) and the router's own (the riser's and the mast's M4 among them). The NEMA 23 card on each
motor plate. feet_ok: 9.3 to 10.3kg on each of five feet, within their 8 to 12kg, three under the gantry at the back
where the centre of mass is (64mm behind the middle): six would carry 6 to 10kg each, under the window. cables_ok over
the three axes, fourteen rules on each of the seven cables, six on the chain and six on each of the nine clips (W2):
every stop on its part (each clip on its face by construction, the cable at its axis; each junction 2.75 to 5.15mm off
its face; each terminal 2mm off the board, jointed to its tray) and every still span clear of the still frame; the
spindle's span over Z at k_moving (R49.5: k·d + d/2), 76.2mm of slack at its shortest (-o z_pos=40mm), its longest at
-o z_pos=-40mm; every other span at k_fixed (R30.25 to R42, the chain cables' shared spans R53: 5·9 + 16/2), nothing
moving its ends apart, the slack on the terminal and moving spans alone; every still span within the IET's 250mm
horizontal or 400mm vertical (d ≤ 9mm), each first clip at least 25mm from its terminal (NASA); each clip fits its
bundle (16mm in each of the three the chain cables share: 7 + 9mm in the beam clip and the drop, 7 + 9 + 5.5mm in the
foot, where Y's joins them; on HT_T50R ties), each MB4A tapped M3 6mm deep (2·d), the MB3A's few
grams within the 63g 3M's rule gives its 19mm base; each lead reaches (172.8, 171.2 and 123.6mm of its 300mm); 2.8A
through each junction's JST_XH (rated 3A), the spindle's 10.4A on unrated ferrules (not checked); the chain bends at
R48 over the spindle cable's R45, | CF10_4G15C | sep | CF10_4X05C | across it, 23% full.

The axes moved (the second command: X and Y at a corner of their travel, Z 40mm down). The working area goes with the
table (its corners are read where the parts are built: y offset by y_pos), and every check passes as above but one:
feet_ok reads the built pose, and there feet[2] carries 7.97kg (the back left), under its 8kg: a foot-load
warning. The table's 5.3kg and X's 10.8kg move the centre of mass 65 x 33mm over the travel, more than five of these
feet under this base can keep within 8 to 12kg at every corner (estimated, placing them for it): the feet are placed
for the machine built mid-travel, the first command, where each is within its window.

R2 (the stiffness probe): what changed and why. The tool tip's deflection under the cut, tip_ok over the 300 x 300 x 80mm
box, was the machine's one unchecked claim; its first reading (the #201, a 12mm base, 15mm uprights) straddled 0.1mm
along all three axes at 30N (x 48 to 280um, y 45 to 183, z 24 to 101). Decided by, in order: the cutter (45.5mm out of
the nut: 52 to 76% of x and y), the base plate's bending (49% of z), the left upright's and the right one's bending out
of their planes (x). Changed: the cutter to a 1/4in two-flute stub (lib/router_parts.STUB, RTJ Tool 2in overall, 32.8mm
out: x0.37 the cutter term; the cradle follows, cradle_x); the base 12 to 20mm (BASE_T; 58.4kg, six feet now: 8.75 to
11.6kg each); the left upright 15 to 25mm (UP_T, its outer face moving out, the base with it, M5x30 into the beam) and the
right 15 to 17mm (its key channel no longer breaks its inner face: the 27deg knife edge; the rails end at 225, its
inner face at 227.7); a preloaded (double) nut on all three screws (lib/stage.SCREW: play alone, 56um an axis, was over
the 25um the aluminium tolerance leaves; the nut's other figures and envelope are the single nut's, assumed). The
foot at (266, 250) moved to (250, 250): its M6 tap was 0.076mm from a bracket's M5 tap (cnc-thin-wall error).
Forces. Wood and plywood, the pass that sets the size (FINISH): 20N: a 6mm-deep, 1mm-wide pass at 0.1mm a tooth is 16.4N
(cutting_force, unit power, +-40%), 20N is 1.2x it. Roughing (ROUGH): 30N, the research's 25 to 30N for a 1/4in tool; its
x straddles (27 to 130um, centre 78 at 0.1mm): rough 0.3mm over size (allowed above). Aluminium 6061, light finishing,
fz 0.07mm (both flutes cutting over the spindle's runout), cutting_force's Kienzle kc 1366N/mm2 +-35%: AL_FINISH ap
0.5 x ae 0.1mm (mean 0.40N, peak 14N) held to 0.05mm; AL_SKIM ap 0.3 x ae 0.05mm (0.13N, peak 6.6N) held to 0.025mm.
The cutter is read at the cut's peak, the frame at its mean (tip_ok's cut=). Results, stiff end to soft end at the worst
pose (x -150 or 150, y +-150, z -40), centre in brackets, um: wood_finish 20N / 0.1mm: x 18 to 87 (53), y 18 to 56 (37),
z 13 to 35 (26): passes even at the soft end. wood_rough 30N: x 27 to 127 (78) straddles, y 27 to 84, z 20 to 53 pass.
al_finish: x 4.4 to 31 (18), y 4.5 to 30, z 0.1 to 0.2 against 0.05mm: passes. al_skim: x 2.0 to 14 (8), y 2.0 to 14, z
0.03 to 0.08 against 0.025mm: passes. NOT held: 10N in aluminium (x 9 to 42um, y 9 to 28 against 25: straddles; the
research's 15N at 0.6 N/um needs the frame's soft end, 0.24 N/um along x, 0.36 along y), and a 3mm-deep, 0.3mm-wide pass
at 6.3N mean (its 126N peak on the cutter: x 41 to 281um). So ±0.025mm in 6061 is promised for skim passes (ap <= 0.3,
ae <= 0.05mm) or frame loads under 3N, ±0.05mm for ap <= 0.5, ae <= 0.1mm; a 20mm-out cutter (a 1-1/2in 1/4in stub, not
verified in a catalogue) would carry 1mm x 0.2mm at 0.025mm. Z holds everything: the cut's axial is 0.3 of its
resultant and the base is stiff now. The spindle's nose stiffness (no maker publishes it: its break-even is 0.46 N/um
along x and y at 30N) and the motors' holding are left out, so every figure is a stiff-end figure for those two.
The frame: holds(y.plate .. base) and holds(x.plate .. left .. base) pass at the drives' peak forces (capacity-unknown
allowed: the screws' proof loads are no one's data).
Build order (each step's screws, and those under what goes on later, reached with the later parts off: order_y, order_x,
order_z, whose without= lists are the tool's own verified removal orders, so the order backwards): 1 the base, its six feet
(M6 studs, at the bench, before it stands). 2 Y: the bed's eight M5 down into the base first (the trench empty, with nothing
else on the base), the rails (40 M3), the carriages (no screw), the BK10 with its screw (4 M6), the right-hand motor plate
(4 M5 into the bed's end), the table onto the carriages (16 M3 from above), the BF10 (2 M6), the coupler, the motor (4 M4),
the nut (6 M4 along the screw), the spoilboard. 3 The left upright with its two foot brackets (8 M5). 4 The gantry as one unit
on the bench: the beam's rails (36 M3), carriages, the BK10 with its screw, the left upright's 8 M5 to the beam's end (after
the BK10), the plate (16 M3), the BF10, coupler, motor, nut, then Z's bed onto X's plate (4 M5), Z's rails (20 M3),
carriages, BK10 and screw, plate, coupler, motor, nut and BF10 (BF10 off before the nut: Z's BF10 blocks the nut's screws),
then the spindle, the cutter, the two caps (2 M5 each), the cable mast and the chain's riser (2 M4 each); the gantry's right
upright to the base with its brackets (4 M5). 5 The tray (4 M4) and the board (4 M3), the clips, then the cables.
Machinable as drawn: every cnc-tap-depth warning fixed (each blind tap drilled 0.5 x D past its thread, thread_length=),
but the X plate's Z taps, allowed: 12mm of plate gives 1.5mm of floor under them; no cnc error is left (the 27deg knife
edge too). Still warning: short-engagement, 28 screws in aluminium engaged under 2 x d (the baseline's, not R2's). What stays: three setups (top, bottom, the end face) on the base, the Y, X and Z plates, four on the
beam: each plate's nut bore and its six M4 taps run along the screw, the beam's ends are tapped (both) for the uprights;
the base's third axis (-y) the lint names without the face. Tolerances only on fits (none here): the rails' faces skimmed
flat to 0.025mm per 200mm (rail-datum), the base's 20mm cast plate.

Skills. building-mechanisms: bought-in (aicad.parts throughout; the spindle's nose measured, NOSE; the controller's
board assumed, labelled); guide-rods (none: MGN12 rails and MGN12H carriages, each rail screwed down its length, so
nothing presses or floats; no LM8UU to retain either: the carriages hold their own balls); lead-screw (ball screws,
each fixed in its BK10 at the motor and supported in its BF10, the nut bolted to the plate's boss, a slit coupler);
motor-mount (each motor plate follows the nema_motor card, 6061; Z's and Y's motors turned half round and X's a
quarter on their shafts for their leads, which the square of screws allows); stroke (turns over the three axes, each
axis alone in its own frame, the cutter allowed into the spoilboard; covers on the working area); reach (every screw,
the carriages' and the supports' at the stroke's ends, the riser's and the mast's from between the chain's runs);
nut-traps (none: every screw goes into a tapped hole or a heat-set insert); load-path (feet_ok on rated feet; holds
is R2's, with the tip's deflection); belt (none: ball screws); drive-sizing (drives on each axis at its stated cut
and 48V, Z held by its 35N strut); pen-lift (none); cables (the motors' stock leads to JST_XH junctions by them, Z's
on the chain's riser; the chain cables through X's chain on R48, their layout and separator its rules'; catalogue
clips, HT_MB4A screwed into tapped M3 and one adhesive HT_MB3A, the chain cables sharing three and Y's joining them
at the base's foot clip; cables_ok(self, by=[x, y, z])
passing; the cut list and harness exported).

Not checked (R2): the tip's deflection under the cut (the cutter, the carriages, the screw and the frame in series);
reach with a part removed (the carriage screws go in before the plates carry anything); the feet's M6 studs (a stud
has no hole for screw_fits).
"""
from aicad import *
from aicad import hole
from aicad.kits import mech
from aicad.parts import (C3D_201, JST_XH, Board, Cable, Clip, DragChain, EndMill, EndMillSpec, Foot, Spindle, cables_ok,
                         cutting_force)

from lib.router_parts import (BORE_Z, BRACKET_Y, CAP_X, CHAIN, CHAIN_SPEC, COLLET, CONTROLLER, RISER_TAPS_Y, SPOIL_T, STUB,
                              CableMast, ChainRiser, ClampCap, ControllerTray, FootBracket, Spoilboard, Table, Upright,
                              XPlate, ZPlate, cradle_x)
from lib.stage import BK_SETBACK, CARRIAGE_TOP, DEPTH, MOTOR_FACE, TOP, Bed, MotorPlate, Stage

CUT = 30 * N                       # the cut each axis is driven against (stated: see the docstring)
# R2: the cuts the tip is held against (the docstring's "Accuracy"). Spindle runout: the DC52's listed one (cutting_force)
_SPINDLE, _TOOL = Spindle("DC52_500W", nose=45 * mm), EndMill(spec=STUB)
ROUGH = 30 * N                     # wood roughing, the research's 25 to 30N for a 1/4in tool: left stock for the finish pass
FINISH = 20 * N                    # wood or plywood, the pass that sets the size: a 6mm-deep, 1mm-wide pass at 0.1mm a tooth
#                                    estimates 16.4N (cutting_force, unit power kc 273N/mm2 +-40%); 20N covers 1.2 times it
AL_FINISH = cutting_force("aluminium_6061", _TOOL, fz=0.07 * mm, ap=0.5 * mm, ae=0.1 * mm, spindle=_SPINDLE)
AL_SKIM = cutting_force("aluminium_6061", _TOOL, fz=0.07 * mm, ap=0.3 * mm, ae=0.05 * mm, spindle=_SPINDLE)
NOSE = 45 * mm                     # the DC52's clamp band's lower edge to its collet nut's face (measure yours)
Y_Z = DEPTH                        # the Y bed's floor on the base's top
X_Y = 134 * mm                     # the beam's front face (the X rails' plane) in y: the spindle's axis over y = 0
X_Z = 272.5 * mm                   # the X rails' centre height: the tip 1mm into the spoilboard at Z's low end
SPOIL_TOP = Y_Z + TOP + SPOIL_T    # 90mm: the spoilboard's top over the base's
UP_T = 25 * mm                     # the left upright's thickness (R2: 15mm before; out-of-plane it is the x path's softest plate)
UP_L = -235 * mm - UP_T            # the left upright's outer face (its inner face the beam's end, at -235)
UP_R = 150 * mm + BK_SETBACK + MOTOR_FACE   # the right upright's outer face: X's motor plate, the motor's face
CHAIN_Y = 60 * mm                  # the chain's lower run on the beam's top, its tray (X frame: the rib's face, y 60)
CHAIN_Z = -26.5 * mm               # across the beam's 53mm top, in its middle
BASE_T = 20 * mm                   # the base plate (R2: 12mm before; its bending was Z's top term, 49%)
BASE_X0, BASE_X1 = UP_L - 45 * mm, 290 * mm
BASE_Y0, BASE_Y1 = -272 * mm, 272 * mm  # W2: 10mm more at the front, for X's clips
FEET = [(UP_L - 20 * mm, -240 * mm), (266 * mm, -240 * mm), (UP_L - 20 * mm, 250 * mm), (-130 * mm, 250 * mm),
        (120 * mm, 250 * mm), (250 * mm, 250 * mm)]
Y_MOUNTS = (120 * mm, 215 * mm)    # the Y bed's floor screws into the base, along the Y travel, ±60 across
TRAY_AT = (-235 * mm, -100 * mm)
X_JOIN = (3.5 * mm, 150 * mm)  # X's junction on the right upright's front face: in from its outer edge, its height
CF9_R = 2.75 * mm                  # a CF9_4X05's radius: its centre over the base where it lies on it
FRONT_RUN = BASE_Y0 + 16 * mm      # X's cable along the base's front edge, between it and Y's bed's front end (y -250)
X_C1 = 46.2 * mm                   # W2 fix E2: X's run's middle clip, on a tab of the base ...
TAB = (40 * mm, 12 * mm)           # ... 40 x 12mm out of its front edge (W2 fix E3: 3mm clear of Y's bed)
BACK_RUN = BASE_Y1 - 5 * mm        # Y's along its back edge, behind Y's motor plate (y 262.2), under Y's motor (z 7.8)
# W1 Step 7: the junction where Y's stock lead meets its extension, on the base (a JST_XH housing on it)
BASE_JOINS = {"y_join": ((-130 * mm, BACK_RUN, CF9_R), "-x")}


class YStage(Stage):
    """Y: the table, 340 x 340 on four MGN12H 150 apart, carrying the MDF spoilboard (its four M5 countersunk into the
    table's margin) and nothing else: 5.3kg moving."""

    stroke: Length = 300 * mm
    cs: Length = 150 * mm
    rail_len: Length = 500 * mm
    rail_y: Length = 110 * mm
    screw_len: Length = 428 * mm
    plate_len: Length = 340 * mm
    plate_width: Length = 340 * mm
    bk_at = 52.5 * mm       # the carriages, 150 apart, stop 2.5mm short of the motor plate, the rails 0.2mm short
    cut = CUT
    motor_turn = 180 * deg  # W1 Step 7: its lead leaves toward -x, to the junction behind its motor plate

    def make_bed(self, lay):
        return Bed(x0=-self.rail_len / 2, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
                   bk_x=lay["x_bk"], bf_x=lay["x_bf"], bolt_ya=40 * mm, bolt_yb=100 * mm, bolt_za=-46 * mm,
                   bolt_zb=-46 * mm, mount_x=Y_MOUNTS[0], mount_x2=Y_MOUNTS[1], mount_y=60 * mm)

    def make_plate(self):
        return Table(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y, access=8 * mm)

    def make_motor_plate(self, lay):
        return MotorPlate(x1=lay["x1"], t=self.mp_t, y_lo=-130 * mm, y_hi=130 * mm, z_lo=-DEPTH, z_hi=10 * mm,
                          bolt_ya=40 * mm, bolt_yb=100 * mm, bolt_za=-46 * mm, bolt_zb=-46 * mm, slot_x=lay["x_set"])

    def extras(self, lay):
        self.spoil = Spoilboard().at(self.pos, 0 * mm, TOP)

    def extra_carried(self):
        return [self.spoil]

    def extra_ports(self):
        self.port("spoil", self.spoil)

    def extra_checks(self):
        yield screw_fits(M5_FLAT, 20 * mm, through=self.spoil.fix, into=self.plate.fix)
        yield reach(self.spoil.fix)


class ZStage(Stage):
    """Z, on X's plate: 80mm of travel. Its plate's cradle and two caps clamp the spindle's band (its lower edge on the
    cradle's lower face: the plate's `saddle`), the cutter in the spindle's ERM11 collet, 45.5mm out of the nut. Its
    3.56kg (34.9N along the slide) is held up by a 35N gas strut (bought, not modelled), within the guides' 2.4N of
    friction of the weight (drives' holding: 32.5 to 37.2N holds it; 40N would lift it, 30N let it fall)."""

    stroke: Length = 80 * mm
    cs: Length = 85 * mm
    rail_len: Length = 240 * mm
    rail_y: Length = 56 * mm
    screw_len: Length = 198 * mm
    plate_len: Length = 150 * mm
    plate_width: Length = 165 * mm
    bk_at = 43 * mm         # at Z's low end the BK10's screws clear the spindle's top with a plain key (by 4.5mm)
    end_mill: EndMillSpec = STUB   # the cutter: the cradle follows its stickout (lib/router_parts.cradle_x)
    accel = 500 * mm / s ** 2
    speed = 20 * mm / s
    cut = CUT
    counter = 35 * N
    motor_turn = 180 * deg  # W1: its lead leaves toward -x, over X's plate to the junction behind the chain

    def make_bed(self, lay):
        return Bed(x0=-self.rail_len / 2, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
                   bk_x=lay["x_bk"], bf_x=lay["x_bf"], mount_x=112 * mm, mount_y=24 * mm)

    def make_plate(self):
        return ZPlate(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y, access=8 * mm,
                      cradle_x=cradle_x(self.end_mill))

    def make_motor_plate(self, lay):
        return MotorPlate(x1=lay["x1"], t=self.mp_t, y_lo=-60 * mm, y_hi=60 * mm, z_lo=-DEPTH, z_hi=16 * mm,
                          slot_x=lay["x_set"])

    def extras(self, lay):
        self.spindle = Spindle("DC52_500W", nose=NOSE)
        joint(self.plate.saddle, self.spindle.clamp)
        self.cutter = EndMill(spec=self.end_mill, collet=COLLET)
        joint(self.spindle.nut, self.cutter.nut)
        cx = self.pos + cradle_x(self.end_mill)
        self.cap_a = ClampCap().at(cx - CAP_X, 0 * mm, BORE_Z)
        self.cap_b = ClampCap().at(cx + CAP_X, 0 * mm, BORE_Z)

    def extra_carried(self):
        return [self.spindle, self.cutter, self.cap_a, self.cap_b]

    def extra_ports(self):
        for name in ("spindle", "cutter", "cap_a", "cap_b"):
            self.port(name, getattr(self, name))

    def extra_checks(self):
        yield screw_fits(M5, 35 * mm, through=self.cap_a.screws, into=self.plate.cap_taps_a)
        yield screw_fits(M5, 35 * mm, through=self.cap_b.screws, into=self.plate.cap_taps_b)
        yield reach(self.cap_a.screws)
        yield reach(self.cap_b.screws)


class XStage(Stage):
    """X, on the gantry's beam (its bed): carries Z (turned 90deg, its travel along X's +y) and the drag chain for Z's
    cables. The chain's fixed end is on the beam's top at mid-stroke, its moving end with the plate (`position=pos`),
    drawn whole: its lower run lies on the beam (its tray: tray=self.bed), its bend at `chain.bend(pos)` and its
    upper run back to the moving end. turns re-solves it at every step (Slide chains=): the lower run may rest on the
    beam; anything else it meets fails."""

    stroke: Length = 300 * mm
    cs: Length = 100 * mm
    rail_len: Length = 450 * mm
    rail_y: Length = 46 * mm
    screw_len: Length = 410 * mm
    plate_len: Length = 150 * mm
    plate_width: Length = 245 * mm
    z_pos: Length = 0 * mm
    end_mill: EndMillSpec = STUB
    mp_t = 17 * mm          # R2: the gantry's right upright, 15mm before: x's plate bends out of its plane (tip_ok), and the key
                            # channel for the coupler's screw broke the inner face (27deg knife edge) at 15
    left_ext = 10 * mm
    cut = CUT
    motor_turn = -90 * deg  # W1 Step 7: its lead leaves toward the front, to the junction on the upright's front face

    def make_bed(self, lay):
        return Bed(x0=-self.rail_len / 2 - self.left_ext, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
                   bk_x=lay["x_bk"], bf_x=lay["x_bf"], with_left=1 * mm)

    def make_plate(self):
        return XPlate(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y)

    def make_motor_plate(self, lay):
        return RightUpright(x1=lay["x1"], t=self.mp_t, y_lo=-X_Z, y_hi=70 * mm, z_lo=-126 * mm, z_hi=34 * mm,
                            tap_y=24 * mm - X_Z, tap_za=X_Y - BRACKET_Y[0], tap_zb=X_Y - BRACKET_Y[1],
                            slot_x=lay["x_set"])

    def extras(self, lay):
        self.z = ZStage(pos=self.z_pos, end_mill=self.end_mill).at(self.pos, 0 * mm, TOP + DEPTH, turn=90 * deg)
        self.chain = DragChain(CHAIN_SPEC, stroke=self.stroke, position=self.pos, tray=self.bed).at(
            0 * mm, CHAIN_Y, CHAIN_Z, axis="+y")
        # W1 Task 9b: the riser under the chain's moving bracket, its mount (jointed to it), on the plate's back face;
        # in the chain's frame at the port (its y across, X's -z; its z up, X's y), so the plate's back face is
        # CHAIN_Z - CARRIAGE_TOP across and the riser's taps RISER_TAPS_Y - CHAIN_Y - (2·R + h/2) under the port
        port_up = 2 * CHAIN.r.value * mm + CHAIN.outer_h.value * mm / 2
        self.riser = ChainRiser(plate_v=CHAIN_Z - CARRIAGE_TOP, screw_w=RISER_TAPS_Y - CHAIN_Y - port_up)
        joint(self.chain.moving, self.riser.seat)
        self.mast = CableMast().at(self.pos, 0 * mm, 0 * mm)
        self.allow("cnc-tap-depth", on=self.plate, reason="the Z bed's four M5 taps (9mm of thread) go 10.5mm into a 12mm "
                   "plate: 0.5 x D more would leave 0.5mm of floor (cnc-thin-wall); 1.5mm is what the plate has to give")
        # W2: the spindle cable's clip under the mast's shelf (screwed into its 8mm), 40mm off the spindle's axis, as
        # far along -x as the shelf's face takes its 28mm footprint (the shelf's end is 55mm off the axis): straight
        # over the spindle (x 0) the span on to the chain's moving bracket can't turn its R49.5 (126.4mm of the 133mm
        # it needs); x -20 builds clean, and the cable turns up into the clip at every Z
        self.sp_clip = Clip("HT_MB4A", on=self.mast, face="-y", at=xyz(x=-40 * mm, z=84 * mm), along="z", fix="screw")
        # W2 Task 8: the chain cables' first shared clip, on the beam's top between the chain's fixed end and the left
        # upright, so neither span from the chain to the upright runs over 250mm (span's proposal had no face under
        # the span's middle, off the beam's back edge). Measured: x -100 is one of a range (-60 builds clean too); at
        # x -140 the span from the chain's fixed end can't turn into it, nor the span on to the drop clear the beam
        self.beam_clip = Clip("HT_MB4A", on=self.bed, face="+y", at=xyz(x=-100 * mm, z=CHAIN_Z), along="x",
                              fix="screw")

    def extra_carried(self):
        return [self.z, self.riser, self.mast]

    def chains(self):
        return [self.chain]

    def extra_ports(self):
        self.port("z", self.z)
        self.port("ztravel", self.z.travel)
        self.port("cutter", self.z.cutter)
        self.port("spindle", self.z.spindle)
        self.port("chain", self.chain)
        self.port("riser", self.riser)
        self.port("mast", self.mast)
        self.port("sp_clip", self.sp_clip)  # W2: the root's spindle cable passes it
        self.port("beam_clip", self.beam_clip)  # W2 Task 8: and both chain cables this one
        self.port("z_motor", self.z.motor)  # W1: its lead is a cable's end at the root (A1: exported level by level)

    def extra_checks(self):
        yield screw_fits(M5, 12 * mm, through=self.z.bed.mount_taps, into=self.plate.z_taps)
        yield reach(self.z.bed.mount_taps, at=any_of([self.z.travel.to(-40 * mm), self.z.travel.to(40 * mm)]))
        # R2 build order, Z's bed onto X's plate (4 M5 up from its floor), the last of Z's screws to be reached: every
        # part of Z that goes on after it is off (the verified order is the build order backwards, see "Build order")
        z = self.z
        yield reach(z.bed.mount_taps, without=[self.mast, self.sp_clip, z.cap_b, z.cap_a, z.cutter, z.spindle, z.bf, z.nut, z.motor, z.coupler, z.plate,
                                               z.bk, z.screw, z.carriages, z.rails], name="order_z")
        yield screw_fits(M4, 12 * mm, through=self.riser.screws, into=self.plate.riser_taps)  # W1 Task 9b
        yield reach(self.riser.screws)
        yield screw_fits(M4, 20 * mm, through=self.mast.screws, into=self.plate.mast_taps)
        yield reach(self.mast.screws)


class RightUpright(MotorPlate):
    """X's motor plate, the gantry's right upright. W1 Step 7: the junction for X's motor's stock lead on its back
    face (`x_join`, a JST_XH housing, n down the face: its extension runs on down to the base's back edge)."""

    def build(self):
        super().build()
        self.x_join_frame = Datum.frame(at=(self.x1 + self.t - X_JOIN[0], X_JOIN[1] - X_Z, self.z_hi + 5 * mm),
                                        normal="-y")
        self.port("x_join", self.x_join_frame, hardware=JST_XH)


class Base(Part):
    """The base plate, 585 x 544 x 12 6061 (the biggest piece sent out): the Y bed's eight M5 taps, the foot brackets'
    eight, the controller tray's four M4, and an M6 tap under each foot's stud."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.plate = Box(BASE_X1 - BASE_X0, BASE_Y1 - BASE_Y0, BASE_T).at(
            (BASE_X0 + BASE_X1) / 2, (BASE_Y0 + BASE_Y1) / 2, -BASE_T)
        # W2 fix E2: a tab 12mm out of the front edge under x_cable_c1, whose 28mm footprint fits nowhere between the
        # edge and Y's bed (y -250) on X's run
        self.tab = Box(TAB[0], TAB[1], BASE_T).at(X_C1, BASE_Y0 - TAB[1] / 2, -BASE_T)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.y_taps = Holes(hole.tapped(M5, thread_length=10 * mm), 12.5 * mm,
                            at=[xyz(x=sx * 60 * mm, y=sy * y) for y in Y_MOUNTS for sx in (-1, 1) for sy in (-1, 1)]
                            ).through(self.top)
        for tag, x in (("r", UP_R + 26 * mm), ("l", UP_L - 26 * mm)):
            for i, y in enumerate(BRACKET_Y):
                setattr(self, f"bracket_taps_{tag}{i}", Holes(hole.tapped(M5, thread_length=10 * mm), 12.5 * mm,
                                                             at=[xyz(x=x, y=y - 12 * mm), xyz(x=x, y=y + 12 * mm)]
                                                             ).through(self.top))
        tx, ty = TRAY_AT
        self.tray_taps = Holes(hole.tapped(M4, thread_length=8 * mm), 10 * mm,
                               at=[xyz(x=tx + sx * 42 * mm, y=ty + sy * 55 * mm) for sx in (-1, 1) for sy in (-1, 1)]
                               ).through(self.top)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, -BASE_T), normal="-z")
        self.foot_taps = Holes(hole.tapped(M6, thread_length=10 * mm), 13 * mm, at=[xyz(x=x, y=y) for x, y in FEET]).through(self.under)
        for name, (at, n) in BASE_JOINS.items():
            setattr(self, f"{name}_frame", Datum.frame(at=at, normal=n))
            self.port(name, getattr(self, f"{name}_frame"), hardware=JST_XH)


class Router(Assembly):
    """The machine; `z_pos`, `x_pos`, `y_pos` pose the axes; `end_mill` is the cutter (Z's cradle follows it)."""

    z_pos: Length = 0 * mm
    x_pos: Length = 0 * mm
    y_pos: Length = 0 * mm
    end_mill: EndMillSpec = STUB

    def build(self):
        self.base = Base()
        self.feet = Foot("NEWPORT_M_SA2_FT_70").at_each([Pose(x, y, -BASE_T) for x, y in FEET])
        self.y = YStage(pos=self.y_pos).at(0 * mm, 0 * mm, Y_Z, turn=90 * deg)
        self.x = XStage(z_pos=self.z_pos, pos=self.x_pos, end_mill=self.end_mill).at(0 * mm, X_Y, X_Z, axis="-y")
        self.left = Upright(x=UP_L, t=UP_T, axis_z=X_Z, height=X_Z + 70 * mm)
        self.brackets_l = FootBracket().at_each([Pose(UP_L, y, 0 * mm, 180 * deg) for y in BRACKET_Y])
        self.brackets_r = FootBracket().at_each([Pose(UP_R, y, 0 * mm) for y in BRACKET_Y])
        self.tray = ControllerTray().at(*TRAY_AT, 0 * mm, turn=90 * deg)
        self.board = Board(spec=CONTROLLER)
        joint(self.tray.standoffs, self.board.mounting, turn=0 * deg)
        # W1: Z's motor's stock lead to a junction on the chain's riser, a chain cable from there; the spindle's cable
        # up to the mast's clip, through the chain (the DC52 draws about 10.4A: 500W in at 48V, derived); both off the
        # beam's top behind it, clipped down the left upright's inner face and on the base to the board's back edge
        self.z_lead = Cable("LEAD_23HS22", ends=(self.x.z_motor.lead, self.x.riser.z_join))
        # W2: Z's and the spindle's cables share three HT_MB4A (X's beam_clip, these two): the drop down the left
        # upright's inner face and the foot on the base: a 16mm bundle (9 + 7mm, Glenair; the foot's 9 + 7 + 5.5mm with
        # Y's cable is 16mm too) on HT_T50R ties, their shared spans at R53. The drop's z 285 and y 205 are what the
        # span from the beam clip needs to clear the beam (x.bed): at z 300 or 270, or at y 185, it runs into it; y 225
        # builds clean too. The foot's UP_L + 30: 10mm nearer the upright (UP_L + 20) the span down from the drop runs
        # into the upright; y 110 to 170 and UP_L + 60 build clean
        self.drop = Clip("HT_MB4A", on=self.left, face="+x", at=xyz(y=205 * mm, z=285 * mm), along="z", fix="screw")
        self.foot = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=UP_L + UP_T + 15 * mm, y=140 * mm), along="y",
                         fix="screw")
        self.z_cable = Cable("CF10_4X05C", ends=(self.x.riser.z_join, self.tray.z_motor),
                             via=[self.x.chain, self.x.beam_clip, self.drop, self.foot])
        self.sp_cable = Cable("CF10_4G15C", ends=(self.x.spindle.lead, self.tray.spindle), current=10.4 * A,
                              via=[self.x.sp_clip, self.x.chain, self.x.beam_clip, self.drop, self.foot])
        # W1 Step 7: X's and Y's motors' stock leads to junctions by them, CF9_4X05 extensions on to the board: X's
        # from the right upright's front face along the base's right side and front edge to the board's front edge,
        # Y's along the base's back edge behind its motor plate and forward beside the chain cables
        self.x_lead = Cable("LEAD_23HS22", ends=(self.x.motor.lead, self.x.mplate.x_join))
        # W2: X's extension on four HT_MB4A screwed to the base (its right side, its front corner, its front edge, and
        # span's proposal between them), Y's on an adhesive HT_MB3A along the back edge (its 36 g/m: a few grams a
        # span, of the 63g 3M's rule gives a 19mm base), then into the chain cables' foot clip with them. Measured:
        # x_drop's y 20 is one of a range (-30 to 50 build clean; at 60 the span from the junction on the upright's
        # front face runs into the upright, x.mplate); x_corner's FRONT_RUN + 45 likewise (0 to +60 build clean,
        # measured at 0, +10 and +45 to +60 by 5, with x_cable_c1 3mm clear of Y's bed: W2 fix E3; at +70 the span on
        # to x_cable_c1 runs into Y's bed); x_left's -180 likewise (-150 and -210 build clean)
        self.x_drop = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=UP_R - X_JOIN[0], y=20 * mm), along="y",
                           fix="screw")
        self.x_corner = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=UP_R - X_JOIN[0], y=FRONT_RUN + 45 * mm),
                             along="y", fix="screw")
        self.x_left = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=-180 * mm, y=FRONT_RUN), along="x",
                           fix="screw")
        # W2 Task 8: span's proposal, pasted as offered (its span from x_corner to x_left 424.5mm, over 250mm), at y
        # -255.6. W2 fix E2: there it ran 1105mm³ into Y's bed (no rule read a clip's neighbours then: its clear rule
        # fails it now, and span offers none on the run: no row fits between the base's edge and the bed), so it sits
        # further out, on the base's tab, the run bending out to it: 3mm clear of the bed (W2 fix E3; 0.6mm at first,
        # too little for a moulded clip on a bed screwed through clearance holes)
        self.x_cable_c1 = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=X_C1, y=BASE_Y0 + 5 * mm), along="x",
                               fix="screw")
        self.x_cable = Cable("CF9_4X05", ends=(self.x.mplate.x_join, self.tray.x_motor),
                             via=[self.x_drop, self.x_corner, self.x_cable_c1, self.x_left])
        self.y_lead = Cable("LEAD_23HS22", ends=(self.y.motor.lead, self.base.y_join))
        # y_back at BACK_RUN - 4.5: its 19mm footprint flush with the base's back edge (y 272), as far back as the
        # tape lies on the face (3mm further it runs off: mount fails); x -175 is 45mm from Y's junction (x -130): at
        # -150 the lead can't turn its R30.25 into the clip, and -185 builds clean
        self.y_back = Clip("HT_MB3A", on=self.base, face="+z", at=xyz(x=-175 * mm, y=BACK_RUN - 4.5 * mm), along="x")
        self.y_cable = Cable("CF9_4X05", ends=(self.base.y_join, self.tray.y_motor), via=[self.y_back, self.foot])
        self.allow("stiffness-straddles", reason="wood_rough, along x only: the 30N roughing slot spans 27 to 130um at the "
                   "tip (0.23 to 1.1 N/um) against 0.1mm. The left upright (2.5 to 20um) and the cutter (3 to 22um) carry "
                   "most of the soft end; rough with 0.3mm left and the finish pass (20N, passes at the soft end) sets "
                   "the size; a dial at the tip under a known side load says where in the band the machine sits")
        self.allow("capacity-unknown", reason="hold_y and hold_x: the carriage and rail screws are metal on metal and "
                   "no maker rates their proof load against a cut's reaction; the loads are a few N a screw (3.06N on "
                   "the X rail's M3), far under an M3's proof load, which this build does not check")
        self.allow("chain-separator", reason="igus series 08's separators are unpublished; this chain's 12mm bound "
                   "holds any of them")

    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        # R2: the tool tip against the work, in each direction over the 300 x 300 x 80 box (tip_ok: aicad help stiffness)
        tip, work = self.x.cutter.tip, self.y.spoil
        yield mech.tip_ok(tip, work, load=FINISH, within=0.1 * mm, by=[x, y, z], name="wood_finish")
        yield mech.tip_ok(tip, work, load=ROUGH, within=0.1 * mm, by=[x, y, z], name="wood_rough")
        yield mech.tip_ok(tip, work, load=AL_FINISH, within=0.05 * mm, by=[x, y, z], name="al_finish")
        yield mech.tip_ok(tip, work, load=AL_SKIM, within=0.025 * mm, by=[x, y, z], name="al_skim")
        # R2 build order: the Y bed's eight M5 are the first screws on the base and the last to be reached, with the
        # whole machine off it (the tool's verified removal order, backwards: "Build order" in the docstring)
        yield reach(self.y.bed.mount_taps, name="order_y", without=[
            self.y_back, self.x_cable_c1, self.x_left, self.x_corner, self.x_drop, self.foot, self.drop, self.board,
            self.tray, self.x, self.brackets_r, self.brackets_l, self.left, self.y.spoil, self.y.nut, self.y.motor,
            self.y.coupler, self.y.bf, self.y.plate, self.y.mplate, self.y.bk, self.y.screw, self.y.carriages,
            self.y.rails])
        # and the gantry's: the right upright's four M5 into the beam's end, with everything on the beam off it
        yield reach(self.x.mplate.bed_screws, name="order_x", without=[
            self.x.mast, self.x.riser, self.x.z, self.x.nut, self.x.motor, self.x.coupler, self.x.bf, self.x.plate,
            self.left, self.x.bk, self.x.screw, self.x.carriages, self.x.rails])
        # R2: the frame where it carries the cut (holds: the drives' peak forces, the weight; capacity-unknown allowed below)
        yield holds(self.y.plate, self.y.carriages, self.y.rails, self.y.bed, self.base, self.y.nut, self.y.screw,
                    self.y.bk, name="hold_y")
        yield holds(self.x.plate, self.x.carriages, self.x.rails, self.x.bed, self.x.mplate, self.left, self.base,
                    name="hold_x")
        yield mech.turns(self, [x, y, z], allow=[(self.x.cutter, self.y.spoil, 2 * mm)])  # into the spoilboard
        # the area on the table, which Y moves along +y: its corners are read where the parts are built, so they go
        # with the table's own position (at any -o y_pos=) and the spindle's axis over x 0, y 0 at mid-travel
        area = (xyz(x=-150 * mm, y=self.y_pos - 150 * mm, z=SPOIL_TOP),
                xyz(x=150 * mm, y=self.y_pos + 150 * mm, z=SPOIL_TOP))
        yield mech.covers(self.x.cutter.tip, area, by=[x, y, z], on=self.y.spoil)
        yield feet_ok(self)
        yield from cables_ok(self, by=[x, y, z])
        yield screw_fits(M5, 30 * mm, through=self.left.bed_screws, into=self.x.bed.left_taps)
        yield reach(self.left.bed_screws)
        for i, tag in enumerate("ab"):  # each foot bracket: two M5 across into its upright, two down into the base
            left, right = self.brackets_l[i], self.brackets_r[i]
            yield screw_fits(M5, 10 * mm, through=left.across, into=getattr(self.left, f"bracket_taps_{tag}"))
            yield screw_fits(M5, 10 * mm, through=right.across, into=getattr(self.x.mplate, f"bracket_taps_{tag}"))
            yield screw_fits(M5, 12 * mm, through=left.down, into=getattr(self.base, f"bracket_taps_l{i}"))
            yield screw_fits(M5, 12 * mm, through=right.down, into=getattr(self.base, f"bracket_taps_r{i}"))
            for bracket in (left, right):
                yield reach(bracket.across)
                yield reach(bracket.down)
        yield screw_fits(M4, 8 * mm, through=self.tray.screws, into=self.base.tray_taps)
        yield reach(self.tray.screws, tool=ball_key())
        yield screw_fits(M3, 8 * mm, through=self.board.mounting_holes, into=self.tray.inserts)
        yield reach(self.board.mounting_holes)
        yield screw_fits(M5, 12 * mm, through=self.y.bed.mount_taps, into=self.base.y_taps)
        yield reach(self.y.bed.mount_taps, at=any_of([self.y.travel.to(-150 * mm), self.y.travel.to(150 * mm)]))


__main_part__ = Router
