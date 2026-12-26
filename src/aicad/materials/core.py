"""The core's materials (open core spec §4.5, O4 plan "Ownership"): the properties the core owns, its models, and the
materials every process shares (the structural metals, the common plastics the anonymous material and fasteners use,
FR-4, carbide, rubber), with their densities (typical, as before: each comment says where it comes from) and the
metals' stiffness and strength (E1, R1, the capsule's and the bridge's: textbook values but where a maker or a
standard is named). A kit's materials and values are its own (`Kit.materials`, `Kit.material_values`): the core's
expansion and conductivity have their values from the growth and thermal kits, which read their sources.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.core.sources import Source
from aicad.materials import DENSITY_UNIT, Model, Property, Value, Values, dense

STRESS = "MPa"
CELSIUS = "°C"


def parse_expansion(raw) -> float:
    """`[materials.<name>] expansion`: α in 1/K, a plain number over -1e-4 and under 1e-3 (like 23e-6)."""
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not -1e-4 < raw < 1e-3:
        raise ValueError(f"expected a linear expansion in 1/K like 23e-6 (an aluminium's), "
                         f"got {raw!r}")  # builtin-ok: the profile makes it a bad-profile error
    return float(raw)


def parse_conductivity(raw) -> float:
    """`[materials.<name>] conductivity`: W/(m·K), a plain number over 0 and under 2500 (diamond's)."""
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not 0 < raw < 2500:
        raise ValueError(f"expected a thermal conductivity in W/(m·K) as a plain number, like 160 (an aluminium's), "
                         f"got {raw!r}")  # builtin-ok: the profile makes it a bad-profile error
    return float(raw)


PROPERTIES = (
    Property("density", DENSITY_UNIT, "its mass per volume: a part's mass is its volume times this", "core",
             example='"1.2g/cm3"'),
    # the stresses `aicad.strength.data` builds a `Metal` or `Printed` of: each a `Sourced`, which a value without a
    # source cannot be (`sourced`)
    Property("modulus", STRESS, "its elastic (Young's) modulus E", "core", example="200000", sourced=True),
    Property("shear_modulus", STRESS, "its shear modulus G (else E/(2(1 + ν)))", "core", example="77000",
             sourced=True),
    Property("poisson", "1", "its Poisson's ratio ν", "core", example="0.3"),
    Property("yield_strength", STRESS, "its yield (or proof) strength; [low, likely, high] where it varies", "core", example="250", sourced=True,
             ranged=True),
    Property("ultimate_strength", STRESS, "its ultimate tensile strength", "core", example="400", sourced=True),
    Property("endurance_strength", STRESS, "the stress a polished specimen bears reversed without end (a steel), or for "
             "its endurance_cycles", "core", example="450", sourced=True),
    Property("endurance_cycles", "1", "the cycles its endurance_strength is at: a steel's knee, 1e6; others have none, "
             "and it is the cycles they were tested to", "core", example="1e6"),
    Property("elongation", "%", "its elongation at break", "core", example="20"),
    Property("specific_heat", "J/(kg·K)", "its specific heat capacity", "core", example="900"),
    Property("resistivity", "Ω·m", "its electrical resistivity", "core", example="1.7e-8"),
    Property("max_service_temp", "°C", "the highest temperature its strength is read at: hotter, a check gives it none", "core", example="60"),
    # the analysis kits read them, and give the built-in materials' values (`Kit.material_values`), each worded with
    # its source; a project gives its own in [materials.<name>]
    Property("expansion", "1/K", "its linear thermal expansion α (a wood's across its grain)", "core",
             parse=parse_expansion, example="23e-6", sourced=True),
    Property("conductivity", "W/(m·K)", "its thermal conductivity", "core", parse=parse_conductivity, example="0.2",
             sourced=True),
)

MODELS = (
    Model("elastic", ("modulus",)),
    Model("strength", ("yield_strength",)),
    Model("thermal", ("conductivity", "specific_heat")),
    Model("expansion", ("expansion",)),
)


PLASTIC, METAL = "plastic", "metal"

MATERIALS = (
    dense("pla", PLASTIC, 1.24),
    dense("petg", PLASTIC, 1.27),
    dense("abs", PLASTIC, 1.04),
    # E1: printed ASA and PolyMide CoPA (dry, and conditioned at 70% RH), typical (assumed: no density in the research's
    # sources; makers list about 1.07 and 1.12)
    dense("asa", PLASTIC, 1.07),
    dense("pa", PLASTIC, 1.12),
    dense("pa_wet", PLASTIC, 1.12),
    dense("nylon", PLASTIC, 1.01),  # PA12 as sintered (SLS/MJF); FDM PA6 is about 1.14: define your own
    dense("pa12", PLASTIC, 1.01),  # the same as nylon
    # the plastics sold as sheet, rod and resin, one name each, whichever kits shape them or give their values. Typical:
    # AmesWeb, Density of Plastics (from Machinery's Handbook), https://amesweb.info/Materials/Density-of-Plastics.aspx
    dense("hdpe", PLASTIC, 0.959),
    dense("ldpe", PLASTIC, 0.925),
    dense("uhmw", PLASTIC, 0.94),
    dense("pp", PLASTIC, 0.905),
    dense("polycarbonate", PLASTIC, 1.20),
    dense("pmma", PLASTIC, 1.19),  # acrylic
    dense("pom", PLASTIC, 1.412),  # acetal, copolymer and homopolymer alike
    dense("pvc", PLASTIC, 1.384),
    dense("ptfe", PLASTIC, 2.17),
    dense("peek", PLASTIC, 1.31),
    dense("aluminium_6061", METAL, 2.70),
    # the capsule (2026-10-30), typical: Ti-6Al-4V 4.43 (ASM; a spacecraft's propellant tanks and COPV liners);
    # 2219-T87 2.84 (ASM; the welded or spun-formed aluminium of crewed pressure shells and launch vehicle tanks)
    dense("titanium_6al4v", METAL, 4.43),
    dense("aluminium_2219", METAL, 2.84),
    # typical: grey cast iron EN-GJL-250 (EN 1561), 7.20g/cm³ (KIPP's EN-GJL-250 sheet, https://kipp.es/en/en-gjl-250)
    dense("grey_iron", METAL, 7.20),
    # cast aluminium EN AC-42100 (AlSi7Mg0.3, A356) sand cast T6, 2.68g/cm³ (Xometry's A356 sheet, `A356_SHEET`): a
    # cylinder head's, a bracket's, a grown casting's
    dense("aluminium_a356", METAL, 2.68),
    dense("steel", METAL, 7.85),
    # typical: SAE 4130 chromoly, normalized, 7.8 (MakeItFrom, Normalized 4130 Cr-Mo Steel); frame tube
    dense("steel_4130", METAL, 7.85),
    # typical: S355J2H structural hollow section (EN 10210-1), a bridge's or a building's steel; 7.85 (EN 1991-1-1
    # Table A.4's 77 to 78.5kN/m³)
    dense("steel_s355", METAL, 7.85),
    dense("stainless_316", METAL, 8.00),
    dense("copper", METAL, 8.96),  # hardware spec §5: a DIN 7603 sealing ring's (pure copper, 8.94 to 8.96)
    dense("brass", METAL, 8.50),  # typical: free-cutting brass (CW614N, C36000), 8.4 to 8.5
    dense("fr4", "laminate", 1.85),  # typical: FR-4 circuit board, 1.8 to 1.9
    # typical: cemented carbide, WC-6%Co 14.95 (Goodfellow, https://www.azom.com/article.aspx?ArticleID=2278); WC-Co
    # grades run 13.4 (20% Co) to 15 (a hobby end mill's 6 to 10% Co, about 14.5 to 14.95); the research gives none.
    # A cermet, read as a metal by the frame checks (its tensile strength standing for a yield)
    dense("carbide", METAL, 14.95),
    # typical: polyurethane and Buna-S bumpers, 1.1 to 1.2 (G2b: aicad.parts.Foot)
    dense("rubber", "elastomer", 1.10),
    # FDM's flexible filament, TPU 95A: 1.20 to 1.24 at 23°C, ISO 1183 (Polymaker PolyFlex TPU95 technical data sheet,
    # https://wiki.polymaker.com/polymaker-products/more-about-our-products/documents/technical-data-sheets/tpu/
    # polyflex-tm-tpu95); its density only: a print's coupons (E 33.6MPa at 95A, no yield) are not the fdm kit's yet
    dense("tpu", "elastomer", 1.22),
    # foams, for case inserts, trays and padding (closed-cell crosslinked foams by BS EN ISO 7214, process skins on:
    # Zotefoams TIS 01 Product Specification, Table 1, https://zotefoams.com/wp-content/uploads/2016/01/
    # TIS-01-Product-Specification.pdf): EVA foam, Evazote EV50, 41 to 54kg/m³ (50 nominal); PE foam, Plastazote
    # LD45, 37 to 47kg/m³ (45 nominal). Open-cell PU foam (a case's pick-and-pluck or a cushion), polyether, 15 to
    # 60kg/m³ by grade (Foamland's polyether polyurethane foams, knowde.com); 30 typical
    dense("eva_foam", "foam", 0.050),
    dense("pe_foam", "foam", 0.045),
    dense("pu_foam", "foam", 0.030),
    # the hose valve's spring wire (typical): EN 10270-3 1.4310 (AISI 302) 7.9
    dense("stainless_302", METAL, 7.90),
    # R1: EN AW-6063, the T-slot extrusions' metal (the cnc kit's extrusions extend it: `aicad.kits.cnc.cnc_materials`)
    dense("aluminium_6063", METAL, 2.70),
)


# --- the metals' stiffness and strength (E1: what `aicad.strength.data.material` builds a `Metal` from) -------------

METALS = Source("Engineering ToolBox", "Young's modulus and yield of common metals", "typical",
                url="https://www.engineeringtoolbox.com/young-modulus-d_417.html",
                note="assumed: textbook values, not in the E1 research (its notes neither give nor fetch them); a "
                     "rod or extrusion's datasheet replaces them")
# R1: an EndMill is carbide; a holds path through one needs its stiffness and strength
CARBIDE = Source("Goodfellow tungsten carbide WC 94/Co 6 (AZoM)", "tensile modulus 600GPa, tensile strength 1440MPa, "
                 "compressive strength 5300 to 7000MPa", "typical",
                 url="https://www.azom.com/article.aspx?ArticleID=2278",
                 note="assumed: a handbook value, not in the R1 research; carbide is brittle: its tensile strength "
                      "stands for the yield")
# grey cast iron EN-GJL-250 (EN 1561): brittle, no yield; its 0.1% proof stress (Rp0.1, 165 to 228MPa) stands for it
GJL_250 = Source("KIPP, EN-GJL-250 material sheet", "E 103 to 118 kN/mm², Rm 250 to 350MPa, Rp0.1 165 to 228MPa, "
                 "density 7.20g/cm³", "maker", url="https://kipp.es/en/en-gjl-250",
                 note="the lower ends: E 103GPa, Rp0.1 165MPa standing for a yield grey iron does not have")
# cast aluminium EN AC-42100 (AlSi7Mg0.3, A356) sand cast and heat treated, T6: a casting's figures are its standard's
# minima (separately cast test bars), the casting itself somewhat below them
EN_1706 = Source("Roth Giesserei, Datenblatt EN AC-AlSi7Mg0,3", "DIN EN 1706:1998 Sandguss T6 minima: Rm 230MPa, Rp0.2 "
                 "190MPa, A50mm 2%, 75 HBS", "maker",
                 url="https://www.roth-giesserei.de/pdf/MechEigenschaftenAluTabelleHomepage2019Si7Mg.pdf",
                 note="a foundry's sheet of the standard's minima (separately cast test bars); it gives no modulus or "
                      "density: A356_SHEET's")
A356_SHEET = Source("Xometry, Material Properties of A356 Aluminum Alloy", "density 2.68g/cm³, modulus of elasticity "
                    "72.4GPa; A356-T6 sand cast Rm 234 to 310MPa, Rp0.2 165 to 234MPa, A 3 to 10%", "public",
                    url="https://xometry.asia/wp-content/uploads/2025/07/1774070994-A356-Datasheet.pdf",
                    note="a supplier's sheet: its modulus and density (the strengths are EN 1706's minima, lower)")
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
# R1: EN AW-6063 T5, the T-slot extrusions' metal
HYDRO = Source("Hydro EN AW-6063 data sheet", "E 69GPa, G 26GPa; EN 755-2 T5 (t ≤ 10mm) Rp0.2 130MPa", "maker",
               url="https://hydro.com/globalassets/08-about-hydro/hydro-worldwide/austria/nenzing/alloy-data-sheets/"
                   "hydro-en-aw-6063.pdf",
               note="the conservative T5 alloy of the T-slot families; Misumi's HFS alloys are stronger")


# the ultimate strengths (roadmap 4.0, the materials reconciliation): one per metal, read by the fluid kit's fatigue,
# the sheet kit's bend force, `mech.stands`' bearing and the weld kit's parent S-N line, each the pair of the metal's
# yield above (a standard's least values, or one maker's sheet for both)
A36 = Source("ASTM A36/A36M, carbon structural steel", "yield 250MPa (36ksi) least; tensile strength 400 to 550MPa "
             "(58 to 80ksi)", "standard", url="https://en.wikipedia.org/wiki/ASTM_A36",
             note="from memory, unread: aicad's \"steel\" yields at 250MPa (METALS), A36's least; its least tensile "
                  "strength, 400MPa, is taken with it. EN 10025-2's S235 pairs 235MPa with f_u 360MPa: a project "
                  "whose steel is S235 gives [materials.steel] yield_strength and ultimate_strength")
A240_316 = Source("ASTM A240/A240M, type 316 (S31600) plate, sheet and strip", "yield (0.2% offset) 205MPa least, "
                  "tensile strength 515MPa least, elongation 40%", "standard",
                  url="https://www.upmet.com/sites/default/files/datasheets/316-316l.pdf",
                  note="from memory, unread: the least values, the pair of the 205MPa yield (METALS); EN 10088-2's "
                       "1.4401 (Rm 520 to 680MPa) and sheet suppliers' mid-range 580MPa are above it")
C36000 = Source("Copper Development Association, C36000 free-cutting brass", "Sut 330 to 530MPa (makeitfrom's range "
                "of tempers)", "typical",
                url="https://makeitfrom.com/material-properties/UNS-C36000-CW603N-Free-Cutting-Brass",
                note="read 2026-10-28: the range's low end, the soft temper's, taken with the lowest yield; CW614N "
                     "(aicad's \"brass\") stands for C36000")
AA_6061 = Source("Aluminum Association / ASM, 6061-T6", "tensile strength 310MPa, yield 276MPa (typical)", "typical",
                 note="from memory, unread: the T6 temper's typical pair, as METALS' 276MPa yield")

# a polished specimen's, fully reversed: what `aicad.strength.fatigue` lowers for a part's surface, size and load
COPPER_FATIGUE = Source("Copper Development Association, C36000 free-cutting brass", "fatigue strength about 97 to 140MPa at "
                "10^8 cycles, reversed bending", "typical",
                url="https://makeitfrom.com/material-properties/UNS-C36000-CW603N-Free-Cutting-Brass",
                note="from memory, unread (copper.org's fatigue page gives only a cartridge brass's 24ksi, hard): its "
                     "low end, 97MPa, is taken, with the lowest Sut (the core's 330MPa); CW614N stands for C36000")
ALUMINIUM_FATIGUE = Source("Aluminum Association / ASM, 6061-T6", "fatigue strength 96.5MPa at 5 x 10^8 cycles (R. R. Moore)",
                   "typical", note="from memory, unread")
STEEL_FATIGUE = Source("Shigley's Mechanical Engineering Design, ch. 6", "a steel's Se' = 0.5 Sut (Sut to 1400MPa)", "typical",
                note="from memory, unread: half the core's ultimate strength of each steel ")


# how far one batch's yield is from another's: the low end the least its standard lets through, the high end the mean of the
# batches tested and two of their standard deviations
A36_TESTS = Source("Brockenbrough for AISC, MTR Survey of Plate Material (2001)", "Table 4, A36 to 0.75in: 14,900 mill tests, mean "
                   "1.30 times the least, coefficient of variation 0.10", "public",
                   url="https://www.aisc.org/globalassets/aisc/research-library/mtr-survey-of-plate-material-used-in-"
                       "structural-fabrication.pdf")
S355_TESTS = Source("EN 1993-1-1:2022 Annex E", "S355: mean 1.20 times the least, coefficient of variation 5.0%", "standard",
                    url="https://orbi.uliege.be/bitstream/2268/349300/1/Manuscript_FB_angles_ULiege.pdf",
                    note="as a paper of the University of Liege quotes it")
STAINLESS_TESTS = Source("Afshan et al., Reliability analysis of structural stainless steel design provisions", "austenitic: mean 1.3 "
                         "times the least, coefficient of variation 0.060", "public",
                         url="https://bura.brunel.ac.uk/bitstream/2438/13852/1/FullText.pdf")
ALUMINIUM_TESTS = Source("Skejic et al., The Basis for Reliability-Based Mechanical Properties of Structural Aluminium Alloys (2021)",
                         "Table 2, producers' certificates: 6061-T6 mean 263MPa, coefficient of variation 0.07 (27 samples); "
                         "6063-T5 166MPa, 0.12 (16)", "public", url="https://mdpi.com/2076-3417/11/10/4485",
                         note="few samples; the alloys with hundreds vary by 0.04 to 0.09")


def _hottest(metal: str, page: str, note: str = "") -> Source:
    """MakeItFrom's "Maximum Temperature: Mechanical" of `metal`: the highest a check rates it at (`Metal.limit`)."""
    return Source(f"MakeItFrom, {metal}", "maximum temperature, mechanical", "public",
                  url=f"https://www.makeitfrom.com/material-properties/{page}", note=note)


HOT_STEEL = _hottest("ASTM A36 carbon steel", "ASTM-A36-SS400-S275-Structural-Carbon-Steel")
HOT_S355 = _hottest("ASTM A36 carbon steel", "ASTM-A36-SS400-S275-Structural-Carbon-Steel",
                    "assumed: another structural carbon steel's figure stands for S355's")
HOT_4130 = _hottest("Normalized SAE-AISI 4130 Cr-Mo Steel", "Normalized-4130-Cr-Mo-Steel")
HOT_316 = _hottest("Annealed 316 Stainless Steel", "Annealed-316-Stainless-Steel")
HOT_A356 = _hottest("356.0-T6 Cast Aluminum", "356.0-T6-Cast-Aluminum", "assumed: 356.0's stands for A356's")
HOT_6061 = _hottest("6061-T6 Aluminum", "6061-T6-Aluminum")
HOT_6063 = _hottest("6063-T5 Aluminum", "6063-T5-Aluminum")
HOT_BRASS = _hottest("UNS C36000 Free-Cutting Brass", "UNS-C36000-CW603N-Free-Cutting-Brass")
HOT_IRON = Source("Grey cast iron in service", "about 400°C before it grows and scales", "typical",
                  note="assumed: from memory, unread")
HOT_CARBIDE = Source("Cemented carbide in service", "about 500°C before its cobalt oxidises in air", "typical",
                     note="assumed: from memory, unread")


def _metal(name: str, e: float, yield_: float, source: Source, g: float | None = None,
           ultimate: tuple | None = None, *, hot: tuple, endures: tuple | None = None,
           between: tuple = (None, None)) -> Values:
    """A metal's E, yield and (where its source gives one) G, in MPa; `ultimate` (MPa, its Source), its ultimate
    tensile strength; `hot` (°C, its Source), the highest temperature they are read at; `endures`
    (MPa, the cycles, its Source), what it bears reversed; `between` ((low, high) in MPa, its Source), how far its yield
    is from one batch to another."""
    values = {"modulus": Value(e, STRESS, source), "yield_strength": Value(yield_, STRESS, source, *between)}
    if g is not None:
        values["shear_modulus"] = Value(g, STRESS, source)
    if ultimate is not None:
        values["ultimate_strength"] = Value(ultimate[0], STRESS, ultimate[1])
    if endures is not None:
        values["endurance_strength"] = Value(endures[0], STRESS, endures[2])
        values["endurance_cycles"] = Value(endures[1], "1", endures[2])
    values["max_service_temp"] = Value(hot[0], CELSIUS, hot[1])
    return Values(name, values)


# in the order the frame checks list them (`aicad.strength.data.metals`)
VALUES = (
    _metal("steel_s355", 210000, 355, S355, g=81000, ultimate=(490, S355), hot=(400, HOT_S355),
           between=((355, 469), S355_TESTS)),
    _metal("steel_4130", 190000, 440, CHROMOLY, ultimate=(670, CHROMOLY), hot=(420, HOT_4130),
           endures=(335, 1e6, STEEL_FATIGUE)),
    _metal("grey_iron", 103000, 165, GJL_250, hot=(400, HOT_IRON), between=((165, 228), GJL_250)),
    Values("aluminium_a356", {"modulus": Value(72400, STRESS, A356_SHEET),
                              "yield_strength": Value(190, STRESS, EN_1706, (165, 234), A356_SHEET),
                              "ultimate_strength": Value(230, STRESS, EN_1706), "elongation": Value(2, "%", EN_1706),
                              "max_service_temp": Value(170, CELSIUS, HOT_A356)}),
    _metal("steel", 200000, 250, METALS, ultimate=(400, A36), hot=(400, HOT_STEEL),
           endures=(200, 1e6, STEEL_FATIGUE), between=((250, 390), A36_TESTS)),
    _metal("stainless_316", 193000, 205, METALS, ultimate=(515, A240_316), hot=(590, HOT_316),
           endures=(257.5, 1e6, STEEL_FATIGUE), between=((205, 298), STAINLESS_TESTS)),
    _metal("aluminium_6061", 69000, 276, METALS, ultimate=(310, AA_6061), hot=(170, HOT_6061),
           endures=(96.5, 5e8, ALUMINIUM_FATIGUE), between=((240, 300), ALUMINIUM_TESTS)),
    _metal("brass", 100000, 200, METALS, ultimate=(330, C36000), hot=(120, HOT_BRASS),
           endures=(97, 1e8, COPPER_FATIGUE)),
    _metal("carbide", 600000, 1440, CARBIDE, hot=(500, HOT_CARBIDE)),
    _metal("aluminium_6063", 69000, 130, HYDRO, g=26000, hot=(160, HOT_6063),  # E, yield (T5), G
           between=((130, 206), ALUMINIUM_TESTS)),
)
