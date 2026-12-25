"""The composite kit's materials (the COPV, 2026-10-28): unidirectional plies of fibre in resin, and the metal of a
load-sharing liner with its fatigue curve. Pure Python: never imports OCP or aicad.kernel."""
from dataclasses import dataclass

from aicad.cards import Source
from aicad.errors import AicadError

TORAY = Source("Toray T700S data sheet (CFA-005)", "fibre: tensile strength 4900MPa, modulus 230GPa, density "
               "1.80g/cm³; composite (60% fibre, epoxy): 0deg tensile strength 2550MPa, modulus 135GPa", "maker",
               note="from memory (not fetched here); the composite's transverse figures (E2 8.5GPa, G12 4.5GPa, "
                    "nu12 0.3) are typical of a carbon/epoxy ply")
EGLASS = Source("an E-glass/epoxy ply, 55% fibre", "E1 40GPa, E2 9GPa, G12 4GPa, nu12 0.25, 0deg strength 1000MPa, "
                "density 1.95g/cm³", "typical", note="from memory: the handbooks' common figures")
PLY_ACROSS = Source("NTNU TMM4175, material properties", "carbon/epoxy (a), E-glass/epoxy and S-glass/epoxy at 55% fibre: "
                    "strength across the fibres 40MPa; expansion along and across them -0.5 and 30, 7.0 and 22, 4.0 and "
                    "20 x 1e-6/K", "typical", url="https://folk.ntnu.no/nilspv/TMM4175/material-properties.html",
                    note="partly estimated, the page says: values that show how the materials differ, not design data")
WOUND = Source("filament-wound vessels' realised fibre strength", "a wound vessel bursts at about 80% of its plies' "
               "coupon strength (the translation efficiency)", "typical",
               note="from memory: 75 to 90% in the COPV literature; 80% assumed")
AL6061 = Source("6061-T6 (ASM, MMPDS)", "E 68.9GPa, nu 0.33, Rp0.2 276MPa, Rm 310MPa, density 2.70g/cm³, expansion 23.6e-6/K", "typical",
                note="the handbook's minimum for drawn tube; a liner maker's own heat treatment may be higher")
TI6AL4V = Source("Ti-6Al-4V, annealed (ASM, MMPDS)", "E 113.8GPa, nu 0.342, Rp0.2 880MPa, Rm 950MPa, density "
                 "4.43g/cm³, expansion 8.6e-6/K", "typical", note="from memory: the handbook's annealed figures; a spacecraft COPV's liner")
TI6AL4V_SN = Source("Ti-6Al-4V fatigue (Basquin)", "sigma_a = 2030MPa (2N)^-0.104 at R = -1, mean stress by "
                    "Smith-Watson-Topper", "typical",
                    note="from memory: the strain-life tables' annealed Ti-6Al-4V constants (Boller and Seeger); "
                         "smooth metal")
AL6061_SN = Source("6061-T6 fatigue (Basquin)", "sigma_a = 383MPa (2N)^-0.053 at R = -1 (the stress-life part of its "
                   "strain-life curve), mean stress by Smith-Watson-Topper", "typical",
                   note="from memory: Boller and Seeger's 6061-T651 constants; smooth metal, so a liner's neck, "
                        "notched by its thread, lives shorter")


class CompositeError(AicadError):
    """A ply, a dome, a winding or a vessel refused at its line, with the fix (`bad-winding`)."""

    code = "bad-winding"


@dataclass(frozen=True)
class Lamina:
    """A unidirectional ply of fibre in resin: its stiffness along (`e1`) and across (`e2`) the fibres, in-plane shear
    `g12`, Poisson's `nu12` (MPa), its strength along the fibres `xt` (MPa, a coupon's), the share of it a wound
    vessel realises (`realised`), its density (g/cm³), the aicad material its parts are, and where it comes from; the
    stress across the fibres that cracks its resin (`yt`, MPa), and its expansion along (`a1`) and across (`a2`) them
    (1/K), which curing hot leaves in a wound wall."""

    name: str
    e1: float
    e2: float
    g12: float
    nu12: float
    xt: float
    density: float
    material: str
    source: Source
    yt: float
    a1: float
    a2: float
    realised: float = 0.8

    @property
    def strength(self) -> float:
        """The ply's strength along its fibres in a wound vessel (MPa): `xt` x `realised`."""
        return self.xt * self.realised

    @property
    def strain(self) -> float:
        """The fibre strain at which a wound ply breaks: `strength / e1`."""
        return self.strength / self.e1

    def q(self) -> tuple[float, float, float, float]:
        """The ply's reduced stiffness in its own axes (MPa): Q11, Q22, Q12, Q66."""
        nu21 = self.nu12 * self.e2 / self.e1
        d = 1 - self.nu12 * nu21
        return self.e1 / d, self.e2 / d, self.nu12 * self.e2 / d, self.g12


@dataclass(frozen=True)
class LinerMetal:
    """A load-sharing liner's metal: E, Poisson's ratio, 0.2% proof and tensile strength (MPa), its Basquin fatigue
    curve (sigma_a = `sf` (2N)^`b` at R = -1, MPa), and the aicad material its part is; its expansion `a` (1/K) and the
    `slope` of its stress against its strain once it yields (MPa; 0: it carries its yield and no more)."""

    name: str
    e: float
    nu: float
    yield_: float
    uts: float
    sf: float
    b: float
    material: str
    source: Source
    a: float
    slope: float = 0.0

    @property
    def plastic_slope(self) -> float:
        """The stress it gains per unit of plastic strain (MPa)."""
        return self.slope / (1 - self.slope / self.e)

    def life(self, smax: float, samp: float) -> float:
        """Cycles to crack initiation at a peak stress `smax` and an amplitude `samp` (MPa): Smith-Watson-Topper's
        equivalent amplitude sqrt(smax samp) on the Basquin curve; inf where it is 0 or less."""
        if smax <= 0 or samp <= 0:
            return float("inf")
        eq = (smax * samp) ** 0.5
        return 0.5 * (eq / self.sf) ** (1 / self.b)


T700_EPOXY = Lamina("T700S/epoxy", 135000.0, 8500.0, 4500.0, 0.3, 2550.0, 1.56, "carbon_epoxy", TORAY, 40.0,
                    -0.5e-6, 30e-6)
EGLASS_EPOXY = Lamina("E-glass/epoxy", 40000.0, 9000.0, 4000.0, 0.25, 1000.0, 1.95, "glass_epoxy", EGLASS,
                      40.0, 7e-6, 22e-6)
AL6061_T6 = LinerMetal("6061-T6", 68900.0, 0.33, 276.0, 310.0, 383.0, -0.053, "aluminium_6061", AL6061,
                       23.6e-6)
# the capsule (2026-10-30): a spacecraft COPV's thin titanium liner
TI6AL4V = LinerMetal("Ti-6Al-4V", 113800.0, 0.342, 880.0, 950.0, 2030.0, -0.104, "titanium_6al4v", Source(
    TI6AL4V.title, TI6AL4V.where + "; " + TI6AL4V_SN.where, "typical", note=TI6AL4V.note + "; " + TI6AL4V_SN.note),
                     8.6e-6)
