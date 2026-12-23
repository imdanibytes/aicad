"""The cut kit's processes (`process = "cut"`, `"wire"`): each an `aicad.process.Process`, registered by the kit's
`Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` and `aicad.lints` alone (never OCP, `aicad.kernel` or the
kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.lints import LintInfo
from aicad.process import Process

# what each lint measures and its fix (`aicad.lints`, `aicad help lints`)
CUT_LINTS = (
    # the profile-cutting lints (`aicad.kits.cut.kernel.cut_lints`, `aicad.kits.cut.cut_rules`): read off the plate's profile
    LintInfo(
        "cut-profile", "error", ("cut",),
        "a cut part's faces against its plate (its largest face's plane and the face opposite): every face one of the "
        "two plate faces, or a wall square to them through the whole thickness; a pocket's floor, a step, a "
        "chamfer, a counterbore or a tilted wall can't be cut as a profile, nor a part that bends",
        "make it a profile (Extrude a sketch through the plate, cut holes through), machine it after (allow("
        "'cut-profile', on=..., reason=...) naming the second operation), or make it process = \"cnc\" or \"sheet\"",
    ),
    LintInfo(
        "cut-small-hole", "warning", ("cut",),
        "each hole of a cut part's profile across its narrowest (a circle's diameter, a slot's width) against the "
        "least the [cut] method cuts round: a laser about the plate's thickness, a waterjet about 1mm, a plasma about "
        "1.5 times the thickness, and never under the kerf (typical)",
        "open the hole up, or drill it after cutting: allow('cut-small-hole', on=..., reason=...)",
    ),
    LintInfo(
        "cut-thickness", "warning", ("cut",),
        "a cut part's plate thickness against the thickest the [cut] method cuts in its material (a fibre laser: mild "
        "steel 20mm, stainless 15mm, aluminium 12mm; a plasma: steel 25mm; a waterjet: 150mm; typical; [cut] "
        "thickest sets the shop's own)",
        "use thinner plate, another method ([cut] method = \"waterjet\" or \"plasma\"), or machine it (process = "
        "\"cnc\")",
    ),
    LintInfo(
        "cut-stock", "info", ("cut",),
        "the plate a cut part is cut from: its material and thickness, the method and its kerf, the profile's blank "
        "size, its cut length (every outline and hole round) and its pierces (one per outline and hole), and its mass",
        "nothing: it is the cut list's line (cut.md)",
    ),
)

# cut as a 2D profile from plate by a laser, a waterjet or a plasma torch: every face a plate face or a wall square to
# them through the whole thickness (`aicad.kits.cut.kernel.cut_lints`, `aicad.kits.cut.cut_rules`); its profiles at
# 1:1 in the fab pack's `cut/` (`aicad.kits.cut.kernel.fab_cut`)
CUT = Process("cut", "profile cut from plate (laser, waterjet or plasma): a 2D outline and its holes through the "
                     "plate's thickness", "cut",
              ("cut-profile", "cut-small-hole", "cut-thickness", "cut-stock", "hole-edge"),
              lints_module="aicad.kits.cut.kernel.cut_lints", lint_infos=CUT_LINTS, part_file="step", plate=True,
              pack="aicad.kits.cut.kernel.fab_cut",
              colour="#6F8FAF", scopable=("cut-profile", "cut-small-hole", "hole-edge"),
              errors=("cut-profile",),  # a face off its profile: machined after
              blank="aicad.kits.cut.kernel.cut_lints:blank", places=1, grow="aicad.kits.cut.cut_rules:grow_rules")

WIRE_LINTS = (
    # the wire-EDM lints (`aicad.kits.cut.kernel.wire_lints`, `aicad.kits.cut.wire_rules`)
    LintInfo(
        "wire-path", "error", ("wire",),
        "a face no straight wire cuts: at some sample, no straight line in the face runs clear of the part both ways (a "
        "blind pocket's floor and sides, a sphere, a fillet's curve), or the wire leans over [wire] taper (30deg)",
        "open it through the part, or make it in another step (self.machined(..., by=...)); a blind cavity is die-sunk: "
        "allow('wire-path', on=..., reason=...) naming the operation",
    ),
    LintInfo(
        "wire-corner", "warning", ("wire",),
        "an inside corner between two wire-cut faces sharper than the wire leaves: half its diameter and the spark gap "
        "([wire] wire 0.25mm and gap 0.025mm: r 0.15mm)",
        "Fillet(0.15*mm, edges_between=(a, b)), relieve the corner, or a thinner [wire] wire",
    ),
    LintInfo(
        "wire-narrow", "warning", ("wire",),
        "the air in front of a wire-cut face narrower than the kerf (the wire and its gap both sides, 0.3mm), or a closed "
        "inside profile narrower than the start hole it is threaded through ([wire] start_hole, 1mm)",
        "widen it, open the profile to the part's edge, or set the shop's own [wire] figures",
    ),
    LintInfo(
        "wire-stock", "info", ("wire",),
        "what a wire cuts of a part: the wire, and the closed inside profiles (a start hole each)",
        "nothing: it is the wire's line of the fab pack (wire.md)",
    ),
)

# cut by a straight wire's sparks right through the part: from plate or bar, or after another process made it
# (`Part.machined(by="wire")`)
WIRE = Process("wire", "wire EDM: straight cuts right through a hard or a soft metal", "wire",
               ("wire-path", "wire-corner", "wire-narrow", "wire-stock", "hole-edge"),
               lints_module="aicad.kits.cut.kernel.wire_lints", lint_infos=WIRE_LINTS, part_file="step", plate=True,
               later=True, pack="aicad.kits.cut.kernel.fab_wire", colour="#8FA8C8",
               scopable=("wire-path", "wire-corner", "wire-narrow", "hole-edge"), errors=("wire-path",))

PROCESSES = (CUT, WIRE)  # the kit's `processes`, in this order
