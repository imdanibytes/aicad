"""`aicad help holes` (M6a spec §6): the hole vocabulary's reference, the text the CLI prints and the MCP resource
`aicad://reference/holes` serves. Every snippet in it is built by `tests/holes/test_discovery.py`. Pure Python: never
imports OCP or `aicad.kernel`."""

_LINES = (
    "aicad holes: name the screw, insert, shaft or panel part and what the hole is for; aicad resolves every number "
    "(from aicad import hole)",
    "",
    "The vocabulary (each a HoleSpec; Holes(spec, at=...).through(face) cuts it at the size its part's process builds)",
    "  hole.clearance(screw, fit=\"normal\", seat=None, recess=None)  a screw passes: ISO 273's bore (fits "
    "close|fine|H12, normal|medium|free|H13, loose|coarse|H14)",
    "    seat=\"counterbore\": a socket head (M3): DIN 974-1's diameter (M3 6.0mm), the head's height + recess deep",
    "    seat=\"countersink\": a flat head (M3_FLAT, M4_FLAT, M5_FLAT, M6_FLAT: ISO 10642, 90deg): a cone at the "
    "head's own angle, its mouth widened so the head sits recess below the surface",
    "    recess: how far the head's top sits below the surface, with a seat only (None: 0.2mm, just below flush; "
    "recess=0.3*mm with seat=, else bad-hole)",
    "    d=5*mm: a maker's own hole (screw_fits passes any screw thinner); named=True with it where the maker's "
    "drawing names the screw for a hole no wider than it (Omron D2F: hole.clearance(M2, d=2*mm, named=True)): the "
    "screw passes at no clearance, and screw_fits says so",
    "    slot=3*mm, along=\"x\": a slot, the bore's width and slot free along the part's x (u, v, x, y or z; a seat "
    "slotted with it, a counterbore its own stadium; no countersink): screw_fits passes a screw anywhere along it "
    "and says how far it sits from the middle, reach tries its head at both ends, the fab hole tables list it as a "
    "slot (its width, length and free travel), and trips reads it as a switch's mount set at assembly "
    "(LimitSwitch(adjusted=True))",
    "  hole.tapped(screw)  a threaded hole, screw a catalog screw or thread.metric(\"M10\"): on an FDM part its "
    "thread is modelled (the bore D1 + 2 x [fits] thread, the groove along a true helix, 90deg countersinks at the "
    "open ends; M5 and up); elsewhere the tap drill d - P (M3 2.5mm) and the thread (M3x0.5) as metadata, unless "
    "modelled=True",
    "    thread_length= (R2): a blind tap's thread from its mouth, the drill going on deeper: Hubs' 0.5·D unthreaded "
    "below it (hole.tapped(M3, thread_length=8*mm) in a hole 9.5mm deep); screw_fits engages the thread only, and a cnc "
    "part's blind tap drilled less than 0.5·D past its thread warns cnc-tap-depth (aicad help lints)",
    "  hole.pilot(screw, kind)  a screw makes its own thread in a print: kind=\"forming\" 0.8·d (EJOT), "
    "kind=\"machine\" the tap drill + 0.1mm (on a machined part the same sizes: a tap drill or a thread-forming "
    "screw's hole, which explain() notes; hole.tapped records the thread)",
    "    material=, wall= (a moulded boss): a thread-forming screw for plastics (PT_K22 to PT_K50, EJOT PT / Plastite) "
    "or material= with kind=\"forming\" reads EJOT's table by plastic (ABS: pilot 0.8·d, boss 2·d, 2·d engaged; PA 6, "
    "PC, PP, POM ...): the pilot, a pilot wall of the boss's, the engagement; wall= the part's nominal wall, so a boss "
    "wall over 60% of it notes mould-boss-sink (hole.pilot(PT_K30, \"forming\", material=\"abs\", wall=2*mm))",
    "  hole.clinch(item)  a PEM self-clinching nut or standoff (CLS-M3-1, SO-M3-8, BSO-M3-10, TSO-M3-8) pressed into a "
    "sheet: the maker's mounting hole, nothing added; the sheet-clinch lint holds the sheet to its least thickness and "
    "the hole's centre to its least distance from an edge or a bend. Place it with aicad.parts' ClinchNut(name) or "
    "Standoff(name) (riding on the sheet: self.ride(nut, on=self.chassis)); a screw into its thread "
    "(hole.clinch_thread(item), the part's own) is found and sized by the fab pack as into a tap",
    "  hole.insert(insert)  a heat-set insert (M3_HEATSET): its hole, blind, its length + 1mm deep",
    "  hole.bore(shaft, fit=\"snug\", shoulder=None, flat=None)  a Shaft (D_SHAFT_6, with its flat: a D-bore; SHAFT_1_4), a "
    "Bearing's OD (the mech kit's ball_bearing(\"608\") too), a linear bearing's (LM8UU, or a LinearBearing part) or a "
    "diameter (6*mm); fit press, snug or slide; a printed bearing seat is hole.bore(BEARING_608, fit=\"press\") "
    "(22.1mm), while fit() is the old helper for a machined seat or an explicit allowance (no_interference(allow=)); "
    "shoulder=True leaves the bearing's own retaining lip at the far end (a ball bearing's housing shoulder, NSK's Da "
    "max; a linear bearing's, midway between rod and outside, typical), shoulder=12*mm a lip of that diameter: the seat "
    "as deep as the bearing is long, the lip through, its thickness the under seat check; the FDM lip opening is the "
    "bearing maker's Da max + 0.2mm ([fits] hole), the open bearing's (the shielded 688ZZ has its own)",
    "  hole.panel(part)  a panel-mount part's hole, through its wall (PANEL_M8, a Pepperl+Fuchs M8 sensor "
    "connector's cutout with its anti-rotation flat; PANEL_M12; JACK_712A, a Switchcraft DC barrel jack: aicad "
    "catalog jack)",
    "  hole.nut_trap(screw, depth=None, slot=None, roof=\"bridge\", inset=None)  a captive nut (D1): hole.nut_trap(M3) "
    "is a hex pocket 5.5 + [fits] nut 0.3mm across flats (ISO 4032's nut + its play, on every process), the nut's "
    "thickness + 0.5mm deep (2.9mm), M3's clearance bore through; across a horizontal FDM axis a flat faces the print "
    "direction (a short bridge); faces pocket (the hex's sides and floor) and slot",
    "    slot=\"+v\", inset=6*mm: a captive nut, buried 6mm below the face, dropped in through a slot out of the part "
    "toward +v of the drilled face (it stops where it first comes out; until=\"all\" on the Holes goes on through everything that way); "
    "roof=\"bridge\" (default) leaves one layer over the bore where the pocket's floor prints as a ceiling (the "
    "hole drilled along the print direction: drill it out after printing), roof=None leaves it open; "
    "screw_fits(M3, 10*mm, through=..., into=self.base.trap) checks the screw reaches a pitch past the nut",
    "    a trap whose bore runs on into another cut (a bore, a slit; a slotted trap in a clamp) may note "
    "hole-through-everything and cut on through all the part: give depth=, the span from its face to where it "
    "should stop; the pocket is a hex, across corners 2/√3 of across flats (M3 5.8 and 6.7mm, M4 7.3 and 8.4mm with "
    "the play): a nut trap's explain() gives both, for the wall beside it",
    "  hole.dowel(pin, fit=\"press\")  a dowel pin's hole (a DowelPin, its spec or \"ISO 8734 2\"): press reamed H7, "
    "slip F7 (the class on the drawing); a print takes the press or slide allowance instead",
    "  a WoodScrew (WOOD_8_PAN) takes hole.clearance (its shank hole; seat=\"countersink\" for a flat head) and "
    "hole.pilot(screw, \"hardwood\" | \"softwood\"); the fab pack finds the screw and its stock inch length",
    "  mech.belt_clamp(width=6*mm, teeth=8)  a printed tooth clamp for a GT2 belt's end (a slot, ridges on its -v "
    "wall); a port on it is a mech.Belt end (aicad help belts)",
    "  a flat (a Shaft's or a PanelPart's) is measured across the flats: from the flat to the far side of the hole, "
    "the D's height (PANEL_M8: 7.1mm, 7.3mm printed)",
    "  a D's flat faces +v of the drilled face, and a face's v follows its sketch's turn (a sketch turned 180deg "
    "flips the flat, with no message): flat=\"+y\" pins it, the part's own \"+x\" to \"-z\" (the part of that "
    "direction lying in the face's plane: a turned sketch leaves it; one along the hole's axis is a bad-hole) or the "
    "face's \"+u\", \"-u\", \"+v\", \"-v\" (as a nut trap's slot=): hole.bore(D_SHAFT_6, flat=\"+y\"); it "
    "also stays put across a horizontal FDM axis, where an unaimed D turns its flat up the print",
    "  spec.explain(process=) says how each number came about for a part of that process, with its sources (a "
    "Holes feature resolves its spec for the part it is on): "
    "print(hole.clearance(M3_FLAT, seat=\"countersink\").explain(process=\"fdm\"))",
    "  holes matched to a part: drill(self.base, \"tray_taps\", hole.tapped(M4), under=self.tray.screws) in an "
    "Assembly's build(), after the tray is placed, puts a spec hole in the base on each of the tray's hole axes "
    "(side=\"far\": from the base's other face), named base.tray_taps for every check (docs/guide/assemblies.md)",
    "  your own hardware: Bolt(..., head=\"flat\", head_angle=90*deg, pitch=0.5*mm), Insert(..., min_wall=1.6*mm), "
    "Shaft(name, d, source, flat=None), PanelPart(name, thread, hole_d, panel_min, panel_max, source, flat=None); "
    "the catalog's: aicad catalog shaft, aicad catalog \"m3 flat\"",
    "",
    "The process is applied once, per part (its own process, else an ancestor's, else [project] process)",
    "  fdm: every circle and D but a bore's (a D's flat too) and every countersink mouth + [fits] hole (0.2mm; 0mm "
    "for a slicer that compensates holes); a bore, round or D, + its fit's own allowance instead (press 0.1, snug "
    "0.25, slide 0.4mm, on the flat too), never smaller than the shaft; a pilot as printed, nothing added",
    "    a plain round hole (no seat, no flat) whose axis lies within 1deg of horizontal is cut as a teardrop: its "
    "sides at the profile's max_overhang, its point clipped 1.2·r above the centre; Holes(..., teardrop=False) keeps "
    "it round; seats never are",
    "    a D (a D-bore, a panel D: PANEL_M8 in an upright wall) across such an axis turns its flat up the print and its "
    "round part rises in the teardrop's sides to the flat, a short bridge: no potential-overhang, no allow() (a D "
    "across any other axis, a knob's bore, keeps its flat on +v; teardrop=False keeps a plain D); when that turns "
    "the flat away from the face's +v the build says which way it faces (info hole-flat-turned): turn the shaft "
    "or part to match, or it meets the round side; a flat or clip wider than a 10mm bridge is linted as one",
    "  none, cnc, sls: the nominal sizes, nothing added (a drilled board's M3 holes: 3.4mm normal, 3.2mm close); a "
    "machined bore names its ISO 286 class (snug, slide: H7; press: give the interference on the drawing); the "
    "shaft's half is self.fit(self.seat, \"k6\") on the feature that makes it (a bore's own, self.fit(self.hole, "
    "\"H7\")), read against its mate by mech.fits_ok(self) and drawn Ø15 k6 (+0.012/+0.001)",
    "  fdm / nominal: M3 3.6 / 3.4; M3_FLAT mouth 7.32 / 7.12, 1.86 deep; M3 counterbore 6.2 x 3.2 / 6.0 x 3.2; "
    "M3_HEATSET 4.2 x 6.7 / 4.0 x 6.7; D_SHAFT_6 snug 6.25, flat 4.75 / 6.0, flat 4.5",
    "  depth: an insert's blind, everything else through the material it starts in, stopping where it first comes "
    "out (a panel hole in a box's front wall leaves the back wall whole, as Holes(3.4*mm) does; until=\"all\" goes "
    "through every wall); depth= is the whole hole's, seat included; faces wall, "
    "bottom, start and seat (a counterbore's floor and wall, a countersink's cone)",
    "    to go through several walls (a fork, a clevis, a housing's two bearing walls), give until=\"all\", or "
    "drill each wall's face; a blind depth= that runs out of its wall and into more material is the warning "
    "cut-second-wall, flagging the hole (a pattern's instance, else the feature: allow('cut-second-wall', "
    "on=self.cross[2], reason=...) covers that one); Holes(d, depth, until=\"all\") says it is meant, to that depth "
    "through every wall on the way (a cross drilling through a gallery on to a riser), with no warning; a hole that stops short of more material on its axis says so (info hole-stops-at-wall, "
    "with the span and the faces it meets there); it comes out where all of its section has (a rib under part of it "
    "is cut, a cross bore inside it does not end it), and a side wall grazing only its edge does not carry it on "
    "(the note says that material runs on)",
    "  Holes(3.4*mm) is today's hole: no allowance, no teardrop, no checks; with no depth it stops at its wall too",
    "",
    "Checks: a spec-made Holes adds its own to its part's checks, named <feature>: <kind> (inserts: insert wall); a "
    "failure names the hole and its fix: by its path, then, of several at= on one face, its place and offset "
    "(kit.case.inserts hole 0 at (-11mm, -11mm), the worked case's below), or a pattern instance's path[i] "
    "(enclosure.case.inserts[2]: one at= through a pattern's faces)",
    "  insert wall  material round an insert's hole >= the insert's min_wall (Ruthex: M3 1.6mm)",
    "  pilot wall  material round a pilot >= 0.5·d (with material=: EJOT's boss wall, ABS 0.6·d)",
    "  under seat  material under a counterbore or countersink >= the profile's [fdm] min_wall (a resin part's "
    "[sla] min_wall or its resin's own; a machined part is held to [fdm]'s too; the message says so)",
    "  panel  the wall at a panel part's hole within its panel_min to panel_max",
    "  in an assembly's checks(), the holes of two direct children (or of a pattern's instance, self.lids[0].screws):",
    "    yield screw_fits(M3_FLAT, 8*mm, through=self.lid.screws, into=self.case.inserts)  coaxial within 0.2mm as "
    "placed; engages at least the insert's length - 1mm (a pilot 2·d, a tapped hole 1·d); does not bottom out; a "
    "failure names the stock length that fits, or, when none does, the nearest stock lengths and what each lacks "
    "or exceeds",
    "      the length is a socket head's under its head (ISO 4762), a flat head's overall (ISO 10642)",
    "    yield no_interference(self.pin, self.hub, allow=8*mm3)  an intended overlap (a machined press fit modelled "
    "with its interference) passes up to that volume; the overlap is always reported",
    "",
    "Refusals, at your line, naming the fix",
    "  unknown-hardware: an unknown fit name (it lists them); a size with no table (no counterbore for an inch screw: "
    "cut your own); a screw with no pitch for hole.tapped or a machine pilot (Bolt(..., pitch=0.5*mm))",
    "  bad-hole: a seat that does not match the head (M3 is a socket head: M3_FLAT for a countersink); "
    "hole.tapped(..., modelled=False) on FDM (a print cannot take a tap drill: leave modelled out for a printed "
    "thread); a negative "
    "recess, or one with no seat; a pilot kind or bore fit aicad has none of; a depth= no deeper than the seat; "
    "a nut trap shallower than its nut, a slot without inset= (or inset= without a slot)",
    "  bad-thread: hole.tapped below M5 on FDM (printed threads below M5 do not hold: hole.insert(M3_HEATSET) or a "
    "pilot); an inch screw modelled (aicad models ISO metric threads); under two pitches of material (aicad help "
    "threads)",
    "  bad-check-args: a screw_fits hole not for the screw's diameter, a seat not for its head, or not a clearance "
    "(through=) or insert, pilot, tapped or nut trap (into=) hole",
    "",
    "A worked case, a kit of parts (examples/enclosure builds a whole enclosure with the same calls: its lid printed "
    "plate down and drilled from its bottom face, its knob printed top down on a blind bore)",
    "  the case, printed: self.inserts = Holes(hole.insert(M3_HEATSET), at=corners).through(self.body.top)",
    "  the 3.2mm lid on it (1.34mm under each seat; 3mm leaves 1.14mm, under a 1.2mm min_wall): self.screws = Holes(hole.clearance(M3_FLAT, seat=\"countersink\"), "
    "at=corners).through(self.plate.top)",
    "  a knob on a pot's shaft: self.bore = Holes(hole.bore(D_SHAFT_6, fit=\"press\")).through(self.body.bottom) "
    "(through: a blind bore printed opening down has a ceiling, which potential-overhang flags)",
    "  a board (process = \"none\", drilled FR4): self.mounting = Holes(hole.clearance(M3, \"close\"), "
    "at=corners).through(self.board.top)",
    "  the assembly's checks(): yield screw_fits(M3_FLAT, 8*mm, through=self.lid.screws, into=self.case.inserts) "
    "(5.0mm into the 6.7mm hole); yield no_interference(self.knob, self.shaft)",
    "  print files, export --each: aicad export parts/case.py --format stl --each writes each part in its print pose "
    "(print_direction up, on z = 0) to out/print/<part path>.stl, a pattern's alike instances one file; a bought-in "
    "part (process = \"none\": the board) beside printed ones is skipped, and the reply says so; a machined part "
    "(process = \"cnc\") is no print: its STEP, as modelled in its own axes, goes to out/machine/<part path>.step "
    "whatever the format (the file a CAM program reads)",
)


def holes_text() -> str:
    """The text of `aicad help holes` and of `aicad://reference/holes` (no trailing newline): the vocabulary, the
    process rule, the checks, the refusals and a worked case."""
    return "\n".join(_LINES)
