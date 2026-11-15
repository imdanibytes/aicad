"""`aicad help stiffness` (R2 spec §9; MCP aicad://reference/stiffness): `structure.stiffness_ok`, the deflection at any
point of a structure (E6), first; then `tip_ok`, the tool tip's stiffness, its machine-tool case. The loop
and its two ends, the springs (guides, drives, the cutter, the spindle's nose, the motor), the joint table with each
row's evidence, the members' bands, the kinds, how to read a report (quoted from the router's own build) and act on a
straddle (which line to follow, the allow, every fix), the refusals, the accuracy evidence, the play, the first mode,
the cheapest missing measurement (a bracket coupon) and a worked weak-to-stiff example (the router's variants:
tests/test_r2_weak_router.py holds its numbers and the quoted report to the built ones). R3 (spec §7, plan Task 10):
the plate superelement, its term and its fallback; the section solve, its store and the warping band; how to read
the first mode's line; calibrating with a dial (measured=) and what its refusal means; the coupon's procedure; and
the validation machine (examples/htmcnc), told without its figures (tests/test_r3_htmcnc.py holds them). The
constants are read from the tables they describe; the kernel's (the gate, the mesh, the shear centre's 10%) are
held to theirs by tests/test_r3_help.py. Pure Python."""

GENERIC_EXAMPLE = "yield structure.stiffness_ok(self.arm.end, self.base, load=20 * N, within=0.05 * mm)"
TIP_EXAMPLE = ("yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, within=0.1 * mm, by=[x, y, z], "
               "name=\"wood\")")
# The worked example's stiff ends along Y (µm at 30N), as tests/test_r2_weak_router.py builds them; the router's
# with its cutter read at the cut's peak at the router's feed, 0.04mm a tooth: 30.5N with its radial share (the
# Onsrud's feed; the weak router's beam on its two single brackets alone, no end screws: was 880 and 870);
# "router_soft" the router's soft end along Y (the page says the pass's whole band)
WORKED = {"weak": 912, "two_z": 891, "router": 59, "router_soft": 390}  # fab gaps 2026-11-08: the spindle's nose read
# from its shaft (the plates superelements, with the nose rigid: 882, 861, 28.6 and 89.1)
# (T12 I2): lines of the router's wood report along X (examples/router, `aicad build parts/router.py`), in
# order, each a whole line but those ending in "…", cut there (the head's centre and target, and
# the cutter's fix, FIXES' printed in full below); tests/test_r2_weak_router.py holds each to a line of the built
# report (spaces collapsed). R3 Task 4: re-read from the build with the plates as superelements (the
# centre their compliance's middle, the first mode and the closing forces re-read); fab gaps 2026-11-08: re-read
# with the spindle's nose from its shaft, its first term
SAMPLE = (
    "tip_ok straddles: along x at x.plate -150mm, y.plate -150mm, x.z.plate -40mm: 0.071–0.4 N/µm (75.7µm–420µm at "
    "30N, …",
    "1. its nose from its shaft: Ø8, its last 40mm a Ø16 chuck on 2 x 608, 80 to 120mm apart, 55 to 80mm to the nut, "
    "the span the bare shaft to rigid (its rotor's core); 0.0997N/µm to 0.986N/µm at 30N (balls by Palmgren's "
    "contact, no play; the collet apart) (typical) 30.4µm–301µm 68%",
    "2. x.z.cutter: carbide rod 32.8mm out of its nut, stepped to whole at Ø3.81 (Mitsubishi 0.8·D; 1 flute: 0.6·D, "
    "assumed); read at the cut's peak, x1.02 across the tool (typical) 7.76µm–57.8µm 13%",
    "3. left: aluminium_6061, a plate (Ritz, its patches rigid at their screw centres to mean) (derived) 6.07µm–11.1µm "
    "4%",
    "omitted: y.spoil: the work: rigid, not priced; x.z.spindle's collet (the stiff end holds only if it is over 1.2 "
    "N/µm: Spindle(..., stiffness=)); x.screw's motor's holding stiffness (the stiff end holds only if it is over "
    "0.5N·m/rad: Nema(..., holding=))",
    "play, apart: x.screw's nut ≤ 50µm (THK General Catalog A15-19, Table 13); y.plate on y.bed's rails ≤ 3µm (Hiwin "
    "Z0's clearance); x.z.plate on x.z.bed's rails ≤ 3µm (Hiwin Z0's clearance)",
    "decides: x.z.spindle's nose and x.z.cutter together (at their stiff ends they settle the straddle, the soft end "
    "then 99.3µm; …",
    "terms: 14 derived, 2 typical, 8 unverified, 8 bounded, 2 omitted; outer bounds a mechanism at x.plate -150mm, "
    "y.plate -150mm, x.z.plate -40mm (pinned) to 0.4 N/µm (rigid)",
    "first mode 38.9Hz (lumped; Dunkerley 24.6 ≤ f ≤ Rayleigh 116)",  # was "≤ 56.9Hz (Rayleigh, …)"
    "stays closed: the joint left–x.bed (4 M5) with ≥ 55.3N a screw; the joint x.mplate–x.bed (4 M5) with ≥ 50.6N a "
    "screw; the joint x.z.bed–x.plate (4 M5) with ≥ 35N a screw; ...: screw_fits(..., torque=)",
)
MODE_SAMPLE = next(line for line in SAMPLE if line.startswith("first mode "))  # the page's first mode, the build's
PLATE_SAMPLE = next(line for line in SAMPLE if line.startswith("3. left: "))  # a plate superelement's term
# the router's reports print no cross line now (each under 10% of its direction's motion); the weak
# router's along y does
CROSS = "cross: 3.27e+03µm across it at the centre (63%)"  # the weak router's report, along y
COUPON_ARM = 200.0  # mm: the bracket coupon's arm
COUPON_LOAD = 9.81  # N: 1kg on it
BRACE_K = 15e3  # N/mm: a brace's axial path, two T-nuts at about 30kN/mm in series with the strut (the research's)
BRACE_A = 100.0  # mm: the research's example, from the corner
WIDTH = 116


def coupon_tip(end: str = "centre") -> float:
    """How far 1kg on a 200mm arm moves the arm's end (mm) on one 2020 bracket at its row's `end` (centre, soft,
    stiff)."""
    from aicad.structure.joint_springs import bracket

    return COUPON_LOAD * COUPON_ARM / getattr(bracket(20.0), end)[4] * COUPON_ARM


def stiffness_text() -> str:
    """The page."""
    from aicad.parts.screw_data import SFU1204
    from aicad.structure import frame
    from aicad.structure.data import STUBBY, preload
    from aicad.structure.joint_springs import (BRACKET_ROWS, K_SCREW, NUT_FACTOR, OUT_OF_PLANE, PINNED_LIMIT,
                                               SLIP_MU, T_NUT_SLIP, TWO_BRACKETS, brace)
    from aicad.structure.member_bands import BEAM_ASPECT, OUT_OF_PLANE_SOFT, PLATE_RATIO, SOFT_IN_PLANE, STIFF
    from aicad.structure.plates import CAP as PLATE_CAP
    from aicad.structure.plates import DEGREE as PLATE_DEGREE
    from aicad.structure.springs import (CLEARANCE_SOFTER, FEW_SOFT, FLUTE_STIFF, GUIDE_LATERAL, GUIDE_REVERSE,
                                         KINDS, MMC_FLUTES, PRELOAD_HOLDS, PRELOAD_P0, PUSH_PULL, WHOLE_SOFT)
    from aicad.structure.tip_data import (ACCURACY, CALIBRATION, CLASSES, FIRST_MODE_FLAG, FIXES, GUIDE_PLAY,
                                          MODE_OMITS)
    from aicad.kits.mech.tip import TARGETS

    rows = ", ".join(f"{s}-series {c / 1e6:g} kN·m/rad ({lo / 1e6:g} to {hi / 1e6:g}, {kind})"
                     for s, (c, lo, hi, kind) in BRACKET_ROWS.items())
    lat_soft, lat, lat_stiff = GUIDE_LATERAL
    p0 = PRELOAD_P0
    s_brace = brace(BRACE_K, BRACE_A)
    fixes = [f"    {cls}: {fix}; test: {test}" for cls, (fix, test) in FIXES.items()]
    sample = [f"    {line}" for line in SAMPLE]
    return "\n".join(_wrapped([
        "aicad stiffness: how far a point of a structure deflects under a stated load, against the tolerance you",
        "state (structure.stiffness_ok, aicad.structure); a machine's tool tip under its cut is its case (mech.tip_ok)",
        "",
        "structure.stiffness_ok holds any point against a ground part under a stated load, as a loop of springs and",
        "beams solved at each pose, not FEA: a bracket's end, a caliper's jaw under its clamp, an arm's tip. Each",
        "term's stiffness is a band (a stiff end, a centre, a soft end), never one number, each with its kind and its",
        "source; the verdict is three-way (fails even stiff, passes even soft, straddles naming what decides it).",
        "",
        "structure.stiffness_ok(point, ground, *, load, within=None, k=None, by=(), at=None, torque=None, name=None)",
        "  point: a child's frame port (self.arm.end); ground: the part it is measured against (self.base). The load",
        "  acts at the point and, equal and opposite, at its place carried into the ground: the loop between them is",
        "  what is checked, wherever the whole stands.",
        "  load: a force (20*N: along x, y and z in turn), or a Load or (x, y, z) force vector (that direction only).",
        "  within= the deflection allowed at that load, or k= the stiffness wanted; one, never both.",
        "  by, at, torque: as tip_ok's below (the slides that move the point or the ground, poses of your own, the",
        "  screws' torque).",
        "    " + GENERIC_EXAMPLE,
        "  Its report reads as tip_ok's below, in a structure's words: the ground omitted (rigid, not priced), the",
        "  accuracy line, no reference figures. A bar bonded to a block reads beam theory, F·L³/(3·E·I) across it",
        "  (tests/structure/test_e6_stiffness.py).",
        "",
        "mech.tip_ok is stiffness_ok at a machine's tool tip: it holds the cutter's tip against the work under a",
        "stated cut, and adds the tool at its point: the cutter read at its cut's peak, the spindle's nose, a dial's",
        "calibration (measured=) and the routers' reference figures. Everything from the loop on is the same for",
        "both. Reading its report and acting on a straddle: below, from a real build.",
        "",
        "mech.tip_ok(tip, work, *, load, within=None, k=None, by=(), at=None, torque=None, cut=None, measured=None,",
        "            name=None)",
        "  tip: a tool's tip port (self.x.cutter.tip), or a dial at the collet: tip=<head>.nut (self.x.spindle.nut,",
        "  the spindle's nose still read between its body and the nut); work: the part the work is held on",
        "  (self.y.spoil).",
        "  load: the cut (cutting_force's Cut: its in-plane resultant along x and y, its axial along z; a force",
        "  30*N along x, y and z in turn; or a Load). State the force you design to (aicad help cutting).",
        "  cut: the Cut beside a force (cut=cutting_force(...)): the loop stays at the force, or at the cut's mean where",
        "  that is more (a frame whose modes sit under tooth passing responds to the mean); the cutter is read at the",
        "  cut's peak (.peak: one effective tooth when fz is under twice the runout, cutting_force(..., runout=), else",
        "  the spindle's listed one, else 30µm assumed; its own mode far above). A Cut as load= holds the loop at its",
        "  means and the cutter at its peak over its mean. The report's load: line says so.",
        "  within= the deflection allowed at that load, or k= the stiffness wanted; one, never both. With neither it",
        f"  is refused, naming the research's derived cases: {TARGETS[0]}; {TARGETS[1]}.",
        "  by: the slides (mech.Slide) that move the tip and the work, each at its two ends and its middle, a vertical",
        "  one at its lowest (the router's x, y, z = self.x.travel, self.y.travel, self.x.ztravel);",
        "  at: one position instead. torque: the screws' torque where no screw_fits(torque=) in the same checks()",
        "  states it (a face-to-face joint closed below decompression is rigid).",
        "  measured: a dial test of the built machine, mech.Dial(along=\"x\", moved=0.06*mm, force=50*N,",
        "  resolution=0.01*mm, at=None) or a list, one a direction (at: one of the check's poses, a slide's to() or",
        "  its label; None the first). The joint terms' stiffness (face-to-face, bracket and bounded joints, less",
        "  what is given) is fitted by one factor so the band's centre reads the dial there, every other term at its",
        "  centre; the dial's resolution gives the factor's interval, and the check then reads the joints' rows the",
        "  dial loads on it, their placeholder rows and the rows it barely loads on their own ends, the rest on",
        "  their bands: \"calibrated: joints ×s (s0 to s1) ...\" in the accuracy line's place.",
        "    " + TIP_EXAMPLE,
        "",
        "The loop",
        "  The parts between the tip and the work: the blocks of the connection graph on the way from one to the",
        "  other. A dangling branch (a drag chain, its tray, a motor) is not on it: its mass is, in the first mode.",
        "  A bought block (a carriage, a BK10, a spindle) is rigid inside, and so is a stubby part (its longest",
        f"  extent under {STUBBY.value:g}x its mean thickness, its bores filled: a nut's block, a cap). A rail goes into "
        "its bed, a carriage into its plate; each pose moves the moving parts and re-places their guides, drives and "
        "sliding joints.",
        "  A slide with nothing driving it, loaded along its rails, is a mechanism: at the stiff end the check fails",
        "  (bad-load, \"declare its drive\": a mech.BallScrewPair in the same model); at the soft end that end reads",
        "  \"a mechanism at <pose>\" and the check never passes at its soft end: a straddle at best (warned,",
        "  stiffness-straddles). A belt-driven slide is refused (bad-load): a belt's",
        "  spring is R3's (R2 spec §10); check its frame with holds_ok(...) and its belt with mech.belt_ok.",
        "",
        "The springs",
        "  Guides: each carriage on its rail, radial from Hiwin's rigidity at its preload class (Z0, Z1,",
        f"  \"unbranded\"; ZF on a spec of your own, a clearance class: no preload), lateral {lat:g}x and reverse-radial "
        f"{GUIDE_REVERSE[1]:g}x ({lat_soft:g} to {lat_stiff:g}: "
        "NSK, Rexroth, Schneeberger); the radial",
        f"  row, roll k̄·r² and pitch k̄·L²/12 at their mean k̄ = {PUSH_PULL[1]:g}x ({PUSH_PULL[0]:g} to "
        f"{PUSH_PULL[2]:g}: a block's rows push and pull),",
        "  yaw at the lateral (derived, unverified). Carriage(preload=) states the class. A block carrying more",
        f"  across its rail than THK's {PRELOAD_HOLDS:g} x its preload P0 warns preload-exceeded, P0 by series and "
        f"class, each range at its top (MGN Z1 {p0['MGN']['Z1']:g}·C; HG Z0 {p0['HG']['Z0']:g}·C, ZA "
        f"{p0['HG']['ZA']:g}·C, ZB {p0['HG']['ZB']:g}·C); an MGN's Z0 and \"unbranded\" state no preload and never "
        f"warn. Past it the block runs toward its clearance curve (THK: {CLEARANCE_SOFTER:g}x softer), which no band "
        "end carries.",
        "  Drives: the screw's shaft A·E/a to its fixed support, the nut (each maker's K at its own C), the",
        "  support's bearings, the coupler's twist reflected through the lead; in series between the nut's holder and",
        "  the fixed support's.",
        f"  The cutter: a stepped carbide rod at its stiff end (flutes at {FLUTE_STIFF:g}·D, then the shank), the whole "
        f"stickout at {WHOLE_SOFT:g}·D at its soft (E 600GPa; Mitsubishi's, a {MMC_FLUTES}-flute end mill's figure); "
        f"under {MMC_FLUTES} flutes the soft end takes {FEW_SOFT:g}·D (assumed: the feasibility study's 1-flute case), "
        "and the report names the count. Read at a cut's peak, its term is scaled by the peak over the load (x1.02 "
        "on the router's wood check). A cutter past its collet's least insertion (ER: two thirds of its length) is "
        "refused; past the nut into the spindle's bore it needs Spindle(..., bore=).",
        "  The spindle's nose: Spindle(..., stiffness=) when measured, collet included. No maker publishes it: where",
        "  the spindle's catalogue row gives its shaft and bearings (SpindleShaft) the check reads the nose from them",
        "  (the overhung shaft on its two ball bearings, typical) and prints the collet's break-even apart; with",
        "  neither, the nose is left out and the check prints its break-even instead (the stiffness above which the",
        "  stiff end still holds).",
        "  The motor: Nema(..., holding=) when the drive's holding torque is the loop's (an unpowered axis).",
        "",
        "Joints: the joint table (each row with its evidence)",
        "  Face to face, screwed metal on metal: rigid below its decompression moment (n·F_p·b/6 about each row; four",
        "  M5 at 5kN across 60mm, 200N·m). With no torque stated its band runs from closed (rigid, its stiff end) to",
        "  zero preload (its soft end: Σk·z² about its compression edge, k "
        f"{K_SCREW[0] / 1e3:g}kN/mm a screw (Macillo), the low end of the research's {K_SCREW[0] / 1e3:g} to "
        f"{K_SCREW[1] / 1e3:g}, an unverified extrapolation), and the report's stays closed: line gives the preload "
        "that keeps it shut. With a torque stated (screw_fits(..., torque=0.5*N*m), or tip_ok(torque=); F = T/(K·d) "
        f"at K {NUT_FACTOR[0]:g}, the less preload) it is solved rigid at every band end: a moment past decompression "
        "only warns decompresses (M_u/M_dec,u + M_v/M_dec,v over 1), the band does not soften, and a shear past "
        f"μ·n·F_p warns slips (μ {SLIP_MU.value:g}, a placeholder).",
        f"  T-slot brackets in their plane: {rows}; two on opposite faces {TWO_BRACKETS[0]:g}x one ({TWO_BRACKETS[1]:g} "
        f"to {TWO_BRACKETS[2]:g}x); out of plane and in the member's torsion {OUT_OF_PLANE[0]:g}x in plane (pinned to "
        f"{OUT_OF_PLANE[2]:g}x, a placeholder): a single bracket in its member's torsion is a friction pivot about "
        "its leg's screw, pinned at its soft end.",
        "  Rows the table prices but tip_ok does not match in a model (a brace or a joining plate you add is a part on",
        "  the loop like any other, its screw groups joints): A joining plate Σk_s·r² over its T-nuts a leg (k_s "
        f"{T_NUT_SLIP[0] / 1e3:g}kN/mm, {T_NUT_SLIP[1] / 1e3:g} to {T_NUT_SLIP[2] / 1e3:g}, below slip; unverified at "
        "M5); a diagonal brace k_b·a²/2 at a from the corner, k_b its axial path (two T-nuts at about 30kN/mm in "
        f"series with the strut, about {BRACE_K / 1e3:g}kN/mm: {s_brace / 1e6:g} kN·m/rad at a = {BRACE_A:g}mm, "
        f"about {s_brace / BRACKET_ROWS[45][0]:.0f}x a 45-series bracket's {BRACKET_ROWS[45][0] / 1e6:g}; derived). "
        "Guler's tests and the research's joint table: derived or unverified, labelled.",
        "  A joint the table has no row for (a stubby part's group, the router's machined foot angles) is bounded,",
        "  not modelled: rigid at its stiff end; at its soft end EN 1993-1-8's nominally pinned limit, S·L/(E·I) = "
        f"{PINNED_LIMIT.value:g} over the member it joins (typical: the softest a joint can be and not be called "
        "pinned; about a member's own torsion aicad's extension). Never rigid at its soft end, never pinned inside "
        "the band: pinned only in the outer bound.",
        "",
        "Members",
        "  Beams as holds reads them (aicad help structure), sliced along their length, each slice's J the section",
        "  solve's (Sections, below).",
        "  A plate on the loop is a superelement, not sliced: a member (a section at least "
        f"{PLATE_RATIO:g}x as wide as deep, shorter than {BEAM_ASPECT:g}x its width along its member) that passes the "
        "plate gate (its two largest flat faces face away from each other and cover at least 80% of its flat area, and its "
        "volume over its outline's area times its thickness is at most 1.2) is one Ritz solve over its real outline "
        f"(Kirchhoff bending and plane-stress membrane, a degree-{PLATE_DEGREE} Legendre basis, its through-holes as "
        f"holes, its thickness the solid's own at each point, a boss capped at {PLATE_CAP:g}·t), condensed to the "
        "places the loop holds it: one multi-node element in the frame (a Super), its strain energy a term like any "
        "other. Its band is how its patches grip, not where it is held (the solve sees that): a screw group of three "
        "or more screws off one line is held rigid at its screw centres at the stiff end and by their mean (RBE3) at "
        "the soft; a carriage's screws and a drive support's are the mean over their screw centres at both ends, and "
        "a group of one or two screws (or of screws on one line) the mean over washer rings round them. The stiff end is that coupling's, not a proven bound: a clamped washer and its contact "
        "may be stiffer, and the term says so. A held rotation, a rigid ring or a rigid disc is never used (each "
        "locks the plate). The centre is the middle of the two ends' compliance.",
        f"  Reading its term (the report's \"{PLATE_SAMPLE.split(' (derived)')[0]}\"): kind derived, its band the two "
        "couplings, \"to mean\" the soft end; its patches all mean at both ends where no group holds it rigid. Its "
        "record's words name the degree, the outline, the patches (how many held rigid), a thickness cap (a boss read "
        "as a stiffening, not rigid), a one- or two-screw group carrying a moment (it doesn't converge in degree: a "
        "log singularity), and that it bends about its mid-plane (a one-sided pocket's offset is not modelled). Its "
        "fix and test are the plate's (below): a thicker plate, more screws in a group, or its patches nearer the load.",
        "  The fallback: a part the gate refuses (an angle such as the router's foot brackets, a rib or a boss over the "
        "gate's 1.2, a printed part, one held at under two places on the loop) keeps R2's plate band, as factors on its member's "
        f"bending compliance: x{STIFF:g} to x{SOFT_IN_PLANE:g} in its plane and x{OUT_OF_PLANE_SOFT:g} out of it, "
        f"x{STIFF:g} its stiff end (support along all four edges, Batista), x{SOFT_IN_PLANE:g} and "
        f"x{OUT_OF_PLANE_SOFT:g} its soft (corner points, Batista's and Li's plate solutions; point ties, the base's "
        "plate FE); read across its short span (wider than it is long) it is bounded, its soft end the feasibility "
        "study's Ritz factor at its aspect. Its term says so: \"<part>: <material>, a plate banded "
        f"x{STIFF:g} to x… (not a superelement)\", the record's words ending \"not a superelement (<why>)\", the gate's own reason. That band "
        "is far wider than a superelement's (R2's ends a factor of ten apart): a flat plate, its faces parallel and its ribs or bosses in "
        "a part of their own, is read by the solve instead.",
        "",
        "Sections",
        "  Each slice's torsion constant J is the warping-function solve's (sectionproperties, Prandtl–Saint-Venant by "
        "finite elements, meshed at a largest triangle of A/200), with its warping constant C_w and its shear centre, "
        "on every slice but a plain rectangle (Roark's, exact enough) and a circle or an annulus (πd⁴/32, exact). A "
        "drawn section reads its own solve, a drawn T-slot's too: the solve is of the section drawn, so it is that "
        "part's J (a catalogue Extrusion with its maker's It stays the recommended path). The class rule (Roark's "
        "equivalent rectangle, the open wall's ½∮t³/3, Bredt for a closed cell) is only the fallback where the solve "
        "fails, and the term's record says why.",
        "  Solves are kept in the solve store, outside the project: $AICAD_CACHE_DIR, else the user cache "
        "(~/.cache/aicad, ~/Library/Caches/aicad on macOS), sections/ and plates/ (the plates' condensed stiffness), "
        "keyed by the normalised outline (moved or mirrored, the same key) and the solver's version. A design's "
        "sections are solved once per machine, shared across projects; the store only saves time, never decides a "
        "result, and may be deleted.",
        "  A Misumi extrusion's It is the warping solve on its traced outline (Misumi publishes none): a single-module "
        "profile's (2020, 3030) ±7% (derived: the error of item's two profiles traced and solved the same way), a "
        "multi-module one's from its solve to 0.10·I (typical: its closed joint cells untested). A profile of your own "
        "gives its maker's It.",
        "  Warping: an open thin-walled member joined at both ends by spread screw patterns takes Vlasov's restrained "
        "warping at its stiff end (its twist with both ends' warping held, the torque entering at mid-span or at an "
        "end, where the loop's torque enters), St Venant's alone at its soft: restrained warping only stiffens, and a "
        "hobby joint seldom stops a section warping. Closed, solid and round sections take none. An open section whose "
        "shear centre lies more than 10% of its depth off its centroid says so in its term (\"a transverse load's "
        "twist is not modelled\": the frame's beams lie on their centroids).",
        "",
        "Reading the report: one block a direction, at its worst pose (runs of the router's wood check along x, as",
        "aicad build parts/router.py prints them in examples/router)",
        *sample,
        "  The head: the verdict, the pose, the band in N/µm and in µm at the load (stiff end–soft end, its centre)",
        "  and the target. The verdict, at each direction (x, y, z) over the poses: passes even at the soft end; fails",
        "  even at the stiff end (fails); else straddles (passes, warning stiffness-straddles). A soft end that is a",
        "  mechanism at some pose reads \"a mechanism at <pose>\" and never passes at its soft end: a straddle at",
        "  best, warned.",
        "  1. to 5.: the terms ranked by their share of the tip's compliance (strain energy) at the centre, each with",
        "  its kind and its own µm band, stiff end to soft; the record carries every term. The kinds: "
        f"{', '.join(KINDS)}; every term in the record has its kind, its band and its source, and no stiffness is "
        "printed without its band.",
        f"  cross: the tip's motion square to the load at the centre, shown when over 10% of it (the weak router along y: \"{CROSS}\").",
        "  omitted: each left-out term's break-even. Omitted terms give break-evens: on a straddle \"the stiff end holds "
        "only if it is over\" it, on a pass \"passes only if it is over\" it.",
        "  play, apart: each nut's and guide's dead band carried to the tip, never in the band (Play, below).",
        "  decides: (a straddle only) the smallest set of terms whose stiff ends, the rest at their soft ends, settle",
        "  it at every pose: one term alone, two or three together (each term alone is tried, then pairs and threes",
        "  of the 6 that move the soft end most), or \"no set of up to three settles it\": then test the loop itself,",
        "  a dial at the tip under a known load. Each term with its fix and its test.",
        "  terms: the kinds counted; outer bounds: every joint pinned as E1 pins it with every other spring at its",
        "  soft end (pinned), to every joint rigid with every spring at its stiff end (rigid). \"a mechanism at <pose>",
        "  (pinned)\": with the joints pinned the loop moves freely there, so that bound has no number; an outer bound",
        "  is never the band.",
        "  stays closed: an untorqued face-to-face joint's closure break-even, a preload a screw, not a torque:",
        f"  T = K·F·d (K {NUT_FACTOR[1]:g} to {NUT_FACTOR[0]:g}); an M5 at 0.5N·m holds "
        f"{preload(0.5, 5.0, NUT_FACTOR[0]):.0f}N at K {NUT_FACTOR[0]:g}: screw_fits(..., torque=0.5*N*m) states it.",
        "",
        "Acting on it",
        "  A fail names its top term and that term's fix (\"even the stiff end moves ..., the top term is <term>:",
        "  <fix>\"): apply it and build again. A straddle: follow decides:, not the top term. The ranking is share at",
        "  the centre; decides: is what settles the verdict, so the top term may be missing from it, or need a",
        "  partner, or no set of up to three may settle it (the router's aluminium x: then the line says so and names",
        "  the dial at the tip); on the router's wood x the spindle's nose is first (68%) and the cutter second",
        "  (13%), the two settling it together at their stiff ends. In turn: (1) apply a deciding term's fix, or state the torque a",
        "  joint asks for; (2) or run its test: a dial says where in its band the machine sits (aicad takes a measured "
        "Spindle(..., stiffness=) and Nema(..., holding=) for those terms, a coupon's Bracket(..., stiffness=) for a "
        "bracket's row, and a dial at the tip of the built machine, measured=, for every joint at once: below); (3) "
        "or allow it in the",
        "  build that yields the check, the reason naming what decides each direction and the test that settles it:",
        "    self.allow(\"stiffness-straddles\", reason=\"x: the spindle's nose and the cutter decide it; a dial at the nut, "
        "then at the tip, under a known side load says where they sit\")",
        "  A straddle passes with its warning, and the build keeps the warning until it is allowed. The check's other",
        "  warnings carry their own codes beside it (\"... (also play-exceeds: allow('stiffness-straddles', ...)",
        "  covers it with this check)\"): the one allow covers them all, so its reason speaks to each. No allow covers",
        "  a fail. Read the top term before buying stiffer rails: on the router the guides never decide.",
        "  Each kind of term's fix and test (a straddle's decides: and a fail's top term print the same):",
        *fixes,
        "",
        "Refusals",
        "  bad-check-args: no target, or both; a tip that is not a tip port. bad-load: a loop that does not close (where",
        "  the graph stops), a slide with nothing driving it at the stiff end, a belt-driven slide, a loop part with no",
        "  stiffness data (the material to add).",
        "  ill-conditioned: aicad refuses rather than guess; one code, two forms. It can't tell a free motion from a",
        "  soft one: on its kinematic reference (every member at one stiffness of its own free motions) the frame's "
        f"softest motions sit under its cut ({frame.FREE_CUT:g} of its stiffest) with no {frame.FREE_GAP:g}x gap to set "
        "the free ones apart, which only geometry makes (a modelling error to look for). Or it is too soft to read: "
        f"the loop's stiffness off its free motions has an estimated condition over aicad's {frame.tens(frame.TOO_SOFT)} (its "
        "deflection would be rounding: a wire-thin member). Each names the members it bends (the too-soft form from the "
        "loop's own response under the load): hold the motion (a drive, a joint, a support) if it is meant to be "
        "still, or give the slenderest of those members a stiffer section or a shorter span. A load drives a free "
        f"motion when its work on it is over aicad's {frame.DRIVEN:g} of itself (a mechanism), else it leaves it "
        "where it is. Met inside a straddle's search for its deciding set a refusal never aborts the "
        "check: decides: says it can't tell, and to test the loop itself.",
        f"  calibration-out-of-range: measured='s factor outside {CALIBRATION[0]:g} to {CALIBRATION[1]:g}x: the model "
        "misses a term; it names the omitted terms with the stiffness each would need, and what a dial reads that the "
        "model doesn't (play, the bench); a reading within a division of 0.3 or 3x reads s there. bad-check-args "
        "too: a dial whose resolution is over half its reading, a direction with no joint term, a dial the joints "
        "move under two of its divisions across 0.3 to 3x (it still says whether the reading lies outside the band, "
        "and then what the model omits).",
        "",
        "The accuracy",
        f"  {ACCURACY}.",
        f"  Reference classes: {CLASSES}.",
        "  The band is printed with this line beside it, never multiplied into it.",
        "",
        "Play",
        f"  Kept apart from the springs: a ball nut's axial play (THK, {SFU1204.play.value * 1000:g}µm unpreloaded, a "
        f"rolled SFU1204), a guide's clearance (Hiwin, the class's largest: Z0 {GUIDE_PLAY['Z0'] * 1000:g}µm, ZF and "
        f"unbranded {GUIDE_PLAY['ZF'] * 1000:g}µm). Play alone over the allowance warns play-exceeds. A preloaded "
        "(double) nut takes the nut's out; firmware backlash compensation acts only where the commanded direction "
        "reverses, never where the cut's force reverses on the nut (climb milling, a slot's cross-feed), so it is no "
        "reason to allow it; a dial at the plate under a reversing load measures it.",
        "",
        "The first mode",
        f"  A band at each direction's worst pose, \"{MODE_SAMPLE}\": every part on the loop but the work (and each "
        "part a slide carries off it) is a mass at its centre where it stands at the pose, with its own rotary "
        "inertia, carried rigidly from its own frame nodes (their mean: a plate's attach nodes, a member's along its "
        "length). The machine is held where the bench holds it: the work, and each stationary loop part its standing "
        "feet (aicad.parts.Foot) carry, at its node nearest each foot; with no feet, the work alone. Unit loads at "
        "each mass's six motions and at the held nodes give the masses' compliance F, all at the bands' centres with "
        "the cutter at its own stiffness. The lumped mode is that model's own (λ_max of M½·F·M½); Dunkerley's trace "
        "is under it, Rayleigh's quotient on the direction's static shape over it, by construction (one stiffness, "
        "one mass model).",
        f"  Under {FIRST_MODE_FLAG:g}Hz the lumped mode warns low-first-mode. What the model leaves out lowers it: "
        f"{MODE_OMITS}. Static stiffness governs where a wall is cut, so a pass under the flag is allowable with a "
        "reason that says so. Chatter is not predicted (no source "
        "gives a hobby machine's damping).",
        "  Reading the line: the lumped figure is the one to act on, and the one the flag reads. Dunkerley's and "
        "Rayleigh's are bounds on that same model's mode, not on the machine's: every term sits at its band's centre, "
        "so the line is not a band over the stiffness bands, and the machine's own mode can sit outside it where the "
        "model leaves something out (the omissions above all lower it). Dunkerley far under the lumped figure means "
        "the model's higher modes sit near its first (its trace sums them all); Rayleigh far over it, that the static "
        "shape under the cut is not the mode's. What raises it: the terms the static report ranks first along that "
        "direction are the usual place to start (it is the same loop), or lighten what rides farthest out on it; a part's mass is read from its material and its solid.",
        "",
        "The cheapest missing measurement",
        "  The joints carry most of the band. A bracket coupon settles a row: two 2020 pieces, one bracket, a",
        f"  {COUPON_ARM:g}mm arm and a dial indicator, the load in the bracket's plane. The procedure: clamp one piece "
        "to the bench along its length; screw the other to its end at right angles with the one bracket, its screws "
        "at the torque you build with, into the same T-nuts; set the dial on the clamped piece (not the bench), its "
        f"stylus at the arm's end, {COUPON_ARM:g}mm from the corner, square to the arm in the bracket's plane; hang the "
        "load at that point, read, take it off and read again (the zero should return: if not, the joint slipped, and "
        "a slipping joint is no stiffness), and repeat three times, the mean the reading. "
        f"1kg on the arm's end moves it "
        f"about {coupon_tip():.1f}mm at the table's central figure ({coupon_tip('stiff'):.2f} to "
        f"{coupon_tip('soft'):.2f}mm across its 20-series row, {BRACKET_ROWS[20][1] / 1e6:g} to "
        f"{BRACKET_ROWS[20][2] / 1e6:g} kN·m/rad; the research reads a 2020 corner at about 1). Its reading is a "
        "stiffness: the arm turns δ/L for a moment F·L, so k = F·L²/δ, less the arm's own bend first (δ − F·L³/(3·E·I) "
        f"of the arm's piece); 1kg at {COUPON_ARM:g}mm moving {coupon_tip():.2f}mm reads "
        f"{COUPON_LOAD * (COUPON_ARM / 1000) ** 2 / (coupon_tip() / 1000):.0f}N·m/rad. State it on each bracket of "
        f"that kind, Bracket(\"HBLFSN5\", stiffness={COUPON_LOAD * (COUPON_ARM / 1000) ** 2 / (coupon_tip() / 1000):.0f}"
        "*N*m): tip_ok reads it in place of the table's row for that bracket in plane (out of plane and in "
        "torsion still 0.25x it, a placeholder pinned at its soft end, so its kind is placeholder). A dial at the tip "
        "of the built machine instead calibrates every joint at once (measured=, below).",
        "",
        "Calibrating with a dial (measured=)",
        "  The test: the machine built, the dial's stand on the work's table (on the work, not the bench, or the dial "
        "reads the bench too), its stylus at the tool's tip along one of the check's directions (a dial at the "
        "collet: tip=<head>.nut, as tip_ok(self.x.spindle.nut, ...), its nose still between the body and the dial, "
        "omitted with its break-even or Spindle(..., stiffness=)'s term); the axes at one of "
        "the check's poses (by=: a slide's ends and middle; name it at= by a slide's to(), or by its label as the "
        "report prints it); a known push at the tip along the stylus (a spring scale, or a weight over a pulley), "
        "large enough to move the tip at least twice the dial's division; push once first to take up the play, zero "
        "the dial, push, read and release, three times, one way only (a push both ways adds the play, which the fit "
        "would count as joint give), the mean the reading. Then:",
        "    mech.tip_ok(..., measured=[mech.Dial(along=\"x\", moved=0.06*mm, force=50*N, resolution=0.01*mm, "
        "at=self.x.travel.to(0*mm))])",
        "  The fit scales the joint terms (face-to-face, bracket and bounded joints, less what Bracket(stiffness=) "
        "gives) by one factor s so the band's centre reads the dial, every other term at its centre: the research puts "
        "60 to 70% of a machine's compliance in its joints, and they carry most of the model's error. Scaling every "
        "term instead would let a dial hide a missing one. The report's accuracy line for that direction becomes "
        "\"calibrated: joints ×s (s0 to s1) ... from a dial of ...\": s0 to s1 the dial's division read through the "
        "fit, the joints the dial loads named, the rows it barely loads and the placeholder rows on their own bands; "
        "a term all of whose rows took the interval reads kind calibrated. The other directions keep the accuracy "
        "line, so dial each direction you rely on.",
        f"  A refusal is a finding. calibration-out-of-range means no factor in {CALIBRATION[0]:g} to "
        f"{CALIBRATION[1]:g}x makes the model read the dial: the model misses a term, and scaling the joints further "
        "would hide it. Its message says which way. A dial softer than the model with its joints at 0.3x: a "
        "compliance the model leaves out, and the message lists each omitted term with the stiffness that alone would "
        "make up the gap (state it: Spindle(..., stiffness=), Nema(..., holding=)), and what a dial reads that the "
        "model doesn't (play, the bench, the dial's own stand). A dial stiffer than the model with its joints at 3x: "
        "a term read too soft (it names the largest others), or the dial isn't reading the loop the check models "
        "(where the dial and the push sit). Fix the model or the test; never move the reading, the pose or the force "
        "until it fits. bad-check-args: a dial whose division is over half its reading (a finer dial, or a larger "
        "push), a direction the check doesn't load or two dials along one, a pose that is none of the check's, a "
        "direction with no joint term to scale, or a dial the joints move under two of its divisions across 0.3 to 3x. "
        "That refusal still sets the reading against the model's band at the dial's pose: past its soft end it gives "
        "the gap and the omitted terms with the stiffness each would need, as calibration-out-of-range does (the "
        "model misses a term); under its stiff end, the terms that may read too soft; inside it, that the dial agrees "
        "with the model but can't narrow its band.",
        "",
        "Validation: a measured machine (examples/htmcnc)",
        "  aicad's own check of tip_ok against a real machine: HTMCNC's all-aluminium build, whose author measured its "
        "tip with a dial along X, Y and Z and at points up the frame. Its geometry is unpublished, so it is a "
        "reconstruction from its parts list and plate stock, every unknown fixed in examples/htmcnc/ASSUMPTIONS.md "
        "(each with its rule) and committed before its first tip_ok ran; nothing moved after a result was seen. The "
        "criterion is the research's: each axis's band brackets the reading, or its centre lies within 2x of it.",
        "  The honest result: X's band brackets its reading; Z's centre is within 2x of its reading; Y's centre misses "
        "by more than 2x, and so does the load-point split (how much of X's give the author found at the gantry's "
        "top, against the model's). The misses are pinned as the recorded result, not loosened "
        "(tests/test_r3_htmcnc.py has the figures); ASSUMPTIONS.md's closing notes record what was found after the "
        "first result and what the model leaves out, and examples/htmcnc/SENSITIVITY.md the sensitivity to its three "
        "likeliest assumptions and the alternatives tried (sensitivity.py writes it).",
        "  What it means for your machine: the band is the model's, held to one machine on two axes of three; a pass "
        "is conditional on what the model includes. A dial on your own machine (measured=) is the way to hold the "
        "model to it, and a refusal there is the model telling you it misses a term.",
        "",
        "Worked: a weak router made stiff (examples/router/variants/weak_router.py; whole designs swapped, not each",
        "fix applied in turn)",
        "  One 4040 gantry beam on a single bracket at each end (no end screws), X on one rail, Z on one rail: at",
        f"  30N along Y even the stiff end moves about {WORKED['weak']}µm and it fails; the top term is its single "
        "brackets (x.br_r–x.mplate, then left–x.br_l), each a friction pivot in the beam's torsion (a second bracket, "
        "a joining plate, or a brace): stiffer rails would not help. At the soft end both pivots are pinned and the "
        "beam rolls on them: a mechanism. Its first mode, 6.3 to 7Hz lumped, warns low-first-mode.",
        f"  Z on two rails (TwoZRails): about {WORKED['two_z']}µm, still the brackets. The router itself, a closed U beam",
        "  on two rails between plate uprights (the research's \"replace rotations with axial paths\"):",
        f"  {WORKED['router']:g} to {WORKED['router_soft']:g}µm along Y at 30N, straddling 0.1mm, the spindle's nose and its "
        "one-flute cutter deciding it, the cutter read at the cut's 30.5N peak at 0.04mm a tooth (tip_ok(..., cut=cutting_force(...)): the "
        "frame responds to the mean, the cutter to the peak); along X it straddles too (the report above): past the frame, the spindle decides.",
    ]))


def _wrapped(lines: list) -> list:
    """Each line over the page's width wrapped at its own indent (the figures read from the tables run long)."""
    import textwrap

    out = []
    for line in lines:
        indent = line[:len(line) - len(line.lstrip())]
        out += textwrap.wrap(line, WIDTH, subsequent_indent=indent, break_on_hyphens=False,
                             break_long_words=False) if len(line) > WIDTH else [line]
    return out
