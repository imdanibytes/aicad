"""The intake valve: a 30mm head on a 5.5mm stem, X45CrSi9-3 (EN 10090, a martensitic valve steel), hardened at the
tip and the seat face. Eight per engine."""
from model.dims import INTAKE_HEAD_D
from model.valvetrain.dims import STEM_FIT, THROAT, valve_length
from model.valvetrain.valve import Valve


class IntakeValve(Valve):
    material = "steel_x45crsi9_3"
    head_d = INTAKE_HEAD_D
    throat = THROAT["intake"]
    length = round(valve_length(1), 3)
    stem_fit = STEM_FIT["intake"]

    @property
    def designation(self) -> str:
        return f"intake valve, head {self.head_d:g}mm, stem 5.5{self.stem_fit}, {self.length:g}mm, X45CrSi9-3"
