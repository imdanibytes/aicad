"""The ignition: four spark plugs in the head's wells (each on its crushed gasket on the well's seat, its thread in
the head's), four pencil coils down the wells over them, each bolted by its ear into the cam cover's boss (M6 x 20).
In the engine's axes. The plugs' reach, electrodes and threads, and the coils' bolts in the cover, are checked in the
engine's checks (`model/sparks.py`), where the head and the cover are."""
from aicad import Assembly, mm
from aicad.parts import HexBolt
from model.dims import CYL_X
from model.ignition.coil import Coil
from model.ignition.dims import COIL_BOLT, EAR_T, EAR_Y, seat_z, terminal_z
from model.ignition.spark_plug import SparkPlug
from model.top.dims import COVER_TOP


class Ignition(Assembly):
    def build(self):
        self.plugs = [SparkPlug().at(x * mm, 0 * mm, seat_z() * mm) for x in CYL_X]
        self.coils = [Coil().at(x * mm, 0 * mm, terminal_z() * mm) for x in CYL_X]
        self.coil_bolts = [HexBolt("ISO 4017 M6", length=COIL_BOLT * mm).at(x * mm, EAR_Y * mm,
                                                                           (COVER_TOP + EAR_T) * mm, axis="-z")
                           for x in CYL_X]
        for i, coil in enumerate(self.coils):
            self.port(f"coils[{i}]", coil)  # the engine's checks reach each coil's bolt hole (its screw_fits)
        for plug in self.plugs:
            self.allow("parts-overlap", on=plug, reason="a plug's thread drawn at its major diameter in the head's "
                       "tapped hole (the tap drill's bore), its gasket drawn crushed: its engagement is checked in "
                       "model/sparks.py")
        for bolt in self.coil_bolts:
            self.allow("parts-overlap", on=bolt, reason="a bolt drawn at its major diameter in its tapped hole (the "
                       "tap drill's bore): its engagement is screw_fits'")
