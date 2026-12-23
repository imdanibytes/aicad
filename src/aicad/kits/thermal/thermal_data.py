"""Thermal figures (analysis layer spec §2.6, §4 row P3): each material's conductivity, expansion (α) and emissivity, the
natural-convection coefficient of free air and the contact conductance of a joint, each a `ThermalFigure`: its nominal
value, the low and high ends of its range (the band `thermal.network` solves at, spec §5 item 1), and its `Source`.

Research note: `docs/sources/2026-11-15-thermal-defaults.md`. The cloud session that gathered these could
reach PyPI and GitHub only (every handbook and maker host refused the proxy's CONNECT), so the sources are read where
they could be: DIN EN 12524's conductivities as the `ht` package (1.2.0, PyPI) tabulates them; natural convection
derived from the Churchill-Chu and McAdams plate correlations (as `ht.conv_free_immersed` gives them) over the sizes and
rises a desktop machine's parts see; contact conductance from Holman's Table 2-2 and Cengel's Example 3-5 as the FOSSEE
textbook companions on GitHub reproduce them; emissivities from Wikipedia's Emissivity table (a GitHub mirror of the
article). What none of them gives is labelled assumed, with why. Expansion is the growth kit's (`growth_data`).

Each material's conductivity (the core's property) and emissivity (the kit's) are registry values (`aicad.materials`,
open core O4): the kit gives them to each material it has a figure of (`VALUES`, its `material_values`), whoever
declares the material. A material the registry does not have (a project's own) reads as the family its name says
(`LIKE`: `[materials.steel_c45]` as steel), as before; one of no family here has no conductivity and an unknown
surface's emissivity.

Units: conductivity W/(m·K), emissivity 1, convection and contact conductance W/(m²·K): plain floats
(aicad's units have no thermal dimension; spec §5 item 3).

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad import materials as registry
from aicad.core.sources import Source
from aicad.materials import Value, Values

RESEARCH = "docs/sources/2026-11-15-thermal-defaults.md"


@dataclass(frozen=True)
class ThermalFigure:
    """A sourced figure with its range: `nominal`, `low`, `high` (low <= nominal <= high), its `source`."""

    nominal: float
    low: float
    high: float
    source: Source

    def __post_init__(self):
        if not self.low <= self.nominal <= self.high:
            raise ValueError(f"ThermalFigure {self.nominal}: low <= nominal <= high")  # builtin-ok: a table typo

    @property
    def kind(self) -> str:
        return self.source.kind

    def text(self, unit: str) -> str:
        if self.low == self.high:
            return f"{self.nominal:g}{unit}"
        return f"{self.nominal:g}{unit} ({self.low:g} to {self.high:g})"


# --- sources -------------------------------------------------------------------------------------------------------

EN_12524 = Source("DIN EN 12524:2000, building materials' design values (as the ht package tabulates them)",
                  "thermal conductivity at about room temperature, W/(m·K)", "standard",
                  url="https://github.com/CalebBell/ht/blob/master/ht/insulation.py",
                  note="read from ht 1.2.0's building_materials (PyPI sdist): aluminium alloys 160, steel 50, "
                       "stainless steel 17, copper 380, brass 120, polyamide (nylon) 0.25, polyester resin 0.19, "
                       "polystyrene 0.16, epoxy resin 0.2, natural rubber 0.13")
NEAREST_PLASTIC = Source("DIN EN 12524:2000 (via ht), the nearest polymer", "PLA and PETG are polyesters: the "
                         "polyester resin's 0.19; ABS and ASA the polystyrene's 0.16", "typical",
                         url="https://github.com/CalebBell/ht/blob/master/ht/insulation.py",
                         note="assumed: the standard lists no PLA, PETG, ABS or ASA; a printed part's infill and "
                              "layers lower it further (the Biot caveat names such a part)")
RESINS = Source("Engineering ToolBox, Thermal conductivity of materials", "at 25°C, W/(m·K): polyethylene high density "
                "0.42 to 0.51, low density 0.33, polypropylene 0.1 to 0.22, polycarbonate 0.19, acrylic 0.2, acetals "
                "0.23", "typical", url="https://www.engineeringtoolbox.com/thermal-conductivity-d_429.html",
                note="where it gives a range, the nominal is its middle")
EMISSIVITY = Source("Wikipedia, Emissivity: table of total hemispherical emissivities", "aluminium foil 0.03, "
                    "aluminium anodized 0.9, paint (including white) 0.9, copper polished 0.04, oxidized 0.87",
                    "typical", url="https://en.wikipedia.org/wiki/Emissivity",
                    note="read from a mirror of the article on GitHub (ajb2969/MLInformationRetrieval, "
                         "html_documents/Emissivity.html): the cloud session could not reach wikipedia.org")
EMISSIVITY_ASSUMED = Source("aicad's assumption", "a surface whose finish the model does not say", "typical",
                            note="assumed: the finish (bright, oxidised, plated, painted) sets a metal's emissivity "
                                 "from a few hundredths to 0.9; the band spans what the finish could be")
CHURCHILL_CHU = Source("Churchill & Chu 1975 (vertical plate), McAdams (horizontal plates), as ht.conv_free_immersed "
                       "gives them", "air at a 40°C film, plates 30 to 300mm, rises of 5 to 40K: vertical 2.9 to 8.0, "
                       "facing up 3.9 to 11.7, facing down 2.0 to 5.9 W/(m²·K)", "typical",
                       url="https://github.com/CalebBell/ht/blob/master/ht/conv_free_immersed.py",
                       note=f"derived (the research note, {RESEARCH}): 2.5 to 10, nominal 5, spans a desktop "
                            f"machine's parts in still room air; not an enclosure's inside, nor a fan's draught")
HOLMAN = Source("Holman, Heat Transfer, Table 2-2 (contact conductance of typical surfaces)",
                "304 stainless, ground, in air: 1/h_c = 5.28e-4 m²·K/W (1894 W/(m²·K))", "typical",
                url="https://github.com/FOSSEE/all-scilab-tbc-books-ipynb/blob/master/Heat_Transfer_In_SI_Units_by_"
                    "J_P_Holman/2-Steady_State_Conduction_One_Dimension.ipynb",
                note="read in the FOSSEE companion's Example 2.11 (hc = 1893.93); the table's ground aluminium in air "
                     "reads about 11400")
CENGEL = Source("Cengel, Heat and Mass Transfer, Example 3-5", "aluminium plates: h_c = 11000 W/(m²·K)", "typical",
                url="https://github.com/FOSSEE/Python-Textbook-Companions/blob/master/Heat_And_Mass_Transfer_-_A_"
                    "Practical_Approach_by_Y._A._Cengel/ch3.ipynb",
                note="read in the FOSSEE companion's chapter 3")
METAL_JOINT = Source("Holman Table 2-2 and Cengel Example 3-5", "a dry metal joint in air: 1894 (304 stainless, "
                     "ground) to 11000 (aluminium) W/(m²·K)", "typical", url=HOLMAN.url,
                     note="derived: the band is the two sourced ends, nominal their geometric mean (4560); a bolted "
                          "joint's mean pressure is under the tables' (MPa), so its conductance may sit lower still")
PLASTIC_JOINT = Source("aicad's assumption", "a joint where either side is a polymer: 100 to 1000 W/(m²·K)",
                       "typical", note="assumed: no table reached gives a printed part's contact conductance; its "
                                       "0.2 W/(m·K) bulk limits the joint more than the interface does, so the band is "
                                       "wide and the part's Biot number is named")
UNKNOWN_JOINT = Source("aicad's assumption", "a joint where a side's material has no conductivity in aicad: 100 to "
                       "11000 W/(m²·K), the polymer's low end to the metal's high", "typical",
                       note="assumed: the material is not known to be a metal or a polymer")
# --- the figures ---------------------------------------------------------------------------------------------------

FREE_AIR_H = ThermalFigure(5.0, 2.5, 10.0, CHURCHILL_CHU)
METAL_H_C = ThermalFigure(4560.0, 1894.0, 11000.0, METAL_JOINT)
PLASTIC_H_C = ThermalFigure(300.0, 100.0, 1000.0, PLASTIC_JOINT)
UNKNOWN_H_C = ThermalFigure(1000.0, 100.0, 11000.0, UNKNOWN_JOINT)

BARE_ALUMINIUM_E = ThermalFigure(0.09, 0.03, 0.2, Source(
    "Wikipedia, Emissivity (aluminium foil 0.03), and aicad's assumption", "bare or machined aluminium", "typical",
    url=EMISSIVITY.url, note="the low end read (foil 0.03); the nominal 0.09 and the high 0.2 (a dull or oxidised "
                             "plate) assumed; declare emissivity = 0.9 on an anodised part's class"))
ANODISED_E = ThermalFigure(0.9, 0.8, 0.9, Source(
    "Wikipedia, Emissivity (aluminium anodized 0.9)", "an anodised extrusion (a catalogue profile is sold anodised)",
    "typical", url=EMISSIVITY.url, note="the nominal read; the low 0.8 (a thin clear anodise) assumed"))
METAL_E = ThermalFigure(0.4, 0.1, 0.9, EMISSIVITY_ASSUMED)
POLYMER_E = ThermalFigure(0.9, 0.85, 0.95, Source(
    "Wikipedia, Emissivity (paint 0.9, smooth glass 0.95)", "a polymer surface (a printed part, a board's solder "
    "mask, a black-painted motor)", "typical", url=EMISSIVITY.url,
    note="assumed from the table's paint and glass: a dielectric surface near room temperature; the band 0.85 to 0.95"))
UNKNOWN_E = ThermalFigure(0.5, 0.1, 0.9, EMISSIVITY_ASSUMED)


@dataclass(frozen=True)
class ThermalMaterial:
    """One material's thermal figures: `conductivity` (None: not known; the Biot caveat then cannot be read) and
    `emissivity`."""

    name: str
    conductivity: ThermalFigure | None
    emissivity: ThermalFigure


CONDUCTIVITY, EMISSIVITY_UNIT = "W/(m·K)", "1"


def _k(value: float, source: Source = EN_12524, band: tuple | None = None) -> Value:
    return Value(value, CONDUCTIVITY, source, band=band)


def _e(figure: ThermalFigure) -> Value:
    return Value(figure.nominal, EMISSIVITY_UNIT, figure.source, band=(figure.low, figure.high))


EXTRUSIONS = ("extrusion_hfs5_2020", "extrusion_hfs5_2040", "extrusion_hfs5_2080", "extrusion_hfs5_4040",
              "extrusion_hfs6_3030", "extrusion_hfs6_3060")  # the catalogue's, sold anodised (their k is 6063's)

# the figures by material: (conductivity or None, emissivity, its materials)
FIGURES = (
    (None, ANODISED_E, EXTRUSIONS),
    (_k(160.0), BARE_ALUMINIUM_E, ("aluminium_6061", "aluminium_2219", "aluminium_6063")),
    (_k(17.0), METAL_E, ("stainless_316", "stainless_302")),
    (_k(50.0), METAL_E, ("steel", "steel_4130", "steel_s355", "grey_iron")),
    (_k(380.0), METAL_E, ("copper",)),
    (_k(120.0), METAL_E, ("brass",)),
    (_k(0.19, NEAREST_PLASTIC), POLYMER_E, ("pla", "petg", "polyester")),
    (_k(0.16, NEAREST_PLASTIC), POLYMER_E, ("abs", "asa")),
    (_k(0.25), POLYMER_E, ("pa", "pa_wet", "nylon", "pa12", "pa66")),
    (_k(0.465, RESINS, (0.42, 0.51)), POLYMER_E, ("hdpe",)),
    (_k(0.33, RESINS), POLYMER_E, ("ldpe",)),
    (_k(0.16, RESINS, (0.1, 0.22)), POLYMER_E, ("pp",)),
    (_k(0.19, RESINS), POLYMER_E, ("polycarbonate",)),
    (_k(0.2, RESINS), POLYMER_E, ("pmma",)),
    (_k(0.23, RESINS), POLYMER_E, ("pom",)),
    (None, POLYMER_E, ("uhmw", "pvc", "ptfe", "peek")),
    (_k(0.2), POLYMER_E, ("fr4", "pcb_assembly", "carbon_epoxy", "glass_epoxy")),
    (_k(0.13), POLYMER_E, ("rubber", "nbr", "tread_compound", "sidewall_compound", "apex_compound", "liner_compound",
                           "skim_compound")),
    (_k(50.0), POLYMER_E, ("stepper_motor",)),  # a steel stack and case, painted black (assumed)
)
EN_12524_HEAT = Source("DIN EN 12524:2000, building materials' design values (as the ht package tabulates them)",
                       "specific heat capacity, J/(kg·K)", "standard", url=EN_12524.url,
                       note="read from ht 1.2.0's building_materials (PyPI sdist): aluminium alloys 880, steel 450, "
                            "stainless steel 460, cast iron 450, copper and brass 380, polyamide 1600, polyester resin "
                            "1200, polystyrene 1300, polyurethane 1800, natural rubber 1100, timber and plywood 1600, "
                            "oriented strand board and fibreboard 1700, polyurethane foam 1500, polyethylene foam 2300")
NEAREST_HEAT = Source("DIN EN 12524:2000 (via ht), the nearest polymer", "PLA and PETG as polyester resin, 1200; ABS and ASA "
                      "as polystyrene, 1300; EVA foam as polyethylene foam, 2300", "typical", url=EN_12524.url,
                      note="assumed: the standard lists none of them")
LAMINATE_HEAT = Source("DIN EN 12524:2000 (via ht), epoxy resin 1400 and glass 750", "half of each by mass", "typical",
                       url=EN_12524.url, note="assumed: a board's glass content, 40 to 60% by mass")
# what a kg of it takes to warm by a degree: (J/(kg·K), source, its materials)
HEATS = (
    (880.0, EN_12524_HEAT, (*EXTRUSIONS, "aluminium_6061", "aluminium_2219", "aluminium_6063", "aluminium_a356")),
    (450.0, EN_12524_HEAT, ("steel", "steel_4130", "steel_s355", "grey_iron", "stepper_motor", "rolling_bearing")),
    (460.0, EN_12524_HEAT, ("stainless_316", "stainless_302")),
    (380.0, EN_12524_HEAT, ("copper", "brass")),
    (1600.0, EN_12524_HEAT, ("pa", "pa_wet", "nylon", "pa12", "pa66", "pine", "oak", "white_oak", "red_oak", "walnut", "cherry",
                             "maple", "ash", "beech", "birch", "poplar", "douglas_fir", "white_pine", "c16", "c24", "spf",
                             "plywood")),
    (1700.0, EN_12524_HEAT, ("osb3", "mdf", "hdf", "hardboard")),
    (1200.0, EN_12524_HEAT, ("polyester",)),
    (1800.0, EN_12524_HEAT, ("tpu",)),
    (1100.0, EN_12524_HEAT, ("rubber", "nbr", "tread_compound", "sidewall_compound", "apex_compound", "liner_compound",
                             "skim_compound")),
    (1500.0, EN_12524_HEAT, ("pu_foam",)),
    (2300.0, EN_12524_HEAT, ("pe_foam",)),
    (2300.0, NEAREST_HEAT, ("eva_foam",)),
    (1200.0, NEAREST_HEAT, ("pla", "petg")),
    (1300.0, NEAREST_HEAT, ("abs", "asa")),
    (1075.0, LAMINATE_HEAT, ("fr4", "pcb_assembly", "glass_epoxy")),
)


def _values() -> tuple:
    """Each material's figures of both tables, as one `Values`."""
    out: dict = {}
    for k, e, names in FIGURES:
        for name in names:
            out[name] = {**({"conductivity": k} if k is not None else {}), "emissivity": _e(e)}
    for heat, source, names in HEATS:
        for name in names:
            out.setdefault(name, {})["specific_heat"] = Value(heat, "J/(kg·K)", source)
    return tuple(Values(name, values) for name, values in out.items())


VALUES = _values()

# a material the registry does not have, by its name: (name test, the registered material it reads as); first match
LIKE = (
    (lambda n: n.startswith("extrusion_"), "extrusion_hfs5_2020"),
    (lambda n: n.startswith("alumin"), "aluminium_6061"),
    (lambda n: n.startswith("stainless"), "stainless_316"),
    (lambda n: n.startswith("steel"), "steel"),
    (lambda n: n.endswith("_compound"), "rubber"),
)


def _figure(value: Value) -> ThermalFigure:
    low, high = value.band if value.band is not None else (value.number, value.number)
    return ThermalFigure(value.number, low, high, value.source)


def thermal_material(name, project: tuple = ()) -> ThermalMaterial:
    """`name`'s thermal figures: the registry's, `project`'s materials laid over it (`aicad.process.
    project_materials`: its own values, or a material of its own extending one); each figure a material the registry
    does not have lacks read as `LIKE` says; else an unknown material's (no conductivity, emissivity 0.1 to 0.9)."""
    own = name if isinstance(name, str) else None
    like = own
    if own is not None and not registry.known(own):
        like = next((m for test, m in LIKE if test(own)), None)
    k, e = ((registry.value(own, p, project=project) or registry.value(like, p, project=project))
            for p in ("conductivity", "emissivity"))
    return ThermalMaterial(str(name), None if k is None else _figure(k),
                           UNKNOWN_E if e is None else _figure(e))


def contact_conductance(a: ThermalMaterial, b: ThermalMaterial) -> ThermalFigure:
    """A joint's contact conductance between materials `a` and `b`: a metal joint's where both conduct like metals
    (over 10 W/(m·K)), a polymer joint's where either is a polymer, else the unknown joint's wide band."""
    ks = [m.conductivity.nominal if m.conductivity is not None else None for m in (a, b)]
    if all(k is not None and k > 10 for k in ks):
        return METAL_H_C
    if any(k is not None and k < 1 for k in ks):
        return PLASTIC_H_C
    return UNKNOWN_H_C


def joint_family(figure: ThermalFigure) -> str:
    """The family a joint's contact conductance belongs to (`contact_conductance`'s figure): "metal", "polymer" or
    "unknown". The network's band takes one value per family present, each at its ends (`thermal_network`)."""
    return "metal" if figure is METAL_H_C else "polymer" if figure is PLASTIC_H_C else "unknown"


__all__ = ["ANODISED_E", "BARE_ALUMINIUM_E", "FREE_AIR_H", "METAL_H_C", "PLASTIC_H_C", "ThermalFigure",
           "ThermalMaterial", "UNKNOWN_E", "UNKNOWN_H_C", "VALUES", "contact_conductance", "joint_family",
           "thermal_material"]
