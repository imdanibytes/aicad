"""`aicad help stiffness` (R2 spec §9; MCP aicad://reference/stiffness): `structure.stiffness_ok`, the deflection at any
point of a structure (E6). The loop and its two ends, the springs (guides, drives, the motor), the joint table with
each row's evidence, the members' bands, the kinds, how to read a report and act on a straddle (which line to follow,
the allow, every fix), the refusals, the accuracy evidence, the play, the first mode, the cheapest missing
measurement (a bracket coupon). R3 (spec §7, plan Task 10): the plate superelement, its term and its fallback; the
section solve, its store and the warping band; how to read the first mode's line; the coupon's procedure. A machine
tool's tip, `tip_ok`, and its worked examples (the router's report, a dial's calibration, the validation machine, a
weak router made stiff) are the CNC kit's page, `aicad help tip` (`aicad.kits.cnc.help`; engine spec §2.7). The
constants are read from the tables they describe; the kernel's (the gate, the mesh, the shear centre's 10%) are
held to theirs by tests/test_r3_help.py. Pure Python."""

GENERIC_EXAMPLE = "yield structure.stiffness_ok(self.arm.end, self.base, load=20 * N, within=0.05 * mm)"
COUPON_ARM = 200.0  # mm: the bracket coupon's arm
COUPON_LOAD = 9.81  # N: 1kg on it
BRACE_K = 15e3  # N/mm: a brace's axial path, two T-nuts at about 30kN/mm in series with the strut (the research's)
BRACE_A = 100.0  # mm: the research's example, from the corner
WIDTH = 116
# a report's lines as the page draws them (a machine tool's, quoted from the router's build, are `aicad help tip`'s)
FORM_MODE = "first mode <f>Hz (lumped; Dunkerley <f1> ≤ f ≤ Rayleigh <f2>)"
FORM_PLATE = "<n>. <part>: <material>, a plate (Ritz, its patches rigid at their screw centres to mean)"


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
    from aicad.structure.springs import (CLEARANCE_SOFTER, GUIDE_LATERAL, GUIDE_REVERSE, KINDS, PRELOAD_HOLDS,
                                         PRELOAD_P0, PUSH_PULL)
    from aicad.structure.stiffness import ACCURACY, FIXES
    from aicad.structure.stiffness_data import FIRST_MODE_FLAG, GUIDE_PLAY, MODE_OMITS

    rows = ", ".join(f"{s}-series {c / 1e6:g} kN·m/rad ({lo / 1e6:g} to {hi / 1e6:g}, {kind})"
                     for s, (c, lo, hi, kind) in BRACKET_ROWS.items())
    lat_soft, lat, lat_stiff = GUIDE_LATERAL
    p0 = PRELOAD_P0
    s_brace = brace(BRACE_K, BRACE_A)
    fixes = [f"    {cls}: {fix}; test: {test}" for cls, (fix, test) in FIXES.items()]
    return "\n".join(_wrapped([
        "aicad stiffness: how far a point of a structure deflects under a stated load, against the tolerance you",
        "state (structure.stiffness_ok, aicad.structure); a machine tool's tip under its cut is the CNC kit's case",
        "(tip_ok: aicad help tip)",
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
        "  by: the slides (mech.Slide) that move the point and the ground, each at its two ends and its middle, a",
        "  vertical one at its lowest; at: one position instead. torque: the screws' torque where no",
        "  screw_fits(torque=) in the same checks() states it (a face-to-face joint closed below decompression is",
        "  rigid).",
        "    " + GENERIC_EXAMPLE,
        "  Its report (below): the ground omitted (rigid, not priced), the accuracy line, no reference figures. A bar",
        "  bonded to a block reads beam theory, F·L³/(3·E·I) across it (tests/structure/test_e6_stiffness.py).",
        "",
        "The loop",
        "  The parts between the point and the ground: the blocks of the connection graph on the way from one to the",
        "  other. A dangling branch (a drag chain, its tray, a motor) is not on it: its mass is, in the first mode.",
        "  A bought block (a carriage, a BK10, a motor's case) is rigid inside, and so is a stubby part (its longest",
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
        "  The motor: Nema(..., holding=) when the drive's holding torque is the loop's (an unpowered axis).",
        "",
        "Joints: the joint table (each row with its evidence)",
        "  Face to face, screwed metal on metal: rigid below its decompression moment (n·F_p·b/6 about each row; four",
        "  M5 at 5kN across 60mm, 200N·m). With no torque stated its band runs from closed (rigid, its stiff end) to",
        "  zero preload (its soft end: Σk·z² about its compression edge, k "
        f"{K_SCREW[0] / 1e3:g}kN/mm a screw (Macillo), the low end of the research's {K_SCREW[0] / 1e3:g} to "
        f"{K_SCREW[1] / 1e3:g}, an unverified extrapolation), and the report's stays closed: line gives the preload "
        "that keeps it shut. With a torque stated (screw_fits(..., torque=0.5*N*m), or stiffness_ok(torque=); F = T/(K·d) "
        f"at K {NUT_FACTOR[0]:g}, the less preload) it is solved rigid at every band end: a moment past decompression "
        "only warns decompresses (M_u/M_dec,u + M_v/M_dec,v over 1), the band does not soften, and a shear past "
        f"μ·n·F_p warns slips (μ {SLIP_MU.value:g}, a placeholder).",
        f"  T-slot brackets in their plane: {rows}; two on opposite faces {TWO_BRACKETS[0]:g}x one ({TWO_BRACKETS[1]:g} "
        f"to {TWO_BRACKETS[2]:g}x); out of plane and in the member's torsion {OUT_OF_PLANE[0]:g}x in plane (pinned to "
        f"{OUT_OF_PLANE[2]:g}x, a placeholder): a single bracket in its member's torsion is a friction pivot about "
        "its leg's screw, pinned at its soft end.",
        "  Rows the table prices but the check does not match in a model (a brace or a joining plate you add is a part on",
        "  the loop like any other, its screw groups joints): A joining plate Σk_s·r² over its T-nuts a leg (k_s "
        f"{T_NUT_SLIP[0] / 1e3:g}kN/mm, {T_NUT_SLIP[1] / 1e3:g} to {T_NUT_SLIP[2] / 1e3:g}, below slip; unverified at "
        "M5); a diagonal brace k_b·a²/2 at a from the corner, k_b its axial path (two T-nuts at about 30kN/mm in "
        f"series with the strut, about {BRACE_K / 1e3:g}kN/mm: {s_brace / 1e6:g} kN·m/rad at a = {BRACE_A:g}mm, "
        f"about {s_brace / BRACKET_ROWS[45][0]:.0f}x a 45-series bracket's {BRACKET_ROWS[45][0] / 1e6:g}; derived). "
        "Guler's tests and the research's joint table: derived or unverified, labelled.",
        "  A joint the table has no row for (a stubby part's group, a machined angle) is bounded,",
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
        f"  Reading its term (the report's \"{FORM_PLATE}\"): kind derived, its band the two "
        "couplings, \"to mean\" the soft end; its patches all mean at both ends where no group holds it rigid. Its "
        "record's words name the degree, the outline, the patches (how many held rigid), a thickness cap (a boss read "
        "as a stiffening, not rigid), a one- or two-screw group carrying a moment (it doesn't converge in degree: a "
        "log singularity), and that it bends about its mid-plane (a one-sided pocket's offset is not modelled). Its "
        "fix and test are the plate's (below): a thicker plate, more screws in a group, or its patches nearer the load.",
        "  The fallback: a part the gate refuses (an angle, a rib or a boss over the "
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
        "Reading the report: one block a direction, at its worst pose (a machine tool's, quoted from a build: aicad",
        "help tip)",
        "  The head: the verdict, the pose, the band in N/µm and in µm at the load (stiff end–soft end, its centre)",
        "  and the target. The verdict, at each direction (x, y, z) over the poses: passes even at the soft end; fails",
        "  even at the stiff end (fails); else straddles (passes, warning stiffness-straddles). A soft end that is a",
        "  mechanism at some pose reads \"a mechanism at <pose>\" and never passes at its soft end: a straddle at",
        "  best, warned.",
        "  1. to 5.: the terms ranked by their share of the point's compliance (strain energy) at the centre, each with",
        "  its kind and its own µm band, stiff end to soft; the record carries every term. The kinds: "
        f"{', '.join(KINDS)}; every term in the record has its kind, its band and its source, and no stiffness is "
        "printed without its band.",
        "  cross: the point's motion square to the load at the centre, shown when over 10% of it.",
        "  omitted: each left-out term's break-even. Omitted terms give break-evens: on a straddle \"the stiff end holds "
        "only if it is over\" it, on a pass \"passes only if it is over\" it.",
        "  play, apart: each nut's and guide's dead band carried to the point, never in the band (Play, below).",
        "  decides: (a straddle only) the smallest set of terms whose stiff ends, the rest at their soft ends, settle",
        "  it at every pose: one term alone, two or three together (each term alone is tried, then pairs and threes",
        "  of the 6 that move the soft end most), or \"no set of up to three settles it\": then test the loop itself,",
        "  a dial at the point under a known load. Each term with its fix and its test.",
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
        "  partner, or no set of up to three may settle it (then the line says so and names a dial at the point). In",
        "  turn: (1) apply a deciding term's fix, or state the torque a joint asks for; (2) or run its test: a dial says "
        "where in its band the structure sits (aicad takes a measured Nema(..., holding=) for that term and a coupon's "
        "Bracket(..., stiffness=) for a bracket's row); (3) or allow it in the",
        "  build that yields the check, the reason naming what decides each direction and the test that settles it:",
        "    self.allow(\"stiffness-straddles\", reason=\"x: the arm's two brackets decide it; a coupon of each, under "
        "a known load, says where they sit\")",
        "  A straddle passes with its warning, and the build keeps the warning until it is allowed. The check's other",
        "  warnings carry their own codes beside it (\"... (also play-exceeds: allow('stiffness-straddles', ...)",
        "  covers it with this check)\"): the one allow covers them all, so its reason speaks to each. No allow covers",
        "  a fail. Read the top term before buying stiffer guides: they seldom decide.",
        "  Each kind of term's fix and test (a straddle's decides: and a fail's top term print the same):",
        *fixes,
        "",
        "Refusals",
        "  bad-check-args: no target, or both; a point that is not a frame port. bad-load: a loop that does not close (where",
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
        "The accuracy",
        f"  {ACCURACY}.",
        "  The band is printed with this line beside it, never multiplied into it.",
        "",
        "Play",
        f"  Kept apart from the springs: a ball nut's axial play (THK, {SFU1204.play.value * 1000:g}µm unpreloaded, a "
        f"rolled SFU1204), a guide's clearance (Hiwin, the class's largest: Z0 {GUIDE_PLAY['Z0'] * 1000:g}µm, ZF and "
        f"unbranded {GUIDE_PLAY['ZF'] * 1000:g}µm). Play alone over the allowance warns play-exceeds. A preloaded "
        "(double) nut takes the nut's out; firmware backlash compensation acts only where the commanded direction "
        "reverses, never where the load reverses on the nut (a cut's force: climb milling, a slot's cross-feed), so it is no "
        "reason to allow it; a dial at the plate under a reversing load measures it.",
        "",
        "The first mode",
        f"  A band at each direction's worst pose, \"{FORM_MODE}\": every part on the loop but the ground (and each "
        "part a slide carries off it) is a mass at its centre where it stands at the pose, with its own rotary "
        "inertia, carried rigidly from its own frame nodes (their mean: a plate's attach nodes, a member's along its "
        "length). The machine is held where the bench holds it: the ground, and each stationary loop part its standing "
        "feet (aicad.parts.Foot) carry, at its node nearest each foot; with no feet, the ground alone. Unit loads at "
        "each mass's six motions and at the held nodes give the masses' compliance F, all at the bands' centres with "
        "a tool at its own stiffness. The lumped mode is that model's own (λ_max of M½·F·M½); Dunkerley's trace "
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
        "*N*m): the check reads it in place of the table's row for that bracket in plane (out of plane and in "
        "torsion still 0.25x it, a placeholder pinned at its soft end, so its kind is placeholder). A dial at the point "
        "of the built machine instead calibrates every joint at once (tip_ok's measured=: aicad help tip).",
        "",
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


from aicad.core.deprecated import moved_names as _moved_names  # noqa: E402

# the router's worked figures and quoted report (engine spec §2.7, E7): the CNC kit's page's (`aicad help tip`), read
# here under their old names
__getattr__ = _moved_names(__name__, dict.fromkeys(
    ("TIP_EXAMPLE", "WORKED", "SAMPLE", "MODE_SAMPLE", "PLATE_SAMPLE", "CROSS"), "aicad.kits.cnc.help"))
