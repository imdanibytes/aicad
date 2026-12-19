"""The CNC kit's help pages: `aicad help machine_tools` (building a machine that moves a tool, from
`machine_tools.md`), `aicad help cutting` (the head, the cutter and the cut: `Spindle`,
`EndMill`, `cutting_force`) and `aicad help tip` (`tip_ok`, `structure.stiffness_ok` with a tool at its point: the
tool's springs, the router's report quoted, acting on it, a dial's calibration, the validation machine and a weak
router made stiff). `aicad help controller` is `aicad.kits.cnc.controller.controller_text`. The generic pages these
build on are the core's: `aicad help stiffness` (`aicad.structure.stiffness_help`), `aicad help machines`
(`aicad.parts.help`). tests/examples/test_weak_router.py holds the worked numbers and the quoted report to the built ones;
tests/examples/test_htmcnc.py the validation's. Pure Python."""
from pathlib import Path

from aicad.kits.cnc import tip as _tip
from aicad.kits.cnc import tip_data as _td
from aicad.kits.cnc import tool_springs as _ts
from aicad.structure.stiffness_help import WIDTH, _wrapped  # noqa: F401  (the page's width, its wrapping)

TIP_EXAMPLE = ("yield cnc.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, within=0.1 * mm, by=[x, y, z], "
               "name=\"wood\")")
# The worked example's stiff ends along Y (µm at 30N), as tests/examples/test_weak_router.py builds them; the router's
# with its cutter read at the cut's peak at the router's feed, 0.04mm a tooth: 30.5N with its radial share (the
# Onsrud's feed; the weak router's beam on its two single brackets alone, no end screws: was 880 and 870);
# "router_soft" the router's soft end along Y (the page says the pass's whole band)
WORKED = {"weak": 912, "two_z": 891, "router": 59, "router_soft": 390}  # fab gaps 2026-11-08: the spindle's nose read
# from its shaft (the plates superelements, with the nose rigid: 882, 861, 28.6 and 89.1)
# (T12 I2): lines of the router's wood report along X (examples/router, `aicad build parts/router.py`), in
# order, each a whole line but those ending in "…", cut there (the head's centre and target, and
# the cutter's fix, FIXES' printed in full below); tests/examples/test_weak_router.py holds each to a line of the built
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

_CUTTING = (
    "aicad cutting: a machine tool's head, its cutter and the cut (the CNC kit: aicad.kits.cnc, its catalogue too).",
    "Its travel, reach, chains, stance and frame are any machine's: aicad help machines.",
    "",
    "The head and the tip",
    "  Spindle(\"DC52_500W\", nose=45*mm): a 52mm DC spindle (VFD65_1500W, VFD80_2200W; the routers MAKITA_RT0701C,",
    "    DEWALT_DWP611, KRESS_800), its clamp band at z = 0, its body up, its nose down to the collet nut's face. No",
    "    maker but Kress publishes the nose: it is a parameter, measure yours (a Spindle without it is refused, naming",
    "    it). Ports clamp, nut, top.",
    "  EndMill(\"C3D_201\", collet=\"ERM11\"): a cutter in its collet: its tip stands its stickout out of the nut's face",
    "    (overall length less what the collet holds: 45.5mm for a #201 in an ER11 or the DC52's ERM11). The head's nut",
    "    decides the collet: ERM11 on a DC52, ER11 on a VFD65, ER20 on a VFD80, a router's own (ROUTER_1_4,",
    "    ROUTER_8MM: Bosch's 20mm least insertion unless insert= says how deep). An 8mm shank in an ER11 is refused,",
    "    naming the collets and cutters that fit. joint(self.spindle.nut, self.cutter.nut) refuses a collet the head",
    "    does not take (an ER20 on a DC52), naming those it does; the cutter's tip port is where the cutting force",
    "    acts. In holds a cutter is a rod of 0.8 x its diameter (Mitsubishi Materials).",
    "",
    "The cut: aicad estimates it, you state the force you design to (no default)",
    "  from aicad.kits.cnc import EndMill, cutting_force",
    "  cut = cutting_force(\"hardwood\", EndMill(\"C3D_201\"), fz=0.04*mm, ap=3*mm, ae=6.35*mm)",
    "  F̄t = kc·ap·ae·fz·z/(π·D) (Sandvik): kc by Kienzle for aluminium_6061 (kc1.1 350N/mm², at a 1mm chip, x",
    "    hm^-0.25 at the cut's mean chip hm: a thinner chip, a larger kc, which print(cut) shows; ±35%), by unit power",
    "    for hardwood, plywood, oak, pmma and polycarbonate (273N/mm², ±40%; the plastics assumed), softwood, pine and",
    "    mdf (91), hdpe (150, assumed); kc=300*N/mm**2 is your own. cut.ft (31N here), cut.feed (0.5·(π/4)·F̄t),",
    "    cut.across ((π/4)·F̄t), cut.axial (0.3·F̄t); print(cut) for the working, the source and the spread; spindle=",
    "    and rpm= add its power cap, F̄t ≤ P/vc (P at its top speed; below it its torque is held, P·n/n_max: derived).",
    "    A bad rpm, a depth over the flutes, a width over the cutter's or a kc under 0 is refused, naming the fix.",
    "    cut.peak: the largest instant force (one flute in a slot π x F̄t), on one effective tooth when fz is under",
    "    twice the runout (runout=, else the spindle's own, else the R1 research's 30µm, assumed: Rubeo and",
    "    Schmitz); the cutter deflects with it, a frame with the mean: cnc.tip_ok(..., load=30*N, cut=cut).",
    "  Design points: 10N finishing, 25 to 30N wood roughing with 1/4in tools, 50N aggressive (Sienci's stiffness",
    "    rating commentary, typical: aicad.kits.cnc.cutting.DESIGN_POINTS).",
    "  State it where it acts: drives(..., force=30*N) on each axis, or Load(self.cutter.tip, (0*N, 30*N, 0*N)).",
    "  How far the tip gives under it: cnc.tip_ok(self.cutter.tip, self.spoil, load=cut, within=0.1*mm, by=[x, y,",
    "    z]), the cutter banded from a stepped rod to its whole stickout; Spindle(..., stiffness=) when measured (no",
    "    maker publishes it: left out, its break-even is printed): aicad help tip.",
    "    The cutter and its feed set the cutter's term: examples/router chose the Onsrud 63-620 (ONSRUD_63_620, one",
    "    flute, 32.8mm out of an ERM11) at fz=0.04*mm from tip_ok's own output. In its 2.5mm maple slot on the DC52's",
    "    listed 0.05mm of runout the #201 at that feed cuts on one effective tooth (26.1N mean, 81.9N peak), the",
    "    Onsrud at 8.69N and 27.3N; under 20µm of runout the #201's three flutes all cut (27.3N peak), level with",
    "    the Onsrud at the same feed rate, so the choice rests on the runout (the router's docstring, \"The cutter\").",
)


def machine_tools_text() -> str:
    """`aicad help machine_tools`: building a machine that moves a tool over work (no trailing newline)."""
    return (Path(__file__).parent / "machine_tools.md").read_text(encoding="utf-8").rstrip("\n")


def cutting_text() -> str:
    """`aicad help cutting` (no trailing newline)."""
    return "\n".join(_CUTTING)


def tip_text() -> str:
    """`aicad help tip`: tip_ok, the tool's part of the stiffness check."""
    TARGETS = _tip.TARGETS  # read at call time: a test may patch the tables
    ACCURACY, CALIBRATION, CLASSES, FIXES = _td.ACCURACY, _td.CALIBRATION, _td.CLASSES, _td.FIXES
    FEW_SOFT, FLUTE_STIFF, MMC_FLUTES, WHOLE_SOFT = _ts.FEW_SOFT, _ts.FLUTE_STIFF, _ts.MMC_FLUTES, _ts.WHOLE_SOFT

    fixes = [f"    {cls}: {fix}; test: {test}" for cls, (fix, test) in FIXES.items()]
    sample = [f"    {line}" for line in SAMPLE]
    return "\n".join(_wrapped([
        "aicad tip: a machine tool's tip under its cut, cnc.tip_ok (the CNC kit: aicad.kits.cnc.tip_ok)",
        "",
        "tip_ok is structure.stiffness_ok at a machine's tool tip: it holds the cutter's tip against the work under a",
        "stated cut, and adds the tool at its point: the cutter read at its cut's peak, the spindle's nose, a dial's",
        "calibration (measured=) and the routers' reference figures. The loop, its springs and joints, plates and",
        "sections, the bands, the report's lines, the first mode and the coupon are the same for both: aicad help",
        "stiffness. This page is the tool's part, worked through the router's own build.",
        "",
        "cnc.tip_ok(tip, work, *, load, within=None, k=None, by=(), at=None, torque=None, cut=None, measured=None,",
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
        "  measured: a dial test of the built machine, cnc.Dial(along=\"x\", moved=0.06*mm, force=50*N,",
        "  resolution=0.01*mm, at=None) or a list, one a direction (at: one of the check's poses, a slide's to() or",
        "  its label; None the first). The joint terms' stiffness (face-to-face, bracket and bounded joints, less",
        "  what is given) is fitted by one factor so the band's centre reads the dial there, every other term at its",
        "  centre; the dial's resolution gives the factor's interval, and the check then reads the joints' rows the",
        "  dial loads on it, their placeholder rows and the rows it barely loads on their own ends, the rest on",
        "  their bands: \"calibrated: joints ×s (s0 to s1) ...\" in the accuracy line's place.",
        "    " + TIP_EXAMPLE,
        "",
        "The tool's springs",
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
        "",
        "Reading the report: one block a direction, at its worst pose (runs of the router's wood check along x, as",
        "aicad build parts/router.py prints them in examples/router)",
        *sample,
        "  The lines read as aicad help stiffness says (Reading the report). The weak router's along y has a cross:",
        f"  line: \"{CROSS}\".",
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
        "    cnc.tip_ok(..., measured=[cnc.Dial(along=\"x\", moved=0.06*mm, force=50*N, resolution=0.01*mm, "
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
        "(tests/examples/test_htmcnc.py has the figures); ASSUMPTIONS.md's closing notes record what was found after the "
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
