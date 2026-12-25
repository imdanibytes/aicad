"""The battery, a bought 4-cell lithium polymer pack."""
from aicad import A, Box, Datum, Part, Power, V, g, mm
from aicad.kits import circuit
from model.power.leads import XT60

LONG, WIDE, HIGH = 139.0, 47.0, 37.0


class Battery(Part):
    """Tattu's 5200mAh 4S 35C with its XT60. Its frame: x along it, its lead at the back, its top at z 0."""

    process, material = "none", "pc_abs_pack"
    weighs = 429.8 * g
    designation = "Tattu 5200mAh 4S 35C lithium polymer battery, XT60"
    source = "readymaderc.com's listing: 139 x 47 x 37mm, 429.8g"

    def build(self):
        self.body = Box(LONG * mm, WIDE * mm, HIGH * mm).at(0 * mm, 0 * mm, -HIGH * mm)
        self.port("top", self.body.top)
        self.lead_at = Datum.frame(at=(-LONG / 2 * mm, 0 * mm, -14 * mm), normal="-x")
        self.port("lead", self.lead_at, hardware=XT60, power=Power.out(14.8 * V, 182 * A, source="its maker: 5.2Ah at 35C"))
        # 4.2V a cell full; about 3mΩ a cell in a pack this size (assumed: makers don't publish it), 1mΩ for its own leads and XT60
        self.cells = circuit.Supply(volts=16.8 * V, ohms=0.013, within=0.0)
