"""`aicad help stiffness` (R2 spec §9; MCP aicad://reference/stiffness): `tip_ok`, the tool tip's stiffness. The loop
and its two ends, the springs (guides, drives, the cutter, the spindle's nose, the motor), the joint table with each
row's evidence, the members' bands, the kinds, how to read a band, a break-even and a straddle, the accuracy evidence,
the play, the first mode, the cheapest missing measurement (a bracket coupon) and a worked weak-to-stiff example
(the router's variants: tests/test_r2_weak_router.py holds its numbers to the built ones). Pure Python."""

TIP_EXAMPLE = ("yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, within=0.1 * mm, by=[x, y, z], "
               "name=\"wood\")")
# The worked example's stiff ends along Y (µm at 30N), as tests/test_r2_weak_router.py builds them; the router's
# with its cutter read at the cut's peak at the router's feed, 0.04mm a tooth: 30.5N with its radial share (R2 fix
# G1, the Onsrud's feed; the weak router's beam on its two single brackets alone, no end screws: was 880 and 870)
WORKED = {"weak": 1120, "two_z": 1100, "router": 30.7}
COUPON_ARM = 200.0  # mm: the bracket coupon's arm
COUPON_LOAD = 9.81  # N: 1kg on it
WIDTH = 116


def coupon_tip() -> float:
    """How far 1kg on a 200mm arm moves the arm's end (mm) on one 2020 bracket at its central figure."""
    from aicad.structure.joint_springs import bracket

    return COUPON_LOAD * COUPON_ARM / bracket(20.0).centre[4] * COUPON_ARM


def stiffness_text() -> str:
    """The page."""
    from aicad.structure.joint_springs import BRACKET_ROWS, K_SCREW
    from aicad.structure.member_bands import OUT_OF_PLANE_SOFT, SOFT_IN_PLANE, STIFF
    from aicad.structure.springs import KINDS
    from aicad.structure.tip_data import ACCURACY, CLASSES, FIRST_MODE_FLAG
    from aicad.kits.mech.tip import TARGETS

    rows = ", ".join(f"{s}-series {c / 1e6:g} kN·m/rad ({lo / 1e6:g} to {hi / 1e6:g}, {kind})"
                     for s, (c, lo, hi, kind) in BRACKET_ROWS.items())
    return "\n".join(_wrapped([
        "aicad stiffness: how stiff a machine's tool tip is under its cut (mech.tip_ok, aicad.kits.mech)",
        "",
        "mech.tip_ok holds the cutter's tip against the work under a stated cut, as a loop of springs and beams solved",
        "at each pose, not FEA. Each term's stiffness is a band (a stiff end, a centre, a soft end), never one number,",
        "each with its kind and its source.",
        "",
        "mech.tip_ok(tip, work, *, load, within=None, k=None, by=(), at=None, torque=None, cut=None, name=None)",
        "  tip: a tool's tip port (self.x.cutter.tip); work: the part the work is held on (self.y.spoil).",
        "  load: the cut (cutting_force's Cut: its in-plane resultant along x and y, its axial along z; a force",
        "  30*N along x, y and z in turn; or a Load). State the force you design to (aicad help cutting).",
        "  cut: the Cut beside a force (cut=cutting_force(...)): the loop stays at the force, or at the cut's mean where",
        "  that is more (a frame whose modes sit under tooth passing responds to the mean); the cutter is read at the",
        "  cut's peak (.peak: one effective tooth when fz is under twice the runout; its own mode far above). A Cut as",
        "  load= holds the loop at its means and the cutter at its peak over its mean. The report's load: line says so.",
        "  within= the deflection allowed at that load, or k= the stiffness wanted; one, never both. With neither it",
        f"  is refused, naming the research's derived cases: {TARGETS[0]}; {TARGETS[1]}.",
        "  by: the slides that move the tip (each at its two ends and its middle; a vertical slide at its lowest);",
        "  at: one position instead. torque: the screws' torque where no screw_fits(torque=) in the same checks()",
        "  states it (a face-to-face joint closed below decompression is rigid).",
        "    " + TIP_EXAMPLE,
        "",
        "The loop",
        "  The parts between the tip and the work: the blocks of the connection graph on the way from one to the",
        "  other. A dangling branch (a drag chain, its tray, a motor) is not on it: its mass is, in the first mode.",
        "  A bought block (a carriage, a BK10, a spindle) is rigid inside; a rail goes into its bed, a carriage into",
        "  its plate; each pose moves the moving parts and re-places their guides and drives.",
        "  A slide with no drive is no loop: bad-load, \"declare its drive\" (a mech.BallScrewPair in the same model).",
        "",
        "The springs",
        "  Guides: each carriage on its rail, radial from Hiwin's rigidity at its preload class (Z0, Z1, ZF,",
        "  \"unbranded\"), lateral 0.7x and reverse-radial 0.7x (0.5 to 1.0: NSK, Rexroth, Schneeberger); the radial",
        "  row, roll k̄·r² and pitch k̄·L²/12 at their mean k̄ = 0.85x (0.75 to 1.0: a block's rows push and pull),",
        "  yaw at the lateral (derived, unverified). Carriage(preload=) states the class; a load past 2.8x its",
        "  preload (Hiwin's per series and class) warns preload-exceeded.",
        "  Drives: the screw's shaft A·E/a to its fixed support, the nut (each maker's K at its own C), the",
        "  support's bearings, the coupler's twist reflected through the lead; in series between the nut's holder and",
        "  the fixed support's.",
        "  The cutter: a stepped carbide rod at its stiff end (flutes at 0.8·D, then the shank), the whole stickout",
        "  at 0.7·D at its soft (E 600GPa; Mitsubishi's 4-flute figure: under 4 flutes, 0.6·D, assumed, the",
        "  feasibility study's 1-flute case). A cutter past its collet's least insertion (ER: two thirds of its",
        "  length) is refused; past the nut into the spindle's bore it needs Spindle(..., bore=).",
        "  The spindle's nose: Spindle(..., stiffness=) when measured. No maker publishes it: left out, the check",
        "  prints its break-even instead (the stiffness above which the stiff end still holds).",
        "  The motor: Nema(..., holding=) when the drive's holding torque is the loop's (an unpowered axis).",
        "",
        "Joints: the joint table (each row with its evidence)",
        "  Face to face, screwed metal on metal: rigid below its decompression moment (n·F_p·b/6 about each row; four",
        "  M5 at 5kN across 60mm, 200N·m); above it Σk·z² about its compression edge, k "
        f"{K_SCREW[0] / 1e3:g} to {K_SCREW[1] / 1e3:g}kN/mm a screw",
        "  (Macillo). With no torque stated its band runs closed to zero preload, and the closure break-even (the",
        "  preload that keeps it shut) is printed: screw_fits(..., torque=0.5*N*m) states it (F = T/(K·d), K 0.3 to",
        "  0.2). Past decompression warns decompresses; past μ·n·F_p warns slips (μ 0.2, a placeholder).",
        f"  T-slot brackets in their plane: {rows}; two brackets 1.5 to 2.5x one; out of plane",
        "  x0 to x1 (a placeholder); a single bracket in its member's torsion is a friction pivot, pinned at its soft",
        "  end. A joining plate Σk·r² over its T-nuts (20kN/mm each below slip); a brace k_b·a² (about 10x a",
        "  45-series bracket at 100mm). Guler's tests and the research's joint table: derived or unverified, labelled.",
        "  A joint the table has no row for is bounded: rigid within its band, pinned (E1's row free about its line)",
        "  in the outer bound only.",
        "",
        "Members",
        "  Beams as holds reads them (aicad help structure). A plate-like member (width over 5x its depth) is banded:",
        f"  in its plane x{STIFF:g} to x{SOFT_IN_PLANE:g} of the beam's bending, out of it to x{OUT_OF_PLANE_SOFT:g} "
        "(Batista's and Li's plate",
        "  solutions; the base read at its point ties). An extrusion's It is 0.10 to 0.15·I (typical), a drawn",
        "  T-slot's held to its open wall's J, never Bredt's closed reading.",
        "",
        "Reading it",
        f"  The kinds: {', '.join(KINDS)}. Every term in the record has its kind, its band and its source;",
        "  no stiffness is printed without its band.",
        "  The verdict, at each direction (x, y, z) over the poses: passes even at the soft end; fails even at the",
        "  stiff end (fails); else straddles (passes, warning stiffness-straddles).",
        "  The terms ranked by their share of the tip's compliance (strain energy), the top 5 with their µm band.",
        "  A straddle names the terms that decide it (those whose swing moves the verdict), each with a fix and a",
        "  test: the cutter a shorter stickout; a joint its torque, a gusset or a brace; torsion twin beams or a",
        "  closed section; a guide a stiffer class or a second rail. Read the top term before buying stiffer rails.",
        "  Omitted terms give break-evens: the stiff end holds only while the term is over that stiffness.",
        "  The outer bounds: every bounded joint rigid, then pinned.",
        "",
        "The accuracy",
        f"  {ACCURACY}.",
        f"  Reference classes: {CLASSES}.",
        "  The band is printed with this line beside it, never multiplied into it.",
        "",
        "Play",
        "  Kept apart from the springs: a ball nut's axial play (THK, 50µm unpreloaded), a guide's clearance (Hiwin:",
        "  ZF 4-10µm, Z0 0-3µm). Play alone over the allowance warns play-exceeds (a firmware's backlash",
        "  compensation takes out a nut's play: say so in the allow's reason).",
        "",
        "The first mode",
        "  Rayleigh's quotient on the static shape, an upper bound; under "
        f"{FIRST_MODE_FLAG:g}Hz warns low-first-mode. Chatter is",
        "  not predicted (no source gives a hobby machine's damping).",
        "",
        "The cheapest missing measurement",
        "  The joints carry most of the band. A bracket coupon settles a row: two 2020 pieces, one bracket, a",
        f"  {COUPON_ARM:g}mm arm and a dial indicator: 1kg on the arm's end moves it about {coupon_tip():.1f}mm at the "
        "table's",
        "  central figure. aicad does not take it yet (R3's measured=).",
        "",
        "Worked: a weak router made stiff (examples/router/variants/weak_router.py)",
        "  One 4040 gantry beam on a single bracket each side, X on one rail, Z on one rail: at 30N along Y,",
        f"  even the stiff end moves about {WORKED['weak']}µm and it fails; the top term is its single brackets, each",
        "  a friction pivot in the beam's torsion (a second bracket, a joining plate, or a brace); at the soft end the",
        "  beam rolls on the two pivots, a mechanism.",
        f"  Z on two rails (TwoZRails): about {WORKED['two_z']}µm, still the brackets. The router itself, a closed U beam",
        "  on two rails between plate uprights (the research's \"replace rotations with axial paths\"): about",
        f"  {WORKED['router']:g}µm along Y at 30N, its one-flute cutter read at the cut's 30.5N peak at 0.04mm a tooth",
        "  (tip_ok(..., cut=cutting_force(...)): the frame responds to the mean, the cutter to the peak), passing",
        f"  0.1mm even at its soft end, where the weak router reads its {WORKED['weak']}µm at its stiff end.",
    ]))


def _wrapped(lines: list) -> list:
    """Each line over the page's width wrapped at its own indent (the figures read from the tables run long)."""
    import textwrap

    out = []
    for line in lines:
        indent = line[:len(line) - len(line.lstrip())]
        out += textwrap.wrap(line, WIDTH, subsequent_indent=indent) if len(line) > WIDTH else [line]
    return out
