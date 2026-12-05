"""The ignition: four spark plugs in the head's wells (each on its crushed gasket on the well's seat, its thread in
the head's), four pencil coils down the wells over them, each bolted by its ear into the cam cover's boss (M6 x 20).
In the engine's axes. The plugs' reach, electrodes and threads, and the coils' bolts in the cover, are checked in the
engine's checks (`model/sparks.py`), where the head and the cover are."""
from aicad import Assembly, mm
from aicad.parts import Screw
from model.dims import CYL_X
from model.ignition.coil import Coil
from model.ignition.dims import COIL_BOLT, EAR_T, EAR_Y, seat_z, terminal_z
from model.ignition.spark_plug import SparkPlug
from model.top.dims import COVER_TOP


class Ignition(Assembly):
    def build(self):
        self.plugs = [SparkPlug().at(x * mm, 0 * mm, seat_z() * mm) for x in CYL_X]
        self.coils = [Coil().at(x * mm, 0 * mm, terminal_z() * mm) for x in CYL_X]
        self.coil_bolts = [Screw("ISO 4017 M6", length=COIL_BOLT * mm).at(x * mm, EAR_Y * mm,
                                                                           (COVER_TOP + EAR_T) * mm, axis="-z")
                           for x in CYL_X]
        for i, coil in enumerate(self.coils):
            self.port(f"coils[{i}]", coil)  # the engine's checks reach each coil's bolt hole (its screw_fits)
