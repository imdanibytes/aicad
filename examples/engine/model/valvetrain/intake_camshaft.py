"""The intake camshaft: eight lobes of the intake's lift curve (`INTAKE_CURVE`: 8.7mm at the lobe, 104deg of cam at
1.2mm), each pair phased by its cylinder's firing angle (1-3-4-2)."""
from aicad import mm
from aicad.kits import mech

from model.valvetrain.camshaft import EngineCamshaft
from model.valvetrain.dims import CAM_CORE_D, CAM_LENGTH, INTAKE_CURVE, journals, lobes


class IntakeCamshaft(EngineCamshaft):
    spec: mech.CamshaftSpec = mech.CamshaftSpec(lobes(INTAKE_CURVE), d=CAM_CORE_D * mm, length=CAM_LENGTH * mm, journals=journals())

    @property
    def designation(self) -> str:
        return f"intake camshaft, {INTAKE_CURVE}"
