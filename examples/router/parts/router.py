"""A desktop CNC router, R1's showcase: one ball-screw axis (lib/stage.py's `Stage`) built once and placed three
times. A moving table on Y under a fixed gantry, X on the gantry's beam, Z on X's plate (Z nested in X: X exports
Z's travel, cutter and spindle). The plates are machined 6061 (`process = "cnc"`; sheet metal round two: Z's motor
bracket and the bay's cover are bent steel, `process = "sheet"`); every drive part is bought from
`aicad.parts`: MGN12 rails and MGN12H carriages, SFU1204 ball screws on a BK10 (fixed, at the motor) and a BF10,
Misumi 25mm slit couplers, NEMA 23 motors (StepperOnline 23HS22-2804S) on 48V drivers, a 52mm 500W DC spindle with
its ERM11 collet and an LMT Onsrud 63-620 (1/4in, one flute, 32.8mm out: R2's tip_ok named it, below), an MDF
spoilboard, an igus series 08 drag chain on X,
five Newport rated feet (six since W4). W1: its seven cables, declared and cut to length: Z's motor and the spindle through X's chain,
X's and Y's motors along the frame, all to the controller's board. W2: held by nine catalogue clips with their mounts
cut (eight HT_MB4A screwed into tapped M3, one adhesive HT_MB3A), the chain cables sharing three of them as a bundle,
no still span over its 250mm (two placed by span's proposals: the docstring's Layout). W3: switched on (the
docstring's "The electrics"): the bay on the base (an LRS-350-48 for three DM556T drivers, an LRS-50-24 for the board
and a PWM-to-0-10V converter, the spindle's KIT_GOVERNOR_500W), three limit switches, 20 cables held by eighteen
catalogue clips (twelve HT_MB4A, six HT_MB3A), electrics_ok on all of it. Sheaths: a sheath at the bundle's D wherever
two cables share a clip or a span, and no two wires drawn into each other (Y's motor cable over the driver channel on
a clip on the supply's panel). Crossings: Z's cable, on its clip on the base again (the sheaths' cable bridge gone),
humped round the converter's feed where it crosses it by the small supply (`over=`: 65.6mm long, 1.9mm down under
the feed, the side its axis lies on, adding 0.29mm); Y's panel clip kept (on the base, Y's cable would cross Z's step
cable in its own last bend into its driver, where no hump can be laid, and Z's cable at 14.6deg, under the
15deg a crossing needs). W4: the mains side (the docstring's "The mains side"): the mains box, 31 cables held by
twenty-seven catalogue clips (twenty-one HT_MB4A, six HT_MB3A), the three cords on nine clips under the base.

    aicad build parts/router.py                    about 117s cold, 3s cached (lib/stage.py: one axis); measured
                                                   on theaiserver at the W3 close (48 cores, fresh caches; master
                                                   116s)
    aicad build parts/router.py -o x_pos=150mm -o y_pos=-150mm -o z_pos=-40mm      the axes moved (±150, ±150, ±40)
    aicad export parts/router.py --format cables   the cut list and the harness (out/cables/router.cuts.tsv)
    aicad export parts/router.py --format fab      the fab pack (out/fab/: below), about 1.4x a cold build

Intake. Given (R1 spec §5, after the router probe): 300 x 300 x 80mm of travel, a moving table, 6061 plates, MGN12H,
SFU1204 on BK10/BF10, NEMA 23 at 48V, a 52mm ER spindle with a catalogue cutter, a spoilboard, a drag chain on X,
rated feet; wood, MDF and plastics. Stated (nothing published decides them): the spindle's nose, 45mm from its clamp
band to its collet nut's face (`NOSE`: no maker publishes it, measure yours); the cut, 30N (below); Z's
counterbalance, a buyable gas strut, 50N to 65N over its stroke (Stabilus's least); rapids of 100mm/s at 1000mm/s² on X and Y, 20mm/s at 500mm/s² on Z. Bought: the controller, an
MKS DLC32 (fab gaps 2026-11-07: it was a 100 x 75mm box on the DLC32's holes, kept, which no one sells). W1, the cables (spec §8): each motor's stock 500mm lead (LEAD_23HS22)
to a JST_VH junction by it, a chainflex cable from there; the spindle's own cable, CF10_4G15C (the research's VFD
spindle cable: running a 48V DC spindle on it is this example's choice, no datasheet covers DC spindle leads), its
10.4A derived (500W in at 48V; W3: no current= now, the circuit gives 5A, the governor's 100V into its 500W);
every cable ending at the board in ferrules (FERRULE_05, FERRULE_15) on screw terminals at its edges (no drawing
places a board's terminals: their places are this example's, Decision 18), unrated, so current says the ferrules are
not checked (W3: each motor's now ends at its driver's terminal block, rated by the driver's maker). X's chain
carries two cables side by side with a separator between,
and series 08 publishes no separator: its 12mm bound holds any, so the chain-separator warning is allowed, saying so
(W3: Z's limit cable between them, two separators, each bound 3.5mm: assumed to hold series 08's, unpublished).

The cut. cutting_force("hardwood", EndMill("C3D_201"), fz=0.04*mm, ap=2.5*mm, ae=6.35*mm) estimates 26N: a full-width
slot 2.5mm deep in maple at 0.04mm a tooth (kc 273N/mm² by unit power, ±40%). The design point is 30N, the research's
25 to 30N for wood roughing with a 1/4in cutter (aicad help cutting). Every axis is driven against all of it,
drives(..., force=30*N): along the slide, the conservative reading. A cut's peak is not its mean, and a cutter
deflects with its peak (its own mode far above tooth passing), a frame with the mean (its modes under it: the R1
research). So each tip_ok holds the loop at its design point and reads the cutter at its cut's peak at the router's
feed (tip_ok(..., cut=tip_cut(...)), which passes the DC52's listed runout, 0.05mm: a feed a tooth under twice it cuts
on one effective tooth, Rubeo and Schmitz). The feed is a router setting, `fz` (FZ): 0.04mm a tooth, 480mm/min on the
Onsrud's one flute at the DC52's 12,000rpm. There the Onsrud's cut means 8.69N and peaks at 27.3N (30.5N with its
radial share: its term x1.02 at the 30N); at the aluminium point, a 6061 slot 0.25mm deep (half the R1 research's
0.5mm: fab gaps 2026-11-08, the spindle's nose read from its shaft), 2.79N and 7.83N (8.75N: under the 9N).

The cutter (R2 fix G1: chosen from tip_ok's own output; wood against 0.1mm at 30N, µm from the stiff end to the soft).
The Onsrud 63-620 at 0.04mm a tooth reads X 75.7 to 420, Y 59 to 390, Z 36.3 to 71.8 (fab gaps 2026-11-08: the
spindle's nose read from its shaft, 30.4 to 301µm of each, now the first term; with it rigid X read 45.3 to 119 and
Y passed, 28.6 to 89.1). At three times
that feed rate, 0.12mm a turn: the Onsrud at 0.12mm a tooth peaks at 81.9N (x3.05) and reads X 91.2 to 536, Y 74.5 to
506; the #201 (Router(end_mill=C3D_201)), 45.5mm out, at 0.04mm a tooth cuts on one effective tooth under the DC52's
0.05mm and peaks at 81.9N too: X 134 to 825, Y 118 to 795; X and Y fail there even at their stiff ends; under 20µm of
runout (a better collet) its three flutes all cut, 27.3N: X 89.9 to 516, Y 73.4 to 486, level with the Onsrud at
that feed rate. So the choice rests on the runout: on
the DC52's listed 0.05mm the Onsrud at 0.04mm a tooth is the stiffest by far, its price a third of the #201's feed
rate; under 20µm the #201 matches the Onsrud feed rate for feed rate. Z reads 36.2 to 71.7 with the #201: along the
tool the cutter is a fraction of a µm. No 2- or 3-flute stub is catalogued: the #251's two flutes stand 45.5mm out, as
the #201's three.

Options. (1) Kinematics: a moving table (chosen: one central Y screw, no racking, the gantry never moves, Z's cables the
only moving ones; its price the footprint) or a moving gantry (two Y screws or a cross-shaft, a lighter Y). (2) Guides:
MGN12H (chosen) or MGN15 or HGR15 (stiffer: R2's tip_ok says the rails are a few percent of the tip's give, not
the term that decides it). (3) Drive: a ball
screw (chosen: η 0.91, a 4mm lead, the nut's 0.05mm of play: a preloaded nut takes it out where the cut reverses on
it: The tip, below) or a belt (too soft to cut aluminium). (4)
The axes as one class placed three times (chosen: one design, checked once in its own frame, its travel and parts
exported) or three copies. (5) Z held when unpowered by a counterbalance (chosen: a Stabilus 6449IM gas strut, 50N
to 65N over its stroke, bought, not modelled: over Z's weight, so Z rises to its top unpowered, its cutter clear) or a braked motor (the PKP268D28M-L: its 2.26N·m stalled on a 1204 pushes 3.2kN into a BK10 rated 3.1kN,
and drives warns stall-thrust). (6) The spindle's cable across Z: a free span from the spindle's top to a clip on a
mast over it, then X's chain (chosen: the span only lengthens and shortens with Z, 76.9mm of slack at its shortest) or a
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
footprint, for straight over it the span on to the chain can't turn its R49.5). Bought: the fab pack's BOM
(below) lists every bought part from the tree, every screw and insert from its joint, and what the model draws no
body for from the checks' buy(...): the igus chain's two mounting brackets (on the riser's shelf and the beam), Z's
35N gas strut (W3: the drivers, supplies and governor are modelled, bought from the tree); W2's clips and their
ties are its cut list's, with 21 M3
screws for the mounts (W4: nine more, the cords' clips under the base), M3x6 (each HT_MB4A's typical 1.5mm base at
its hole + 4.5mm of a tap 6mm blind, right for any base 0 to 3mm: no maker gives it; the cut list's to-buy block). The cables (export's cut list, each cut plus its A-620 band, never short):
the spindle's CF10_4G15C cut 1520mm (+51), Z's CF10_4X05C 2150mm (+102), X's CF9_4X05 180mm (+25) and Y's 560mm
(+51) (W3: each now to its driver, the spindle's to the governor), the three motors' leads as they come (500mm; 172.8,
171.2 and 123.6mm used, the path and its housing's 10mm, the rest a coil to stow), and W3's thirteen more (the three
feeds, three step cables, three limit cables, the board's and the converter's feeds, the PWM and speed cables) and
the bay fan's feed (fab gaps 2026-11-07, 410mm); to buy 1.57m of CF10_4G15C, 2.25m of CF10_4X05C and 2.53m of
CF9_4X05, 5.98m of CF9_3X014, 6 JST_VH housings (a pair at each junction), 4 JST_XH (the limit and PWM inputs on the
board) and 52 FERRULE_05.

Layout (mm; the base's top at z 0, the axes built mid-travel, the spindle's axis on x 0, y 0). The Y bed's floor on
the base, its travel along +y; the table's top at z 78, the spoilboard's at 90. The gantry's beam (X's bed) along x
between the left upright (x -250 to -235) and the right (X's motor plate, 229.7 to 244.7), its rails' plane at y 134
facing -y, their centre at z 272.5; Z's bed on X's plate, its travel along +z. The cutter's tip is at z 129, from 89
(1mm into the spoilboard) to 169 over Z's travel; Z's bed ends at z 152.5, so work up to about 60mm thick passes
under it. The machine is 596 x 590 x 585mm on its feet (Y's motor stands 46mm past the base at the back, the cable
mast's shelf is its top) and 55.3kg (sheet metal round two: 54.7kg before the bay's cover; W4: 52.5kg before the mains box; W3: 49.5kg
before the bay). X's drag chain lies on the beam's top, its fixed
end at mid-stroke, drawn whole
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

The cutter and the floors. Z's cradle sits for the cutter chosen (`end_mill`, ONSRUD_63_620 here): the cutter's
stickout in the ERM11 less the #201's 45.5mm moves the cradle along Z's plate (lib/router_parts.py's `cradle_x`: the
Onsrud's 32.8mm brings it 12.7mm down the plate; ZStage(insert=) grips the shank deeper, EndMill(insert=), and the
cradle follows that too), so a #102
(Router(end_mill=C3D_102): 20.1mm out, the cradle 25.4mm down the plate, 3.4mm past its end) ends 1mm into the
spoilboard at Z's low end as the #201 does. Y's and Z's beds bolt down with M5x16 under a 7.5mm counterbore: 9.5mm
into the base's or X's plate's taps, tapped through; an M5x12 takes a 6mm T-nut in a 20-series slot (5.8mm of thread)
if a copy stands its beds on extrusions.

What it passes (1170 checks; its warnings allowed, each saying why: chain-separator, tip_ok's two
stiffness-straddles, and short-engagement on the four joints no stock length brings to 2·d, each allowed in the
build that drives its screws, on the plate they go into, and on the two supplies' own base threads, W3's: the
electrics, the screws' length tolerance kept under the maker's 3mm).
turns over the three axes, each pair along each slide in turn, the cutter allowed 2mm into the spoilboard (closest: X's plate to its bed 2mm, Y's table over its
motor 1.8mm; the cutter goes 1mm into the board), X's drag chain re-solved at every step, its lower run resting on the
beam (its tray) and the riser holding its moving bracket (its mount: each proved clear of the chain's whole sweep
once), the cables re-solved with it, the spindle's (which X and Z both move) proved apart over their whole box,
nearest the riser at 5.15mm. covers on the 300 x 300 working area (0mm to spare: the travel is the area). drives on
each axis, four results each: the torque (Y 155mN·m needed at 1500rpm against 178 available at 48V, x1.1; X 162,
x1.1 (1.10), its 10.8kg moving mass carrying Z, the riser, the mast and the cables' ends; Z 93.2 against 939 at
300rpm), the speed (critical speeds 9,556 to 56,157rpm and the DN limit 4,082rpm: x2.7),
the thrust (a stalled 1.26N·m motor pushes 1.8kN into a BK10 rated 3.1kN, x1.7; under the coupler's 2N·m, x1.6) and
the holding (Z's 34.8N weight, the strut's 35N within the guides' 2.4N friction of it: 32.5 to 37.2N holds it).
screw_fits and reach on every bought part's screws (rails, carriages, nuts, BK10s, BF10s, motors, the couplers'
clamp screws, the board) and the router's own (the riser's and the mast's M4 among them). The NEMA 23 card on each
motor plate. feet_ok: 8.19 to 10.7kg on each of six feet at 55.3kg (8.25 to 10.4 at W4's 54.7kg; W4: the mains box's 2.2kg on the right put a
fifth foot over its 12kg at the moved pose wherever it stood, so a sixth, the back middle at x 30 and the right edge at
y 40; five carried 9.53 to 11.6kg at W3's 52.5kg with the bay, the back middle foot at x 160; 9.3 to 10.3kg at 49.5kg
before it), within their 8 to 12kg. cables_ok over the three axes, fourteen rules
on each of the twenty cables, six on the chain and six on each of the seventeen clips (W3; seven and nine at W2):
every stop on its part (each clip on its face by construction, the cable at its axis; each junction 2.75 to 5.15mm off
its face; each terminal 2mm off the board, jointed to its tray) and every still span clear of the still frame; the
spindle's span over Z at k_moving (R49.5: k·d + d/2), 76.9mm of slack at its shortest (-o z_pos=40mm), its longest at
-o z_pos=-40mm; every other span at k_fixed (R30.25 to R42, the chain cables' shared spans R53: 5·9 + 16/2), nothing
moving its ends apart, the slack on the terminal and moving spans alone; every still span within the IET's 250mm
horizontal or 400mm vertical (d ≤ 9mm), each first clip at least 25mm from its terminal (NASA); each clip fits its
bundle (16mm in each of the three the chain cables share: 7 + 9mm in the beam clip and the drop, 7 + 9 + 5.5mm in the
foot, where Y's joins them; on HT_T50R ties), each MB4A tapped M3 6mm deep (2·d), the MB3A's few
grams within the 63g 3M's rule gives its 19mm base; each lead reaches (172.8, 171.2 and 123.6mm of its 500mm); 2.8A
through each junction's JST_VH (rated 7A, AWG 22 to 16: W3, XH does not hold a 0.5mm² core), the spindle's 5A
(W3: the circuit's, its governor's 100V into the spindle's 500W) at the governor's terminal, which no drawing names
(listed by rated); the chain bends at
R48 over the spindle cable's R45, | CF10_4G15C | sep | CF10_4X05C | across it, 23% full (W3: | CF10_4G15C | sep |
CF9_3X014 | sep | CF10_4X05C |, 25%).

The axes moved (the second command: X and Y at a corner of their travel, Z 40mm down). The working area goes with the
table (its corners are read where the parts are built: y offset by y_pos), and every check passes as above, X's and
Y's trips with them: at z_pos=-40mm the cutter is 1mm into the spoilboard, which turns allows (2mm), and trips' hard
stop is a contact the seek runs into, so it sweeps that pair as turns does, past its allowance, and a contact already
there at the travel's end is carried, not a stop (W3 fix batch 13; no homing order assumed). feet_ok
reads the built pose: each foot carries 8.25 to 10.2kg, within its window at the moved pose too (W4: six feet, the
mains box's mass on the right; on five, feet[1] carried 13.2kg here. W3: the back middle foot at x 160 for the bay's
mass on the right; at x 0, feet[1] carried 13.4kg here). The table's 5.3kg and X's
10.8kg move the centre of mass 62 x 30mm over the travel (W3: 65 x 33mm at 49.5kg), more than six of these
feet under this base can keep
within 8 to 12kg at every corner (estimated, placing them for it): the feet are placed for the machine built
mid-travel and at the docstring's corner.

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
and 48V, Z held by its 35N strut); pen-lift (none); cables (the motors' stock leads to JST_VH junctions by them, Z's
on the chain's riser; the chain cables through X's chain on R48, their layout and separator its rules'; catalogue
clips, HT_MB4A screwed into tapped M3 and one adhesive HT_MB3A, the chain cables sharing three and Y's joining them
at the base's foot clip; cables_ok(self, by=[x, y, z])
passing; the cut list and harness exported).

The tip (R2). tip_ok holds the cutter's tip against the spoilboard over the 9 poses (X and Y at their ends and middle, Z
at its lowest), at the 30N each axis is driven against and a wood tolerance of 0.1mm (0.3 N/µm: the research's derived
point, stated there at 25N, here at 30N), then at a lighter aluminium point (0.025mm at 9N: 0.36 N/µm). Wood, with the
Onsrud at 0.04mm a tooth and the spindle's nose read from its shaft (fab gaps 2026-11-08: Ø8 on two 608s, a Ø16 chuck
its last 40mm, 0.0997 to 0.986 N/µm): X straddles, 75.7 to 420µm (its first mode 38.9Hz), the nose and the cutter at
their stiff ends settling it together; Y straddles, 59 to 390µm, the same two settling it (before the nose was read, the
spindle rigid, X was 45.3 to 119µm and Y passed); Z passes even at its soft end, 36.3 to 71.8µm (38.9Hz, 24.6 to 45.3)
(W4: the sixth foot holds the base at a fourth node; 34.2, 35.2 and 34.2Hz on five). The first mode is the lumped
model's own (R3), between Dunkerley's and Rayleigh's bounds: every part on the loop but the spoilboard a mass at its
centre with its rotary inertia, carried from its own nodes (their mean: a plate's attach nodes, a member's along it),
the machine held where the bench holds it (the spoilboard, and the base at its nodes nearest its six feet): over the
research's 30Hz, so no low-first-mode. R3 reads the five flat plates (the base, the left upright, X's motor plate, X's
and Y's moving plates) as Ritz superelements held where they are screwed, their band only how the screws grip, where R2
banded them x0.284 to x3; the four foot brackets, angles, keep R2's band. At the R1 research's aluminium point (0.5mm
deep, 0.025mm at 15N) the nose failed X and Y even at the loop's stiff end, so the router's aluminium point is the
lighter cut, half as deep at 9N (fab gaps 2026-11-08, the same DC52): X straddles 23.5 to 127µm (no three terms settle
it: with the nose, the cutter and X's bed at their stiff ends it is still 28.9µm against 25), Y 18.5 to 118µm (the nose
and the cutter settle it), Z passes even at its soft end, 11 to 21.7µm; and play alone, 56µm along each (the nut's 50,
the guides' Z0 3 + 3), is over the 25µm: a preloaded (double-nut) SFU1204 takes the nut's out; firmware backlash
compensation acts only on commanded reversals, not where the cut reverses its force on the nut (climb milling, a slot's
cross-feed). The straddles are allowed, saying why; the spindle's collet is left unstated, so its break-even shows
(aluminium X's stiff end holds while it is over 5.8 N/µm).

Build states (R2). The carriage screws go in before the plates carry anything: each stage reaches its 16 M3 under its
moving plate with what the plate carries taken off first, in order (lib/stage.py's payload, reach(without=), each
part's own screws reached and its straight way out verified): Y's under the spoilboard (its four M5 reached; the
clamp grid's 36 M6 holes are left empty, reach(empty=), since clamps go in only to hold work; it lifts off along
+z), X's under the Z stage (its four M5 into X's plate reached, it comes off along +z
in X's axes, 145mm), Z's under its two caps and the spindle (each cap's two M5, then the spindle, no screw holding it,
lifted out of its cradle along +z with the cutter in its collet). Only the caps stand over Z's screws (each group's
failing reach offered without=[self.cap_a] alone), but they and the spindle go on after the screws in the build.

Machinability (R2, the CNC lints, every machined part). Every blind tapped hole is drilled 0.5·D past its thread
(Hubs, the cnc-tap-depth lint: lib/stage.py's `tap`), through where the plate is thinner than that, and no drill
leaves less than 2.5mm under it (at 0.5mm cnc-thin-wall warned). Every screw into tapped 6061 engages 2·d (Nord-Lock's
full strength in aluminium, the short-engagement warning; R2 fix F, the lint's own fix, one stock length longer): the
BK10's and BF10's M6x40 12.5mm into a 13mm thread; the spindle caps' M5x40 (were x35, in the tip's load path) 14.2mm
of a 20mm thread; the motors' M4x16 (were x12) and the motor plates' M5x20 (were x16, the beds' end taps 14mm deep);
the foot brackets' M5x16 across (were x10) into the uprights, X's riser's M4x16 (were x12) and the tray's M4x10 (were
x8), each into a tap run through its plate. Four joints stay under 2·d, each allowed with why, in the build that
drives its screws (Router on the base, XStage and YStage on their plates; never in a part's class, which a variant
reuses with other screws: R2 fix F2): Y's and
Z's beds' M5x16 (were x12: 5.5mm, 1.1·d, under a 7mm thread) engage 9.5mm, 1.9·d, in the base and X's plate, tapped
through; the foot brackets' M5x12 down engage 9.2mm, 1.84·d, in the base; the spoilboard's M5x20 8.2mm, 1.64·d, in
the table: each 12mm plate, a longer stock screw would come out of its underside, where a knock burrs its thread. The back right foot stands at y 253, not 250: its M6 tap from below and the
right bracket's M5 from above left 0.076mm between them at their threads' major diameters (cnc-thin-wall, an error
under Hubs' 0.5mm). What stays as infos: the taps under M6 (Hubs recommends M6); X's motor plate's two 27.4deg knife
edges, where the coupler's set-screw channel breaks out of the bed side by 0.45mm (cnc-acute-edge: the channel sits
where the clamp screw is); the rail faces of the three beds, each pair skimmed to 0.025mm per 200mm (rail-datum,
Hiwin); the table, X's and Z's plates and X's bed machined in three or four setups (cnc-setups; W3: the base too, its
underside's counterbores for the LRS-50-24's M3 and the panel's M5); the stock each part
comes from (cnc-stock). No inside corner, pocket, undercut or wall past a line: the three trenches read 192, 64 and
84mm wide, 39 deep. The spoilboard is cut on the machine (`shop = "self"`: the recommended line is its error line).

The fab pack (F1). `aicad export parts/router.py --format fab` writes out/fab/: the BOM (made parts, bought, the
screws each joint's own, what comes with a part, stock by length, the buy(...) lines), a STEP per machined part and
an STL and 3MF for the tray in their shop frames, the whole machine as one assembly STEP, a hole table per machined
part (alike parts share one: the caps, the four foot brackets), the cut list, and the build order: the deferred
build_order on the root (with Y at either end, where its bed's M5 are reached) and on each Stage, every step
verified, the three step notes at theirs (the tray's inserts, each motor's turn, the spoilboard's first job). What it
cannot fill is in its GAPS.md: the clip screws' length, the rails' and ball screws' stock lengths, the JST_VH
contact. The 1170 checks above are a plain build's; the four build orders are run by the pack (or --only build_order).

The electrics (W3 Task 11). The bay sits on the base inside its footprint (no wider base, no fifth foot; W4's mains box took a sixth), each part
on its own mount: three StepperOnline DM556T on the base's right (each on four M3 into the base's taps, its terminals
to +x), the LRS-350-48 on its end against a 6061 panel at the base's right edge (its four M4, L = 3 by Mean Well's
drawing, from the panel's counterbores; the panel's two M5 from under the base), the LRS-50-24 on the base's front
left (its M3 from under the base), the KIT_GOVERNOR_500W under two 6061 straps (it publishes no holes) on the left
behind the tray, and the PWM-to-0-10V converter (tinycontrol's LC-LM358-PWM2V, the router's own part: the DLC32's
spindle output is PWM and the governor takes 0-10V, so the wired rule would fail on the form without it) beside it.
The DM556 (Leadshine, 20 to 45V) was tried first: volts failed on each driver at 48V (its window's top is 45V), so
the DM556T (20 to 50V) is the row. Cables: each motor's chain cable to its driver's motor block, a CF9_4X05 from the
LRS-350's output to each driver's DC block, a CF9_3X014 step cable from the board to each driver's control along the
front edge with X's cable, the board's and the converter's feeds from the LRS-50, the PWM cable from the board to
the converter and the speed cable from it to the governor's control; the spindle's cable to the governor's spindle
output. The switches (mech.trips_ok; all three adjusted=True, set at assembly on slots: W3 fix batch 14, trips reads
the slots and fails adjusted=True on a mount that cannot move): X a D2HW_ROLLER on a 6061 plate (`XSwitchPlate`, two
M3 through 3mm slots along x) on a 6061 block on the left upright's inner face, its dog on X's plate; Y a D2HW_ROLLER
on a 6061 post on the base under the table's west overhang, the post's foot on two M4 through 3mm slots along y, its
dog under the table; Z a D2HW_LONG_HINGE head-on on a 6061 plate (`ZSwitchPlate`, two M3 through slots along Z's
travel) in a step 8mm down Z's motor plate's front face, flush with it (the plate on the face put the lever 8mm
off its striker: trips failed "not struck"; sheet metal round two: on the sheet bracket's shelf there, the plate
stepped so its M3 stand clear of the shelf's bend, into clinch nuts). Each switch's own M3 and post stay round in its plate (a tapped hole
cannot be slotted; a post in a slot would not locate it); each mount's slots give 1.5mm each way of the 0.7 to 0.8mm
its trips asks. First failures (recorded): at the rapid and not adjusted, X failed no false trip, in time and not
crushed (pressed 2.7mm), Y no false trip and in time, Z not crushed (pressed 4.4 of 3.65mm, head-on); adjusted, Z
passes, X and Y still fail in time (the rapid's 5mm stopping distance runs past the hard stop: X's nut on its BF10
at -153.5mm, Y's carriage on its motor plate at 152.5mm), so X and Y trip at the homing seek only and Z at its
rapid. Decision (recorded, against the spec's "no seek_only", §8): seek_only=True on X and Y. The rapid's stopping
distance is a property of the axis, not the switch: no switch or bracket here stops 100mm/s at 1000mm/s² inside the
1.6mm and 0.1mm to the hard stops, and moving the stops costs travel. So the design depends on the controller's soft
limits keeping rapids off the two switches (grbl $20=1 with homing on and $130/$131 at the travel) and its homing
seek ($25) at 500mm/min or less; the fab pack's build order says so at each switch's step and GAPS.md lists it. The
limit cables go down the bay's west lane (a clip on each of the governor's straps), Z's through X's chain with Z's
cable. electrics_ok(self, rated="list", margin=0.1) at 40°C: the LRS-350-48 gives 5.63A of 7.3A (77%, three drivers
at 0.67 x 2.8A), the governor 5A of 6A (83%), the LRS-50-24 counts no draw. Decision (recorded, against the spec's
rated="all", §8 and §10): rated="list". "all" cannot pass honestly, and the rated record lists sixteen gaps, none
fitted away: the three stock motor leads' ratings (VDE's table at their AWG 22, not the maker's), the three
drivers' DC blocks (Leadshine rates no block), the governor's spindle terminal and the board's and the converter's input terminals (no drawing names them: none
modelled), the governor's derating (no supply row to read), the board's and the converter's draws (unpublished), and
(W3 fix batch 16, a draw is its maker's or it is listed) the spindle's 500W (the three motors' 2.8A windings too,
until their drawing was read, 2026-10-27), and (batch 17) the three drivers' 0.67 shares (Geckodrive's rule
applied to StepperOnline's driver), from typical rows. The DM556Ts set up to 5.6A, over the 2.8A windings, so the walk
and drives read each motor's own 2.8A.
W3 fix batch 14 tried to close the router's own: the converter's terminals are not on its sheet (its 5.08mm class is
this example's assumption from the module's height, not a cited block), so its feed stays listed; the converter's
source is in the BOM (`bought_source`) and its unmodelled VHB pad and terminals in GAPS.md (`not_checked`). The
bay's 3kg on the right put feet[1] at 13.4kg at the moved pose (over its 12kg), so the back middle foot moved from x
0 to 160. build_order: the bay on the base before Y's table goes over it (a
driver comes off +z past the table), Y's switch before the left upright (it blocks the key for the switch's screw),
and each switch's screw driven with the ball-end key its reach names (build_order took each screw's own straight
key before W3 Task 11).

The mains side (W4, `lib/mains_box.py`). A 6061 box on the LRS-350's panel's outer face, past the base's right edge
(80 x 160 x 230, pocketed from its open side, a 3mm cover on four M3: a tool to open it): a Schurter KD inlet (fused
T10A, 2-pole switch) in its rear wall, the Harmony XB5AS8444 e-stop and the XB5AA31 start in its front wall, a Finder
22.34 contactor on a TH35 rail on its back (pole 1 the two Mean Wells, pole 2 the governor, pole 3 the hold-in), an
M5 earth stud, and three M16 glands in its floor. Three H05VV-F 3G1 cords leave the glands straight down past the
base's edge, turn in under the base onto a clip 14mm in from it, run on clips under the base (at most 250mm apart),
and rise into each supply on the shortest S their R29.7 bends allow, from a clip 108mm east of the LRS-50's and the
governor's inputs, low enough to pass under Z's cable and the two feeds on the base (each slot in the base read from
its cord's solved span); each cord's green-yellow core runs from the stud to its supply's earth (`Cable(pe=)`). The
governor's input and earth terminals are placed on its +x side (`places=`, assumed). electrics_ok walks the mains:
the inlet gives 7.44A of its T10A's 75%, the poles 3.18A and 4.25A of 25A; earthed passes on each supply and the
stud; estop_ok: the stop cuts all three supplies (the controller boots in its homing alarm after a reset, $22=1) and
opens positively. The mains box's case screws go in before its parts (reach with a ball-end key), the LRS-350's four
before the box goes on. The neutral (fab gaps 2026-11-07): the inlet's N, the coil's A2 and each cord's blue on a
WAGO 221-415 in the box (neutral=, returns=). Not modelled: the frame's bonding through its screws
(test it at commissioning: the fab pack's GAPS.md), the bay's cover over the supplies' mains terminals (a carry-over).
The enclosure redesign (2026-11-16, spec 2026-11-16-aicad-router-enclosure-design.md §4): three plain attributes a
subclass sets configure the router for a closed cabinet, the defaults building it as above. `controls_at = "remote"`
moves the stop and start to lib/remote.py's `ControlStation` (the box's front wall an M16 gland with a three-hole
insert, the three control cores one circuit each: Decision 11 lands one circuit a cable, so no multi-core control
cable); `inlet_at = "remote"` moves the inlet to an `InletPlate` (an H05VV-F 3G1 cord through a rear gland onto a line
splice, the neutral splice and the stud); `bays = "covered"` puts lib/driver_cover.py's lid on four posts over the
drivers' terminals (the part of the bay the table never sweeps: a whole-bay cover could not come off past the table,
the right upright or its posts), brushes under its feet and the left bay's notch, its entries recorded for the
enclosure. The circuit and its rules are unchanged: whoever places the station and the plate declares their cables
(`control_cores`, `inlet_cord`) and runs `mains_checks`: this router through `remote_parts()` (the test variant,
variants/remote_router.py, on two stand-ins), or an enclosing assembly, to which the router then exports `mains`.
The controller (controller settings, 2026-10-26): controller_ok(self) derives the DLC32's settings from the model and
the fab pack writes them (controller/grbl-settings.txt, fluidnc-axes.yaml, README.md). Each DM556T at MICROSTEPS = 8
(1600 pulses a turn), chosen: 400 steps/mm on the SFU1204's 4mm lead, 2.5um a step (a twentieth of the axes' 56um of
play) and 40,000 steps/s at X's and Y's 100mm/s, a third of Grbl_Esp32's 120,000 (the board's stock firmware, MKS's
fork). X homes - (its switch at its slide's low end), Y homes - (its switch at the table's high end: the table carries
the work, so the tool moves -), Z homes +; $5 = 1 (the three switches NC); $25 the 500mm/min seek X's and Y's trips
are rated for; $130 to $132 each stroke plus its switch's earliest trip past the travel's end. Not derived: the
motors' directions ($3) and the drivers' switch table (GAPS.md, the README's commissioning steps).

The wiring (W5, wiring to the pin): every electrical part's ports carry their pins, each set sourced (the DM556T's P1
PUL+ PUL- DIR+ DIR- ENA+ ENA- and P2 +V GND A+ A- B+ B- from its manual, the DLC32's E S D G, limit headers and J18
from its pin sheet and schematic, the LRS strips' L N FG -V +V, the D2HW's C NO NC, the contactor's and buttons' IEC
60947 numbers); the converter's (this example's own part) are derived from its ports' Power, assumed. All 34 cables
land by matching, no wiring= anywhere. wiring_ok(self) holds landed and cores on each cable, polarity, levels and
reference on each net, the board's firmware names and what it could not read (rated), 116 rules, all passing.
How they land: each step cable (CF9_3X014, 3 cores) S->PUL+, D->DIR+ and G->PUL- and DIR-, bridged at the driver (the
common cathode: one core, a link wire from PUL- to DIR-, a WireViz loop), the board's E and the driver's ENA+/ENA-
left open (the DM556T's manual: "By default it is left UNCONNECTED (ENABLED)", open_ok); the step and dir nets at the
board's 5V, the DM556T's rated volts (7 to 16mA); each limit cable COM->GND and NC->IO (gpio.34 to .36), the header's
5V and the switch's NO left open, one core spare; each feed (CF9_4X05) one DC pair, two cores spare, the three driver
feeds spread over the LRS-350's -V(1..3)/+V(1..3); the motors' stock leads BK GN RD BU (A+ A- B+ B-, the 23HS22's
instruction manual's colours: LEAD_23HS22's row) on the joins' pins 1 to 4 (x_join, y_join, z_join: Terminal housings, junctions), their chain cables on from pins 1 to 4 to the drivers' A+
A- B+ B-, each winding on one driver phase, none reversed; the spindle's 4G cable + and - on the governor's low-side
switched output (common=False: its M- is not its GND), two spare; pwm GND and IO32 on the converter, speed its out and
- on the governor's 0-10V and GND. The mains box's wires land one core each (the inlet's L on the contactor's 1/L1 and
on to the stop's 11 and pole 2's 3/L2, the stop's 12 to the start's 13 and the hold-in pole's 5/L3, the start's 14 and
the hold-in's 6/T3 to the coil's A1), the cords' L on the supplies' L from 2/T1 and 4/T2 and their green-yellow from
the stud (pe=), and their blue from the box's neutral splice to the supplies' N (neutral=). psu24's strip has one +V and one -V and two loads (board_feed, conv_feed): each holds two conductors, landed in
a twin ferrule (0.5 + 0.5mm², an AI-TWIN 2X 0,5 - 8 WH), its fit not read (Mean Well gives no wire range for the
LRS-50's strip). Decision
(recorded): kept. The converter fed from the DLC32's J18 12/24V instead would move a supply load behind the board's
own input and change the circuits electrics_ok reads, and a WAGO splice adds a part and a cable; two conductors in a
twin ferrule on one screw terminal is how a panel builder lands them.
The 13 items rated lists (rated="list"; "all" fails on them): the converter's six derived pins, its PWM input's and
0-10V output's unpublished levels (so those two nets are not read), psu24's twin ferrules on +V and -V, and the
bridged PUL- on each driver's P1 (two conductors on a pin whose port names no Socket). The reviews seeded faults into
this file (tests/parts/test_w5_router_seeded.py): a swapped phase fails "the motor will not turn", a reversed feed
"reversed ... land each + on a +", ENA made needed "4 cores needed, the cable has 3" naming CF10_4X025C, a speed cable
with no return "the signal floats", step and dir swapped "swap cores 1 and 2", a reversed opto "its LED never
conducts", PWM straight onto the governor's 0-10V "a converter between them", the DLC32's step at 3.3V "under its 4 to
5V high window"; a reversed spindle read as a short to psu24's 0V until fix batch 3 made the governor's spindle output
common=False (now "the motor turns backwards"); fix batch 3 also added the rules that fail step onto dir, a reversed
opto and an opto under its window.
Outputs: the fab pack's wiring.md (per cable each core and its pins, its bridges and spares; per part a terminal
table, each pin with what lands there and where from, the cords' earth cores on psu.fg, psu24.fg and governor.pe
included), drawings/wiring.svg and .pdf (aicad drawing parts/router.py --wiring), the BOM's wiring rows (three 30mm
0.14mm² link wires, PUL- to DIR- at each driver; two AI-TWIN 2X 0,5 - 8 WH twin ferrules, psu24's +V and -V),
controller/fluidnc-axes.yaml with the landed pins (X I2SO.1/I2SO.2 and gpio.36, Y I2SO.5/I2SO.6 and gpio.35, Z
I2SO.3/I2SO.4 and gpio.34, the i2so bus and FluidNC's stepping engine I2S_STATIC, dir_delay_us 5 from the DM556T's
5μs direction setup, the spindle's PWM on gpio.32; NO_PIN only on the unlanded shared disable and the spindle's
enable and direction) and its README's commissioning (continuity per net, the earth by the protective bonding test,
polarity per supply output with the spindle unplugged for the governor's + to - check, the drivers' switches, first
power with the motors unplugged); aicad export --format cables writes router.wiring.md beside router.harness.yml,
whose connectors carry the real pins (the bridge a loop).
Not checked (R2): the feet's M6 studs (a stud has no hole for screw_fits).
"""
from aicad import *
from aicad import hole
from aicad.kits import mech
from aicad.parts import (C3D_201, JST_VH, ONSRUD_63_620, Board, Cable, ClinchNut, Clip, DragChain, EndMill,
                         EndMillSpec, Foot, LimitSwitch, PowerSupply, SpeedController, Spindle, StepperDriver, cables_ok,
                         clinch, controller_ok, cutting_force, electrics_ok, estop_ok)

from lib.router_parts import (BORE_Z, BRACKET_Y, CAP_X, CHAIN, CHAIN_SPEC, COLLET, CONTROLLER,
                              PSU_LIFT, PSU_PANEL, RISER_TAPS_Y, SPOIL_T, CableMast,
                              ChainRiser, ClampCap, ControllerTray, FootBracket, GovernorStrap, PsuPanel, PwmConverter,
                              Spoilboard, Table, Upright, XDog, XPlate, XSwitchBlock, XSwitchPlate, YDog,
                              YSwitchPost, ZPlate, ZSwitchPlate, cradle_x)
from lib.bay_cover import COVER_FOOT, COVER_TOP, COVER_T, FAN, NOTCHES, POSTS, BayCover, BayFan, BayPost
from lib.driver_cover import BRUSH_SOURCE, BRUSHES, DPOSTS, DriverCover, DriverPost
from lib.mains_box import CASE_SCREWS, GLANDS_AT, PLACES, MainsBox
from lib.stage import AXIS_Z, BK_SETBACK, CARRIAGE_TOP, DEPTH, MOTOR, MOTOR_FACE, TOP, Bed, MotorPlate, Stage, tap

CUT = 30 * N                       # the cut each axis is driven against (stated: see the docstring)
FZ = 0.04 * mm                     # the router's feed a tooth, a setting (Router(fz=)): the docstring's "The cut"
NOSE = 45 * mm                     # the DC52's clamp band's lower edge to its collet nut's face (measure yours)
Y_Z = DEPTH                        # the Y bed's floor on the base's top
X_Y = 134 * mm                     # the beam's front face (the X rails' plane) in y: the spindle's axis over y = 0
X_Z = 272.5 * mm                   # the X rails' centre height: the tip 1mm into the spoilboard at Z's low end
SPOIL_TOP = Y_Z + TOP + SPOIL_T    # 90mm: the spoilboard's top over the base's
UP_L = -250 * mm                   # the left upright's outer face (15mm: its inner face the beam's end, at -235)
UP_R = 150 * mm + BK_SETBACK + MOTOR_FACE   # the right upright's outer face: X's motor plate, the motor's face
CHAIN_Y = 60 * mm                  # the chain's lower run on the beam's top, its tray (X frame: the rib's face, y 60)
CHAIN_Z = -26.5 * mm               # across the beam's 53mm top, in its middle
BASE_X0, BASE_X1 = -295 * mm, 290 * mm
BASE_Y0, BASE_Y1 = -272 * mm, 272 * mm  # W2: 10mm more at the front, for X's clips
# W3 Task 11: the back middle foot at x 160 (0 before): the bay's drivers and LRS-350 on the right put feet[1] at
# 13.4kg at the docstring's moved pose, over its 12kg; at 160 every foot is within 8 to 12kg at both poses. W4: the
# mains box's 2.2kg on the right put feet[1] at 13.2kg there again, and no fifth foot anywhere under the base holds
# both poses inside 8 to 12kg at 54.7kg (the best, 12.02kg; the rigid plate's split, solved): six, the corners, one
# at the back's middle (x 30) and one on the right edge (y 40, clear of Y's clip y_c2's tap over it), 8.2 to
# 10.4kg at both poses
FEET = [(-270 * mm, -240 * mm), (266 * mm, -240 * mm), (-270 * mm, 250 * mm), (30 * mm, 250 * mm),
        (266 * mm, 253 * mm), (266 * mm, 40 * mm)]
TRAY_AT = (-235 * mm, -112 * mm)
# W3 Task 11: the bay. The drivers on the base's right, their terminals (+x) on the channel to the LRS-350 standing on
# its panel at the right edge; the governor, the LRS-50 and the converter on the left with the tray
DRIVER_X = 205.5 * mm              # the drivers' terminal side, world x (each turned +90deg: its -y side to +x)
DRIVER_W = 75.5 * mm
DRIVERS = (("y", -191 * mm), ("z", -71.5 * mm), ("x", 48 * mm))   # each driver's middle along y
DRIVER_SPEC = "DM556T"
# fab gaps 2026-11-07: Z's strut, the 6-15 table's 50N, 80mm stroke row (F2/F1 about 1.3: its 65N compressed, typical)
STABILUS = ("Stabilus standard programme (LIFT-O-MAT 6-15, p.17: 6449IM/4915DY, 50N, 80mm, 235.5mm, M8), "
            "https://www.stabilus.com/media/default/STABILUS/PDF/Stabilus_Standard_Programm_EN.pdf, read 2026-11-07")
MICROSTEPS = 8                     # each DM556T's switches: 1600 pulses a turn (the docstring's "The controller")
PANEL_X = BASE_X1 - PSU_PANEL[0] / 2   # the LRS-350's panel's middle, its outer face flush with the base's edge
PSU_Y = -72.5 * mm                 # the LRS-350's middle along y
GOV_AT = (-228 * mm, 25.5 * mm)    # the governor's middle, turned -90deg: its terminals to +y
STRAPS_Y = (-25 * mm, 65 * mm)
PSU24_AT = (-240.5 * mm, -223 * mm)  # the LRS-50-24's middle, turned 180deg: its terminals to +x
CONV_AT = (-166 * mm, 125 * mm)   # the converter, turned 90deg: its input to -y, its output to +y
Z_LANE = -140 * mm                 # the converter's inputs' clip, between the left bay and Y's bed, under the table
LANE_X = 35 * mm                   # the west lane's clips on the governor's straps, from their middle (world x -193)
# the limit switches (W3 Task 11): X's D2HW_ROLLER on a block on the left upright, its dog on X's plate (lib/
# router_parts); Y's on a post on the base under the table's left overhang, its dog under the table; Z's D2HW_LONG_HINGE
# head-on over its motor bracket's shelf, struck by Z's plate at the high end
X_SW = (-216.9 * mm, 140.3 * mm, 152.35 * mm)   # the X switch's origin (its mounting face on the block's top)
Y_SW = (-164.35 * mm, 235 * mm, 46.7 * mm)      # the Y switch's origin (its mounting face on the post's -x face)
Z_SW = (136.7 * mm, -48 * mm, 16 * mm)          # the Z switch's origin, Z's frame (its plate's top, where the 12mm
# plate's step had it: its plate sits on the bracket's shelf, 8mm down; 4mm further -y, so the shelf's notch clears
# the motor's upper M4 nut by its edge distance)
# sheet metal round two: Z's motor bracket, 2mm steel (`ZMotorBracket`): the notch its shelf is bent from, its wall
# along Z's y (open to the bracket's -y end) and its floor's height; the shelf's leg past its bend; the motor's four M4
# and the switch plate's two M3 into PEM clinch nuts pressed into it
SHELF = (-30.5 * mm, 4 * mm, 18 * mm)
BRACKET_T = 2 * mm
MOTOR_NUT, SW_NUT = "CLS-M4-2", "CLS-M3-2"   # the PEM nuts (code 2: for sheets from 1.4mm)
# R2 fix F2 (fix-F-rereview m5): why a screw standing out of a through tap matters, in each short-engagement allow
BURR = "standing out unguarded, a knock burrs its thread, which then has to come back out through the tap"
X_JOIN = (3.5 * mm, 150 * mm)  # X's junction on the right upright's front face: in from its outer edge, its height
CF9_R = 2.75 * mm                  # a CF9_4X05's radius: its centre over the base where it lies on it
FRONT_RUN = BASE_Y0 + 16 * mm      # X's cable along the base's front edge, between it and Y's bed's front end (y -250)
X_C1 = 46.2 * mm                   # W2 fix E2: X's run's middle clip, on a tab of the base ...
TAB = (40 * mm, 12 * mm)           # ... 40 x 12mm out of its front edge (W2 fix E3: 3mm clear of Y's bed)
C1_Y = BASE_Y0                     # ... on the edge (sheaths: 5mm out from W3's, an adhesive HT_MB3A now, whose 19mm
#                                    fits the tab there, so Y's step cable, laid at its lane out of the front run's bundle,
#                                    has the room to turn back into its driver)
BACK_RUN = BASE_Y1 - 5 * mm        # Y's along its back edge, behind Y's motor plate (y 262.2), under Y's motor (z 7.8)
# W1 Step 7: the junction where Y's stock lead meets its extension, on the base (a JST_VH housing on it)
BASE_JOINS = {"y_join": ((130 * mm, BACK_RUN, CF9_R), "+x")}
# W4: the mains cords' ways up through the base, each where its cord's S out of its last clip under the base crosses
# the base (read from the span: its axis's run across the 12mm, along x): the LRS-350's beside its strip, the LRS-50's
# and the governor's east of their inputs, each cord low enough there to pass under the cables on the base (Z's, the
# converter's feed, the board's feed) (x, y, the axis's run, along u (x) or v (y))
CORD_HOLES = {"psu": (237.8 * mm, -97 * mm, 7.8 * mm, "u"), "psu24": (-151.5 * mm, -213.5 * mm, 17.2 * mm, "u"),
              "gov": (-147.2 * mm, 0 * mm, 9.8 * mm, "u")}
CORD_HOLE_D = 16 * mm
# the governor's input and its earth on its +x side (world), where its cord rises from under the base (W4: its
# terminals' places are assumed, `SpeedController(places=)`), in its own frame (turned -90deg: its x to world -y)
GOV_PLACES = {"ac_in": ((25.5, 45.5, 20.5), "+y"), "pe": ((35.5, 45.5, 20.5), "+y")}
# the cords' clips under the base (x, y, the way each cord runs): the first of each 14mm in from the base's edge, under
# its gland's lane, where the cord's turn in from its drop has come down to it (its R29.7 bend's rise 3.3mm clear of
# the base's underside there), the M5 heads of the panel's screws (y -127.5, -17.5) clear of them; then the LRS-50's
# and the governor's side by side to x 0 (a clip at most 250mm apart: IET), the LRS-50's south-west, each to a last
# clip 108mm east of its input, the shortest S up into it (its R29.7 bends) from there
UNDER = {"p1": ((276 * mm, GLANDS_AT["psu"]), (-1, 0, 0)),
         "l1": ((276 * mm, GLANDS_AT["psu24"]), (-1, 0, 0)), "l1b": ((138 * mm, -88 * mm), (-0.9875, -0.1574, 0)),
         "l2": ((0 * mm, -110 * mm), (-0.8, -0.6, 0)), "l3": ((-108 * mm, -213.5 * mm), (-1, 0, 0)),
         "g1": ((276 * mm, GLANDS_AT["gov"]), (-1, 0, 0)), "g1b": ((138 * mm, -28 * mm), (-0.99, 0.13, 0)),
         "g2": ((0 * mm, -10 * mm), (-0.99, 0.1, 0)), "g3": ((-108 * mm, 0 * mm), (-1, 0, 0))}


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
    motor_turn = 0 * deg  # W3 Task 11: its lead leaves toward +x, to the junction behind its motor plate (W1: -x)

    def make_bed(self, lay):
        return Bed(x0=-self.rail_len / 2, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
                   bk_x=lay["x_bk"], bf_x=lay["x_bf"], bolt_ya=40 * mm, bolt_yb=100 * mm, bolt_za=-46 * mm,
                   bolt_zb=-46 * mm, mount_x=120 * mm, mount_x2=215 * mm, mount_y=60 * mm)  # its floor's eight M5

    def make_plate(self):
        return Table(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y, access=8 * mm)

    def make_motor_plate(self, lay):
        return MotorPlate(x1=lay["x1"], t=self.mp_t, y_lo=-130 * mm, y_hi=130 * mm, z_lo=-DEPTH, z_hi=10 * mm,
                          bolt_ya=40 * mm, bolt_yb=100 * mm, bolt_za=-46 * mm, bolt_zb=-46 * mm, slot_x=lay["x_set"])

    def extras(self, lay):
        self.spoil = Spoilboard().at(self.pos, 0 * mm, TOP)
        self.dog = YDog().at(self.pos, 0 * mm, 0 * mm)  # W3 Task 11: the Y switch's, on the table's overhang
        # R2 fix F2: allowed here, where the screws are driven (extra_checks), on this stage's own table: an allow in
        # Table's class would cover any screw a variant drives into its taps, with this reason
        self.allow("short-engagement", on=self.plate, reason="the spoilboard's four M5x20 countersunk engage 8.2mm "
                   "(1.64·d) in the 12mm table, the most a stock length gives: an M5x25 would come 1.2mm out of its "
                   f"underside, {BURR}")

    def extra_carried(self):
        return [self.spoil, self.dog]

    def extra_ports(self):
        self.port("spoil", self.spoil)
        self.port("dog", self.dog)

    def payload(self):  # R2: the table's carriage screws go in before the spoilboard
        return [self.spoil], None, None

    def payload_empty(self):  # R2 H2: the clamp grid's holes hold work clamps, never the spoilboard
        return [self.spoil.clamp]

    def extra_checks(self):
        yield screw_fits(M5_FLAT, 20 * mm, through=self.spoil.fix, into=self.plate.fix)
        yield reach(self.spoil.fix)
        yield screw_fits(M3, 8 * mm, through=self.dog.screws, into=self.plate.dog_taps)  # W3 Task 11
        yield reach(self.dog.screws)
        # F1: the pack's build order says it at the spoilboard's step (the probe's stuck point 9)
        yield step_note(self.spoil, "the spoilboard is cut on the machine as its first job: drill its four "
                        "countersunk holes by hand first, fit it, then surface it")


class ZStage(Stage):
    """Z, on X's plate: 80mm of travel. Its plate's cradle and two caps clamp the spindle's band (its lower edge on the
    cradle's lower face: the plate's `saddle`), the cutter in the spindle's ERM11 collet (the Onsrud 32.8mm out of the
    nut, the #201 45.5mm). Its 3.55kg (34.8N along the slide) is held up by a 35N gas strut (bought, not modelled),
    within the guides' 2.4N of friction of the weight (drives' holding: 32.5 to 37.2N holds it; 40N would lift it, 30N
    let it fall)."""

    stroke: Length = 80 * mm
    cs: Length = 85 * mm
    rail_len: Length = 240 * mm
    rail_y: Length = 56 * mm
    screw_len: Length = 198 * mm
    plate_len: Length = 150 * mm
    plate_width: Length = 165 * mm
    bk_at = 43 * mm         # at Z's low end the BK10's screws clear the spindle's top with a plain key (by 4.5mm)
    end_mill: EndMillSpec = C3D_201   # the cutter: the cradle follows its stickout (lib/router_parts.cradle_x)
    insert: Length = 0 * mm           # how deep its shank sits in the collet (EndMill(insert=)); 0: as deep as it holds
    accel = 500 * mm / s ** 2
    speed = 20 * mm / s
    cut = CUT
    # fab gaps 2026-11-07: a buyable strut: Stabilus's least LIFT-O-MAT 6-15 is 50N extended (F1), about 1.3 times
    # that compressed (F2), over Z's 32.5N to 37.2N weight along the slide: unpowered, Z rises to its top
    counter = (50 * N, 65 * N)
    motor_turn = 180 * deg  # W1: its lead leaves toward -x, over X's plate to the junction behind the chain

    def make_plate(self):
        return ZPlate(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y, access=8 * mm,
                      cradle_x=cradle_x(self.end_mill, self.insert))

    mp_t = BRACKET_T  # sheet metal round two: the motor on a 2mm steel bracket, the bed 10mm longer to its face
    bed_screw = 16 * mm  # through the 2mm bracket, the whole 14mm of the bed's end taps

    def make_bed(self, lay):
        return ZBed(x0=-self.rail_len / 2, x1=lay["x1"], rail_len=self.rail_len, rail_y=self.rail_y,
                    bk_x=lay["x_bk"], bf_x=lay["x_bf"], mount_x=112 * mm, mount_y=24 * mm)

    def make_motor_plate(self, lay):
        return ZMotorBracket(x1=lay["x1"], t=self.mp_t, y_lo=-64 * mm, y_hi=60 * mm, z_lo=-DEPTH, z_hi=14 * mm)

    def extras(self, lay):
        self.switch_extras()
        self.tool_extras(lay)

    def switch_extras(self):
        self.allow("backdrives", reason="the gas strut's 50N to 65N (Stabilus's least 6-15) is over Z's weight: "
                   "unpowered, Z rises to its top, the cutter away from the work; the torque counts the over-balance")
        # W3 Task 11: Z's limit switch, head-on, its long hinge lever down to the plate's top face at the high end.
        # W3 fix batch 14: on its own plate (its M3 tap and post hole), the plate on two M3 through slots along Z's
        # travel into the motor plate's front face: set at assembly (adjusted=True), as trips reads the slots
        self.switch = LimitSwitch("D2HW_LONG_HINGE", adjusted=True).at(*Z_SW, axis="-x", turn=180 * deg)
        self.sw_plate = ZSwitchPlate().at(*Z_SW)
        # the PEM nuts, pressed into the motor bracket before it goes on (each rides on it): the motor's four with
        # their heads on its bed side (the bed's end pocketed for the lower two), the switch plate's two with theirs
        # under its shelf
        x1 = self.mplate.x1
        for i, (u, v) in enumerate(MOTOR.pattern(), start=1):
            nut = ClinchNut(MOTOR_NUT).at(x1, u, AXIS_Z + v, axis="-x")
            setattr(self, f"motor_nut_{i}", nut)
            self.ride(nut, on=self.mplate)
        for i, (x, y) in enumerate(ZSwitchPlate.screws_at, start=1):
            nut = ClinchNut(SW_NUT).at(Z_SW[0] + x, Z_SW[1] + y, SHELF[1] + BRACKET_T, axis="-z")
            setattr(self, f"sw_nut_{i}", nut)
            self.ride(nut, on=self.mplate)

    def tool_extras(self, lay):
        # the spindle in its clamp, its cutter and the clamp's caps (a subclass that changes the tool overrides this,
        # keeping the switch)
        self.spindle = Spindle("DC52_500W", nose=NOSE)
        joint(self.plate.saddle, self.spindle.clamp)
        self.cutter = EndMill(spec=self.end_mill, collet=COLLET, insert=self.insert)
        joint(self.spindle.nut, self.cutter.nut)
        cx = self.pos + cradle_x(self.cutter)
        self.cap_a = ClampCap().at(cx - CAP_X, 0 * mm, BORE_Z)
        self.cap_b = ClampCap().at(cx + CAP_X, 0 * mm, BORE_Z)

    def extra_carried(self):
        return [self.spindle, self.cutter, self.cap_a, self.cap_b]

    def extra_ports(self):
        for name in ("spindle", "cutter", "cap_a", "cap_b", "switch"):
            self.port(name, getattr(self, name))

    def motor_fits(self):
        """Sheet metal round two: the motor's four M4 through its flange and the bracket into the PEM nuts pressed
        into the bracket."""
        nuts = [getattr(self, f"motor_nut_{i}") for i in range(1, 5)]
        yield screw_fits(M4, 10 * mm, through=self.motor.screw_holes, into=[n.thread for n in nuts])

    def payload(self):  # R2: Z's carriage screws go in before the caps and the spindle (the cutter in it)
        return [self.cap_a, self.cap_b, self.spindle], None, None

    def fit_order(self):
        # F1 Task 11 review m3: the caps clamp the spindle as soon as it is in its cradle, before the motor's end goes
        # on (by volume alone the plan fitted the motor plate and the motor between them)
        return [self.spindle, self.cap_b, self.cap_a, self.mplate, self.motor]

    def extra_checks(self):
        # R2 fix F: in the tip's load path, M5x40 (was x35), 14.2mm engaged, 2·d
        yield screw_fits(M5, 40 * mm, through=self.cap_a.screws, into=self.plate.cap_taps_a)
        yield screw_fits(M5, 40 * mm, through=self.cap_b.screws, into=self.plate.cap_taps_b)
        yield reach(self.cap_a.screws)
        yield reach(self.cap_b.screws)
        yield screw_fits(M3, 12 * mm, through=self.switch.case.holes, into=self.sw_plate.sw_tap)  # W3 Task 11
        yield reach(self.switch.case.holes)
        # W3 fix batch 14: the switch's plate on its slots (sheet metal round two: into the motor bracket's shelf,
        # before the switch goes on over them)
        yield screw_fits(M3, 8 * mm, through=self.sw_plate.screws, into=[self.sw_nut_1.thread, self.sw_nut_2.thread])
        yield reach(self.sw_plate.screws, without=[self.switch])
        yield buy("Stabilus LIFT-O-MAT 6449IM (4915DY), 50N, 80mm stroke, 235.5mm, M8 ends", 1,
                  why="Z's counterbalance, lifting it clear of the work when unpowered (bought, not modelled: the "
                      "docstring's option 5)", source=STABILUS)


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
    end_mill: EndMillSpec = C3D_201
    insert: Length = 0 * mm  # the cutter's grip in the collet (ZStage(insert=)); 0: as deep as it holds
    mp_t = 15 * mm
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
        self.z = ZStage(pos=self.z_pos, end_mill=self.end_mill, insert=self.insert).at(self.pos, 0 * mm, TOP + DEPTH, turn=90 * deg)
        # R2 fix F2: allowed here, where Z's bed is screwed down (extra_checks), on this stage's own plate, not in
        # XPlate's class, which variants reuse with their own screws
        self.allow("short-engagement", on=self.plate, reason="Z's bed's four M5x16 engage 9.5mm (1.9·d) in the 12mm "
                   "plate, the most a stock length gives under the bed's 6.5mm of floor: an M5x20 would come 1.5mm out "
                   f"of the plate's back face (one of them 6mm short of the chain's riser), {BURR}")
        self.chain = DragChain(CHAIN_SPEC, stroke=self.stroke, position=self.pos, tray=self.bed).at(
            0 * mm, CHAIN_Y, CHAIN_Z, axis="+y")
        # W1 Task 9b: the riser under the chain's moving bracket, its mount (jointed to it), on the plate's back face;
        # in the chain's frame at the port (its y across, X's -z; its z up, X's y), so the plate's back face is
        # CHAIN_Z - CARRIAGE_TOP across and the riser's taps RISER_TAPS_Y - CHAIN_Y - (2·R + h/2) under the port
        port_up = 2 * CHAIN.r.value * mm + CHAIN.outer_h.value * mm / 2
        self.riser = ChainRiser(plate_v=CHAIN_Z - CARRIAGE_TOP, screw_w=RISER_TAPS_Y - CHAIN_Y - port_up)
        joint(self.chain.moving, self.riser.seat)
        self.mast = CableMast().at(self.pos, 0 * mm, 0 * mm)
        self.dog = XDog().at(self.pos, 0 * mm, 0 * mm)  # W3 Task 11: the X switch's, on the plate's back face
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
        return [self.z, self.riser, self.mast, self.dog]

    def payload(self):  # R2: X's carriage screws go in before the Z stage, its bed's M5 clear at either end of Z
        return [self.z], None, any_of([self.z.travel.to(-40 * mm), self.z.travel.to(40 * mm)])

    def chains(self):
        return [self.chain]

    def fit_order(self):
        # F1 Task 11 review I1: the riser holds the chain's moving bracket, so it is screwed to the plate before the
        # chain is laid (by volume alone the plan laid the chain first, its moving end on nothing)
        return [self.riser, self.chain]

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
        self.port("z_switch", self.z.switch)  # W3 Task 11: its contacts a cable's end at the root, its trips there
        self.port("dog", self.dog)

    def extra_checks(self):
        yield screw_fits(M5, 16 * mm, through=self.z.bed.mount_taps, into=self.plate.z_taps)
        yield reach(self.z.bed.mount_taps, at=any_of([self.z.travel.to(-40 * mm), self.z.travel.to(40 * mm)]))
        yield screw_fits(M4, 16 * mm, through=self.riser.screws, into=self.plate.riser_taps)  # W1 Task 9b
        yield reach(self.riser.screws)
        yield screw_fits(M4, 20 * mm, through=self.mast.screws, into=self.plate.mast_taps)
        yield reach(self.mast.screws)
        yield screw_fits(M3, 8 * mm, through=self.dog.screws, into=self.plate.dog_taps)  # W3 Task 11
        yield reach(self.dog.screws)
        yield buy("igus 08.30.048 chain's mounting bracket", 2, why="the chain's two ends: its moving end on the "
                  "riser's shelf, its fixed end on the beam (bought, not modelled)")


class RightUpright(MotorPlate):
    """X's motor plate, the gantry's right upright. W1 Step 7: the junction for X's motor's stock lead on its back
    face (`x_join`, a JST_VH housing, n down the face: its extension runs on down to the base's back edge)."""

    def build(self):
        super().build()
        self.x_join_frame = Datum.frame(at=(self.x1 + self.t - X_JOIN[0], X_JOIN[1] - X_Z, self.z_hi + 5 * mm),
                                        normal="-y")
        self.port("x_join", self.x_join_frame, hardware=JST_VH)


class ZBed(Bed):
    """Z's bed. Sheet metal round two: its end, where the motor's bracket bears, pocketed for the heads of the two
    lower PEM nuts the motor's screws go into (the upper two stand over the bed's top)."""

    def build(self):
        super().build()
        spec = clinch(MOTOR_NUT)
        d, t = spec.head_d, spec.height
        self.nut_pockets = Holes(d + 1 * mm, t + 1 * mm, at=[xyz(y=u, z=AXIS_Z + v) for u, v in MOTOR.pattern()
                                                             if AXIS_Z + v < 0 * mm]).through(self.end_plane)
        self.allow("hole-edge", on=self.nut_pockets, reason="each pocket breaks into the trench over the floor by "
                   "design: it only clears the nut's head where the bracket bears on the bed's end")


class ZMotorBracket(Part):
    """Z's motor bracket (sheet metal round two), 2mm DX51D steel, one bend: its face on the bed's end (four M5
    clearance holes into the end's taps), the motor on its outer face, its pilot through it and its four M4 into PEM
    CLS-M4-2 clinch nuts pressed in from the bed's side; and the Z switch's shelf, a flange 18mm long bent back from a
    notch in its top over the bed's -y rib, 8mm under the face's old top, where the 12mm plate's step had the switch's
    plate: the plate's two M3 into CLS-M3-2 nuts in it. The face stands 14mm up over the rails' plane by the notch (no
    higher: the brake bends the shelf with the face's top past its line, which dips into the die's V as both sides
    rise; at 16mm it met the die, sheet-bend-order). The coupler's clamp screw, 11.45mm short of the motor's face, is
    over the bed's open trench now, reached from above."""

    process = "sheet"
    material = "steel"
    x1: Length = 140.7 * mm
    t: Length = BRACKET_T
    y_lo: Length = -64 * mm
    y_hi: Length = 60 * mm
    z_lo: Length = -50 * mm
    z_hi: Length = 14 * mm
    bolt_ya: Length = 46 * mm
    bolt_yb: Length = 46 * mm
    bolt_za: Length = -10 * mm
    bolt_zb: Length = -30 * mm

    def build(self):
        self.body = Box(self.t, self.y_hi - self.y_lo, self.z_hi - self.z_lo).at(
            self.x1 + self.t / 2, (self.y_lo + self.y_hi) / 2, self.z_lo)
        self.motor_face = Datum.frame(at=(self.x1 + self.t, 0 * mm, AXIS_Z), normal="+x")
        self.pilot = Holes(MOTOR.pilot_hole(), at=[xyz(y=0 * mm, z=AXIS_Z)]).through(self.motor_face)
        self.motor_taps = Holes(hole.clinch(MOTOR_NUT), at=[xyz(y=u, z=AXIS_Z + v) for u, v in MOTOR.pattern()]
                                ).through(self.motor_face)
        self.follows(MOTOR, pilot=self.pilot, holes=self.motor_taps)
        self.allow("sheet-hole-bend", on=self.motor_taps, reason="the upper -y nut's hole is beside the shelf's bend's "
                   "end, across its relief (the cut between them): the bend does not stretch the sheet round it")
        pts = [xyz(y=sy * self.bolt_ya, z=self.bolt_za) for sy in (-1, 1)] + \
              [xyz(y=sy * self.bolt_yb, z=self.bolt_zb) for sy in (-1, 1)]
        self.bed_screws = Holes(hole.clearance(M5), at=pts).through(self.motor_face)
        # the shelf: a notch from the face's -y end to its wall, down to its floor, and the floor's edge bent back
        # toward the stage (-x), its +y end inset by the thickness with a relief beside the notch's wall
        wall, floor, leg = SHELF
        self.top_plane = Datum.frame(at=(0 * mm, 0 * mm, self.z_hi), normal="+z")
        y0 = self.y_lo - 1 * mm
        self.notch = Extrude(Sketch.rect(self.t + 2 * mm, wall - y0).on(
            self.top_plane, offset=xyz(x=self.x1 + self.t / 2, y=(y0 + wall) / 2)), self.z_hi - floor, cut=True)
        self.shelf = Flange(self.notch.end, length=leg, toward=self.body.side["-u"], ends=(0 * mm, self.t),
                            relief=self.t)
        self.shelf_top = Datum.frame(at=(0 * mm, 0 * mm, floor + 2 * self.t), normal="+z")  # r = t, steel's least
        self.sw_nut_holes = Holes(hole.clinch(SW_NUT), at=[xyz(x=Z_SW[0] + x, y=Z_SW[1] + y)
                                                       for x, y in ZSwitchPlate.screws_at]).through(self.shelf_top)


class Base(Part):
    """The base plate, 585 x 544 x 12 6061 (the biggest piece sent out): the plate, its front tab and the mains cords'
    ways. Its holes for the Y bed's eight M5, the foot brackets' eight, the bay's and an M6 tap under each foot's stud
    are drilled by `Router.build()` under the parts that screw into them (matched holes), wherever those stand."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.plate = Box(BASE_X1 - BASE_X0, BASE_Y1 - BASE_Y0, 12 * mm).at(
            (BASE_X0 + BASE_X1) / 2, (BASE_Y0 + BASE_Y1) / 2, -12 * mm)
        # W2 fix E2: a tab 12mm out of the front edge under x_cable_c1, whose 28mm footprint fits nowhere between the
        # edge and Y's bed (y -250) on X's run
        self.tab = Box(TAB[0], TAB[1], 12 * mm).at(X_C1, BASE_Y0 - TAB[1] / 2, -12 * mm)
        self.top = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        # matched holes: the holes the parts on it screw into (the Y bed's, the foot brackets', the bay's, the feet's)
        # are drilled by Router.build() under each part where it stands (`drill`), not repeated here from their places
        for name, (x, y, slot, along) in CORD_HOLES.items():  # W4: the mains cords' ways up from under the base
            if slot.value > 0:
                setattr(self, f"{name}_cord", Extrude(Sketch.slot(slot + CORD_HOLE_D, CORD_HOLE_D, along=along).on(
                    self.top, offset=xyz(x=x, y=y)), 12 * mm, cut=True))  # on the top: located on its drawing
            else:
                setattr(self, f"{name}_cord", Extrude(Sketch.circle(CORD_HOLE_D / 2).on(self.top, offset=xyz(x=x, y=y)),
                                                      12 * mm, cut=True))
        for name, (at, n) in BASE_JOINS.items():
            setattr(self, f"{name}_frame", Datum.frame(at=at, normal=n))
            self.port(name, getattr(self, f"{name}_frame"), hardware=JST_VH)


def tip_cut(end_mill: EndMillSpec, material: str = "hardwood", fz=FZ, spindle=None, runout=None):
    """The cut whose peak a tip_ok reads the cutter at (R2 fix B2): the docstring's full-width slot at `fz` a tooth
    (the router's feed, `Router.fz`), 2.5mm deep in wood, 0.25mm in 6061 (half the R1 research's aluminium slot, what
    the DC52's nose holds: fab gaps 2026-11-08); its peak
    on one effective tooth where fz is under twice the runout, the `spindle`'s listed one (the DC52's 0.05mm) unless
    `runout=` is given. The loop stays at the design point: a frame whose modes sit under tooth passing responds to
    the mean, the cutter (its own mode far above) to the peak."""
    ap = 0.25 * mm if material == "aluminium_6061" else 2.5 * mm
    return cutting_force(material, end_mill, fz=fz, ap=ap, ae=end_mill.d, spindle=spindle, runout=runout)


class Router(Assembly):
    """The machine; `z_pos`, `x_pos`, `y_pos` pose the axes; `end_mill` is the cutter (Z's cradle follows it): R2,
    the Onsrud 63-620, 32.8mm out, the move tip_ok names (the #201's 45.5mm, `Router(end_mill=C3D_201)`, before it);
    `fz` the router's feed a tooth, a setting, which the tip's cuts are read at (the docstring's "The cutter")."""

    z_pos: Length = 0 * mm
    x_pos: Length = 0 * mm
    y_pos: Length = 0 * mm
    end_mill: EndMillSpec = ONSRUD_63_620
    insert: Length = 0 * mm  # the cutter's grip in the collet (EndMill(insert=)): Z's cradle follows it too
    fz: Length = FZ
    # the enclosure redesign (the docstring's "The enclosure redesign"): plain attributes, varied by a subclass
    # (variants/remote_router.py), so the open machine's tree and checks stay as they were
    controls_at = "box"  # "remote": the stop and start on a ControlStation (lib/remote.py), cores into the box
    inlet_at = "box"     # "remote": the inlet on an InletPlate, its cord into the box
    bays = "open"        # "covered": the drivers' cover (lib/driver_cover.py), the left bay's notch brushed

    def remote_parts(self):
        """The enclosure redesign: place a remote configuration's station and inlet plate and declare their cables
        (lib/remote.py's control_cores and inlet_cord), where the router owns them. Here none: the router leaves
        them to its owner (the enclosure, which places them on its fascia and back panel and owns the cables, with
        this router's `mains` port); a subclass that owns them (variants/remote_router.py's stand-ins) overrides
        this, setting `station` and `inlet_plate`."""

    def owns_mains(self) -> bool:
        """Whether the mains circuit is whole below the router, so its own checks() read electrics_ok, wiring_ok and
        estop_ok on it (else its owner yields `mains_checks(owner)`)."""
        return ((self.controls_at == "box" or "station" in self.children)
                and (self.inlet_at == "box" or "inlet_plate" in self.children))

    def stop(self):
        """The emergency stop estop_ok reads: the box's, or the station's."""
        return self.mains.stop if self.controls_at == "box" else self.children["station"].stop

    def mains_checks(self, machine):
        """The mains side's checks on `machine` (this router, or the assembly that owns its remote station and inlet
        plate): electrics_ok, wiring_ok, and estop_ok on the station's stop or the box's, cutting the three supplies."""
        yield from electrics_ok(machine, rated="list", margin=0.1)
        yield from wiring_ok(machine)
        yield estop_ok(machine, self.stop(), cuts=[self.psu.dc_out, self.psu24.dc_out, self.governor.spindle])

    def make_mains(self):
        """The mains box: the open router's (W4), or the enclosure redesign's with its controls or its inlet remote."""
        for name in ("controls_at", "inlet_at"):
            if getattr(self, name) not in PLACES:
                raise ValueError(f"Router.{name} is one of {', '.join(PLACES)}, got {getattr(self, name)!r}")
        box = MainsBox()
        if self.controls_at != "box" or self.inlet_at != "box":
            box.controls_at, box.inlet_at = self.controls_at, self.inlet_at  # external state: the cache keys on it
        return box

    def covered(self):
        """The enclosure redesign's bays (`bays = "covered"`): the drivers' cover on its four posts, an M4 up from
        under the base into each (lib/driver_cover.py); its feet's brush strips and the left bay's notch's are
        bought (checks())."""
        if self.bays not in ("open", "covered"):
            raise ValueError(f"Router.bays is open or covered, got {self.bays!r}")
        if self.bays == "open":
            return
        self.dcover_posts = DriverPost().at_each([Pose(x, y, 0 * mm) for x, y in DPOSTS])
        drill(self.base, "dcover_holes", hole.clearance(M4, seat="counterbore"),
              under=[p.foot_tap for p in self.dcover_posts], side="far")
        self.dcover = DriverCover()

    def covered_checks(self):
        """The covered bays' checks: the drivers' cover on its posts and the posts on the base (its M4 from under the
        base, before the feet), the brush strips under its feet and in the left bay's notch, bought."""
        yield screw_fits(M4, 10 * mm, through=self.dcover.posts, into=[p.top_tap for p in self.dcover_posts])
        yield reach(self.dcover.posts)
        yield screw_fits(M4, 16 * mm, through=self.base.dcover_holes, into=[p.foot_tap for p in self.dcover_posts])
        yield reach(self.base.dcover_holes, desk=False, without=[self.feet[1], self.feet[5]])
        brush = sum((length for _, length, _ in BRUSHES.values()), 0 * mm)
        yield buy(f"brush strip for 1mm sheet, 40mm bristles: {BRUSH_SOURCE}",
                  round(float(brush.value) / 1000 + 0.05, 2), unit="m",
                  why="under the drivers' lid's front, right and back feet: the cables pass through its bristles, the "
                      "chips do not")
        notch = sum(((n1 - n0) for (n0, n1), _ in NOTCHES.values()), 0 * mm)
        yield buy(f"brush strip for 1mm sheet, 70mm bristles: {BRUSH_SOURCE}", round(float(notch.value) / 1000 + 0.05,
                  2), unit="m", why="across the left bay's cable notch, inside its edge grommet: the cables through "
                  "it, the chips kept out")

    def build(self):
        self.base = Base()
        # R2 fix F2: the two joints into the base under 2·d, allowed here, where checks() drives them, on the base as a
        # whole (an allow from an assembly names a direct child; the tray's M4x10 into it pass at 8.2mm, 2.05·d): never
        # in Base's class, which a variant reuses with its own screws, or none
        self.allow("short-engagement", on=self.base, reason="Y's bed's eight M5x16 engage 9.5mm (1.9·d) under its "
                   "6.5mm of floor, and each foot bracket's two M5x12 engage 9.2mm (1.84·d) under its 8mm foot, in the "
                   "12mm base, the most a stock length gives: an M5x20 or an M5x16 would come 1.5mm or 1.2mm out of "
                   f"its underside, {BURR}")
        # each step a part placed, then the holes it screws into drilled in the base under it (matched holes)
        # the feet under the base, an M6 tapped 10mm up into it over each one's stud
        self.feet = Foot("NEWPORT_M_SA2_FT_70").at_each([Pose(x, y, -12 * mm) for x, y in FEET])
        drill(self.base, "foot_taps", *tap(M6, 10 * mm), under=[f.base for f in self.feet])
        # the Y stage, its bed's eight M5 into the base, tapped through so its M5x16 engage 9.5mm (R2 fix F)
        self.y = YStage(pos=self.y_pos).at(0 * mm, 0 * mm, Y_Z, turn=90 * deg)
        drill(self.base, "y_taps", hole.tapped(M5), under=self.y.bed.mount_taps)
        # the gantry: X on its two uprights (the right one X's motor plate), each on two foot brackets, two M5 each
        # down into the base, tapped 10mm
        self.x = XStage(z_pos=self.z_pos, pos=self.x_pos, end_mill=self.end_mill, insert=self.insert).at(0 * mm, X_Y, X_Z, axis="-y")
        self.left = Upright(x=UP_L, axis_z=X_Z, height=X_Z + 70 * mm)
        self.brackets_l = FootBracket().at_each([Pose(UP_L, y, 0 * mm, 180 * deg) for y in BRACKET_Y])
        self.brackets_r = FootBracket().at_each([Pose(UP_R, y, 0 * mm) for y in BRACKET_Y])
        for tag, brackets in (("r", self.brackets_r), ("l", self.brackets_l)):
            for i, bracket in enumerate(brackets):
                drill(self.base, f"bracket_taps_{tag}{i}", *tap(M5, 10 * mm), under=bracket.down)
        # the controller's tray, its four M4 tapped through so its M4x10 engage 8.2mm, 2·d (R2 fix F); its board
        self.tray = ControllerTray().at(*TRAY_AT, 0 * mm, turn=90 * deg)
        drill(self.base, "tray_taps", hole.tapped(M4), under=self.tray.screws)
        self.board = Board(spec=CONTROLLER)
        joint(self.tray.standoffs, self.board.mounting, turn=0 * deg)
        # W3 Task 11: the bay. Three DM556T on the base's right, each on its four M3 into the base, tapped 8mm, their
        # terminals (+x) on the channel; the LRS-350-48 on its end against its panel at the right edge, its strip up
        for name, cy in DRIVERS:
            setattr(self, f"drv_{name}", StepperDriver(DRIVER_SPEC, microsteps=MICROSTEPS).at(
                DRIVER_X - DRIVER_W / 2, cy, 0 * mm, turn=90 * deg))
            drill(self.base, f"drv_taps_{name}", *tap(M3, 8 * mm), under=getattr(self, f"drv_{name}").mount)
        # the LRS-350's panel: two M5 up into its bottom edge, counterbored from under the base
        self.panel = PsuPanel(at_y=PSU_Y).at(PANEL_X, PSU_Y, 0 * mm)
        drill(self.base, "panel_holes", hole.clearance(M5, seat="counterbore"), under=self.panel.base_taps, side="far")
        self.psu = PowerSupply("LRS-350-48").at(PANEL_X - PSU_PANEL[0] / 2, PSU_Y, PSU_LIFT + 107.5 * mm,
                                                turn=-90 * deg, axis="-x")
        # the governor, held down by two straps, an M4 each side tapped through
        self.governor = SpeedController("KIT_GOVERNOR_500W", places=GOV_PLACES).at(*GOV_AT, 0 * mm, turn=-90 * deg)
        self.strap_a = GovernorStrap().at(GOV_AT[0], STRAPS_Y[0], 0 * mm)
        self.strap_b = GovernorStrap().at(GOV_AT[0], STRAPS_Y[1], 0 * mm)
        for i, strap in enumerate((self.strap_a, self.strap_b)):
            drill(self.base, f"strap_taps_{i}", hole.tapped(M4), under=strap.screws)
        # the limit switches and their blocks
        self.x_switch = LimitSwitch("D2HW_ROLLER", adjusted=True).at(*X_SW, axis="-y")
        self.x_sw_block = XSwitchBlock(sw_x=X_SW[0], sw_y=X_SW[1])
        self.x_sw_plate = XSwitchPlate().at(*X_SW)  # W3 fix batch 14: set along x on its slots
        self.y_switch = LimitSwitch("D2HW_ROLLER", adjusted=True).at(*Y_SW, turn=90 * deg)
        self.y_sw_post = YSwitchPost(sw_z=Y_SW[2]).at(Y_SW[0], Y_SW[1], 0 * mm)
        drill(self.base, "ysw_taps", hole.tapped(M4), under=self.y_sw_post.screws)
        # the LRS-50-24 on its two M3 base threads (Mean Well's, 3mm deep), up from under the base, counterbored 4.5mm
        # so an M3x10 engages 2.5mm of the 3mm (W3 fix batch 14: its tip its length tolerance under the maker's depth;
        # an M3x12 in the 3mm counterbore ran to it)
        self.psu24 = PowerSupply("LRS-50-24").at(*PSU24_AT, 0 * mm, turn=180 * deg)
        drill(self.base, "psu24_holes", hole.clearance(M3, cbore=(6.5 * mm, 4.5 * mm)), under=self.psu24.mount,
              side="far")
        self.converter = PwmConverter().at(*CONV_AT, 0 * mm, turn=90 * deg)
        # sheet metal round two: the bay's cover over the controller, the LRS-50-24 and the governor, on its four
        # posts, its fan under its top over the controller
        self.cover_posts = BayPost().at_each([Pose(x, y, 0 * mm) for x, y in POSTS])
        drill(self.base, "cover_holes", hole.clearance(M4, seat="counterbore"),
              under=[p.foot_tap for p in self.cover_posts], side="far")  # an M4 up from under the base into each
        self.cover = BayCover()
        self.fan = BayFan().at(*FAN, COVER_TOP - COVER_T)
        # the cables (W3 Task 11: first, each straight between its ends)
        self.z_lead = Cable("LEAD_23HS22", ends=(self.x.z_motor.lead, self.x.riser.z_join))
        self.drop = Clip("HT_MB4A", on=self.left, face="+x", at=xyz(y=205 * mm, z=285 * mm), along="z", fix="screw")
        self.foot = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=UP_L + 30 * mm, y=170 * mm), along="y",
                         fix="screw")
        # W3 Task 11: Z's cable and the three limit cables down the bay's west lane, clear of the table's sweep: an
        # MB4A on the upright's inner face under the drop (100mm: they go down behind X's beam first), an
        # adhesive clip on each of the governor's straps (its bridge's top, 45.5mm), then Z's to a clip on the base by
        # the tray and round the bed's front corner; the converter's two inputs up a clip under the table's overhang
        self.zv = Clip("HT_MB4A", on=self.left, face="+x", at=xyz(y=205 * mm, z=100 * mm), along="z", fix="screw")
        self.lane_b = Clip("HT_MB3A", on=self.strap_b, face="+z", at=xyz(x=LANE_X, y=0 * mm), along="y")
        self.lane_a = Clip("HT_MB3A", on=self.strap_a, face="+z", at=xyz(x=LANE_X, y=0 * mm), along="y")
        self.zc = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=-170 * mm, y=-125 * mm), along="y", fix="screw")
        self.zc2 = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=Z_LANE, y=-80 * mm), along="y", fix="screw")
        self.x_left = Clip("HT_MB3A", on=self.base, face="+z", at=xyz(x=-100 * mm, y=BASE_Y0 + 10 * mm), along="x")
        self.x_cable_c1 = Clip("HT_MB3A", on=self.base, face="+z", at=xyz(x=X_C1, y=C1_Y), along="x")
        self.e1 = Clip("HT_MB3A", on=self.base, face="+z", at=xyz(x=198 * mm, y=BASE_Y0 + 10 * mm), along="x")
        self.n1 = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=245 * mm, y=-160 * mm), along="y", fix="screw")
        self.n2 = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=245 * mm, y=-40 * mm), along="y", fix="screw")
        self.y_c1 = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=215 * mm, y=122 * mm), along="y", fix="screw")
        self.y_c2 = Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=262 * mm, y=30 * mm), along="y", fix="screw")
        # sheaths (`apart`): Y's motor cable lands south of where Z's cables leave the channel north, so it goes over
        # them: down the supply's panel, under the supply, on a clip 45mm up its inner face. Crossings: kept, not
        # laid with over=: on the base it would cross Z's step cable in its own last bend, the R30.2 turn into its
        # driver's terminals, which Z's step cable's own (43mm north of it) leaves no straight before
        self.y_c3 = Clip("HT_MB4A", on=self.panel, face="-x", at=xyz(y=-90 * mm - PSU_Y, z=45 * mm), along="y",
                         fix="screw")
        front = [self.x_left, self.x_cable_c1]
        # crossings: the small supply's two feeds before Z's cable, which comes down between the supply and the
        # converter on a clip on the base (zc) and crosses the converter's feed at 24deg: over=, so its run's straight
        # takes the hump (a 65.6mm hump on the feed would need straight 21mm from its terminal's bend, which it lacks).
        # The feed comes off the supply's terminals above Z's cable, so the hump goes the side Z's axis already lies
        # on: 1.9mm down, under the feed (sheaths: on a cable bridge over both feeds, `CableBridge`, gone)
        self.board_feed = Cable("CF9_4X05", ends=(self.psu24.dc_out, self.board.dc_in))
        self.conv_feed = Cable("CF9_4X05", ends=(self.psu24.dc_out, self.converter.dc_in), via=[self.zc2])
        self.z_cable = Cable("CF10_4X05C", ends=(self.x.riser.z_join, self.drv_z.motor),
                             via=[self.x.chain, self.x.beam_clip, self.drop, self.zv, self.lane_b, self.lane_a,
                                  self.zc] + front + [self.e1, self.n1], over=[self.conv_feed])
        self.sp_cable = Cable("CF10_4G15C", ends=(self.x.spindle.lead, self.governor.spindle),
                              via=[self.x.sp_clip, self.x.chain, self.x.beam_clip, self.drop, self.foot])
        self.x_lead = Cable("LEAD_23HS22", ends=(self.x.motor.lead, self.x.mplate.x_join))
        self.x_cable = Cable("CF9_4X05", ends=(self.x.mplate.x_join, self.drv_x.motor))
        self.y_lead = Cable("LEAD_23HS22", ends=(self.y.motor.lead, self.base.y_join))
        self.y_cable = Cable("CF9_4X05", ends=(self.base.y_join, self.drv_y.motor), via=[self.y_c1, self.y_c2, self.y_c3])
        for name, _ in DRIVERS:
            drv = getattr(self, f"drv_{name}")
            setattr(self, f"{name}_feed", Cable("CF9_4X05", ends=(self.psu.dc_out, drv.dc_in)))
            via = front + {"y": [], "z": [self.e1, self.n1], "x": [self.e1, self.n1, self.n2]}[name]
            setattr(self, f"{name}_step", Cable("CF9_3X014", ends=(getattr(self.board, f"{name}_step"), drv.control),
                                                via=via))
        # fab gaps 2026-11-07: the fan from the converter's supply terminals (a twin ferrule each with the converter's
        # feed), back along that feed through zc2 and up under the cover to the fan's leads
        self.fan_feed = Cable("CF9_4X05", ends=(self.converter.dc_in, self.fan.lead), via=[self.zc2])
        self.speed = Cable("CF9_3X014", ends=(self.converter.out, self.governor.control), via=[self.foot])
        # the limit switches' NC contacts to the board's limit inputs (CF9_3X014), each down the west lane (the
        # straps' clips) to the board: Z's from its motor plate up to the spindle cable's clip under the mast, through
        # X's chain and down the left upright with Z's cable; X's from its block down an adhesive clip on the
        # upright's inner face under the beam; Y's from under the table's edge
        self.xl_clip = Clip("HT_MB3A", on=self.left, face="+x", at=xyz(y=170 * mm, z=115 * mm), along="z")
        lane = [self.lane_b, self.lane_a]
        self.z_limit = Cable("CF9_3X014", ends=(self.x.z_switch.contacts, self.board.z_limit),
                             via=[self.x.sp_clip, self.x.chain, self.x.beam_clip, self.drop, self.zv] + lane)
        self.x_limit = Cable("CF9_3X014", ends=(self.x_switch.contacts, self.board.x_limit), via=[self.xl_clip] + lane)
        self.y_limit = Cable("CF9_3X014", ends=(self.y_switch.contacts, self.board.y_limit), via=lane)
        # W4: the mains box on the LRS-350's panel; its three cords out of its rear, down its clips and under the
        # base on clips there, up through the base into each supply's input, each with its green-yellow core from the
        # box's earth stud to the supply's earth, and its blue from the box's neutral splice to the supply's N
        self.mains = self.make_mains()
        for name, ((x, y), along) in UNDER.items():
            setattr(self, f"u_{name}", Clip("HT_MB4A", on=self.base, face="-z", at=xyz(x=x, y=y), along=along,
                                            fix="screw"))
        m, cord = self.mains, "H05VV_F_3G1"
        self.c_psu = Cable(cord, ends=(m.k.t1, self.psu.ac_in), via=[m.psu_gland.cable, m.psu_gland.out, self.u_p1],
                           pe=(m.stud.pe, self.psu.fg), neutral=(m.nbar.n, self.psu.ac_in))
        self.c_psu24 = Cable(cord, ends=(m.k.t1, self.psu24.ac_in),
                             via=[m.psu24_gland.cable, m.psu24_gland.out, self.u_l1, self.u_l1b, self.u_l2, self.u_l3],
                             pe=(m.stud.pe, self.psu24.fg), neutral=(m.nbar.n, self.psu24.ac_in))
        self.c_gov = Cable(cord, ends=(m.k.t2, self.governor.ac_in),
                           via=[m.gov_gland.cable, m.gov_gland.out, self.u_g1, self.u_g1b, self.u_g2, self.u_g3],
                           pe=(m.stud.pe, self.governor.pe), neutral=(m.nbar.n, self.governor.ac_in))
        # the board's PWM to the converter through zc2; fab gaps 2026-11-07: with the fan's feed in zc2's bundle it
        # crosses the governor's cord on its way up, laid over it
        self.pwm = Cable("CF9_3X014", ends=(self.board.spindle_ttl, self.converter.pwm), via=[self.zc2],
                         over=[self.c_gov])
        # R2 fix G1 (T8 I3, m4): what each straddle rests on, read from the two checks' own deciding lines. One allow
        # covers both checks' straddles, any axis's: this reason speaks of wood X and Z and every aluminium axis, so
        # a new straddle (wood Y passes today) is a re-read of the report, not a free pass
        # R3 Task 7: the first mode, the lumped model's held at the feet, is over 30Hz: no low-first-mode to allow
        # (a check warns with one code, the straddle's first: were it under, this reason would have to say why)
        # R3 Task 4: the plates read as superelements, wood Z passes (its 102µm soft end was R2's base plate band)
        # and the cutter alone settles wood X; aluminium's Z, the base's plate now its patches' grip, no three settle
        self.allow("stiffness-straddles", reason="wood: X and Y straddle until the spindle's nose (read from its "
                   "shaft, typical) and the cutter (its one flute's 0.6·D soft end, assumed) are at their stiff ends: "
                   "a dial at the nut, then at the tip, under a known side load says where they sit; "
                   "aluminium, the lighter cut (0.25mm deep at 9N) the DC52's nose can hold: no three terms settle X, "
                   "the nose and the cutter settle Y, and the 56µm of "
                   "play (the nut's 50, the guides' 3 + 3) is over the 25µm: the cut reverses its force on the nut "
                   "(climb milling, a slot's cross-feed), which firmware backlash compensation, acting on commanded "
                   "reversals only, never takes out; a preloaded (double-nut) SFU1204 does")
        # W3 Task 11: Mean Well draws the LRS-350's base threads M4, L = 3 (its sheet-steel case): no screw engages
        # more
        self.allow("short-engagement", on=self.psu, reason="the LRS-350-48's four M4x10 engage 2.5mm of the 3mm "
                   "base threads Mean Well draws (M4, L = 3: a longer screw reaches into the case; W3 fix batch 14: "
                   "the screw's length tolerance kept under it), under 1·d; their load is the supply's own weight, "
                   "on four")
        self.allow("short-engagement", on=self.psu24, reason="the LRS-50-24's two M3x10 engage 2.5mm of the 3mm "
                   "base threads Mean Well draws (M3, L = 3.0), their length tolerance kept under it, under 1·d; "
                   "their load is the supply's own weight, on two")
        # sheaths: the bundle mates (cables sharing a tie, a block or a supply's output) drawn into each other as
        # they converge on it, past the fan-out `apart` allows there: each is drawn taut and straight from where it
        # leaves its own route, which a real loom lies side by side; each pair and its overlap is in the warning
        self.allow("cable-apart", reason="bundle mates converging on the tie, block or output they share, drawn taut "
                   "and straight where a loom lies them side by side; each pair's overlap is listed")
        self.allow("chain-separator", reason="igus series 08's separators are unpublished; this chain's layout "
                   "leaves 3.5mm for each of its two (W3: Z's limit cable between the two chain cables; 12mm for one "
                   "before), assumed to hold series 08's: measure one")
        # the enclosure redesign: the drivers' cover, and the remote station and inlet plate where the router owns
        # them (the mains box's port for an owner that does not)
        self.covered()
        if self.controls_at == "remote" or self.inlet_at == "remote":
            self.remote_parts()
            if not self.owns_mains():
                self.port("mains", self.mains)

    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        yield mech.turns_ok(self, [x, y, z], allow=[(self.x.cutter, self.y.spoil, 2 * mm)])  # into the spoilboard
        # the area on the table, which Y moves along +y: its corners are read where the parts are built, so they go
        # with the table's own position (at any -o y_pos=) and the spindle's axis over x 0, y 0 at mid-travel
        area = (xyz(x=-150 * mm, y=self.y_pos - 150 * mm, z=SPOIL_TOP),
                xyz(x=150 * mm, y=self.y_pos + 150 * mm, z=SPOIL_TOP))
        yield mech.covers_ok(self.x.cutter.tip, area, by=[x, y, z], on=self.y.spoil)
        yield feet_ok(self)
        # R2: the tip's stiffness against the spoilboard over the 9 poses, the loop at the cut each axis is driven
        # against and a wood tolerance, then at a lighter aluminium point (0.025mm at 9N, half the research's cut, the
        # DC52's nose its limit: fab gaps 2026-11-08); the cutter at each
        # cut's peak at the router's feed (R2 fix B2): the docstring's "The cut" and "The tip"
        wood, aluminium = (tip_cut(self.end_mill, m, self.fz, self.x.spindle) for m in ("hardwood", "aluminium_6061"))
        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=CUT, cut=wood, within=0.1 * mm, by=[x, y, z],
                          name="tip_ok wood")
        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=9 * N, cut=aluminium, within=0.025 * mm,
                          by=[x, y, z], name="tip_ok aluminium")
        # W3 Task 11: the limit switches. X and Y are tripped by the homing seek only (grbl's 500mm/min, the
        # stage's accel): at the rapid the stopping distance runs past the hard stop, so soft limits keep rapids
        # off them; Z, head-on on the motor plate, takes the rapid (lib/stage.py's speed and accel)
        yield mech.trips_ok(self.x_switch, x, "low", striker=self.x.dog, accel=self.x.accel, seek_only=True)
        yield mech.trips_ok(self.y_switch, y, "high", striker=self.y.dog, accel=self.y.accel, seek_only=True)
        yield mech.trips_ok(self.x.z_switch, z, "high", speed=self.x.z.speed, accel=self.x.z.accel)
        yield from cables_ok(self, by=[x, y, z])
        owned = self.owns_mains()  # the enclosure redesign: else the owner of the station and plate checks them
        # W3 Task 11: rated="list", not "all": "all" fails on what no part here publishes (the motors' stock leads'
        # gauge, the drivers' and the DLC32's and the governor's own terminals, the governor's derating, the board's
        # and the converter's draws); every one is listed in the check's text and the docstring's "The electrics"
        if owned:
            yield from electrics_ok(self, rated="list", margin=0.1)
        # W5 Task 3: the wiring to the pin: every core landed, each net's polarity, the step signals' 5V on the
        # DM556T's 5V optos, each single-ended input's return; rated="list" (the converter's pins are derived)
        if owned:
            yield from wiring_ok(self)
        # the controller's settings (the fab pack's controller/): steps/mm, rates and homing from the drives and trips
        yield controller_ok(self)
        yield screw_fits(M5, 20 * mm, through=self.left.bed_screws, into=self.x.bed.left_taps)
        yield reach(self.left.bed_screws)
        for i, tag in enumerate("ab"):  # each foot bracket: two M5 across into its upright, two down into the base
            left, right = self.brackets_l[i], self.brackets_r[i]
            yield screw_fits(M5, 16 * mm, through=left.across, into=getattr(self.left, f"bracket_taps_{tag}"))
            yield screw_fits(M5, 16 * mm, through=right.across, into=getattr(self.x.mplate, f"bracket_taps_{tag}"))
            yield screw_fits(M5, 12 * mm, through=left.down, into=getattr(self.base, f"bracket_taps_l{i}"))
            yield screw_fits(M5, 12 * mm, through=right.down, into=getattr(self.base, f"bracket_taps_r{i}"))
            for bracket in (left, right):
                yield reach(bracket.across)
                yield reach(bracket.down)
        # (the bay's cover and its fan come off for them; its posts stand clear of both)
        bay_cover = [self.cover, self.fan]  # off in this order
        yield screw_fits(M4, 10 * mm, through=self.tray.screws, into=self.base.tray_taps)
        yield reach(self.tray.screws, tool=ball_key(), without=bay_cover)
        yield screw_fits(M3, 8 * mm, through=self.board.mounting_holes, into=self.tray.inserts)
        yield reach(self.board.mounting_holes, without=bay_cover)
        # W3 Task 11: the switches' screws
        yield screw_fits(M3, 12 * mm, through=self.x_switch.case.holes, into=self.x_sw_plate.sw_tap)
        yield reach(self.x_switch.case.holes, tool=ball_key())
        # W3 fix batch 14: the X switch's plate on its slots along x, two M3 into the block's top
        yield screw_fits(M3, 16 * mm, through=self.x_sw_plate.screws, into=self.x_sw_block.plate_taps)
        yield reach(self.x_sw_plate.screws, tool=ball_key())
        yield screw_fits(M4, 40 * mm, through=self.x_sw_block.screws, into=self.left.xsw_taps)
        yield reach(self.x_sw_block.screws)
        yield screw_fits(M3, 12 * mm, through=self.y_switch.case.holes, into=self.y_sw_post.sw_tap)
        yield reach(self.y_switch.case.holes, tool=ball_key(room=18 * mm))
        yield screw_fits(M4, 16 * mm, through=self.y_sw_post.screws, into=self.base.ysw_taps)
        yield reach(self.y_sw_post.screws, at=self.y.travel.to(-150 * mm))
        # W3 Task 11: the bay's screws
        for name, _ in DRIVERS:
            drv = getattr(self, f"drv_{name}")
            yield screw_fits(M3, 10 * mm, through=drv.mount_holes, into=getattr(self.base, f"drv_taps_{name}"))
            if self.bays == "covered":  # the enclosure redesign: the drivers' cover comes off for them
                yield reach(drv.mount_holes, tool=ball_key(), without=[self.dcover])
            else:
                yield reach(drv.mount_holes, tool=ball_key())  # the table overhangs the inner two
        yield screw_fits(M5, 20 * mm, through=self.base.panel_holes, into=self.panel.base_taps)
        yield reach(self.base.panel_holes, desk=False)  # from under the base, on the bench before it stands
        yield screw_fits(M4, 10 * mm, through=self.panel.psu_screws, into=self.psu.mount_holes)
        # W4: before the mains box goes on over two of them (its own four M5 not in yet), and the box's four into the
        # panel before its parts go in
        yield reach(self.panel.psu_screws, without=[self.mains], empty=[self.mains.case.screws])
        yield screw_fits(M5, 16 * mm, through=self.mains.case.screws, into=self.panel.mains_taps)
        inside = [self.mains.cover, self.mains.k, self.mains.rail]  # off first
        yield reach(self.mains.case.screws, tool=ball_key(),  # tilted 12.5deg past the pocket's wall
                    without=inside + ([self.mains.inlet] if self.inlet_at == "box" else []))
        # W4: the e-stop takes the power from the motors' supply, the controller's and the spindle's governor (the
        # enclosure redesign: the station's stop, where the router owns its station)
        if owned:
            yield estop_ok(self, self.stop(), cuts=[self.psu.dc_out, self.psu24.dc_out, self.governor.spindle])
        yield screw_fits(M3, 10 * mm, through=self.base.psu24_holes, into=self.psu24.mount_holes)
        yield reach(self.base.psu24_holes, desk=False, without=[self.feet[0]])  # on the bench, before its feet
        for i, strap in enumerate((self.strap_a, self.strap_b)):
            yield screw_fits(M4, 16 * mm, through=strap.screws, into=getattr(self.base, f"strap_taps_{i}"))
            yield reach(strap.screws, tool=ball_key(room=20 * mm))
        # sheet metal round two: the bay cover on its posts, the posts on the base from under it
        yield screw_fits(M4, 10 * mm, through=self.cover.posts, into=[p.top_tap for p in self.cover_posts])
        yield reach(self.cover.posts)
        yield screw_fits(M4, 16 * mm, through=self.base.cover_holes, into=[p.foot_tap for p in self.cover_posts])
        yield reach(self.base.cover_holes, desk=False, without=[self.feet[0]])
        grommet = sum((2 * (z - COVER_FOOT) + (n1 - n0) for (n0, n1), z in NOTCHES.values()), 0 * mm)
        yield buy("edge grommet strip, for 1mm sheet", round(float(grommet.value) / 1000 + 0.05, 2), unit="m",
                  why="round the bay cover's cable notch, so its edge does not cut the cables through it")
        if self.bays == "covered":
            yield from self.covered_checks()
        yield screw_fits(M5, 16 * mm, through=self.y.bed.mount_taps, into=self.base.y_taps)
        yield reach(self.y.bed.mount_taps, at=any_of([self.y.travel.to(-150 * mm), self.y.travel.to(150 * mm)]))
        # F1: the fab pack (aicad export parts/router.py --format fab): the tray's step note and the root's order,
        # verified with Y at either end, where its bed's eight M5 are reached (deferred: a plain build skips it). The
        # order is given (F1 Task 11 review m2): nothing checks what holds a part up (spec carry-over 4), so the plan
        # alone stood the gantry on the base with no screw and fitted the left upright, the tray and the board before
        # the right foot brackets that hold it; here each upright is bracketed down as it goes on
        yield step_note(self.tray, "seat the heat-set inserts in the tray before it goes on")
        # fab gaps 2026-11-07: the box's four M5 are in the BOM (F13); the build order fits the box as one unit, so it
        # cannot drive them itself (they are driven from inside the empty case): the note says how it goes on
        if self.controls_at == "box" and self.inlet_at == "box":
            yield step_note(self.mains, "fit the empty case first: its four M5x16 (4mm ball-end key) through its back "
                            "into the panel, then its rail, contactor, inlet, buttons, glands and stud as its own "
                            "steps list them, then its cover (the build order fits the box as one unit, so it shows "
                            "no screw holding it)")
        else:
            yield step_note(self.mains, "fit the empty case first: its four M5x16 (4mm ball-end key) through its back "
                            "into the panel, then its rail, contactor, splices, glands and stud as its own steps list "
                            "them; pass the control cores and the inlet's cord in through their glands and land them "
                            "before its cover goes on (the build order fits the box as one unit, so it shows no screw "
                            "holding it)")
        # W3 Task 11: the bay on the base before Y's table goes over it (a driver comes off +z past the table), Y's
        # switch before the left upright (which blocks the key for its screw), X's switch on its block last
        covered = [*self.dcover_posts, self.dcover] if self.bays == "covered" else []
        yield build_order(self, order=[self.base, self.drv_x, self.drv_y, self.drv_z, self.panel, self.psu,
                                       self.psu24, self.governor, self.strap_a, self.strap_b, self.converter, *covered,
                                       self.y_sw_post, self.y_switch, self.y, self.x, self.brackets_r[0],
                                       self.brackets_r[1], self.left, self.brackets_l[0], self.brackets_l[1],
                                       self.tray, self.x_sw_block, self.x_sw_plate, self.x_switch,
                                       *self.cover_posts, self.fan, self.cover],
                          at=any_of([self.y.travel.to(-150 * mm), self.y.travel.to(150 * mm)]))


__main_part__ = Router
