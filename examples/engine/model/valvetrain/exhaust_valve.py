"""The exhaust valve: a 26mm head on a 5.5mm stem, X53CrMnNiN21-9 (EN 10090, the austenitic "21-4N" valve steel, hot
strength at the exhaust's heat), its stem a looser class for the hotter guide. Eight per engine."""
from model.dims import EXHAUST_HEAD_D
from model.valvetrain.dims import STEM_FIT, THROAT, valve_length
from model.valvetrain.valve import Valve


class ExhaustValve(Valve):
    material = "steel_x53crmnnin21_9"
    head_d = EXHAUST_HEAD_D
    throat = THROAT["exhaust"]
    length = round(valve_length(-1), 3)
    stem_fit = STEM_FIT["exhaust"]

    @property
    def designation(self) -> str:
        return f"exhaust valve, head {self.head_d:g}mm, stem 5.5{self.stem_fit}, {self.length:g}mm, X53CrMnNiN21-9"
