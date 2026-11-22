"""The exhaust camshaft: eight lobes of the exhaust's lift curve (`EXHAUST_CURVE`: 8.3mm at the lobe, 102deg of cam
at 1.3mm), each pair phased by its cylinder's firing angle (1-3-4-2)."""
from aicad import mm
from aicad.kits import mech

from model.valvetrain.camshaft import EngineCamshaft
from model.valvetrain.dims import CAM_CORE_D, CAM_LENGTH, EXHAUST_CURVE, journals, lobes


class ExhaustCamshaft(EngineCamshaft):
    spec: mech.CamshaftSpec = mech.CamshaftSpec(lobes(EXHAUST_CURVE), d=CAM_CORE_D * mm, length=CAM_LENGTH * mm, journals=journals())

    @property
    def designation(self) -> str:
        return f"exhaust camshaft, {EXHAUST_CURVE}"
