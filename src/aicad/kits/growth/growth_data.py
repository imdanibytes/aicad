"""Linear thermal expansion (α, 1/K) by material: the growth kit's figures (`aicad.kits.growth`), each a nominal with a
band and its source, read in `docs/superpowers/research/2026-11-15-expansion-data.md`: FreeCAD's material library (its
cards cite MatWeb, copper.org and a maker's data sheet), Wikipedia's thermal-expansion table, the Simplify3D properties
table, and the data sheets of Eastman (Eastar 6763, a PETG), INEOS Styrolution (Luran S, an ASA) and Ultimaker (TPU
95A); a band where they disagree. Wood has two: along its grain and across it.

Each figure is a registry value (`aicad.materials`, open core O4): the kit gives the core's property `expansion` (a
wood's across its grain) and its own `expansion_along` (a wood's along it) to each material it has a figure of
(`VALUES`, the kit's `material_values`), whoever declares the material. A material the registry does not have (a
project's own) reads as the family its name says (`LIKE`: `[materials.steel_c45]` as steel), as before.

- `figures(name)`: `(across, along)`, each a `aicad.materials.Value` (a wood's along its grain, else None), `(None,
  None)` for a material with no figure (the anonymous default, a belt, a project's own of no family here:
  `[materials.<name>] expansion` gives it).

Pure Python."""
from aicad import materials as registry
from aicad.core.sources import Source
from aicad.materials import Value, Values

RESEARCH = "docs/superpowers/research/2026-11-15-expansion-data.md"
FREECAD = "https://github.com/FreeCAD/FreeCAD/tree/main/src/Mod/Material/Resources/Materials/Standard"
WIKI_TE = "https://en.wikipedia.org/wiki/Thermal_expansion"
S3D = "https://github.com/dougbrion/3d-printing-guide/blob/master/material-guide.md"


UNIT = "1/K"


def _x(nominal: float, low: float, high: float, title: str, said: str, kind: str = "typical", url: str | None = None,
       note: str | None = None) -> Value:
    """A figure in 1e-6/K as the sources print it, kept in 1/K, its band (low, high)."""
    return Value(nominal * 1e-6, UNIT, Source(title, said, kind, url=url, note=note or f"read: {RESEARCH}"),
                 band=(low * 1e-6, high * 1e-6))


ALUMINIUM_A = _x(23.1, 23.0, 23.6, "FreeCAD material cards; Wikipedia, Thermal expansion", "aluminium: generic 23.1, "
                 "AlMgSi1 (6082) 23, 6061-T6 23.6 (MatWeb); Wikipedia 23.1 µm/(m·K)", url=FREECAD)
STEEL_A = _x(12.0, 10.8, 13.0, "FreeCAD material cards; Wikipedia, Thermal expansion", "steel: generic 12, S235JR and "
             "S355J2 11; Wikipedia carbon steel 10.8, steel 11 to 13 µm/(m·K)", url=FREECAD)
IRON_A = _x(10.0, 10.0, 11.8, "FreeCAD material cards; Wikipedia, Thermal expansion", "grey iron EN-GJL-250 10 "
            "(FreeCAD); iron 11.8 (Wikipedia) µm/(m·K)", url=FREECAD)
STAINLESS_A = _x(16.0, 10.1, 17.3, "Wikipedia, Thermal expansion; FreeCAD material cards", "stainless steel 10.1 to 17.3 "
                 "µm/(m·K) (Wikipedia); FreeCAD's X5CrNi18-10 and X5CrNiMo17-12-2 cards 11", url=WIKI_TE,
                 note="the band is the sources' range (a ferritic grade's 10 to an austenitic's 17.3); the nominal 16, "
                      "an austenitic 302/304/316's, is assumed inside it, as FreeCAD's 11 for those grades is a "
                      "ferritic figure. Read: " + RESEARCH)
COPPER_A = _x(17.0, 16.5, 17.0, "Wikipedia, Thermal expansion; FreeCAD material cards", "copper 17 (Wikipedia); generic "
              "16.5, C10200 16.9 (copper.org) µm/(m·K)", url=WIKI_TE)
BRASS_A = _x(19.0, 18.7, 21.2, "Wikipedia, Thermal expansion; FreeCAD material cards", "brass 19 (Wikipedia); C23000 "
             "red brass 18.7, C46400 naval brass 21.2 (copper.org) µm/(m·K)", url=WIKI_TE)
TITANIUM_A = _x(8.6, 8.6, 8.6, "FreeCAD material cards; Wikipedia, Thermal expansion", "Ti-6Al-4V 8.6 (FreeCAD); "
                "titanium 8.6 (Wikipedia) µm/(m·K)", url=FREECAD)
CARBIDE_A = _x(4.7, 4.4, 5.0, "Wikipedia, Cemented carbide", "WC-Co: 4.4 at 5.9% cobalt, about 5.0 at 13% µm/(m·K), "
               "20 to 60°C", url="https://en.wikipedia.org/wiki/Cemented_carbide")
PLA_A = _x(68.0, 41.0, 68.0, "Simplify3D properties table; FreeCAD's PLA card (SD3D's data sheet)", "PLA 68 (Simplify3D); "
           "41 (SD3D) µm/(m·K)", url=S3D)
PETG_A = _x(60.0, 51.0, 72.0, "Simplify3D properties table; Eastman Eastar 6763 data sheet; FreeCAD's PET card",
            "PETG 60 (Simplify3D); Eastar 6763, the copolyester PETG filaments are made of, 51 (ASTM D696, −30 to 40°C); "
            "PET 72 (MatWeb via FreeCAD) µm/(m·K)", url="https://plasticker.de/docs/recybase/43561_1720088124.pdf")
PET_A = _x(72.0, 51.0, 72.0, "FreeCAD's PET card (MatWeb); Eastman Eastar 6763 data sheet", "PET 72; the copolyester "
           "51 µm/(m·K)", url=FREECAD)
ABS_A = _x(90.0, 90.0, 120.0, "Simplify3D properties table; FreeCAD's ABS card (MatWeb); Wikipedia, ABS",
           "ABS 90 (Simplify3D), 93 (MatWeb), 120 (Wikipedia) µm/(m·K)", url=S3D)
ASA_A = _x(95.0, 80.0, 110.0, "INEOS Styrolution, Luran S 757R data sheet", "ASA 80 to 110 µm/(m·K) (ISO 11359)",
           url="https://plasticker.de/docs/recybase/35956_1735808178.pdf",
           note="the nominal is the range's middle (derived). Read: " + RESEARCH)
NYLON_A = _x(82.0, 82.0, 95.0, "FreeCAD's PA6 card (MatWeb); Simplify3D properties table", "PA6 82 (MatWeb); nylon 95 "
             "(Simplify3D) µm/(m·K)", url=FREECAD,
             note="no PA12 or PA66 figure was read: theirs is taken as PA6's. Read: " + RESEARCH)
PC_A = _x(68.0, 65.0, 70.0, "FreeCAD's PC card; Wikipedia, Polycarbonate", "PC 68 (FreeCAD), 65 to 70 (Wikipedia) "
          "µm/(m·K)", url="https://en.wikipedia.org/wiki/Polycarbonate")
POM_A = _x(109.0, 104.0, 120.0, "FreeCAD's POM cards (MatWeb); Wikipedia, Polyoxymethylene", "POM copolymer 109, "
           "homopolymer 104 (MatWeb), 120 (Wikipedia) µm/(m·K)", url=FREECAD)
TPU_A = _x(100.0, 90.0, 100.0, "Ultimaker TPU 95A data sheet (v3.005); Simplify3D properties table", "TPU 95A 100 "
           "along the flow (ASTM E693); TPU 90 (Simplify3D) µm/(m·K)",
           url="https://www.utwente.nl/en/rpl/Data%20sheets/Ultimaker%203/TPU%2095A.pdf",
           note="a softer TPU than 95A expands more; neither source gives one. Read: " + RESEARCH)
PP_A = _x(123.0, 123.0, 150.0, "FreeCAD's PP card (MatWeb); Wikipedia, Thermal expansion", "PP 123 (MatWeb), 150 "
          "(Wikipedia) µm/(m·K)", url=FREECAD)
FR4_A = _x(13.0, 12.0, 14.0, "Wikipedia, FR-4", "FR-4 in its plane 14 (x) and 12 (y), through it 70 µm/(m·K)",
           url="https://en.wikipedia.org/wiki/FR-4",
           note="in-plane: a board grows in its plane; through its thickness (70) it is not modelled. A woven "
                "glass-epoxy's in-plane figure (glass_epoxy too). Read: " + RESEARCH)
CARBON_A = _x(2.0, -0.8, 30.0, "Wikipedia, Thermal expansion (CFRP), and aicad's assumption", "CFRP along its fibre "
              "−0.8 µm/(m·K) (Wikipedia)", url=WIKI_TE,
              note="assumed: the nominal 2 a quasi-isotropic laminate's in-plane figure, the high end 30 across the "
                   "fibres; the layup decides it, which the material name does not say")
WOOD_ALONG_A = _x(3.8, 3.1, 4.5, "USDA Forest Service, wood drying manual, ch. 1; Wikipedia, Thermal expansion",
                  "along the grain 1.7 to 2.5e-6 per °F (3.1 to 4.5 µm/(m·K)) for hard- and softwoods; Douglas-fir 3.5 "
                  "parallel to the grain (Wikipedia)", url="https://www.woodweb.com/knowledge_base/fpl_pdfs/chapter01.pdf")
WOOD_ACROSS_A = _x(36.0, 15.0, 54.0, "Wikipedia, Thermal expansion; USDA Forest Service, wood drying manual, ch. 1",
                   "Douglas-fir 27 radial, 45 tangential, oak 54 across the grain (Wikipedia) µm/(m·K); radial and "
                   "tangential 5 to 10 times the longitudinal (the manual)", url=WIKI_TE,
                   note="derived: the nominal Douglas-fir's radial and tangential mean, the band from 5 times the "
                        "longitudinal low (15) to oak's 54; by species and sawing not resolved. Moisture moves a board "
                        "far more (wood.movement). Read: " + RESEARCH)
SHEET_WOOD_A = _x(6.0, 3.1, 15.0, "aicad's assumption, from the wood figures", "plywood, OSB, MDF, HDF, hardboard in "
                  "their plane", note="assumed: a cross-laminated or fibre sheet sits between a wood's along-grain "
                                      "(3.1) and across-grain figures in its plane; no sheet's figure was read")
RUBBER_A = _x(200.0, 100.0, 250.0, "aicad's assumption", "a rubber or elastomer compound",
              note="assumed: Wikipedia's table lists rubber as disputed; a filled compound runs about 100 to 250 µm/(m·K)")
STEPPER_A = _x(12.0, 10.8, 23.6, "aicad's assumption, from the steel and aluminium figures", "a stepper's laminated "
               "steel stack and aluminium end bells", note="assumed: between steel's low and aluminium's high")

WOODS = ("pine", "c16", "c24", "spf", "oak", "white_oak", "red_oak", "walnut", "cherry", "maple", "ash", "beech",
         "birch", "poplar", "douglas_fir", "white_pine")  # the solid woods and strength-class timber: along and across

# the figures by material: (figure, its materials); a wood's is across its grain, `WOOD_ALONG_A` along it
ACROSS = (
    (ALUMINIUM_A, ("aluminium_6061", "aluminium_2219", "aluminium_6063")),  # the extrusions extend 6063
    (STAINLESS_A, ("stainless_316", "stainless_302")),
    (IRON_A, ("grey_iron",)),
    (STEEL_A, ("steel", "steel_4130", "steel_s355", "rolling_bearing")),
    (TITANIUM_A, ("titanium_6al4v",)),
    (COPPER_A, ("copper",)),
    (BRASS_A, ("brass",)),
    (CARBIDE_A, ("carbide",)),
    (PLA_A, ("pla",)),
    (PETG_A, ("petg",)),
    (PET_A, ("polyester", "polyester_canvas")),
    (ABS_A, ("abs", "servo", "servo_mg90s", "servo_ds3218", "servo_ds3225", "servo_ds3235")),
    (ASA_A, ("asa",)),
    (NYLON_A, ("pa", "pa_wet", "nylon", "pa12", "pa66")),
    (FR4_A, ("fr4", "pcb_assembly", "glass_epoxy")),
    (CARBON_A, ("carbon_epoxy",)),
    (WOOD_ACROSS_A, WOODS),
    (SHEET_WOOD_A, ("plywood", "osb3", "mdf", "hdf", "hardboard")),
    (RUBBER_A, ("rubber", "nbr", "tread_compound", "sidewall_compound", "apex_compound", "liner_compound",
                "skim_compound")),
    (STEPPER_A, ("stepper_motor",)),
)
VALUES = tuple(Values(name, {"expansion": figure, **({"expansion_along": WOOD_ALONG_A} if name in WOODS else {})})
               for figure, names in ACROSS for name in names)

# a material the registry does not have, by its name: (name test, the registered material it reads as, or a figure
# of a plastic no material is registered for); first match wins
LIKE = (
    (lambda n: n.startswith(("extrusion_", "alumin")), "aluminium_6061"),
    (lambda n: n.startswith("stainless"), "stainless_316"),
    (lambda n: n.startswith("iron"), "grey_iron"),
    (lambda n: n.startswith("steel"), "steel"),
    (lambda n: n.startswith("titan"), "titanium_6al4v"),
    (lambda n: n == "pet", "polyester"),
    (lambda n: n == "pa6", "pa"),
    (lambda n: n in ("pc", "polycarbonate"), PC_A),
    (lambda n: n in ("pom", "acetal"), POM_A),
    (lambda n: n == "tpu", TPU_A),
    (lambda n: n == "pp", PP_A),
    (lambda n: n == "birch_plywood", "plywood"),
    (lambda n: n.endswith("_compound"), "rubber"),
)


def figures(name, project: tuple = ()) -> tuple:
    """`(across, along)`: `name`'s expansion (a wood's across its grain) and a wood's along its grain (else None), each
    a `Value`, `project`'s materials laid over the registry (`aicad.process.project_materials`: its own values, or a
    material of its own extending one); a material neither has a figure of reads as `LIKE` says; `(None, None)` for
    one with no figure."""
    if not isinstance(name, str):
        return None, None
    across, along = (registry.value(name, p, project=project) for p in ("expansion", "expansion_along"))
    if registry.known(name) or across is not None:
        return across, along
    for test, like in LIKE:
        if test(name):
            return (like if isinstance(like, Value) else registry.value(like, "expansion")), None
    return None, None


__all__ = ["LIKE", "VALUES", "figures"]
