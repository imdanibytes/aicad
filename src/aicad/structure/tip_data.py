"""R2 (spec §4 "What it reports"): the tip check's reference figures, each with its source: the accuracy evidence
printed beside every band (not multiplied into it), the reference stiffness classes, the first mode's flag, the
guides' play, and each kind of term's fix and test (what a straddle's deciding term suggests). Pure."""
from aicad.cards._core import Source

REPORT = "docs/superpowers/research/reports/Router stiffness and machining rules.md"
ROSJORDET = Source("Røsjordet & Hovland, MIC 40(1) (2019) 11-25", "an untuned lumped model 11% off with its load "
                   "case matched, about 2x too soft when not", "public",
                   url="https://www.mic-journal.no/PDF/2019/MIC-2019-1-2.pdf")
LIAMN = Source("LiamN on the Carbide 3D forum", "a Shapeoko XXL X-beam: 0.027mm calculated, about 0.05mm measured at 50N",
               "typical", url="https://community.carbide3d.com/t/backlash-deflection-and-vibration/28669",
               note="one hobby check, against a 0.03mm noise floor")
LASPAS = Source("Laspas, KTH thesis 2023 (citing Ito)", "joints carry up to 65-70% of a machine tool's compliance",
                "public", url="https://www.diva-portal.org/smash/get/diva2:1813084/FULLTEXT01.pdf")
MAJDA = Source("Majda et al., euspen 2026", "2 N/µm for long-overhang machines, 30 N/µm for stiff machine tools",
               "public", url="https://www.euspen.eu/knowledge-base/ICE26207.pdf")
KIRSANOV = Source("Kirsanov et al. (spbstu)", "Rayleigh's quotient on the static shape: an upper bound on the first "
                  "mode", "public", url="https://engstroy.spbstu.ru/article/2022.111.14/")
HIWIN_PLAY = Source("Hiwin MGN/MGW catalogue H-MG22, Table 3.75", "MGN ZF 4-10µm clearance; Z0 0-3µm, reduced play to "
                    "very light preload; Z1 light preload", "maker",
                    url="https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf")

ACCURACY = ("uncalibrated: lumped models like this have been 11% to 2x off measured (Røsjordet & Hovland); one hobby "
            "check came in 1.9x too stiff (LiamN); joints carry up to 65-70% of a machine tool's compliance (Laspas), "
            "so their bands carry most of it")
# R2 fix H1 (the final review's m7): the hobby range is the R2 research's own survey ("every hobby router measured so
# far sits at 0.03-2.5 N/µm", REPORT), not Majda et al.'s, who give the two classes
CLASSES = ("2 N/µm long-overhang machines, 30 stiff machine tools (Majda et al.); hobby routers measured so far 0.03 "
           "to 2.5 (the R2 research's own survey)")
FIRST_MODE_FLAG = 30.0  # Hz: the research's flag (spec §4)
# R3 spec §5: `tip_ok(measured=)`'s joint factor outside this is "the model misses a term" (calibration-out-of-range;
# the research puts 60 to 70% of a machine's compliance in its joints, so a dial scales them, and only them)
CALIBRATION = (0.3, 3.0)
# R3 spec §3: what the first mode's model leaves out, each of which would lower it (`low-first-mode`'s words)
MODE_OMITS = ("the compliances the report omits, its feet's own give (it is held rigid at its feet: compliant feet add "
              "a whole-machine bounce this does not read), the work's ride on its own stage (the work held rigid) and "
              "each part's give between its nodes (its mass carried rigidly from them)")
GUIDE_PLAY = {"Z0": 0.003, "unbranded": 0.010, "ZF": 0.010}  # mm: the class's largest clearance (HIWIN_PLAY)

# (fix, test) by what a term is
FIXES = {
    # the general words (`aicad help stiffness`); a check's own line reads the cutter fitted and its cut (`cutter_fix`,
    # R2 fix H1, the final review's I3: this line offered the router the cutter it carries, and a feed and a collet
    # that raise or leave a one-flute cutter's peak)
    "cutter": ("a shorter stickout (a shorter catalogue cutter of its diameter where there is one, else a stub of your "
               "own, EndMillSpec(...)), or a larger diameter; at its cut's peak, on two flutes or more cutting on one "
               "effective tooth, a feed a tooth of at least twice the runout or a lower-runout collet (every flute "
               "cutting: a lower peak; cutting_force(..., runout=)); on one flute a higher feed only raises the peak "
               "and the runout leaves it",
               "a dial at the tip"),
    "nose": ("a stiffer spindle", "a dial at the nut under a known side load"),
    "bounded": ("stiffen it: a gusset, a brace, or a face-to-face joint the model reads", "a dial across the joint"),
    "joint": ("state its torque, screw_fits(..., torque=): closed below decompression it is rigid",
              "a dial across the joint"),
    # R3 (spec §1, plan Task 4): a plate superelement's band is how its patches grip, so its fixes are its own
    # thickness, more screws (a group of three or more off one line grips it at its screws), or its patches nearer
    # the load (the span between them is what bends); a part that falls back to R2's band takes the same
    "plate": ("a thicker plate, held at more screws (three or more off one line grip it at their screws), or screwed "
              "nearer the load", "a dial on the plate under a known load"),
    "torsion": ("twin beams, or a closed section", "a dial at the tool under a known side load"),
    "guide": ("a stiffer preload class, a second rail, or blocks farther apart", "a dial at the carriage"),
    "drive": ("fixed–fixed supports, or a stiffer coupler", "a dial at the plate along the screw"),
    "bracket": ("a second bracket, a joining plate, or a brace", "a dial at the corner"),
    "member": ("a deeper section", "a dial on the part"),
}


def cutter_fix(name: str, d: float, out: float, flutes: int, shorter: list, teeth: int | None,
               runout: float | None) -> str:
    """A cutter term's fix read from the cutter fitted (R2 fix H1, the final review's I3): `name`, its diameter `d`
    and stickout `out` (mm), its `flutes`; `shorter` the catalogue cutters of its diameter its collet holds that
    stand out less, `(name, stickout mm)`, shortest first; `teeth` its cut's effective teeth and `runout` (mm), None
    with no cut. Only what lowers the term: a shorter cutter where the catalogue has one (else a stub of your own), a
    larger diameter, and at the cut's peak a feed or a collet only on two flutes or more cutting on one effective
    tooth (on one flute a higher feed raises the peak and the runout leaves it; with every flute cutting a higher
    feed only raises it)."""
    if shorter:
        best, at = shorter[0]
        words = f"a shorter stickout: a shorter catalogue cutter of its Ø{d:g} ({best}, {at:.3g}mm out of its collet " \
                f"against the {name}'s {out:.3g})"
    else:
        words = (f"a shorter stickout: no catalogue cutter of its Ø{d:g} stands out less than the {name} ({out:.3g}mm), "
                 f"so a stub of your own (EndMillSpec(..., oal=))")
    words += ", or a larger diameter"
    if teeth is None or runout is None:
        return words
    if flutes == 1:
        return words + " (one flute: a higher feed only raises its peak, and the runout leaves it)"
    if teeth == 1:
        return (words + f"; at its cut's peak, a feed a tooth of at least {2 * runout:g}mm (twice its {runout:g}mm "
                f"runout: every flute cutting, a lower peak) or a collet of less runout, under half the feed a tooth "
                f"(cutting_force(..., runout=))")
    return words + " (every flute cuts already: a higher feed only raises its peak)"
