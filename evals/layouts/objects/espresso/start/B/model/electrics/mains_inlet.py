"""The mains inlet: a Schurter KD IEC C14 inlet with its 8A time-lag fuse, in the back panel; the machine's mains
source behind its fuse (the cord's plug carries the UK 13A fuse as well)."""
from aicad import V
from aicad.kits.devices import IecInlet

from model.dims import MAINS_V
from model.electrics.dims import FUSE


class MainsInlet(IecInlet):
    def __init__(self, **params):
        super().__init__("SCHURTER_KD", fuse=FUSE, mains=MAINS_V * V, **params)
