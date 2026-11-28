"""The tube and weld rules the tube lint and the weld checks read (`aicad.kits.weld.kernel.tube_lints`, `aicad.kits.weld.kernel.welds`),
each on its source: the tube sizes a stockist carries, the dihedral angles a fillet weld can be laid in, and the
vent a sealed tube needs. Every number is typical: a stockist's list or a welding procedure replaces it.

Pure Python: never imports OCP or `aicad.kernel`."""
import math

from aicad.cards._core import Source
from aicad.core.grow_types import GrowRules
from aicad.process import material_of, strengths_of

INCH = 25.4  # mm

CHROMOLY_TUBE = Source("4130 chromoly round tube a stockist carries (seamless and DOM, SAE 4130, AMS 6360 / "
                       "MIL-T-6736 sizes)", "ODs 3/8 to 2in in eighths, walls .028, .035, .049, .058, .065, .083, "
                       ".095 and .120in", "typical",
                       note="the common inch sizes aircraft and frame builders buy; bicycle tube sets (Columbus, "
                            "Reynolds, True Temper) use the same ODs (22.2, 25.4, 28.6, 31.8, 34.9mm) with butted "
                            "walls: `BUTTED_TUBE`")
BUTTED_TUBE = Source("4130 butted bicycle frame tube as framebuilders' suppliers list it (True Temper, Reynolds 520 "
                     "and 4130 sets, Kaisei 8630R, Nova Cycles 4130)", "ODs 22.2, 25.4, 28.6, 31.8 and 34.9mm (the "
                     "inch ODs); butts 0.8 to 1.2mm, middles 0.5 to 0.9mm, the butt at least 0.2mm over the "
                     "middle; butts about 80 to 150mm, tapers 30 to 60mm", "typical",
                     note="the ranges the common 4130 and chromoly sets fall in, not one catalogue's list: a set is "
                          "sold by its tubes' profiles and lengths, and a builder's supplier's sheet replaces these")
BEND_DIES = Source("Tingley, Selecting the right mandrel and wiper (The Fabricator, Tube & Pipe Journal, 2010)",
                   "wall factor = the tube's OD over its wall; D of bend = the bend's centreline radius over the OD; "
                   "3/4 D is the tightest tube bend suitable for rotary draw bending; a chart of the two picks no "
                   "mandrel, a standard mandrel, a mandrel and wiper, or high-pressure tooling; its example, a "
                   "wall factor of 30.8 at 2D, needs a two-ball mandrel and a wiper", "public",
                   url="https://www.thefabricator.com/tubepipejournal/article/tubepipefabrication/"
                       "selecting-the-right-mandrel-and-wiper",
                   note="the chart's zones are not given in numbers: aicad's lines are a rule of thumb fitted to "
                        "its example (`MANDREL_PER_D`), and `LEAST_D` is a shop's standard die, not the 3/4 D "
                        "limit")
SPRINGBACK = Source("aicad's springback of a bent tube", "the elastic recovery of a fully plastic section: on release "
                    "the curvature falls by σy·Zp / (E·I) (Zp the plastic section modulus, I the second moment); the "
                    "bend opens by that times its arc, so it is overbent by it, on a die that much tighter",
                    "typical", note="beam theory's upper bound for a section bent well past yield (a rotary-draw "
                                    "bend is, at a few D); the tube's ovalising and the strain hardening are left "
                                    "out: a test bend on the shop's bender sets the real figure")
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

STRUCTURAL_CHS = Source("EN 10210-2:2019 hot finished structural hollow sections, circular (a steel stockholder's "
                        "S355J2H range)", "ODs 21.3 to 508mm; walls 2.6 to 25mm by OD", "standard",
                        note="from memory, unread: the common sizes UK and European stockholders list (Tata Celsius "
                             "355, Barrett, Kloeckner), not the standard's whole table; a stockholder's list replaces "
                             "these")
# EN 10210-2's common circular sizes, `STRUCTURAL_CHS`: OD (mm) -> its stocked walls (mm)
CHS = {21.3: (3.2,), 26.9: (3.2,), 33.7: (3.2, 4.0), 42.4: (3.2, 4.0), 48.3: (3.2, 4.0, 5.0), 60.3: (3.2, 4.0, 5.0),
       76.1: (3.2, 4.0, 5.0, 6.3), 88.9: (3.2, 4.0, 5.0, 6.3), 114.3: (3.6, 5.0, 6.3), 139.7: (5.0, 6.3, 8.0, 10.0),
       168.3: (5.0, 6.3, 8.0, 10.0, 12.5), 193.7: (5.0, 6.3, 8.0, 10.0, 12.5, 16.0),
       219.1: (6.3, 8.0, 10.0, 12.5, 16.0), 244.5: (8.0, 10.0, 12.5, 16.0), 273.0: (6.3, 8.0, 10.0, 12.5, 16.0),
       323.9: (6.3, 8.0, 10.0, 12.5, 16.0), 355.6: (8.0, 10.0, 12.5, 16.0), 406.4: (8.0, 10.0, 12.5, 16.0),
       457.0: (10.0, 12.5, 16.0), 508.0: (10.0, 12.5, 16.0)}

ODS = tuple(round(i * INCH / 8, 3) for i in range(3, 17))  # mm, 3/8 to 2in in eighths, `CHROMOLY_TUBE`
WALLS = tuple(round(w * INCH, 3) for w in (0.028, 0.035, 0.049, 0.058, 0.065, 0.083, 0.095, 0.120))  # mm
OD_TOL = 0.1  # mm: an OD this near a listed one is that size
WALL_TOL = 0.02  # mm: a wall this near a listed one is that gauge
CUT_ALLOWANCE = 3.0  # mm over the longest generator, `AICAD_TUBE_ALLOWANCE`
ACUTE_WARN = 30.0  # deg: a fillet weld's dihedral under this warns (`DOWSWELL`)
ACUTE_FAIL = 15.0  # deg: under this a torch can't reach the root (`DOWSWELL`)
VENT = 2.0  # mm: the vent a `weld.cope(vent=True)` drills, `AICAD_VENT`
BUTTED_ODS = (22.225, 25.4, 28.575, 31.75, 34.925)  # mm, `BUTTED_TUBE`
BUTT_WALLS = (0.8, 1.2)  # mm, a butt's least and most, `BUTTED_TUBE`
MIDDLE_WALLS = (0.5, 0.9)  # mm, a middle's least and most
BUTT_STEP = 0.2  # mm: a butt at least this over its middle
LEAST_D = 1.5  # a bend's centreline radius over its OD: tighter than a shop's standard rotary-draw die (`BEND_DIES`:
# 3/4 D is the limit with special tooling); a rule of thumb
MANDREL_PER_D = 8.0  # a wall factor (OD/wall) over this times the D of bend wants a mandrel: a rule of thumb fitted to
# `BEND_DIES`' example (30.8 at 2D: a mandrel; 16 or less at 2D would bend empty)
WIPER_PER_D = 15.0  # a wall factor over this times the D of bend wants a wiper too (thin wall, tight bend)


def butted_for(od: float, walls: tuple) -> bool:
    """Whether a butted tube of `od` and `walls` (start, middle, end; mm) is in the ranges a 4130 butted set's tubes
    fall in (`BUTTED_TUBE`): a listed OD, each butt and the middle in range, each butt `BUTT_STEP` over the middle
    (an end at the middle's wall is single-butted there)."""
    t0, tm, t1 = walls
    if not any(abs(o - od) <= OD_TOL for o in BUTTED_ODS) or not MIDDLE_WALLS[0] - 1e-9 <= tm <= MIDDLE_WALLS[1] + 1e-9:
        return False
    return all(abs(t - tm) < 1e-9 or (BUTT_WALLS[0] - 1e-9 <= t <= BUTT_WALLS[1] + 1e-9 and t >= tm + BUTT_STEP - 1e-9)
               for t in (t0, t1))


def bend_tooling(od: float, wall: float, radius: float) -> tuple[float, float, str]:
    """`(wall factor, D of bend, tooling)` of a bend of centreline `radius` in a tube `od` x `wall` (mm): "none",
    "a mandrel", "a mandrel and a wiper" (`BEND_DIES`, a rule of thumb: `MANDREL_PER_D`, `WIPER_PER_D`)."""
    wf, d = od / wall, radius / od
    tooling = ("a mandrel and a wiper" if wf > WIPER_PER_D * d else "a mandrel" if wf > MANDREL_PER_D * d else "none")
    return wf, d, tooling


def springback(od: float, wall: float, radius: float, angle: float, e: float, yield_: float) -> dict:
    """A bend's springback (`SPRINGBACK`): a tube `od` x `wall` (mm) bent to centreline `radius` (mm) through `angle`
    (deg), of modulus `e` and yield `yield_` (MPa). The fully plastic section's moment σy·Zp released elastically
    takes Δκ = σy·Zp / (E·I) off its curvature (the arc's length kept): `dk` (1/mm); `opens` (deg: a bend made on a
    die of `radius` opens by `angle`·Δκ·R, to a radius 1/(1/R − Δκ), `relaxed`); `die` (mm: the die's centreline
    radius R/(1 + Δκ·R) that springs back to `radius`) and `bend_to` (deg: the angle to bend on it, `angle`·(1 + Δκ·R),
    so it springs back to `angle`), `overbend` (`bend_to` − `angle`); `strain` the outer fibre's over the yield
    strain (the fully plastic section stands for a bend well past yield). Refused (`ValueError`): a bend that never
    yields (its outer fibre's strain under the yield's: it springs back straight)."""
    if not (od / 2) / radius > yield_ / e:
        text = f"a bend of {radius:g}mm centreline radius in a Ø{od:g}mm tube never yields: it springs back straight"
        raise ValueError(text)  # builtin-ok: a pure rule; the tube-bend lint catches it
    d = od - 2 * wall
    zp = (od ** 3 - d ** 3) / 6
    i = math.pi * (od ** 4 - d ** 4) / 64
    dk = yield_ * zp / (e * i)
    k = dk * radius
    relaxed = math.inf if k >= 1 else radius / (1 - k)
    return {"dk": dk, "opens": angle * k, "relaxed": relaxed, "die": radius / (1 + k), "bend_to": angle * (1 + k),
            "overbend": angle * k, "strain": (od / 2) / radius / (yield_ / e)}


def stock_for(od: float, wall: float) -> tuple[float, float] | None:
    """`(od, wall)` of the listed size `od` x `wall` (mm) is, within `OD_TOL` and `WALL_TOL`, or None."""
    o = next((s for s in ODS if abs(s - od) <= OD_TOL), None)
    w = next((s for s in WALLS if abs(s - wall) <= WALL_TOL), None)
    return (o, w) if o is not None and w is not None else None


def structural_for(od: float, wall: float) -> tuple[float, float] | None:
    """`(od, wall)` of the EN 10210-2 circular hollow section (`CHS`) `od` x `wall` (mm) is, within `OD_TOL` and
    `WALL_TOL`, or None."""
    o = next((s for s in CHS if abs(s - od) <= OD_TOL), None)
    w = None if o is None else next((s for s in CHS[o] if abs(s - wall) <= WALL_TOL), None)
    return (o, w) if w is not None else None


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


# --- a grown weldment's rules (grown bodies spec §5a: `Process.grow`) ------------------------------------------------

AICAD_WELD_GAP = Source("aicad's least gap between a grown weldment's tubes", "the smallest stocked OD", "typical",
                        note="a design choice: two tubes closer than a tube's width leave no room for a torch at the "
                             "root of either weld; no source gives a figure")


def stock_ods(material: str | None) -> tuple:
    """The round tube ODs (mm) a stockist carries in `material`: 4130 chromoly's inch sizes (`ODS`, `CHROMOLY_TUBE`)
    for a 4130 steel, else EN 10210-2's structural circular hollow sections (`CHS`, `STRUCTURAL_CHS`)."""
    if isinstance(material, str) and "4130" in material:
        return ODS
    return tuple(sorted(CHS))


def grow_rules(part, profile, plane):
    """The tube process's `Process.grow`: a grown weldment's `GrowRules`, its members straight round tube welded at the
    nodes. Each member's width snaps up to a stocked OD (`sizes`, `stock_ods`); members no thinner than the smallest,
    and no closer (`AICAD_WELD_GAP`); sharp corners (coped ends meet at the nodes); no taper; closed openings free (a
    frame is all openings). Allowables from the material (`aicad.process.strengths_of`)."""
    sizes = stock_ods(material_of(part, profile).value)
    tension, compression, modulus = strengths_of(part, profile)
    return GrowRules(min_member=sizes[0], min_gap=sizes[0], inside_r=0.0, outside_r=0.0, taper_deg=0.0,
                     hollows="free", sizes=sizes, tension=tension, compression=compression, modulus=modulus)
