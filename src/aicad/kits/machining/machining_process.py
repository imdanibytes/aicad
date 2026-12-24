"""The machining kit's processes (`process = "cnc"`, `process = "turn"`, `process = "gear"`): each an
`aicad.process.Process`, registered by the kit's `Kit(processes=...)` (open core spec §4.3). Light: it imports
`aicad.process`, `aicad.lints` and the kit's pure rules (`cnc_rules.REACH`, its processes' reach) alone (never OCP,
`aicad.kernel` or the kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.core.units import mm
from aicad.kits.machining.cnc_rules import REACH
from aicad.lints import LintInfo
from aicad.process import Process

_CNC = ("cnc",)
_DRILLED = ("cnc", "turn", "gear")  # the drilled-hole and wall lints: a turned part's holes and walls too
_TURN = ("turn", "gear")  # a gear's blank is turned

# what each lint measures and its fix (`aicad.lints`, `aicad help lints`)
CNC_LINTS = (
    # R2 spec §6: the CNC lints from features (`aicad.kits.machining.kernel.cnc_lints`, `aicad.kits.machining.cnc_rules`)
    LintInfo(
        "cnc-hole-depth", "error", _DRILLED,
        "a drilled hole's depth below its seat over its nominal diameter (a tapped hole's thread's, not its tap "
        "drill's), per Holes feature (its worst hole): a blind hole's floor down its axis, a through hole's material "
        "beside its bore (one with none beside it is said as not read); 4 to 10 x an info (Hubs' typical; aicad's "
        "choice where the research warns past 4 x: a jobber drill goes 10 x D routinely, 4 x is the end mill's "
        "figure), past 10 x a warning, past 40 x an error (Hubs' feasible); [cnc] shop = \"self\" (or a part's shop "
        "= \"self\") errs past 4 x, Hubs' recommended",
        "a shallower hole, a larger diameter, or drill it from both faces; or allow('cnc-hole-depth', on=self.holes, "
        "reason=...) (an error fails the build until allowed)",
    ),
    LintInfo(
        "cnc-small-hole", "warning", _DRILLED,
        "a bore under Hubs' recommended 2.5mm (a tapped hole's tap drill); no feasible line is published (an error "
        "under shop \"self\")",
        "a larger hole, or allow('cnc-small-hole', on=self.holes, reason=...)",
    ),
    LintInfo(
        "cnc-tap-depth", "warning", _DRILLED,
        "a blind tapped hole drilled less than 0.5·D past its thread (Hubs), the thread its hole.tapped(..., "
        "thread_length=) or else the hole's whole depth (an error under shop \"self\")",
        "drill it 0.5·D past its thread, Holes(hole.tapped(M3, thread_length=8*mm), 9.5*mm, ...), or a shorter "
        "thread; or allow('cnc-tap-depth', on=self.taps, reason=...)",
    ),
    LintInfo(
        "cnc-thread", "info", _DRILLED,
        "a tapped thread under M6 (Hubs recommends M6 or larger; M1 feasible)",
        "an M6 where the part allows it, or a thread insert",
    ),
    LintInfo(
        "cnc-hole-entry", "error", _DRILLED,
        "where a drill starts, read on the finished part: a face leaning more than 10deg from square to the hole (it "
        "skates; Zonda), unless the hole has a flat counterbore; or something nearer behind its mouth than the "
        "shortest standard drill is long (DIN 1897). A hole that comes out is read from its better end",
        "cut a flat for it to start on, or make room for the drill; or allow('cnc-hole-entry', on=self.holes, "
        "reason=...) naming a guide or a right-angle head",
    ),
    LintInfo(
        "cnc-inside-corner", "error", _CNC,
        "a concave edge along a setup axis between two faces parallel to it (sharp: an error, no cutter leaves r = 0 "
        "and no dog-bone relieves it), or a concave cylinder along an axis spanning under half a turn (its radius "
        "under a third of its height, Hubs, or under 1.25 x the [cnc] cutter's radius: a warning); a slot's end or a "
        "bore (half a turn or more) is the pocket-depth rule's, never a corner; an edge one of whose faces is reached "
        "along its own normal is a floor edge for that setup, not a corner, when the pocket there is within 4 x (the "
        "part then needs that setup: cnc-setups counts it), and so is a fillet beside such a floor (past 4 x the "
        "pocket-depth rule reads that floor instead); Holes faces never",
        "round it (a fillet, a rounded sketch corner), or where the cavity is too narrow for that radius round its end "
        "fully (a slot's end, Sketch.slot), or relieve it with a dog-bone; or allow('cnc-inside-corner', on=..., "
        "reason=...)",
    ),
    LintInfo(
        "cnc-pocket-depth", "warning", _CNC,
        "a floor facing a setup axis below the part's top, some of it reached along it: its depth over its pocket's "
        "narrowest width, read halfway between the floor and the next level up, the least of the double-normal "
        "chords across its walls, a concave cylinder's own diameter (a dog-bone, a slot's end) and the largest "
        "inscribed circle; the depth to the cavity's rim (the top of its own walls, those the floor reaches through its "
        "concave edges, and on through a step above narrower than a Ø16 holder centred over it, to what stops the "
        "holder: aicad's choice), never the part's top; a floor that is also a wall along another axis reaching it "
        "(a side-open slot's blind end) is read along the better one, each failing axis named (a run through the part "
        "counts only within 4 x its width); a round bottom's lowest line is its floor; an open cavity with "
        "no two walls facing is a step, not a pocket; a cut through the part is not read (a limitation: from both "
        "faces its reach halves, which can still be past 4 x); past 4 x (Hubs)",
        "a shallower pocket, or wider where it is narrowest; or allow('cnc-pocket-depth', on=..., reason=...)",
    ),
    LintInfo(
        "cnc-thin-wall", "error", _DRILLED,
        "the double-normal chords through material between faces, a tapped hole grown to its thread's major diameter; "
        "metal warns under 0.8mm and errs under 0.5mm, plastic (wood and MDF too, assumed) 1.5 and 1.0mm (Hubs)",
        "move the features apart or thicken what is between; or allow('cnc-thin-wall', on=..., reason=...)",
    ),
    LintInfo(
        "cnc-tall-wall", "error", _CNC,
        "a flat wall that stands free, both its faces rising from the part: how far its free edge is from what holds "
        "it, over its thickness; a warning past 10 x (Xometry), an error past 15 x (RapidDirect); a curved wall is not "
        "read",
        "a shorter or thicker wall, or a rib; or allow('cnc-tall-wall', on=..., reason=...) naming what "
        "holds it",
    ),
    LintInfo(
        "cnc-undercut", "error", _CNC,
        "a face some of which no setup axis reaches: rays from it along each axis it does not face away from meet the "
        "part (Regli et al., DFMXpress); a face several axes reach between them (a ball) is shared; a slot open at "
        "both ends reads as reached along it",
        "open it to an axis, or allow('cnc-undercut', on=..., reason=...) naming the special cutter (a T-slot or "
        "dovetail cutter)",
    ),
    LintInfo(
        "cnc-setups", "info", _CNC,
        "the fewest setup axes that reach every reached face (an exact set cover of the six), and one of the axes "
        "each floor edge read as another setup's needs (the blind end of a side-open slot), past two (a design "
        "choice), naming what needs each setup: the features whose faces (or floor edges) it alone of them reaches",
        "move or open a face to an axis already used",
    ),
    LintInfo(
        "cnc-size", "warning", _CNC,
        "the part's box, any way round, against the largest part the mill takes: [cnc] travel, or where that is unset "
        "Hubs' largest (2000 x 1500 x 200 or 1500 x 800 x 500mm in aluminium, brass, copper, plastic and wood, 1200 x "
        "800 x 500mm in any other metal); of a part another process made, the box of the faces milled on it",
        "split it into parts that join, set [cnc] travel to the shop's own, or allow('cnc-size', reason=...) naming "
        "the machine",
    ),
    LintInfo(
        "cnc-stock", "info", _CNC,
        "a metal part's box against Gleich C250's cast-plate grid (5 to 80mm; a block past it) and Hubs' 3mm "
        "blank allowance, its mass against its blank's",
        "a thickness on the grid saves facing",
    ),
    LintInfo(
        "cnc-acute-edge", "info", _CNC,
        "an edge whose material angle is under 45deg (a knife edge: a design choice), from its two faces' normals",
        "move the features apart, or break the edge",
    ),
    # R2: the face a rail is screwed to (a tree lint, `aicad.kits.machining.kernel.cnc_lints.TREE_LINTS`)
    LintInfo(
        "rail-datum", "info", ("cnc",),
        "a cnc part's face a mech kit Rail stands on: skim it flat to 0.05mm per 200mm (Hiwin MG, Z0/ZF; halved for "
        "Z1 or two rails on one face)",
        "call the face a datum on the drawing and skim it after roughing",
    ),
)

TURN_LINTS = (
    # the turning lints (`aicad.kits.machining.kernel.turn_lints`, `aicad.kits.machining.turn_rules`)
    LintInfo(
        "turn-stock", "info", _TURN,
        "the round bar a turned part is cut from: its diameter about its turn axis and its length, the next bar a "
        "stockist carries 2mm over the diameter, 5mm over the length, and the part's mass against its blank's",
        "turn it smaller to fit a smaller bar, or allow('turn-stock', reason=...) naming the stock",
    ),
    LintInfo(
        "turn-size", "warning", _TURN,
        "a turned part's diameter about its turn axis and its length against the largest the lathe takes: [turn] swing "
        "and length (Hubs' largest, 431 and 990mm, unless set)",
        "split it into parts that join, set [turn] to the shop's own, or allow('turn-size', reason=...) naming the "
        "machine",
    ),
    LintInfo(
        "turn-slender", "error", _TURN,
        "the longest stretch of a turned part's outside no wider than a diameter, over that diameter: a warning past "
        "10 x (it needs a steady rest), an error past 20 x (CADEM); a stretch left the size of the bar is not turned",
        "make it shorter or wider, or leave it the bar's size; or allow('turn-slender', reason=...) naming what "
        "holds it",
    ),
    LintInfo(
        "turn-off-axis", "info", _TURN,
        "the faces a lathe does not turn about the part's turn axis: a plane not square to it, a cylinder, cone, sphere "
        "or torus off it, any other surface but a modelled Thread's (a cross hole, a flat, a keyway)",
        "allow('turn-off-axis', on=..., reason=...) naming the second setup (a drill press, a mill, live tooling)",
    ),
)

GEAR_LINTS = (
    # the gear-cutting lints (`aicad.kits.machining.kernel.gear_lints`, `aicad.kits.machining.gear_rules`)
    LintInfo(
        "gear-runout", "error", ("gear",),
        "a shoulder wider than a toothed band's root closer along the axis to the teeth's end than the cutter needs: "
        "a hob's run-out, sqrt(h (D - h)) / cos(helix) for teeth h deep and a hob of outside diameter D (by module, "
        "typical, or the class's hob_d), or a shaper's over-travel (2.5mm + 0.5 module) into a relief groove",
        "move the shoulder off, turn it below the root there, shape the teeth (gear_method = \"shape\") over a relief "
        "groove, or allow('gear-runout', on=..., reason=...) naming how the teeth are cut",
    ),
    LintInfo(
        "gear-keyway", "warning", ("gear",),
        "a hub keyway (faces neither turned nor teeth that meet a bore on the axis) that does not run the bore's whole "
        "length or is not parallel to the axis: a broach can't cut it",
        "run it through the bore along the axis, slot it, or allow('gear-keyway', on=..., reason=...) naming how",
    ),
    LintInfo(
        "gear-teeth", "info", ("gear",),
        "each toothed band read off the body (faces a lathe does not turn, all round the axis on one stretch and "
        "ring): its method (gear_method, hob by default), module, teeth and helix (from the part's GearSpec where "
        "it has one), face width, root and tip, and the room its cutter needs past each end",
        "nothing: it says how the teeth are cut; a gear part with no teeth found is a turned part (process = "
        "\"turn\")",
    ),
)

BLUE = "#4A78A8"  # decision 15: machined steel blue

CNC = Process("cnc", "CNC machining (metal or wood)", "cnc",
              ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-hole-entry", "cnc-inside-corner",
               "cnc-pocket-depth", "cnc-thin-wall", "cnc-tall-wall", "cnc-undercut", "cnc-setups", "cnc-size",
               "cnc-stock", "cnc-acute-edge", "hole-edge"),
              lints_module="aicad.kits.machining.kernel.cnc_lints", lint_infos=CNC_LINTS, machined=True, plate=True,
              in_house=True, later=True, build="aicad.kits.machining.kernel.cnc_lints:storing", tolerance=True, colour=BLUE,
              reach=REACH,  # Hubs' 4 x pocket and the Ø16 holder: the core's reach and setups reading's rules
              print_pose=False,  # export --each writes its STEP as modelled, for CAM (router probe)
              gear_backlash=0.05 * mm,  # G1: a cut gear's backlash, typical, where [fits] gear_backlash is unset
              # the setups and the stock read the whole part
              scopable=("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-hole-entry",
                        "cnc-inside-corner", "cnc-pocket-depth", "cnc-thin-wall", "cnc-tall-wall", "cnc-undercut",
                        "cnc-acute-edge", "hole-edge"),
              # Hubs' feasible lines (and every recommended one under a shop of "self")
              errors=("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-hole-entry", "cnc-inside-corner",
                      "cnc-pocket-depth", "cnc-thin-wall", "cnc-tall-wall", "cnc-undercut"),
              blank="aicad.kits.machining.kernel.cnc_lints:blank",
              # a blind tapped hole's drill past its thread and the wall under it (a clip's tapped hole, on any host
              # the shop taps); a maker's material families (aicad.supply)
              tapping="aicad.kits.machining.cnc_rules:tapping", families="aicad.kits.machining.cnc_rules:material_family",
              grow="aicad.kits.machining.cnc_rules:grow_rules")

# turned on a lathe from round bar about the part's turn axis (`turn_axis_of`); its drilled holes as a milled part's
# (`aicad.kits.machining.kernel.turn_lints`)
TURN = Process("turn", "turned on a lathe from round bar (its axis the part's turn_axis, +z by default); cross "
               "holes and flats drilled or milled after", "turn",
               ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-hole-entry", "cnc-thin-wall",
                "turn-stock", "turn-size", "turn-slender", "turn-off-axis", "hole-edge"),
               lints_module="aicad.kits.machining.kernel.turn_lints", lint_infos=TURN_LINTS, machined=True,
               tolerance=True, turned=True, later=True, reach=REACH,
               scopable=("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-hole-entry",
                         "cnc-thin-wall", "turn-off-axis", "hole-edge"),
               errors=("turn-slender",), blank="aicad.kits.machining.kernel.turn_lints:blank")

# a blank turned on a lathe, its teeth then hobbed or shaped (its class's `gear_method`,
# `aicad.kits.machining.gear_rules`): the turned part's lints, and the cutter's room and the hub's keyways
# (`aicad.kits.machining.kernel.gear_lints`)
GEAR = Process("gear", "a gear: its blank turned on a lathe about its turn_axis (+z by default), its teeth hobbed or "
               "shaped (gear_method), a hub's keyway broached", "turn",
               ("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-hole-entry", "cnc-thin-wall",
                "turn-stock", "turn-size", "turn-slender", "turn-off-axis", "gear-runout", "gear-keyway", "gear-teeth",
                "hole-edge"),
               lints_module="aicad.kits.machining.kernel.gear_lints", lint_infos=GEAR_LINTS, machined=True,
               tolerance=True, turned=True, reach=REACH,  # its blank is turned
               # the teeth's info reads the whole part
               scopable=("cnc-hole-depth", "cnc-small-hole", "cnc-tap-depth", "cnc-thread", "cnc-hole-entry",
                         "cnc-thin-wall", "turn-off-axis", "gear-runout", "gear-keyway", "hole-edge"),
               errors=("gear-runout",),  # a gear's shoulder in its cutter's way
               blank="aicad.kits.machining.kernel.gear_lints:blank",
               part_check="aicad.kits.machining.gear_rules:check_part",
               drawing="aicad.kits.machining.kernel.gear_lints:drawing_notes")

PROCESSES = (CNC, TURN, GEAR,)  # the kit's `processes`, in this order
