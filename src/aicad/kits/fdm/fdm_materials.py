"""The fdm kit's printing data (open core spec §4.5, O4 plan "Ownership"): a printed material's coupons are a value per
(material, process), not a bulk figure, so each value here is given to the core's plastics (`aicad.materials.core`)
under `fdm`: E and the in-plane strength (the core's `modulus` and `ultimate_strength`), and the kit's own properties
along and across the layers, heat and creep. `aicad.strength.data.material` builds a `Printed` from them (the
`printed` model). The numbers and sources are E1's (spec §1), from docs/sources/research_notes/Frame
strength for printed machines/ (printed_material_properties.md) and its report, retrieved 2026-10-11.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.core.sources import Source
from aicad.materials import Model, Property, Value, Values
from aicad.strength.data import PROPOSAL, Printed, figure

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
GKOUGKOUSI = Source("Gkougkousi et al., Materials 17:1215 (2024)", "ball-on-disk friction of printed surfaces",
                    "public", url="https://pmc.ncbi.nlm.nih.gov/articles/PMC10933746/",
                    note="peer-reviewed; against a steel ball: no printed-on-printed figure exists")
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

FDM = "fdm"  # the kit's process: every value here is a printed coupon's
STRESS, RATIO, CELSIUS = "MPa", "1", "°C"

# each but the bond band a stress (`Sourced`) or a factor (`Factor`) of a `Printed`, which cite their source
# (`sourced`)
PROPERTIES = (
    Property("across_modulus_ratio", RATIO, "a print's across-layer modulus as a share of its in-plane one (the "
             "lowest datasheet's: stiffness barely depends on direction)", "fdm", sourced=True),
    Property("across_strength_ratio", RATIO, "a print's across-layer tensile strength as a share of its in-plane one, "
             "the datasheets' lowest", "fdm", sourced=True),
    Property("bond_band", RATIO, "the bond tests' band of a print's across-layer strength share (a record, not read)",
             "fdm"),
    Property("k_across", RATIO, "the orientation factor of a stress across a print's layers (the research's proposal)",
             "fdm", sourced=True),
    Property("compressive_strength", STRESS, "a print's compressive strength (none sourced: its in-plane tensile "
             "strength stands in)", "fdm", sourced=True),
    Property("hdt", CELSIUS, "a print's heat deflection temperature at 0.45MPa", "fdm", sourced=True),
    Property("glass_transition", CELSIUS, "a print's glass transition temperature (recorded, not read)", "fdm",
             sourced=True),
    Property("clamp_left", RATIO, "the share of a bolted joint's clamp left in a print after a week (creep)", "fdm",
             sourced=True),
    Property("friction_steel", RATIO, "a printed surface's friction coefficient against steel", "fdm", sourced=True),
)

# a `Printed`'s fields and the properties they are read from, each as a stress (`Sourced`, MPa) or a factor
# (`Factor`): the `printed` model's (its optional ones a `Printed` holds None for where a material has none)
FIELDS = (("e", "modulus", "stress"), ("e_ratio", "across_modulus_ratio", "factor"),
          ("s_xy", "ultimate_strength", "stress"), ("z_ratio", "across_strength_ratio", "factor"),
          ("k_across", "k_across", "factor"), ("s_c", "compressive_strength", "stress"), ("hdt", "hdt", "factor"),
          ("tg", "glass_transition", "factor"), ("creep", "clamp_left", "factor"), ("mu", "friction_steel", "factor"))
BOND = "bond_band"

MODELS = (Model("printed", ("modulus", "across_modulus_ratio", "ultimate_strength", "across_strength_ratio",
                            "k_across", "hdt"),
                optional=("compressive_strength", "glass_transition", "clamp_left", "friction_steel", BOND),
                build="aicad.kits.fdm.fdm_materials:printed"),)


def printed(name: str, values: dict) -> Printed:
    """The `printed` model's builder (`aicad.materials.Model.build`): `name`'s `Printed` from its values under a
    process (`aicad.strength.data.material`), each figure the one object of its value (`figure`)."""
    figures = {attr: figure(values[prop], as_) if prop in values else None for attr, prop, as_ in FIELDS}
    bond = values.get(BOND)  # a band; a number alone (a project's) records no band
    return Printed(name, bond=bond.band if bond is not None and bond.band is not None else (), **figures)


# how far a print's modulus is from one printer and its settings to another: the ends of what was published
E_VARIES = {"pla": ((2300, 3431), Source("Polymers, PMC11760914", "printed PLA's modulus over 18 settings of layer height, heat "
                                         "and speed: 2762 to 3431MPa", "public",
                                         url="https://pmc.ncbi.nlm.nih.gov/articles/PMC11760914/",
                                         note="the low end is Prusament's sheet")),
            "abs": ((1807, 2246.6), Source("Tymrak, Kreiger and Pearce, Materials & Design 58 (2014)", "the mean modulus of ABS "
                                           "printed on several open-source printers, 1807MPa", "public",
                                           url="https://digitalcommons.mtu.edu/materials_fp/49/",
                                           note="the high end is Polymaker's sheet"))}

K_ACROSS = (0.5, PROPOSAL)  # across the layers (bond tests 0.3–0.55 of in-plane)
K_OPEN = (0.3, CNC_HOOKS)  # ABS and ASA printed without an enclosure (CNC Kitchen's ASA hook, 29%)


def _printed(name: str, e, e_ratio, s_xy, z_ratio, bond: tuple, k_across, s_c, hdt, tg, creep, mu) -> Values:
    """A printed material's values under `fdm`: each figure `(number, source)`, or None where none is sourced; `bond`
    a band, `()` for none."""
    figures = {"modulus": (e, STRESS), "across_modulus_ratio": (e_ratio, RATIO), "ultimate_strength": (s_xy, STRESS),
               "across_strength_ratio": (z_ratio, RATIO), "k_across": (k_across, RATIO),
               "compressive_strength": (s_c, STRESS), "hdt": (hdt, CELSIUS), "glass_transition": (tg, CELSIUS),
               "clamp_left": (creep, RATIO), "friction_steel": (mu, RATIO)}
    values = {(FDM, prop): Value(fig[0], unit, fig[1]) for prop, (fig, unit) in figures.items() if fig is not None}
    if name in E_VARIES:
        band, source = E_VARIES[name]
        values[(FDM, "modulus")] = Value(e[0], STRESS, e[1], band, source)
    if bond:
        values[(FDM, BOND)] = Value(None, RATIO, band=bond)
    return Values(name, process_values=values)


MATERIAL_VALUES = (
    _printed("pla", (2300, PRUSAMENT_PLA), (0.92, BASF_PLA), (51, PRUSAMENT_PLA), (0.61, BASF_PLA), (0.33, 0.55),
             K_ACROSS, (78.06, AMZA), (55.0, PRUSAMENT_PLA), (61.0, BASF_PLA), (0.9, CLAMP_LEFT), (0.215, GKOUGKOUSI)),
    _printed("petg", (1500, PRUSAMENT_PETG), (0.77, BAMBU_PETG), (47, PRUSAMENT_PETG), (0.81, BAMBU_PETG),
             (0.38, 0.46), K_ACROSS, (65.94, AMZA), (68.0, PRUSAMENT_PETG), (68.0, BAMBU_PETG), (0.8, CLAMP_LEFT),
             (0.098, GKOUGKOUSI)),
    _printed("abs", (2246.6, POLYMAKER_ABS), (0.93, POLYMAKER_ABS), (33.4, POLYMAKER_ABS), (0.89, POLYMAKER_ABS),
             (0.29, 0.29), K_OPEN, None, (110.0, HOOK_HEAT_ABS), None, None, None),
    _printed("asa", (2379, POLYMAKER_ASA), (0.83, POLYMAKER_ASA), (43.8, POLYMAKER_ASA), (0.73, POLYMAKER_ASA),
             (0.29, 0.29), K_OPEN, None, (110.0, HOOK_HEAT), None, None, None),
    _printed("pa", (2703, POLYMAKER_COPA), (0.82, POLYMAKER_COPA), (78.0, POLYMAKER_COPA), (0.59, POLYMAKER_COPA), (),
             K_ACROSS, None, (111.0, POLYMAKER_COPA), (66.0, POLYMAKER_COPA), None, None),
    _printed("pa_wet", (724, POLYMAKER_COPA), (0.91, POLYMAKER_COPA), (34.3, POLYMAKER_COPA), (0.40, POLYMAKER_COPA),
             (), K_ACROSS, None, (111.0, COPA_WET_HDT), (66.0, POLYMAKER_COPA), None, None),
)
