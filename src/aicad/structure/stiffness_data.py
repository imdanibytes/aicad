"""The stiffness check's reference figures (`structure.stiffness_ok`, engine spec §2.6), each with its source: the
evidence for its accuracy line, the first mode's flag, the dial calibration's range, the guides' play. A machine
tool's own (its reference classes, its tool's fixes) are the CNC kit's (`aicad.kits.cnc.tip_data`). Pure."""
from aicad.cards._core import Source

REPORT = "docs/superpowers/research/reports/Router stiffness and machining rules.md"
ROSJORDET = Source("Røsjordet & Hovland, MIC 40(1) (2019) 11-25", "an untuned lumped model 11% off with its load "
                   "case matched, about 2x too soft when not", "public",
                   url="https://www.mic-journal.no/PDF/2019/MIC-2019-1-2.pdf")
LASPAS = Source("Laspas, KTH thesis 2023 (citing Ito)", "joints carry up to 65-70% of a machine tool's compliance",
                "public", url="https://www.diva-portal.org/smash/get/diva2:1813084/FULLTEXT01.pdf")
MAJDA = Source("Majda et al., euspen 2026", "2 N/µm for long-overhang machines, 30 N/µm for stiff machine tools",
               "public", url="https://www.euspen.eu/knowledge-base/ICE26207.pdf")
KIRSANOV = Source("Kirsanov et al. (spbstu)", "Rayleigh's quotient on the static shape: an upper bound on the first "
                  "mode", "public", url="https://engstroy.spbstu.ru/article/2022.111.14/")
HIWIN_PLAY = Source("Hiwin MGN/MGW catalogue H-MG22, Table 3.75", "MGN ZF 4-10µm clearance; Z0 0-3µm, reduced play to "
                    "very light preload; Z1 light preload", "maker",
                    url="https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf")

FIRST_MODE_FLAG = 30.0  # Hz: the research's flag (spec §4)
# R3 spec §5: `tip_ok(measured=)`'s joint factor outside this is "the model misses a term" (calibration-out-of-range;
# the research puts 60 to 70% of a machine's compliance in its joints, so a dial scales them, and only them)
CALIBRATION = (0.3, 3.0)
# R3 spec §3: what the first mode's model leaves out, each of which would lower it (`low-first-mode`'s words)
MODE_OMITS = ("the compliances the report omits, its feet's own give (it is held rigid at its feet: compliant feet add "
              "a whole-machine bounce this does not read), the work's ride on its own stage (the work held rigid) and "
              "each part's give between its nodes (its mass carried rigidly from them)")
GUIDE_PLAY = {"Z0": 0.003, "unbranded": 0.010, "ZF": 0.010}  # mm: the class's largest clearance (HIWIN_PLAY)
