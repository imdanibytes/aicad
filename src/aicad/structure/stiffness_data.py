"""The stiffness check's reference figures (`structure.stiffness_ok`, engine spec §2.6), each with its source: the
first mode's flag and what its model leaves out, the guides' play. A machine tool's own (its accuracy's evidence, its
reference classes, its dial's range, its tool's fixes) are the CNC kit's (`aicad.kits.cnc.tip_data`). Pure."""
from aicad.cards._core import Source

HIWIN_PLAY = Source("Hiwin MGN/MGW catalogue H-MG22, Table 3.75", "MGN ZF 4-10µm clearance; Z0 0-3µm, reduced play to "
                    "very light preload; Z1 light preload", "maker",
                    url="https://damencnc.com/userdata/file/3455-3_HIWIN_MGN_and_MGW_Product_Catalog_2023.pdf")

FIRST_MODE_FLAG = 30.0  # Hz: the research's flag (spec §4)
# R3 spec §3: what the first mode's model leaves out, each of which would lower it (`low-first-mode`'s words)
MODE_OMITS = ("the compliances the report omits, its feet's own give (it is held rigid at its feet: compliant feet add "
              "a whole-machine bounce this does not read), the work's ride on its own stage (the work held rigid) and "
              "each part's give between its nodes (its mass carried rigidly from them)")
GUIDE_PLAY = {"Z0": 0.003, "unbranded": 0.010, "ZF": 0.010}  # mm: the class's largest clearance (HIWIN_PLAY)
