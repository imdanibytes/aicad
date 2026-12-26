"""Frame strength's sourced data (E1 spec §1, §4): printed materials' stiffness, strength by orientation, heat and
creep; metals' stiffness and yield; the factors an allowable is composed of; the safety factors (design choices); the
frame model's validity limits; the fasteners' capacities in printed parts. Every value is a `Sourced` value or a
`Factor` on a `Source`: `maker` (a technical data sheet, printed specimens: Prusament, Polymaker, Bambu, BASF; PEM,
SPIROL), `public` (peer-reviewed: Amza 2021, Krawulski 2025, Gkougkousi 2024, Dogan 2022, Ahn 2002), `typical`
(community tests: CNC Kitchen, Prusa's blog; the research's own proposals, their notes beginning "assumed:" or
"design choice:"). A material without stiffness and strength data has no allowable: `holds` names the ones that
do. The materials' own values (printed coupons per (material, process), the metals' E and yield) are registry values
(`aicad.materials`: the fdm kit's printing data, `aicad.kits.fdm.fdm_materials`; the core's metals,
`aicad.materials.core`). `material` gives the objects the checks read: a `Metal` it builds, and a per-process model's
object its kit's builder makes (`aicad.materials.Model.build`: the fdm kit's `printed` makes a `Printed`), so the core
names no kit's model or property.

The numbers come from docs/sources/research_notes/Frame strength for printed machines/
(printed_material_properties.md, joints_in_printed_parts.md, stiffness_without_fea.md) and its report, retrieved
2026-10-11, but for the metals' (textbook values the research neither gives nor fetches: labelled assumed).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, replace
from functools import lru_cache

from aicad import materials as registry
from aicad.cards._core import Source, Sourced, sourced
from aicad.core.sources import Factor
from aicad.core.units import Quantity
from aicad.kit import function

MPA = Quantity(1.0, "stress")  # 1 MPa = 1 N/mm²


# --- sources ---------------------------------------------------------------------------------------------------------

KRAWULSKI = Source("Krawulski et al., Sci. J. Gdynia Maritime Univ. 136 (2025)", "printed ASA, honeycomb infill: "
                   "E and strength at 20/40/60/80/100%", "public",
                   url="https://sjgmu.umg.edu.pl/index.php/sjgmu/article/download/506/362/1250",
                   note="peer-reviewed; whole specimens (walls and infill), wall count not stated")
RESEARCH = "docs/sources/reports/Frame strength for printed machines.md"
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
PILKEY_HOLE = Source("Pilkey's Formulas for Stress, Strain, and Structural Matrices", "a central round hole in a plate, "
                     "on the net section: 3 where it is small, less as it takes more of the width, and less again for "
                     "a sheet bent out of its plane", "typical",
                     url="https://amesweb.info/stress-concentration-factor-calculator/"
                         "central-circular-hole-in-plate.aspx",
                     note="read as AMESWeb gives them; bending's width factor is given to d/W 0.3 and held there past it")
ROARK = Source("Roark's Formulas for Stress and Strain", "torsion constants: a rectangle ab³/3 − 0.21b⁴ + "
               "0.0175b⁸/a⁴; a thin open wall Σbt³/3; a thin closed cell 4A_m²/∮ds/t (Bredt)", "public",
               url="https://en.wikipedia.org/wiki/Torsion_constant",
               note="the research's search summary printed the rectangle's last sign as −; Roark's form gives + (a "
                    "square's J 0.1406a⁴)")
INFILL_SOURCE = Source(KRAWULSKI.title, KRAWULSKI.where, "public", url=KRAWULSKI.url,
                       note="assumed: printed ASA with honeycomb infill, applied to every material (no other "
                            "material's curve)")
FULL_INFILL = Source("definition", "a solid section keeps all of its strength", "typical",
                     note="the definition: k_infill 1 at 100% infill")


# --- heat --------------------------------------------------------------------------------------------------------------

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
HDT_STRESS = 0.45  # MPa: the load a sourced HDT is measured under (ISO 75-2, method B)
HDT_STRAIN = 0.002  # the outer fibre's strain at it (ISO 75-2: the standard deflection of a flatwise bar)
METAL_LIMIT = 100.0  # °C: a metal's highest use where its material gives no `max_service_temp`
LIMIT_SOURCE = Source("aicad", "a metal with no max_service_temp of its own", "typical",
                      note=f"assumed: its room figures hold to {METAL_LIMIT:g}°C; give the material a "
                           f"max_service_temp to use it hotter")

UNHEATED = Source("aicad", "a project's own material with no max_service_temp", "typical",
                  note="assumed: nothing says how it stands heat; give its max_service_temp in project.toml")


@dataclass(frozen=True)
class Heat:
    """How a material's room figures fall with its temperature: `strength` and `stiffness`, each `((°C, share), ...)`
    read linearly between its points and flat beyond them; `gone` the words for where no strength is left."""

    strength: tuple
    stiffness: tuple
    source: Source
    gone: str

    @staticmethod
    def _share(curve: tuple, temp: float) -> float:
        if temp <= curve[0][0]:
            return curve[0][1]
        for (t0, a), (t1, b) in zip(curve, curve[1:]):
            if temp <= t1:
                return a + (b - a) * (temp - t0) / (t1 - t0)
        return curve[-1][1]

    def strength_at(self, temp: float) -> float:
        """k_temp: the share of its room strength it keeps at `temp` °C."""
        return self._share(self.strength, temp)

    def stiffness_at(self, temp: float) -> float:
        """The share of its room modulus it keeps at `temp` °C (never 0: a frame of it still solves)."""
        return self._share(self.stiffness, temp)


class Heated:
    """What `Printed` and `Metal` share: the room figures' `heat` curve, and the figures read at a temperature
    (`k_temp`, the share of its strength kept: 1 as the registry gives a material)."""

    @property
    def warm(self) -> str:
        """`k_temp` as a line names it beside a strength: "" at full strength."""
        return f" x k_temp {self.k_temp.value:.2g}" if self.k_temp.value != 1.0 else ""

    @property
    def melted(self) -> bool:
        """Whether heat leaves it no strength at all: aicad rates none of it."""
        return self.k_temp.value <= 0

    @property
    def strength(self) -> Quantity:
        """The strength it has at its temperature: `tensile` x `k_temp`."""
        return self.tensile * self.k_temp.value

    def warmed(self, k_temp: Factor, e: float | None = None):
        """It with the share `k_temp` of its strength and the modulus `e` (MPa; None: as it is)."""
        e = self.e if e is None or e == self.e.value else sourced(e * MPA, self.e.source)
        return self if k_temp == self.k_temp and e is self.e else replace(self, k_temp=k_temp, e=e)

    def at(self, temp: float):
        """It at `temp` °C by its own `heat` curve."""
        return self.warmed(Factor(self.heat.strength_at(temp), self.heat.source),
                           self.e.value * self.heat.stiffness_at(temp))


# --- printed materials ------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Printed(Heated):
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
    k_temp: Factor = Factor(1.0, TEMP_SOURCE)

    @property
    def tensile(self) -> Sourced:
        """The strength a mean stress is read against (Goodman's line)."""
        return self.s_xy

    @property
    def s_z(self) -> Quantity:
        """The across-layer strength: σ_XY × the lower of `k_across` and the datasheets' `z_ratio` (spec §1: the
        lower governs), at its temperature."""
        return self.strength * min(self.k_across.value, self.z_ratio.value)

    @property
    def compressive(self) -> Quantity:
        """Its compressive strength, else its in-plane tensile strength (conservative: none sourced), at its
        temperature."""
        return (self.s_c if self.s_c is not None else self.s_xy) * self.k_temp.value

    @property
    def heat(self) -> Heat:
        """Its strength whole up to HDT - 30°C and gone at HDT - 5°C, its modulus falling from the same start to what
        the HDT test itself reads at the HDT, its stress over its strain."""
        hdt = self.hdt.value
        return Heat(((hdt - TEMP_FULL, 1.0), (hdt - TEMP_NONE, 0.0)),
                    ((hdt - TEMP_FULL, 1.0), (hdt, min(1.0, HDT_STRESS / HDT_STRAIN / self.e.value))), TEMP_SOURCE,
                    f"its HDT - {TEMP_NONE:g}°C")


def _f(v: float, source: Source) -> Factor:
    return Factor(v, source)


CREEP_ASSUMED = _f(0.8, Source("E1 research", "a bolted joint's clamp left after a week", "typical", url=RESEARCH,
                               note="assumed: PETG's 0.8 for a material with no creep data (Amza tested PLA and PETG "
                                    "only)"))
MU_ASSUMED = _f(0.1, Source("E1 research", "friction against steel", "typical", url=RESEARCH,
                            note="assumed: PETG's 0.1 for a material with no figure"))


@dataclass(frozen=True)
class Metal(Heated):
    """A metal on a frame's path (a steel rod, an aluminium extrusion): `e` and `yield_`, typical; `g` its shear
    modulus where a maker gives it (R1: Hydro's 6063), else E/(2(1 + ν)); `limit` the highest temperature its figures
    hold to (°C, its material's `max_service_temp`)."""

    name: str
    e: Sourced
    yield_: Sourced
    g: Sourced | None = None
    limit: Factor = Factor(METAL_LIMIT, LIMIT_SOURCE)
    k_temp: Factor = Factor(1.0, LIMIT_SOURCE)

    @property
    def heat(self) -> Heat:
        """Its room figures whole up to `limit`, and no strength over it: aicad has no curve of a hot metal's, so it
        rates none (a step, the safe side)."""
        t = self.limit.value
        return Heat(((t, 1.0), (t, 0.0)), ((t, 1.0),), self.limit.source, f"{t:g}°C")

    @property
    def tensile(self) -> Sourced:
        """The strength a mean stress is read against (Goodman's line): its yield, Soderberg's safe side of it."""
        return self.yield_


EXTRUSION_PREFIX = "extrusion_"  # an cnc.Extrusion's effective-density material: `extrusion_<profile>`
EXTRUSION_METAL = "aluminium_6063"  # the metal a spec of your own's extrusion is (a catalogue one's `extends` it)

METAL_FAMILY = "metal"
_BUILT: dict = {"generation": None, "objects": {}, "lists": {}, "was": {}}  # was: `_same`'s


def _cache() -> dict:
    """The objects built from the registry, kept while it is unchanged (`aicad.materials.generation`)."""
    now = registry.generation()
    if _BUILT["generation"] != now:
        was = {} if len(_BUILT["was"]) >= registry.LAYERS else _BUILT["was"]
        for project, objects in _BUILT["objects"].items():
            was[project] = {**was.get(project, {}), **objects}
        _BUILT.update(generation=now, objects={}, lists={}, was=was)
    return _BUILT


def _objects(project: tuple) -> dict:
    """`project`'s objects, as many projects kept as the registry keeps layers."""
    every = _cache()["objects"]
    if project not in every and len(every) >= registry.LAYERS:
        every.clear()
    return every.setdefault(project, {})


UNSAID = Source("the material's own declaration", "its values", "typical", note="the declaration names no source")


@lru_cache(maxsize=4096)
def figure(value, as_: str):
    """A registry `Value` as the `Sourced` stress (`as_` "stress", in MPa) or the `Factor` (`"factor"`) E1's objects
    hold, one object per value (so two materials reading one value, an extrusion and EN AW-6063, hold the same
    object): what a per-process model's builder makes its figures with (the fdm kit's `printed`)."""
    source = value.source or UNSAID
    return sourced(value.number * MPA, source) if as_ == "stress" else Factor(value.number, source)


def _built_models() -> tuple:
    """The per-process models a kit builds objects of (`aicad.materials.Model.build`), in the registry's order."""
    return tuple(m for m in registry.models().values() if m.build is not None)


def per_process(name: str, process: str | None = None, project: tuple = ()) -> tuple | None:
    """`(model, process)`: the per-process model `name`'s object is built by (`aicad.materials.Model.build`: the fdm
    kit's `printed`) and the process its values are read under: `process` where they complete the model under it,
    else the first process they do (a printed material's coupons stand for it whatever a part's process, E1); None
    where no such model's values are complete for it."""
    for found in _built_models():
        kinds = tuple(k for k in registry.processes_of(name, found.properties[0], project)
                      if not registry.missing(name, found.name, k, project))
        if kinds:
            return found, (process if process in kinds else kinds[0])
    return None


VARIES = 0.14
VARIES_SOURCE = Source("JCSS Probabilistic Model Code, Part 3.2 Structural steel", "Table A: the yield's coefficient of variation 0.07",
                       "public", url="https://jcss-lc.org/publications/jcsspmc/steelpr.pdf",
                       note="assumed: twice it, either way, for any metal that has no range of its own; certificates of "
                            "aluminium alloys vary by 0.04 to 0.12")


STIFFER_SOURCE = Source("Polymers, PMC11760914", "printed PLA's modulus over 18 settings of layer height, heat and speed", "public",
                        url="https://pmc.ncbi.nlm.nih.gov/articles/PMC11760914/",
                        note="assumed: any other print varies as much, from one printer's settings to another's")


def yield_varies(name: str, project: tuple = (), typical: bool = False) -> tuple | None:
    """`(low, high, Source)`: the shares of a metal's yield that one batch of `name` and another may have, from its
    `yield_strength`'s band, else `VARIES` either way; None for what is no metal. `typical`: the shares of a figure in the
    middle of what the metal does (a hardening curve someone measured), not of the registry's, which may be the least."""
    if not _is_metal(name, project):
        return None
    found = registry.value(name, "yield_strength", project=project)
    if found is None or found.band is None or found.number is None:
        return 1 - VARIES, 1 + VARIES, VARIES_SOURCE
    low, high = found.band
    middle = (low + high) / 2 if typical else found.number
    return low / middle, high / middle, found.band_source or found.source or UNSAID


STIFFER = 3431 / 2300  # the stiffest printed PLA published over the softest: Prusament's sheet, 2300MPa, and tests of 2762 to 3431MPa


def stiffness_varies(name: str, process: str, project: tuple = ()) -> tuple:
    """`(low, high, Source)`: the shares of its modulus that one printer's print of `name` and another's may have, from its
    `modulus`' band under `process`, else as far either way as PLA's go, since a sheet's figure may be either end's."""
    found = registry.value(name, "modulus", process, project=project)
    if found is None or found.band is None or found.number is None:
        return 1 / STIFFER, STIFFER, STIFFER_SOURCE
    low, high = found.band
    return low / found.number, high / found.number, found.band_source or found.source or UNSAID


def _is_metal(name: str, project: tuple) -> bool:
    """Whether `name`, or a material it extends, is of the metal family."""
    return any(m is not None and m.family == METAL_FAMILY
               for m in (registry.material(n, project) for n in registry.chain(name, project)))


def metal_figures(name: str, of: str, project: tuple = ()) -> Metal | None:
    """A `Metal` named `name` from the values of `of` (its own, or along its `extends` chain): E and yield, and G where
    given; None where it lacks E or yield."""
    e, y, g, limit = (registry.value(of, p, project=project)
                      for p in ("modulus", "yield_strength", "shear_modulus", "max_service_temp"))
    if e is None or y is None:
        return None
    hold = Metal.limit if limit is None else figure(limit, "factor")
    return Metal(name, figure(e, "stress"), figure(y, "stress"), None if g is None else figure(g, "stress"), hold,
                 Factor(1.0, hold.source))


def material(name: str, process: str | None = None, project: tuple = ()):
    """The stiffness and strength data of the material `name`, built from the registry (`aicad.materials`, laid over
    by `project`'s materials: `aicad.process.project_materials`), or None (no stiffness or strength data). A material
    whose values complete a per-process model (`per_process`: the fdm kit's `printed`, per (material, process)) is
    that model's builder's object (a `Printed`), read under `process` where it has data for it, else under the process
    it has data for; a metal (family `metal`, or extending one) with E and yield is `Metal`. R1: an extrusion's
    effective-density material (a catalogue profile's `extrusion_hfs5_2040` extends EN AW-6063; a spec of your own's
    `extrusion_custom_<name>`) is EN AW-6063 T5's (Hydro), under its own name; a project's own
    `[materials.extrusion_foo]` is not. The same object for the same name, process and project while its values are
    unchanged, whatever other kits load."""
    if not isinstance(name, str):
        return None
    asked, objects = ("asked", name, process), _objects(project)
    if asked in objects:
        return objects[asked]
    found = per_process(name, process, project)  # loads the kits that give its values
    key, objects = (name, None if found is None else found[1]), _objects(project)
    if key not in objects:
        if found is not None:
            model, kind = found
            made = function(model.build)(name, registry.model(name, model.name, kind, project))
        elif name.startswith(EXTRUSION_PREFIX + "custom_"):
            made = metal_figures(name, EXTRUSION_METAL)
        else:
            made = metal_figures(name, name, project) if _is_metal(name, project) else None
        objects, was = _objects(project), _cache()["was"].get(project, {}).get(key)
        objects[key] = was if was == made else made  # a kit that changes nothing of it leaves the object
    objects[asked] = objects[key]
    return objects[key]


def printed() -> dict:
    """name -> `Printed`: every built-in material with printed data, in the order its values are declared."""
    registry.names()  # every kit's, before the lists are read
    lists = _cache()["lists"]
    if "printed" not in lists:
        names = dict.fromkeys(m for model in _built_models() for m, k in registry.given(model.properties[0])
                              if k is not None)
        lists["printed"] = {n: p for n in names if isinstance(p := material(n), Printed)}
    return dict(lists["printed"])


def metals() -> dict:
    """name -> `Metal`: every built-in metal with E and yield of its own (not an extrusion's, which extends one), in
    the order its values are declared."""
    registry.names()
    lists = _cache()["lists"]
    if "metals" not in lists:
        names = dict.fromkeys(m for m, k in registry.given("modulus") if k is None)
        lists["metals"] = {n: m for n in names if isinstance(m := material(n), Metal)}
    return dict(lists["metals"])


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
    gone: str = ""  # where heat leaves no strength (`Heat.gone`)

    @property
    def melted(self) -> bool:
        """Whether heat leaves it no strength at all (`k_temp` 0): no section of it holds."""
        return self.k_temp.value <= 0

    def use(self, sigma: float) -> float:
        """`sigma` (MPa) as a share of the allowable: infinite for any stress where nothing is allowed (a print at its
        HDT - 5°C or over holds no load), 0 for none."""
        if self.value.value > 0:
            return sigma / self.value.value
        return math.inf if sigma > 0 else 0.0

    def text(self) -> str:
        """`5.88MPa: σ_XY 47MPa (Prusament PETG ..., maker) x k_orient 0.5 across the layers (E1 research ..., typical,
        assumed) x k_infill 1 (...) x k_temp 1 (...) / SF 4 (..., design choice)`; a metal's `62.5MPa: yield 250MPa
        (Engineering ToolBox, typical, assumed) / SF 4 (...)`."""
        source = getattr(self.strength, "source", None)
        strength = f"{self.strength.value:g}MPa" + (f" ({cite(source)})" if source is not None else "")
        sf = f"/ SF {self.sf.value:g} ({cite(self.sf.source)})"
        heat = f"x k_temp {self.k_temp.value:.2g} ({cite(self.k_temp.source)}) "
        if self.metal:
            return f"{self.value.value:.3g}MPa: yield {strength} {heat if self.k_temp.value != 1 else ''}{sf}"
        where = "along the layers" if self.along else "across the layers"
        return (f"{self.value.value:.3g}MPa: σ_XY {strength} x k_orient {self.k_orient.value:g} {where} "
                f"({cite(self.k_orient.source)}) x k_infill {self.k_infill.value:.2g} ({cite(self.k_infill.source)}) "
                f"{heat}{sf}")

    def brief(self) -> str:
        """A message's short form: `18.8MPa along the layers (Prusament PETG ...'s 47MPa / SF 2.5, a design choice:
        the record names each term's source)`; a metal's `100MPa (steel's typical yield 250MPa / SF 2.5, ...)`."""
        sf = f"SF {self.sf.value:g}{', a design choice' if 'design choice' in cite(self.sf.source) else ''}"
        source = getattr(self.strength, "source", None)
        if self.metal:
            # (carry-over 13): an extrusion's effective-density key is EN AW-6063 T5, and Hydro's value is
            # the maker's, not typical
            who = "EN AW-6063 T5" if self.metal.startswith(EXTRUSION_PREFIX) else self.metal
            typical = "typical " if source is None or getattr(source, "kind", None) == "typical" else ""
            if self.melted:
                return (f"0MPa ({who}'s {typical}yield {self.strength.value:g}MPa holds to {self.gone}, "
                        f"{cite(self.k_temp.source)}: hotter, aicad has no strength for it)")
            return (f"{self.value.value:.3g}MPa ({who}'s {typical}yield {self.strength.value:g}MPa / {sf}"
                    f"{': ' + cite(source) if source is not None else ''})")
        where = "along" if self.along else "across"
        of = f"{source.title}'s " if source is not None else ""
        heat = f" x k_temp {self.k_temp.value:.2g}" if self.k_temp.value != 1.0 else ""
        if self.melted:
            return (f"0MPa {where} the layers ({of}{self.strength.value:g}MPa, all of it lost by {self.gone})")
        return (f"{self.value.value:.3g}MPa {where} the layers ({of}{self.strength.value:g}MPa{heat} / {sf}: the record "
                f"names each term's source)")


def safety(kind: str, profile=None) -> Factor:
    """The safety factor for a `kind` of load: `[fdm] safety` when the project sets it, else 2.5 short, 4 sustained
    (design choices)."""
    if kind not in KINDS:
        from aicad.errors import AicadError

        raise AicadError(f"a safety factor is for a 'short' or a 'sustained' load, got {kind!r}", code="bad-load")
    from aicad.process import house_printer, printer_settings

    given = printer_settings(profile).safety if profile is not None and house_printer() is not None else None
    if given is not None:
        value = given[0 if kind == "short" else 1]
        return Factor(value, Source("project.toml", "[fdm] safety", "typical", note="declared"))
    return SF_SHORT if kind == "short" else SF_SUSTAINED


def allowable(data, along: bool, kind: str, *, infill: float = 1.0, profile=None) -> Allowable:
    """The allowable stress of `data` (a `Printed` or a `Metal`, at its temperature) under a `kind` of load ("short"
    or "sustained"): a print's for a stress along (or across) its layers at `infill` (1.0: the walls carry the stress,
    the effective section has counted the infill); a metal's its yield over the safety factor."""
    sf = safety(kind, profile)
    metal = isinstance(data, Metal)
    if metal:
        k_orient = k_infill = Factor(1.0, FULL_INFILL)
    else:
        k_orient = _f(1.0, PROPOSAL) if along else (data.k_across if data.k_across.value <= data.z_ratio.value else
                                                    data.z_ratio)
        k_infill = infill_strength(infill)
    value = data.tensile * k_orient.value * k_infill.value * data.k_temp.value / sf.value
    return Allowable(value, data.tensile, k_orient, k_infill, data.k_temp, sf, along or metal,
                     data.name if metal else "", data.heat.gone)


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
PLATE_RATIO = 5.0  # a section 5x as wide as its depth, or wider, is a plate (assumed)


def is_plate(width: float, depth: float) -> bool:
    """Whether a section is a plate's (`PLATE_RATIO`). A 50 x 10mm one is, whichever way its measured sides round."""
    return depth > 0 and width >= PLATE_RATIO * depth * (1 - 1e-6)


KT_HOLE = _f(3.0, PILKEY_HOLE)  # a small hole's, the most one can be


def hole_kt(d: float, width: float, t: float) -> tuple[float, float]:
    """`(Kt pulled along, Kt bent out of its plane)` at the edge of a hole `d` wide through a strip `width` wide and
    `t` thick, on the net section (`PILKEY_HOLE`)."""
    r, deep = min(d / width, 1.0), d / t
    pulled = 3.0 - 3.14 * r + 3.667 * r ** 2 - 1.527 * r ** 3
    sheet = 3.0 if deep < 1 else 1.793 + 0.131 / deep + 2.052 / deep ** 2 - 1.019 / deep ** 3
    r = min(r, 0.3)
    return pulled, min(sheet * (1 - 1.04 * r + 1.22 * r ** 2), pulled)
STEP_RATIO = 1.5  # a section changing more than 1.5x between stations: a step, an unrecognised notch (assumed)
K_FIXED_FREE = _f(2.1, MECHANICALC)
K_PINNED = _f(1.0, MECHANICALC)


def strut_load(e: float, i_min: float, area: float, length: float, k: float, s_y: float) -> float:
    """The axial load a strut buckles at (N; MPa, mm⁴, mm², mm): Euler's π²EI/(KL)² at a slenderness KL/r at or over
    the transition π√(2E/S_y), Johnson's A·(S_y − (S_y·KL/r)²/(4π²E)) below it (MechaniCalc). The research's 324mm,
    8mm steel X rod pinned at both ends: 3.78kN."""
    if s_y <= 0:  # heat left it no strength
        return 0.0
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
