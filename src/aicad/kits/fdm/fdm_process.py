"""The fdm kit's processes (`process = "fdm"`, `process = "sls"`): each an `aicad.process.Process`, registered by the
kit's `Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` alone (never OCP, `aicad.kernel`
or the kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.process import Process

ORANGE = "#E8892B"  # decision 15: printed orange

FDM = Process("fdm", "FDM 3D printing (fused filament)", "fdm",
              ("thin-wall", "potential-overhang", "exceeds-build-volume", "hole-edge"),
              printed=True, plate=True, part_file="stl", colour=ORANGE,
              scopable=("thin-wall", "potential-overhang", "hole-edge"))

SLS = Process("sls", "powder-bed sintering (SLS, MJF, DMLS)", "sls", ("hole-edge",), printed=True, plate=True,
              part_file="stl", colour=ORANGE, scopable=("hole-edge",))

PROCESSES = (FDM, SLS,)  # the kit's `processes`, in this order
