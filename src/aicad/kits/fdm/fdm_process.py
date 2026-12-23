"""The fdm kit's processes (`process = "fdm"`, `process = "sls"`): each an `aicad.process.Process`, registered by the
kit's `Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` alone (never OCP, `aicad.kernel`
or the kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.process import HoleRules, Process, ThreadRules

ORANGE = "#E8892B"  # decision 15: printed orange

FDM = Process("fdm", "FDM 3D printing (fused filament)", "fdm",
              ("thin-wall", "potential-overhang", "exceeds-build-volume", "hole-edge"),
              printed=True, plate=True, part_file="stl", colour=ORANGE,
              scopable=("thin-wall", "potential-overhang", "hole-edge"),
              # a printed hole: [fits] hole on each segment, a teardrop across the print, a nut trap's bridged roof
              holes=HoleRules(allowance=True, teardrop=True, roof=True),
              # a printed thread: modelled, [fits] thread a side, M5 its floor
              threads=ThreadRules(modelled=True, printed=True),
              extruded=True, house_printer=True,
              # a project.toml with an [fdm] section and no [project] process is an fdm project (projects written
              # before processes existed keep their lints)
              default_when_given=True,
              grow="aicad.kits.fdm.fdm_grow:grow_rules")  # a grown print's rules

SLS = Process("sls", "powder-bed sintering (SLS, MJF, DMLS)", "sls", ("hole-edge",), printed=True, plate=True,
              part_file="stl", colour=ORANGE, scopable=("hole-edge",))

PROCESSES = (FDM, SLS,)  # the kit's `processes`, in this order
