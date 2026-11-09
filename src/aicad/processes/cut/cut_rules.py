"""The profile-cutting rules the cut lints read (`aicad.processes.cut.kernel.cut_lints`), each on its source: a part cut as a 2D
profile from plate by a laser, a waterjet or a plasma torch (`process = "cut"`). Every number is typical: a shop's
own replace them, and the project's `[cut]` section is where its method, its kerf and its thickest plate go.

The figures are the common job-shop ones (a fibre laser of 3 to 6kW, an abrasive waterjet, a CNC air plasma of 65 to
105A), written from memory of the cutting guides and machine makers' charts, not read for this: each Source says so.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.cards._core import Source

METHODS = ("laser", "waterjet", "plasma")

THICKEST = Source("the thickest plate each method cuts, by material", "a fibre laser of 3 to 6kW: mild steel 20mm, "
                  "stainless 15mm, aluminium 12mm, brass 6mm; an abrasive waterjet: 150mm of any metal; a CNC air "
                  "plasma of 65 to 105A: mild steel 25mm, stainless and aluminium 20mm (it does not cut brass well)",
                  "typical",
                  note="from memory of job shops' and machine makers' capacity charts (Trumpf's and Bystronic's "
                       "fibre lasers, Hypertherm's Powermax cut charts), not read for this: a shop's own machine "
                       "goes in [cut] thickest")
SMALLEST_HOLE = Source("the smallest hole each method cuts round", "a laser: about the plate's thickness (in steel; a "
                       "smaller hole is cut but not round, the pierce scars it); a waterjet: about 1mm (its jet "
                       "and the abrasive's stream); a plasma: about 1.5 times the thickness (the arc's bevel and "
                       "pierce)", "typical",
                       note="the cutting guides' rules of thumb (SendCutSend's and Hypertherm's design guides give "
                            "about these), from memory: a hole smaller is drilled after cutting")
KERF = Source("the kerf each method cuts", "a laser about 0.2mm, a waterjet about 0.9mm, a plasma about 1.5mm",
              "typical", note="from memory of the makers' charts; the shop offsets its path by half the kerf, so the "
                              "drawn profile is the part's own edge. [cut] kerf sets it")

# the thickest plate (mm) by method and material family (`family`), `THICKEST`; a family not listed has no limit known
THICKEST_MM = {
    "laser": {"steel": 20.0, "stainless": 15.0, "aluminium": 12.0, "brass": 6.0},
    "waterjet": {"steel": 150.0, "stainless": 150.0, "aluminium": 150.0, "brass": 150.0},
    "plasma": {"steel": 25.0, "stainless": 20.0, "aluminium": 20.0},
}
KERF_MM = {"laser": 0.2, "waterjet": 0.9, "plasma": 1.5}  # `KERF`
HOLE_THICKNESSES = {"laser": 1.0, "waterjet": 0.0, "plasma": 1.5}  # a hole's least width, in thicknesses
HOLE_LEAST_MM = {"laser": 0.0, "waterjet": 1.0, "plasma": 0.0}  # and in mm: the larger of the two (`SMALLEST_HOLE`)


def family(material: str | None) -> str | None:
    """A material's family the cutting charts list it under: `"steel"` (mild and alloy steel, cast iron),
    `"stainless"`, `"aluminium"`, `"brass"` (brass and copper), or None (any other: a plastic, a wood)."""
    if not isinstance(material, str):
        return None
    m = material.lower()
    if m.startswith("stainless"):
        return "stainless"
    if m.startswith(("alumin", "aluminum")):
        return "aluminium"
    if m.startswith(("brass", "copper", "bronze")):
        return "brass"
    if m.startswith(("steel", "grey_iron", "iron", "mild")):
        return "steel"
    return None


def thickest(method: str, material: str | None, profile=None) -> float | None:
    """The thickest plate (mm) `method` cuts in `material`: `[cut] thickest`'s entry for the material's name, else
    for its family, else `THICKEST_MM`'s; None when none is known."""
    own = dict(getattr(profile, "cut_thickest", ()) or ()) if profile is not None else {}
    fam = family(material)
    for key in (material, fam):
        if key is not None and key in own:
            return float(own[key].value)
    return THICKEST_MM.get(method, {}).get(fam) if fam is not None else None


def kerf(profile=None) -> float:
    """The kerf (mm): `[cut] kerf`, else the method's typical one."""
    method = getattr(profile, "cut_method", "laser") if profile is not None else "laser"
    own = getattr(profile, "cut_kerf", None) if profile is not None else None
    return float(own.value) if own is not None else KERF_MM[method]


def least_hole(method: str, t: float, kerf_mm: float = 0.0) -> float:
    """The smallest hole (mm across) `method` cuts round in plate `t` thick: `SMALLEST_HOLE`, and never under the
    kerf."""
    return max(HOLE_THICKNESSES[method] * t, HOLE_LEAST_MM[method], kerf_mm)
