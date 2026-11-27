"""The portafilter: the body locked under the group, the basket in its bore and the handle on its spigot (toward -y)."""
from aicad import Assembly, mm

from model.dims import GROUP_X, GROUP_Y, GROUP_Z
from model.portafilter.basket import Basket
from model.portafilter.dims import BODY_D, SPIGOT_Z
from model.portafilter.handle import Handle
from model.portafilter.portafilter_body import PortafilterBody


class Portafilter(Assembly):
    def build(self):
        self.portafilter_body = PortafilterBody().at(GROUP_X * mm, GROUP_Y * mm, GROUP_Z * mm)
        self.basket = Basket().at(GROUP_X * mm, GROUP_Y * mm, GROUP_Z * mm)
        self.handle = Handle().at(GROUP_X * mm, (GROUP_Y - BODY_D / 2) * mm,
                                  (GROUP_Z + SPIGOT_Z) * mm, axis="-y")
        self.port("tip", self.handle.tip)
        self.port("spout_bottom", self.portafilter_body.spout_bottom)
