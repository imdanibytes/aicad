"""The cast kit's processes (`process = "cast"`): each an `aicad.process.Process`, registered by the kit's
`Kit(processes=...)` (open core spec §4.3). Light: it imports `aicad.process` alone (never OCP, `aicad.kernel` or the
kit's heavier modules); its kernel modules are named as strings, read on first use."""
from aicad.process import Process

# sand cast, then machined where `Part.machined()` marks and where `Holes` drill (`aicad.kits.cast.kernel.cast_lints`)
CAST = Process("cast", "sand casting (machined where marked: machined(), and its holes drilled)", "cast",
               ("cast-draft", "cast-undercut", "cast-thin-wall", "cast-inside-corner", "cast-hole-tilt",
                "hole-edge"),
               lints_module="aicad.kits.cast.kernel.cast_lints", machined=True,
               fab_module="aicad.kits.cast.kernel.fab_cast",
               scopable=("cast-draft", "cast-undercut", "cast-thin-wall", "cast-inside-corner", "cast-hole-tilt",
                         "hole-edge"),
               blank="aicad.kits.cast.kernel.cast_lints:blank")

PROCESSES = (CAST,)  # the kit's `processes`, in this order
