"""The core's materials (open core spec §4.5, O4 plan "Ownership"): the properties the core owns, its models, and the
materials every process shares (the structural metals, the common plastics the anonymous material and fasteners use,
FR-4, carbide, rubber), with their densities (typical, as before: each comment says where it comes from). A kit's
materials and values are its own (`Kit.materials`, `Kit.material_values`).

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.materials import DENSITY_UNIT, Model, Property, dense

STRESS = "MPa"

PROPERTIES = (
    Property("density", DENSITY_UNIT, "its mass per volume: a part's mass is its volume times this", "core"),
    Property("modulus", STRESS, "its elastic (Young's) modulus E", "core"),
    Property("shear_modulus", STRESS, "its shear modulus G (else E/(2(1 + ν)))", "core"),
    Property("poisson", "1", "its Poisson's ratio ν", "core"),
    Property("yield_strength", STRESS, "its yield (or proof) strength", "core"),
    Property("ultimate_strength", STRESS, "its ultimate tensile strength", "core"),
    Property("elongation", "%", "its elongation at break", "core"),
    Property("specific_heat", "J/(kg·K)", "its specific heat capacity", "core"),
    Property("resistivity", "Ω·m", "its electrical resistivity", "core"),
    Property("max_service_temp", "°C", "the highest temperature it is used at", "core"),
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
    dense("aluminium_6061", METAL, 2.70),
    # the capsule (2026-10-30), typical: Ti-6Al-4V 4.43 (ASM; a spacecraft's propellant tanks and COPV liners);
    # 2219-T87 2.84 (ASM; the welded or spun-formed aluminium of crewed pressure shells and launch vehicle tanks)
    dense("titanium_6al4v", METAL, 4.43),
    dense("aluminium_2219", METAL, 2.84),
    # typical: grey cast iron EN-GJL-250 (EN 1561), 7.20g/cm³ (KIPP's EN-GJL-250 sheet, https://kipp.es/en/en-gjl-250)
    dense("grey_iron", METAL, 7.20),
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
    # the hose valve's spring wire (typical): EN 10270-3 1.4310 (AISI 302) 7.9
    dense("stainless_302", METAL, 7.90),
    # R1: EN AW-6063, the T-slot extrusions' metal (the catalogue's extrusions extend it: `aicad.materials.pseudo`)
    dense("aluminium_6063", METAL, 2.70),
)

VALUES = ()
