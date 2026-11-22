"""A valve spring: the helix at its installed length (the valve shut), standing on the head's spring pocket's floor
along its own +z. Bought. It is drawn still: aicad's cam drive moves the follower train, and the spring's length with
it is read by the drive's checks (no float, coil bind), not drawn (GitHub #52)."""
from aicad import Length, mm
from aicad.kits import mech

from model.valvetrain.dims import SPRING, SPRING_INSTALLED


class ValveSpring(mech.CoilSpring):
    material = "steel"
    spec: mech.CompressionSpring = SPRING
    length: Length = SPRING_INSTALLED * mm

    @property
    def designation(self) -> str:
        s = SPRING
        return (f"valve spring, {s.d.value:g}mm wire, {s.D.value:g}mm mean, {s.active:g} active coils, free "
                f"{s.free.value:g}mm, ground ends")
