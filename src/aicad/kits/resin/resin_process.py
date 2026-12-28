"""The resin kit's process (`process = "sla"`). Light: it imports `aicad.process`, `aicad.lints` and the limits alone; its kernel
modules are named as strings, read on first use."""
from aicad.lints import LintInfo
from aicad.kits.resin.resin_materials import LIMITS
from aicad.process import HoleRules, Process, ThreadRules

# every reading is of the body turned so its print direction is up, cut into square cells no finer than 0.1mm
RESIN_LINTS = (
    LintInfo(
        "sla-supports-inside", "warning", ("sla",),
        "a ceiling or ledge flatter than [sla] max_overhang that reaches further than [sla] max_ledge from what holds "
        "it or, held on both sides, spans more than [sla] max_bridge, where its supports would stand on the part itself or in a hole or hollow the part closes round: a slicer "
        "fills the hole with them, and they are hard to clear",
        "print it another way up (print_direction on its class), give the hole a pointed or 45deg top, narrow it to "
        "max_bridge, or allow('sla-supports-inside', on=..., reason=...) where a tool can reach the supports",
    ),
    LintInfo(
        "sla-suction-cup", "warning", ("sla",),
        "a hollow sealed all round and behind, by the part or by the build plate, while its mouth lies on the film over "
        "more than [sla] max_cup_area: each lift pulls a vacuum in it; or a hollow closed all round at any size, which "
        "keeps liquid resin in. A vent counts from the layer it opens in",
        "vent it where it starts (a slot or a drain hole of 3.5mm or more near its floor, Formlabs), or print it the "
        "other way up or tilted",
    ),
    LintInfo(
        "sla-large-layer", "warning", ("sla",),
        "the largest area one layer cures against [sla] max_layer_area: each lift peels that area off the film",
        "tilt the part (print_direction), break the area up with slots, or allow('sla-large-layer', reason=...) with "
        "the slow lift it is printed at",
    ),
    LintInfo(
        "sla-first-layers", "warning", ("sla",),
        "an edge of a face lying on the build plate with no bevel, or one lower than [sla] first_layer_bevel or than "
        "the bottom and transition layers: their longer exposure swells the edge outward and a hole inward. A part with no flat face on "
        "the plate stands on supports and is not read",
        "Chamfer(0.7*mm, edges_of=<the face on the plate>), a tapered lead on each hole there, or "
        "allow('sla-first-layers', on=..., reason=...) where the fit does not matter",
    ),
    LintInfo(
        "sla-way-under", "warning", ("sla",),
        "a part flat on the build plate, too low to lever off by hand and with too few notches for a flat screwdriver. By hand: the area "
        "on the plate times half its narrow side over the part's height, against [sla] max_hand_hold, so a low part is hard "
        "to get off however small. For a screwdriver: a gap [sla] pry_gap wide, deep and high, open to the outside, the first "
        "layers swelled by first_layer_bevel and the roof filled in by a quarter of what is over it, up to roof_fill, one for each [sla] max_stuck_area on the plate. It reads the shape alone: the "
        "resin, the plate and the first layers' exposure make it hold harder or less",
        "resin.PryNotch(<the face on the plate>, <a flat side>), a bevel 6mm high, less of the part on the plate, a "
        "taller way up, or allow('sla-way-under', reason=...) for a "
        "plate that flexes",
    ),
    LintInfo(
        "sla-hard-to-wash", "warning", ("sla",),
        "places walled in at the sides and narrower than [sla] brush_gap, where the resin stays through the wash: a sunk letter or "
        "ridge, the loop of a raised letter, the closed end of a slot, a small hole. It reads flat faces. An open corner, a groove "
        "no deeper than it is wide and a pocket no deeper than a quarter of its width pass. It says nothing of a slope or of how "
        "hard the part is brushed",
        "larger lettering, a wider slot or one open at its end, a larger curve, a shallower mark, or allow('sla-hard-to-wash', "
        "on=..., reason=...) where what stays there does no harm",
    ),
    LintInfo(
        "sla-orientation", "info", ("sla",),
        "read only where supports inside, a suction cup, a large layer or the build volume "
        "warns: each of the part's six axes up, and each tilted by [sla] tilt four ways, ranked on a coarser grid "
        "and the best three read in full; it names the way up with the fewest of those warnings where that is fewer than now",
        "set the print_direction it names on the part's class; it weighs no strength and no finish, so look at which faces "
        "take the supports",
    ),
    LintInfo(
        "sla-build-volume", "warning", ("sla",),
        "the body's size along its print direction and across it, square to the part's own axes, against [sla] "
        "build_volume, its footprint either way round",
        "split the part, turn it, or print it on a larger printer",
    ),
)

SLA = Process(
    "sla", "resin printing (SLA, MSLA, DLP)", "sla",
    ("thin-wall", *(i.code for i in RESIN_LINTS), "hole-edge"),
    lints_module="aicad.kits.resin.kernel.resin_lints", lint_infos=RESIN_LINTS,
    scopable=("thin-wall", "sla-supports-inside", "sla-suction-cup", "sla-first-layers", "sla-hard-to-wash", "hole-edge"),
    printed=True, material_limits=tuple(LIMITS), plate=True, part_file="stl", colour="#E8892B",  # decision 15: printed orange
    pack="aicad.kits.resin.kernel.fab_resin",
    # a printed hole gains [fits] hole; a resin's layers are fine enough that a round hole needs no teardrop
    holes=HoleRules(allowance=True), threads=ThreadRules(modelled=True, printed=True))

PROCESSES = (SLA,)  # the kit's `processes`
