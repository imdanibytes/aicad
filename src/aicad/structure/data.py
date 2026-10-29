"""Frame strength's sourced data (E1 spec §1, §4): printed materials' stiffness, strength by orientation, heat and
creep; metals' stiffness and yield; the factors an allowable is composed of; the safety factors (design choices); the
frame model's validity limits; the fasteners' capacities in printed parts. Every value is a `Sourced` value or a
`Factor` on a `Source`: `maker` (a technical data sheet, printed specimens: Prusament, Polymaker, Bambu, BASF; PEM,
SPIROL), `public` (peer-reviewed: Amza 2021, Krawulski 2025, Gkougkousi 2024, Dogan 2022, Ahn 2002), `typical`
(community tests: CNC Kitchen, Prusa's blog; the research's own proposals, their notes beginning "assumed:" or
"design choice:"). A material without a table entry has no allowable: `holds` names the ones that do.

The numbers come from docs/superpowers/research/research_notes/Frame strength for printed machines/
(printed_material_properties.md, joints_in_printed_parts.md, stiffness_without_fea.md) and its report, retrieved
2026-10-11, but for the metals' (textbook values the research neither gives nor fetches: labelled assumed).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.cards._core import Source, Sourced, sourced
from aicad.core.units import Quantity

MPA = Quantity(1.0, "stress")  # 1 MPa = 1 N/mm²


@dataclass(frozen=True)
class Factor:
    """A sourced plain number (a ratio, a factor, a coefficient)."""

    value: float
    source: Source


# --- sources ---------------------------------------------------------------------------------------------------------

PRUSAMENT_PLA = Source("Prusament PLA technical data sheet v1.1 (2022)", "tensile, flexural, HDT; ISO 527-1",
                       "maker", url="https://www.matterhackers.com/r/xFvGl8",
                       note="i3 MK3, 0.2mm layers, 2 perimeters, 0 top/bottom, 100% rectilinear infill; its 'vertical' "
                            "bars are printed on edge (XZ), still loaded in the layer plane")
PRUSAMENT_PETG = Source("Prusament PETG technical data sheet v1.1 (2022)", "tensile, HDT; ISO 527-1", "maker",
                        url="https://www.3dprintergear.com.au/assets/files/technical-data-sheet%20(1).pdf",
                        note="i3 MK3, 0.2mm layers, 2 perimeters, 0 top/bottom, 100% rectilinear infill")
POLYMAKER_PETG = Source("Polymaker PolyLite PETG technical data sheet", "tensile XY and Z (ISO 527)", "maker",
                        url="https://wiki.polymaker.com/polymaker-products/more-about-our-products/documents/"
                            "technical-data-sheets/petg-pet/polylite-tm-petg",
                        note="100% infill, 2 walls, 3 top/bottom, fan off")
BAMBU_PETG = Source("Bambu PETG Basic technical data sheet v2.0", "tensile XY and Z, DSC (ISO 527)", "maker",
                    url="https://www.additive-x.com/shop/mpattachments/file/viewonline/id/580/product_id/2330",
                    note="100% infill, annealed and dried 65°C/8h before testing")
BASF_PLA = Source("BASF Ultrafuse PLA technical data sheet v4.3 (2020)", "tensile XY and ZX, Tg (ISO 527, "
                  "ISO 11357-2)", "maker",
                  url="https://info.sculpteo.com/hubfs/Material%20documentation/Big%20Rep%20PLA/"
                      "Ultrafuse_PLA_TDS_EN_v4.3.pdf", note="specimen infill not stated")
POLYMAKER_ABS = Source("Polymaker PolyLite ABS technical data sheet V5.5", "tensile XY and Z", "maker",
                       url="https://polymaker.com/wp-content/uploads/lana-downloads/PolyLite-ABS_TDS_EN_V5.5.pdf",
                       note="values from the indexed sheet; specimen settings not retrieved")
POLYMAKER_ASA = Source("Polymaker PolyLite ASA technical data sheet V5.4", "tensile XY and Z", "maker",
                       url="https://polymaker.com/wp-content/uploads/lana-downloads/PolyLite_ASA_TDS_EN_V5.4.pdf",
                       note="values from the indexed sheet; specimen settings not retrieved")
POLYMAKER_COPA = Source("Polymaker PolyMide CoPA technical data sheet V5.5 (2026)", "tensile XY and Z, dry and "
                        "conditioned 70% RH; HDT; DSC", "maker",
                        url="https://polymaker.com/wp-content/uploads/lana-downloads/"
                            "TDS_Polymaker_PolyMide-CoPA_V5.5_2026-01-06_EN.pdf",
                        note="100% infill, 2 shells, 3 top/bottom, fan off")
CNC_HOOKS = Source("CNC Kitchen, Comparing PLA, PETG & ASA", "hooks printed upright vs flat: 55%, 46%, 29% (ASA, "
                   "no enclosure)", "typical", url="https://cnckitchen.com/blog/comparing-pla-petg-amp-asa-feat-prusament",
                   note="community test; ASA 'gives' at 110°C, fails at 120°C")
AMZA = Source("Amza et al., Polymers 13:4132 (2021)", "15mm cubes in compression along Z; an M6 bolted joint's "
              "7-day clamp loss", "public", url="https://pmc.ncbi.nlm.nih.gov/articles/PMC8659210/",
              note="peer-reviewed; 100% grid infill, 2 contours, 0.2mm layers; one week-long M6 test")
KRAWULSKI = Source("Krawulski et al., Sci. J. Gdynia Maritime Univ. 136 (2025)", "printed ASA, honeycomb infill: "
                   "E and strength at 20/40/60/80/100%", "public",
                   url="https://sjgmu.umg.edu.pl/index.php/sjgmu/article/download/506/362/1250",
                   note="peer-reviewed; whole specimens (walls and infill), wall count not stated")
GKOUGKOUSI = Source("Gkougkousi et al., Materials 17:1215 (2024)", "ball-on-disk friction of printed surfaces",
                    "public", url="https://pmc.ncbi.nlm.nih.gov/articles/PMC10933746/",
                    note="peer-reviewed; against a steel ball: no printed-on-printed figure exists")
RESEARCH = "docs/superpowers/research/reports/Frame strength for printed machines.md"
PROPOSAL = Source("E1 research: Frame strength for printed machines", "σ_allow = σ_XY × k_orient × k_infill × "
                  "k_temp / SF", "typical", url=RESEARCH,
                  note="assumed: the research's proposal built from the data above; no standards body publishes FDM "
                       "allowables")
SAFETY = Source("E1 research: Frame strength for printed machines", "safety factors", "typical", url=RESEARCH,
                note="design choice: SF 2 to 3 for static loads, 4 or more for a sustained load (belt tension, "
                     "weight); no published convention for printed parts")
CNC_INSERTS = Source("CNC Kitchen, Helicoils vs Threaded Inserts vs Embedded Nuts", "M3 in PETG, 4 perimeters, 100% "
                     "infill: insert 1.17kN / 3N·m, direct screw 1.16kN / 1N·m, nut trap 1.63kN (bottom) and 0.84kN "
                     "(side) / 2N·m", "typical",
                     url="https://www.cnckitchen.com/blog/helicoils-threaded-insets-and-embedded-nuts-in-3d-prints-"
                         "strength-amp-strength-assessment", note="community test, about 3 samples per point")
CNC_HOLES = Source("CNC Kitchen, Are Our Heat-Set Insert Datasheets Wrong?", "M3 inserts in PLA, as-printed holes of "
                   "3.6 to 4.0mm: about 1.4kN, 3 to 4N·m", "typical",
                   url="https://www.cnckitchen.com/blog/are-our-heat-set-insert-datasheets-wrong",
                   note="community test; printed holes come out about 0.25mm small")
CNC_PLA_SCREW = Source("CNC Kitchen, Threaded Inserts Cheap vs Expensive", "M3 screw straight into a 2.7mm hole in "
                       "PLA: 1.39kN, about 1N·m", "typical",
                       url="https://www.cnckitchen.com/blog/threaded-inserts-for-3d-prints-cheap-vs-expensive",
                       note="community test")
PEM_M3 = Source("PEM ISB-M3 and IUTA-M3 heat-set inserts", "in moulded ABS: 680 and 730N, 1.6N·m", "maker",
                url="https://www.pemnet.com/de/products/product-finder/isb-m3/", note="moulded test sheets, not prints")
PEM_M4 = Source("PEM IUTFC-M4 heat-set insert", "in moulded ABS: 963N, 4.1N·m", "maker",
                url="https://stageaws.pemnet.com/products/product-finder/iutfc-m4/", note="moulded, not printed")
PEM_M6 = Source("PEM IUTF series", "M6 in moulded ABS: 2130N, 11.7N·m", "maker",
                url="https://www.pemnet.com/products/product-finder/iutfa-024/", note="moulded, not printed")
SPIROL = Source("SPIROL, How to Select a Threaded Insert for Your 3D Printed Assembly", "printed parts carry 70 to "
                "80% of the moulded figure; performance rises linearly with infill; a solid boss 1.5 to 2x the knurl",
                "maker", url="https://www.spirol.com/assets/files/inserts-for-3d-printed-assemblies-us.pdf")
TORQUE_CAPS = Source("E1 research: Frame strength for printed machines", "torque caps about half the measured strip "
                     "or torque-out", "typical", url=RESEARCH,
                     note="assumed: the research's proposals (insert 1.5N·m, direct screw 0.5, nut trap 1, insert in "
                          "ABS 0.8; M4 by PEM's 2.5x)")
PRELOAD = Source("F = T / (K·d)", "the nut factor K, 0.2 dry steel to 0.3 (Amza's choice)", "typical",
                 note="general bolting practice, as the research applies it")
SEAM = Source("E1 research: Frame strength for printed machines", "seams", "typical", url=RESEARCH,
              note="no seam test data: screws and bearing only (Prusa's single-sample glue test and an abstract on "
                   "interlocking teeth are all the data there is)")
TIMOSHENKO = Source("Timoshenko–Ehrenfest beam theory", "δ = PL³/3EI + PL/κGA; κ 5/6 for a rectangle (Cowper)",
                    "public", url="https://en.wikipedia.org/wiki/Timoshenko%E2%80%93Ehrenfest_beam_theory")
SAINT_VENANT = Source("Saint-Venant's principle", "beam stresses unreliable within about one section depth of a "
                      "load, support or joint", "public", url="https://www.jove.com/science-education/15604/"
                      "saint-venant-s-principle")
PLATES = Source("Bending of plates", "small-deflection theory while w < t/2", "public",
                url="https://en.wikipedia.org/wiki/Bending_of_plates")
MECHANICALC = Source("MechaniCalc, Column Buckling", "Euler above π√(2E/S_y), Johnson below; K 2.1 fixed-free, 1.0 "
                     "pinned-pinned (recommended)", "public", url="https://mechanicalc.com/reference/column-buckling")
PETERSON = Source("Peterson's stress concentration factors", "a small round hole in a wide plate: Kt 3", "typical",
                  url="https://www.machinedesign.com/3d-printing-cad/fea-and-simulation/article/21832451/"
                      "shoulderfillet-stresses-finesse",
                  note="assumed: the textbook value, not fetched by the research; Peterson's charts underpredict "
                       "shoulder fillets by 24% against refined FEA")
ROARK = Source("Roark's Formulas for Stress and Strain", "torsion constants: a rectangle ab³/3 − 0.21b⁴ + "
               "0.0175b⁸/a⁴; a thin open wall Σbt³/3; a thin closed cell 4A_m²/∮ds/t (Bredt)", "public",
               url="https://en.wikipedia.org/wiki/Torsion_constant",
               note="the research's search summary printed the rectangle's last sign as −; Roark's form gives + (a "
                    "square's J 0.1406a⁴)")
METALS = Source("Engineering ToolBox", "Young's modulus and yield of common metals", "typical",
                url="https://www.engineeringtoolbox.com/young-modulus-d_417.html",
                note="assumed: textbook values, not in the E1 research (its notes neither give nor fetch them); a "
                     "rod or extrusion's datasheet replaces them")
HOOK_HEAT = Source("CNC Kitchen, Comparing PLA, PETG & ASA", "an ASA hook 'gives' at 110°C, fails at 120°C", "typical",
                   url=CNC_HOOKS.url, note="assumed: a softening temperature from a hook test, not an HDT (none "
                                           "sourced at 0.45MPa), read as ASA's HDT")
HOOK_HEAT_ABS = Source(HOOK_HEAT.title, HOOK_HEAT.where, "typical", url=CNC_HOOKS.url,
                       note="assumed: ASA's hook-test softening temperature borrowed for ABS (no ABS figure); not an "
                            "HDT")
COPA_WET_HDT = Source(POLYMAKER_COPA.title, "HDT", "maker", url=POLYMAKER_COPA.url,
                      note="measured dry: the sheet gives no conditioned HDT, so the wet nylon takes the dry one's "
                           "(its Tg, 66°C, is lower still when wet; holds reads the HDT only)")
CLAMP_LEFT = Source("Amza et al., Polymers 13:4132 (2021)", "an M6 bolted joint's clamp after 7 days: PLA lost 3.3%, "
                    "PETG 11.5%", "typical", url=AMZA.url,
                    note="derived: Amza's 3.3% (PLA) and 11.5% (PETG) loss in one week-long M6 test, rounded down to "
                         "0.9 and 0.8 with margin for longer service (the research's)")
INFILL_SOURCE = Source(KRAWULSKI.title, KRAWULSKI.where, "public", url=KRAWULSKI.url,
                       note="assumed: printed ASA with honeycomb infill, applied to every material (no other "
                            "material's curve)")
FULL_INFILL = Source("definition", "a solid section keeps all of its strength", "typical",
                     note="the definition: k_infill 1 at 100% infill")


# --- printed materials ------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Printed:
    """A printed material's data (spec §1): `e` its in-plane modulus and `e_ratio` the across-layer one's share (the
    lowest datasheet's: stiffness barely depends on direction); `s_xy` its in-plane tensile strength, `z_ratio` the
    datasheets' lowest across-layer share, `bond` the bond tests' band (record only), `k_across` the orientation
    factor across layers (the research's proposal); `s_c` its compressive strength (None: none sourced, its `s_xy`
    stands in); `hdt` its heat deflection temperature (°C, 0.45 MPa; ABS and ASA a hook test's softening
    temperature, assumed), `tg` its glass transition (°C, None: none sourced; recorded, not read); `creep` the share
    of a bolted joint's clamp left after a week (None: none sourced); `mu` its friction against steel (None: none
    sourced)."""

    name: str
    e: Sourced
    e_ratio: Factor
    s_xy: Sourced
    z_ratio: Factor
    bond: tuple
    k_across: Factor
    s_c: Sourced | None
    hdt: Factor
    tg: Factor | None
    creep: Factor | None
    mu: Factor | None

    @property
    def s_z(self) -> Quantity:
        """The across-layer strength: σ_XY × the lower of `k_across` and the datasheets' `z_ratio` (spec §1: the
        lower governs)."""
        return self.s_xy * min(self.k_across.value, self.z_ratio.value)

    @property
    def compressive(self) -> Quantity:
        """Its compressive strength, else its in-plane tensile strength (conservative: none sourced)."""
        return self.s_c if self.s_c is not None else self.s_xy


def _f(v: float, source: Source) -> Factor:
    return Factor(v, source)


K_ACROSS = _f(0.5, PROPOSAL)  # across the layers (bond tests 0.3–0.55 of in-plane)
K_OPEN = _f(0.3, CNC_HOOKS)  # ABS and ASA printed without an enclosure (CNC Kitchen's ASA hook, 29%)

PRINTED = {
    "pla": Printed("pla", sourced(2300 * MPA, PRUSAMENT_PLA), _f(0.92, BASF_PLA), sourced(51 * MPA, PRUSAMENT_PLA),
                   _f(0.61, BASF_PLA), (0.33, 0.55), K_ACROSS, sourced(78.06 * MPA, AMZA), _f(55.0, PRUSAMENT_PLA),
                   _f(61.0, BASF_PLA), _f(0.9, CLAMP_LEFT), _f(0.215, GKOUGKOUSI)),
    "petg": Printed("petg", sourced(1500 * MPA, PRUSAMENT_PETG), _f(0.77, BAMBU_PETG),
                    sourced(47 * MPA, PRUSAMENT_PETG), _f(0.81, BAMBU_PETG), (0.38, 0.46), K_ACROSS,
                    sourced(65.94 * MPA, AMZA), _f(68.0, PRUSAMENT_PETG), _f(68.0, BAMBU_PETG), _f(0.8, CLAMP_LEFT),
                    _f(0.098, GKOUGKOUSI)),
    "abs": Printed("abs", sourced(2246.6 * MPA, POLYMAKER_ABS), _f(0.93, POLYMAKER_ABS),
                   sourced(33.4 * MPA, POLYMAKER_ABS), _f(0.89, POLYMAKER_ABS), (0.29, 0.29), K_OPEN, None,
                   _f(110.0, HOOK_HEAT_ABS), None, None, None),
    "asa": Printed("asa", sourced(2379 * MPA, POLYMAKER_ASA), _f(0.83, POLYMAKER_ASA),
                   sourced(43.8 * MPA, POLYMAKER_ASA), _f(0.73, POLYMAKER_ASA), (0.29, 0.29), K_OPEN, None,
                   _f(110.0, HOOK_HEAT), None, None, None),
    "pa": Printed("pa", sourced(2703 * MPA, POLYMAKER_COPA), _f(0.82, POLYMAKER_COPA),
                  sourced(78.0 * MPA, POLYMAKER_COPA), _f(0.59, POLYMAKER_COPA), (), K_ACROSS, None,
                  _f(111.0, POLYMAKER_COPA), _f(66.0, POLYMAKER_COPA), None, None),
    "pa_wet": Printed("pa_wet", sourced(724 * MPA, POLYMAKER_COPA), _f(0.91, POLYMAKER_COPA),
                      sourced(34.3 * MPA, POLYMAKER_COPA), _f(0.40, POLYMAKER_COPA), (), K_ACROSS, None,
                      _f(111.0, COPA_WET_HDT), _f(66.0, POLYMAKER_COPA), None, None),
}

CREEP_ASSUMED = _f(0.8, Source("E1 research", "a bolted joint's clamp left after a week", "typical", url=RESEARCH,
                               note="assumed: PETG's 0.8 for a material with no creep data (Amza tested PLA and PETG "
                                    "only)"))
MU_ASSUMED = _f(0.1, Source("E1 research", "friction against steel", "typical", url=RESEARCH,
                            note="assumed: PETG's 0.1 for a material with no figure"))


@dataclass(frozen=True)
class Metal:
    """A metal on a frame's path (a steel rod, an aluminium extrusion): `e` and `yield_`, typical; `g` its shear
    modulus where a maker gives it (R1: Hydro's 6063), else E/(2(1 + ν))."""

    name: str
    e: Sourced
    yield_: Sourced
    g: Sourced | None = None


# R1 (batch 3): an EndMill is carbide; a holds path through one needs its stiffness and strength
CARBIDE = Source("Goodfellow tungsten carbide WC 94/Co 6 (AZoM)", "tensile modulus 600GPa, tensile strength 1440MPa, "
                 "compressive strength 5300 to 7000MPa", "typical",
                 url="https://www.azom.com/article.aspx?ArticleID=2278",
                 note="assumed: a handbook value, not in the R1 research; carbide is brittle: its tensile strength "
                      "stands for the yield")
# grey cast iron EN-GJL-250 (EN 1561): brittle, no yield; its 0.1% proof stress (Rp0.1, 165 to 228MPa) stands for it
GJL_250 = Source("KIPP, EN-GJL-250 material sheet", "E 103 to 118 kN/mm², Rm 250 to 350MPa, Rp0.1 165 to 228MPa, "
                 "density 7.20g/cm³", "maker", url="https://kipp.es/en/en-gjl-250",
                 note="the lower ends: E 103GPa, Rp0.1 165MPa standing for a yield grey iron does not have")
# SAE 4130 chromoly, normalized: a welded frame's tube (the bicycle)
CHROMOLY = Source("MakeItFrom, Normalized SAE-AISI 4130 Cr-Mo Steel", "elastic modulus 190GPa, yield strength 440MPa, "
                  "tensile strength 670MPa, density 7.8g/cm³", "public",
                  url="https://makeitfrom.com/material-properties/Normalized-4130-Cr-Mo-Steel",
                  note="the parent tube's; a weld's heat-affected zone is softer, and no figure for it is read here")
# S355 structural steel (the truss bridge's hollow sections): EN 1993-1-1's design values
S355 = Source("EN 1993-1-1:2005 3.2.6 and Table 3.1; EN 10210-1 S355J2H", "E 210000MPa, G 81000MPa; S355 hot finished "
              "hollow sections, t <= 40mm: f_y 355MPa, f_u 490MPa (EN 1993-1-1 Table 3.1; EN 10210-1 gives f_y 355MPa "
              "to 16mm, 345MPa to 40mm, and f_u 470 to 630MPa)", "standard",
              note="from memory, unread: the design values Eurocode 3 takes; walls over 16mm yield at 345MPa")
METAL = {
    "steel_s355": Metal("steel_s355", sourced(210000 * MPA, S355), sourced(355 * MPA, S355), sourced(81000 * MPA, S355)),
    "steel_4130": Metal("steel_4130", sourced(190000 * MPA, CHROMOLY), sourced(440 * MPA, CHROMOLY)),
    "grey_iron": Metal("grey_iron", sourced(103000 * MPA, GJL_250), sourced(165 * MPA, GJL_250)),
    "steel": Metal("steel", sourced(200000 * MPA, METALS), sourced(250 * MPA, METALS)),
    "stainless_316": Metal("stainless_316", sourced(193000 * MPA, METALS), sourced(205 * MPA, METALS)),
    "aluminium_6061": Metal("aluminium_6061", sourced(69000 * MPA, METALS), sourced(276 * MPA, METALS)),
    "brass": Metal("brass", sourced(100000 * MPA, METALS), sourced(200 * MPA, METALS)),
    "carbide": Metal("carbide", sourced(600000 * MPA, CARBIDE), sourced(1440 * MPA, CARBIDE)),
}


# R1: EN AW-6063 T5, the T-slot extrusions' metal (its own here, so this module never loads aicad.parts)
HYDRO = Source("Hydro EN AW-6063 data sheet", "E 69GPa, G 26GPa; EN 755-2 T5 (t ≤ 10mm) Rp0.2 130MPa", "maker",
               url="https://hydro.com/globalassets/08-about-hydro/hydro-worldwide/austria/nenzing/alloy-data-sheets/"
                   "hydro-en-aw-6063.pdf",
               note="the conservative T5 alloy of the T-slot families; Misumi's HFS alloys are stronger")
ALUMINIUM_6063 = (sourced(Quantity(69000, "stress"), HYDRO), sourced(Quantity(130, "stress"), HYDRO),
                  sourced(Quantity(26000, "stress"), HYDRO))  # E, yield (T5), G
METAL["aluminium_6063"] = Metal("aluminium_6063", *ALUMINIUM_6063)
EXTRUSION_PREFIX = "extrusion_"  # an aicad.parts.Extrusion's effective-density material: `extrusion_<profile>`


def material(name: str):
    """The `Printed` or `Metal` entry named `name`, or None (no stiffness or strength data). R1: an extrusion's
    effective-density material (a catalogue profile's `extrusion_hfs5_2040`, in `aicad.process.MATERIALS`; a spec of
    your own's `extrusion_custom_<name>`) is EN AW-6063 T5's (Hydro), under its own name; a project's own
    `[materials.extrusion_foo]` is not (batch 4)."""
    from aicad.process import MATERIALS

    found = PRINTED.get(name) or METAL.get(name)
    if found is None and isinstance(name, str) and (name.startswith(EXTRUSION_PREFIX + "custom_") or (
            name.startswith(EXTRUSION_PREFIX) and name in MATERIALS)):
        return Metal(name, *ALUMINIUM_6063)
    return found


# --- the allowable's factors -----------------------------------------------------------------------------------------

# Krawulski's printed ASA (honeycomb): modulus and strength at 20/40/60/80/100% infill, as shares of 100%'s
INFILL_E = ((0.2, 1046 / 1924), (0.4, 1084 / 1924), (0.6, 1234 / 1924), (0.8, 1553 / 1924), (1.0, 1.0))
INFILL_S = ((0.2, 23.43 / 43.56), (0.4, 26.37 / 43.56), (0.6, 28.59 / 43.56), (0.8, 34.09 / 43.56), (1.0, 1.0))


def _interp(table, x: float) -> float:
    if x <= table[0][0]:
        return table[0][1] * max(x, 0.0) / table[0][0]  # to zero at no infill (below the data: assumed linear)
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return 1.0


def core_stiffness(infill: float) -> Factor:
    """φ(ρ): the infill core's stiffness share (spec §1: the ASA infill curve, applied to the core under the walls)."""
    return Factor(_interp(INFILL_E, infill), INFILL_SOURCE)


def infill_strength(infill: float) -> Factor:
    """k_infill: a section's strength share at `infill` (Krawulski's ASA, whole specimens; ~0.54 at 20%)."""
    return Factor(_interp(INFILL_S, infill), INFILL_SOURCE if infill < 1.0 else FULL_INFILL)


TEMP_FULL = 30.0  # °C below HDT: k_temp 1 at or below HDT − 30
TEMP_NONE = 5.0  # °C below HDT: k_temp 0 at or above HDT − 5
NEAR_HEAT = 20.0  # °C below HDT: printed-near-heat at or above HDT − 20
STEPPER_TEMP = 50.0  # °C: a part touching a stepper's case (the research's 40–60°C, its middle)
ROOM_TEMP = 25.0
TEMP_SOURCE = Source("E1 research: Frame strength for printed machines", "k_temp", "typical", url=RESEARCH,
                     note="assumed: the research's guesses (1 at 23°C, about 0.5 for PETG at 50–60°C, 0 for PLA at "
                          "50°C or above) read as a ramp from HDT − 30°C to HDT − 5°C; PLA next to a motor is a known "
                          "failure; Dogan 2022: printed specimens broke at 60°C in 3h (the research's notes say every "
                          "one but PC, and elsewhere that nylon did not)")
STEPPER_SOURCE = Source("E1 research: Frame strength for printed machines", "a stepper's case runs 40–60°C",
                        "typical", url=RESEARCH, note="assumed: 50°C, the middle")


def temperature_factor(printed: Printed, temp: float) -> Factor:
    """k_temp at `temp` °C: 1 up to HDT − 30, falling linearly to 0 at HDT − 5 (assumed)."""
    full, none = printed.hdt.value - TEMP_FULL, printed.hdt.value - TEMP_NONE
    k = 1.0 if temp <= full else 0.0 if temp >= none else (none - temp) / (none - full)
    return Factor(k, TEMP_SOURCE)


SF_SHORT = _f(2.5, SAFETY)
SF_SUSTAINED = _f(4.0, SAFETY)
KINDS = ("sustained", "short")


LABELS = ("assumed", "design choice", "derived")  # a note's label, named with its source


def cite(source: Source) -> str:
    """A source as a record names it: its title, kind, and its note's label (`assumed`, `design choice`, `derived`)
    when it has one."""
    label = source.note.split(":")[0] if source.note else ""
    return f"{source.title}, {source.kind}" + (f", {label}" if label in LABELS else "")


@dataclass(frozen=True)
class Allowable:
    """An allowable stress and its terms (spec §1): `value` = σ × k_orient × k_infill × k_temp / SF, each term with
    its source, and `along` (in the layers) or across; a `metal`'s is its yield / SF."""

    value: Quantity
    strength: Quantity
    k_orient: Factor
    k_infill: Factor
    k_temp: Factor
    sf: Factor
    along: bool
    metal: str = ""  # a metal's name: its allowable its typical yield / SF

    def text(self) -> str:
        """`5.88MPa: σ_XY 47MPa (Prusament PETG ..., maker) x k_orient 0.5 across the layers (E1 research ..., typical,
        assumed) x k_infill 1 (...) x k_temp 1 (...) / SF 4 (..., design choice)`; a metal's `62.5MPa: yield 250MPa
        (Engineering ToolBox, typical, assumed) / SF 4 (...)`."""
        source = getattr(self.strength, "source", None)
        strength = f"{self.strength.value:g}MPa" + (f" ({cite(source)})" if source is not None else "")
        sf = f"/ SF {self.sf.value:g} ({cite(self.sf.source)})"
        if self.metal:
            return f"{self.value.value:.3g}MPa: yield {strength} {sf}"
        where = "along the layers" if self.along else "across the layers"
        return (f"{self.value.value:.3g}MPa: σ_XY {strength} x k_orient {self.k_orient.value:g} {where} "
                f"({cite(self.k_orient.source)}) x k_infill {self.k_infill.value:.2g} ({cite(self.k_infill.source)}) "
                f"x k_temp {self.k_temp.value:.2g} ({cite(self.k_temp.source)}) {sf}")

    def brief(self) -> str:
        """A message's short form: `18.8MPa along the layers (Prusament PETG ...'s 47MPa / SF 2.5, a design choice:
        the record names each term's source)`; a metal's `100MPa (steel's typical yield 250MPa / SF 2.5, ...)`."""
        sf = f"SF {self.sf.value:g}{', a design choice' if 'design choice' in cite(self.sf.source) else ''}"
        source = getattr(self.strength, "source", None)
        if self.metal:
            # batch 8 (carry-over 13): an extrusion's effective-density key is EN AW-6063 T5, and Hydro's value is
            # the maker's, not typical
            who = "EN AW-6063 T5" if self.metal.startswith(EXTRUSION_PREFIX) else self.metal
            typical = "typical " if source is None or getattr(source, "kind", None) == "typical" else ""
            return (f"{self.value.value:.3g}MPa ({who}'s {typical}yield {self.strength.value:g}MPa / {sf}"
                    f"{': ' + cite(source) if source is not None else ''})")
        where = "along" if self.along else "across"
        of = f"{source.title}'s " if source is not None else ""
        return (f"{self.value.value:.3g}MPa {where} the layers ({of}{self.strength.value:g}MPa / {sf}: the record "
                f"names each term's source)")


def safety(kind: str, profile=None) -> Factor:
    """The safety factor for a `kind` of load: `[fdm] safety` when the project sets it, else 2.5 short, 4 sustained
    (design choices)."""
    if kind not in KINDS:
        from aicad.errors import AicadError

        raise AicadError(f"a safety factor is for a 'short' or a 'sustained' load, got {kind!r}", code="bad-load")
    if profile is not None and profile.safety is not None:
        value = profile.safety[0 if kind == "short" else 1]
        return Factor(value, Source("project.toml", "[fdm] safety", "typical", note="declared"))
    return SF_SHORT if kind == "short" else SF_SUSTAINED


def allowable(printed: Printed, along: bool, kind: str, *, infill: float = 1.0, temp: float = ROOM_TEMP,
              profile=None) -> Allowable:
    """The allowable stress of `printed` for a stress along (or across) its layers under a `kind` of load ("short" or
    "sustained"), at `infill` (1.0: the walls carry the stress, the effective section has counted the infill) and
    `temp` °C."""
    k_orient = _f(1.0, PROPOSAL) if along else (printed.k_across if printed.k_across.value <= printed.z_ratio.value
                                                else printed.z_ratio)
    k_infill = infill_strength(infill)
    k_temp = temperature_factor(printed, temp)
    sf = safety(kind, profile)
    value = printed.s_xy * k_orient.value * k_infill.value * k_temp.value / sf.value
    return Allowable(value, printed.s_xy, k_orient, k_infill, k_temp, sf, along)


# --- the frame model -------------------------------------------------------------------------------------------------

NU = _f(0.3, TIMOSHENKO)  # Poisson's ratio (the research's; printed polymers 0.3–0.4)
KAPPA = _f(5 / 6, TIMOSHENKO)  # shear coefficient
SLENDER = _f(5.0, Source("E1 research: Frame strength for printed machines", "L/d over 5: plain beam theory; 2 to 5: "
                         "Timoshenko, approximate; under 2: not a beam", "typical", url=RESEARCH,
                         note="the shear term adds about 0.78(h/L)²: 3% at L/h 5, 9% at 3, 20% at 2"))
STUBBY = _f(2.0, SLENDER.source)
LARGE_ROTATION = _f(0.1, Source("E1 research", "linear theory's validity", "typical", url=RESEARCH,
                                note="assumed: a rotation over 0.1 rad (5.7deg) or a deflection over 10% of a "
                                     "member's length is outside small-deflection theory"))
LARGE_DEFLECTION = _f(0.1, LARGE_ROTATION.source)
PLATE_DEFLECTION = _f(0.5, PLATES)  # a plate's deflection over half its thickness
PLATE_RATIO = 5.0  # a section wider than 5x its depth is a plate (assumed)
KT_HOLE = _f(3.0, PETERSON)
STEP_RATIO = 1.5  # a section changing more than 1.5x between stations: a step, an unrecognised notch (assumed)
K_FIXED_FREE = _f(2.1, MECHANICALC)
K_PINNED = _f(1.0, MECHANICALC)


def strut_load(e: float, i_min: float, area: float, length: float, k: float, s_y: float) -> float:
    """The axial load a strut buckles at (N; MPa, mm⁴, mm², mm): Euler's π²EI/(KL)² at a slenderness KL/r at or over
    the transition π√(2E/S_y), Johnson's A·(S_y − (S_y·KL/r)²/(4π²E)) below it (MechaniCalc). The research's 324mm,
    8mm steel X rod pinned at both ends: 3.78kN."""
    r = math.sqrt(i_min / area)
    slender = k * length / r
    if slender >= math.pi * math.sqrt(2 * e / s_y):
        return math.pi ** 2 * e * i_min / (k * length) ** 2
    return area * (s_y - (s_y * slender) ** 2 / (4 * math.pi ** 2 * e))


# --- fasteners in printed parts ---------------------------------------------------------------------------------------

PEM_M3_ABS = 705.0  # N: PEM's two M3 inserts in moulded ABS, 680 and 730 (their mean scales M4 and M6)
PRINTED_SHARE = _f(0.7, SPIROL)  # a printed part carries 70–80% of the moulded figure: the low end


@dataclass(frozen=True)
class Capacity:
    """A fastener's pull-out (`pull`, N, None: no data) and its source, the torque that strips it (`strip`, N·m) and
    the cap the research proposes (`cap`, N·m), each sourced; `note` names what it rests on."""

    pull: float | None
    source: Source
    strip: float | None
    cap: float | None
    cap_source: Source
    note: str = ""


def _scaled(m3: float, ratio: float, source: Source, what: str) -> tuple[float, Source]:
    return m3 * ratio, Source(source.title, f"{source.where}; {what} by PEM's ratio to M3", "typical",
                              url=source.url, note="derived: the research scales M4 by PEM's 963/705 and M6 by "
                                                   "2130/705 (moulded ABS)")


def capacity(kind: str, size: str, material: str, slot: bool = False) -> Capacity:
    """A fastener's pull-out in a printed `material` (spec §4): `kind` "insert", "pilot" (a screw straight into a
    pilot), "nut_trap" (a side pocket when `slot`) or "tapped"; `size` "M3", "M4", ... Measured M3 values (CNC
    Kitchen) where they exist; M4 and M6 inserts by PEM's moulded ratios (×0.7 for prints, SPIROL); ABS and ASA from
    PEM's moulded figures ×0.7; anything else `pull` None (capacity unknown)."""
    caps = {"insert": 1.5, "pilot": 0.5, "nut_trap": 1.0, "tapped": None}
    cap = caps.get(kind)
    if kind == "insert" and material in ("abs", "asa"):
        cap = 0.8
    if size == "M4" and cap is not None:
        cap *= 2.5
    elif size != "M3":  # the research proposes M3's caps and M4's by PEM's ratio: no other size's
        cap = None
    none = Capacity(None, SPIROL, None, cap, TORQUE_CAPS, f"no pull-out data for an {size} {kind} in {material}")
    if kind == "insert":
        if material in ("abs", "asa"):
            base = {"M3": PEM_M3_ABS, "M4": 963.0, "M6": 2130.0}.get(size)
            if base is None:
                return none
            src = {"M3": PEM_M3, "M4": PEM_M4, "M6": PEM_M6}[size]
            return Capacity(base * PRINTED_SHARE.value, src, 1.6 if size == "M3" else None, cap, TORQUE_CAPS,
                            f"PEM's moulded figure x{PRINTED_SHARE.value:g} for a print (SPIROL)")
        m3 = {"pla": (1400.0, CNC_HOLES, 3.0), "petg": (1170.0, CNC_INSERTS, 3.0)}.get(material)
        if m3 is None:
            return none
        if size == "M3":
            return Capacity(m3[0], m3[1], m3[2], cap, TORQUE_CAPS)
        if size in ("M4", "M6"):
            ratio = (963.0 if size == "M4" else 2130.0) / PEM_M3_ABS
            pull, src = _scaled(m3[0], ratio, m3[1], size)
            return Capacity(pull, src, None, cap, TORQUE_CAPS, "scaled from M3")
        return none
    if kind == "pilot" and size == "M3":
        found = {"pla": (1390.0, CNC_PLA_SCREW), "petg": (1160.0, CNC_INSERTS)}.get(material)
        return none if found is None else Capacity(found[0], found[1], 1.0, cap, TORQUE_CAPS,
                                                   "its thread strips at about 1N·m: size the torque")
    if kind == "nut_trap" and size == "M3":
        pull = 840.0 if slot else 1630.0
        note = ("a side pocket: the load pulls the nut toward its open slot" if slot else
                "a pocket loaded into solid material") + ("" if material == "petg" else "; assumed: PETG's figure")
        return Capacity(pull, CNC_INSERTS, 2.0, cap, TORQUE_CAPS, note)
    return none


INTERACTION = _f(2.0, Source("E1 Fix B", "a screw's pull and shear together: (P/Pa)^k + (V/Va)^k <= 1", "typical",
                             note="design choice: steel bolting's elliptical interaction (k 2); no printed-joint "
                                  "data"))
K_NUT = _f(0.3, PRELOAD)  # Amza's; 0.2 for dry steel gives more preload (less conservative for slip)
K_NUT_LOW = _f(0.2, PRELOAD)


def preload(torque_nm: float, d_mm: float, k: float = K_NUT.value) -> float:
    """F = T / (K·d), in N, for `torque_nm` N·m on a screw of `d_mm`."""
    return torque_nm * 1000 / (k * d_mm)
