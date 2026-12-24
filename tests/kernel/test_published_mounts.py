"""A mounted part of a made-up kit (`aicad.mounting`): a magnet that beds in a pocket of whatever it sits on. The build,
the cut it registers and the readers of its hole know it by its `Mounting` alone, never by a clip's class or trait."""
import math
from dataclasses import dataclass

import pytest
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

from aicad import Assembly, Box, Cylinder, Part, build, mm
from aicad.core.boolean import MountCut
from aicad.errors import AicadError
from aicad.kernel.frames import Frame
from aicad.kernel.mounted_body import MountedBody, mounted, mounted_on
from aicad.mounting import Mounting

DEEP = 2.0


class MagnetMount(MountedBody):
    def frame(self):
        return Frame((0.0, 0.0, 10.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))

    def solid(self):
        return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, -DEEP), gp_Dir(0, 0, 1)), 3.0, DEEP + 1).Shape()

    def key(self):
        return f"magnet:{DEEP!r}"


@dataclass(frozen=True, eq=False)
class MagnetFrame:
    mounted: Part
    at: object = None
    _aicad_mount_frame = True


class Magnet(Part):
    process = "none"
    mounting = Mounting(f"{__name__}:MagnetMount")

    def __init__(self, host):
        super().__init__()
        self.__dict__["host"] = host
        self.on(MagnetFrame(self))

    def build(self):
        self.body = Cylinder(6 * mm, 2 * mm)


class Block(Part):
    process = "cnc"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)


class Held(Assembly):
    def build(self):
        self.block = Block()
        self.magnet = Magnet(self.block)
        self.pocket = MountCut(self.block, by=self.magnet)


def test_a_made_up_mounted_part_is_placed_on_its_host_and_cuts_its_mount_there():
    built = build(Held()).built
    assert built.children["magnet"].placement.TranslationPart().Coord() == pytest.approx((0.0, 0.0, 10.0))
    volume = GProp_GProps()
    BRepGProp.VolumeProperties_s(built.children["block"].shape, volume)
    assert volume.Mass() == pytest.approx(1000 - math.pi * 3**2 * DEEP)
    mount = mounted(built, built.part.magnet)
    assert isinstance(mount, MagnetMount) and mount.hole() is None and mount.screws() == []
    assert [m.part for m in mounted_on(built, built.part.block)] == [built.part.magnet]
    assert mounted(built, built.part.block) is None


def test_a_mounting_names_its_kernel_side():
    with pytest.raises(AicadError, match="module:Class"):
        Mounting("magnets")
