"""The tube and weld rules the tube lint and the weld checks read (`aicad.kernel.tube_lints`, `aicad.kernel.welds`),
each on its source: the tube sizes a stockist carries, the dihedral angles a fillet weld can be laid in, and the
vent a sealed tube needs. Every number is typical: a stockist's list or a welding procedure replaces it.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.cards._core import Source

INCH = 25.4  # mm

CHROMOLY_TUBE = Source("4130 chromoly round tube a stockist carries (seamless and DOM, SAE 4130, AMS 6360 / "
                       "MIL-T-6736 sizes)", "ODs 3/8 to 2in in eighths, walls .028, .035, .049, .058, .065, .083, "
                       ".095 and .120in", "typical",
                       note="the common inch sizes aircraft and frame builders buy; bicycle tube sets (Columbus, "
                            "Reynolds, True Temper) use the same ODs (22.2, 25.4, 28.6, 31.8, 34.9mm) with butted "
                            "walls, which aicad does not model: a straight gauge stands for each tube")
DOWSWELL = Source("Dowswell, Weld Clearances for Skewed Joints (AISC Faculty Research Report 2016-03)",
                  "acute-angle welds can be problematic when the dihedral angle is less than 30deg (AWS D1.1:2015 "
                  "9.15.4.2 asks tubular joints under 30deg to be qualified); a fabricator's welder: under 15deg "
                  "might not be weldable from an access standpoint", "public",
                  url="https://www.aisc.org/globalassets/aisc/research-library/160003_doswell_weld-clearances/"
                      "aisc-frr-2016-03_dowswell_weld-clearances.pdf",
                  note="structural steel practice; a TIG torch with a gas lens reaches tighter than a stick "
                       "electrode, so a bicycle's seat stays (about 20deg on the seat tube) are welded, by a "
                       "qualified hand")
AICAD_VENT = Source("aicad's vent rule for welded tube", "a tube whose bore both welds seal needs a vent: a hole "
                    "drilled into it (2mm, or a bottle boss's hole), or through the tube it is coped onto",
                    "typical", note="common framebuilding practice: the air sealed in a tube expands as it is "
                                    "welded and blows through the last of the weld pool; no standard gives a size")
AICAD_TUBE_ALLOWANCE = Source("aicad's tube cut allowance", "the stock cut 3mm over the coped tube's longest "
                              "generator (1.5mm an end, ground or filed to the cope)", "typical",
                              note="a design choice: a notcher or a template and a grinder takes the end back to the "
                                   "line; no source gives one figure")

ODS = tuple(round(i * INCH / 8, 3) for i in range(3, 17))  # mm, 3/8 to 2in in eighths, `CHROMOLY_TUBE`
WALLS = tuple(round(w * INCH, 3) for w in (0.028, 0.035, 0.049, 0.058, 0.065, 0.083, 0.095, 0.120))  # mm
OD_TOL = 0.1  # mm: an OD this near a listed one is that size
WALL_TOL = 0.02  # mm: a wall this near a listed one is that gauge
CUT_ALLOWANCE = 3.0  # mm over the longest generator, `AICAD_TUBE_ALLOWANCE`
ACUTE_WARN = 30.0  # deg: a fillet weld's dihedral under this warns (`DOWSWELL`)
ACUTE_FAIL = 15.0  # deg: under this a torch can't reach the root (`DOWSWELL`)
VENT = 2.0  # mm: the vent a `weld.cope(vent=True)` drills, `AICAD_VENT`


def stock_for(od: float, wall: float) -> tuple[float, float] | None:
    """`(od, wall)` of the listed size `od` x `wall` (mm) is, within `OD_TOL` and `WALL_TOL`, or None."""
    o = next((s for s in ODS if abs(s - od) <= OD_TOL), None)
    w = next((s for s in WALLS if abs(s - wall) <= WALL_TOL), None)
    return (o, w) if o is not None and w is not None else None


def inch_text(mm_value: float) -> str:
    """`1-1/8in`, `.035in`: a listed size in the stockist's words."""
    inches = mm_value / INCH
    if inches < 0.25:
        return f"{inches:.3f}in".lstrip("0")
    whole, eighths = divmod(round(inches * 8), 8)
    if not eighths:
        return f"{whole}in"
    from math import gcd

    g = gcd(eighths, 8)
    frac = f"{eighths // g}/{8 // g}"
    return f"{whole}-{frac}in" if whole else f"{frac}in"
