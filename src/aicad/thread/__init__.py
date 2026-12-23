"""Threads (G2a spec §2): `from aicad import thread`, then `thread.metric("M10")` (ISO 68-1, ISO 262's coarse
pitch), `thread.trapezoidal("Tr10x2")`, `thread.pipe("G3/4")` (ISO 228-1), `thread.pipe("R3/4")` (ISO 7-1's sealing
taper; `"Rc3/4"`, `"Rp3/4"` its sockets), `thread.npt("3/4")` (ASME B1.20.1), `thread.nh("3/4")` (the garden
hose thread, ASME B1.20.7) or `thread.unified("1/4-20")` (ASME B1.1's UNC and UNF; `"3/4"` alone its UNF), a `ThreadSpec`; `Thread(t, length).on(face)`
an external thread,
`Holes(hole.tapped(t))` an internal one, `threads_mate(screw.thread, nut.tapped)` the proof that they mate;
`thread.nut_hex(t)` ISO 4032's nut (any size, `aicad.fastener`'s); `thread.clamp_force(t, torque=)` the power-screw equation's axial force and
`thread.clamp_checks(t, torque=, rated=, engaged=)` a clamping screw's force, root, thread shear and buckling
(`aicad.thread.power`), `thread.engaged(screw, nut, over=slide)` the engaged length it rates, read from the model.
`aicad help threads` (`threads_text()`, the MCP resource `aicad://reference/threads`) has
the rest. Pure Python: never imports OCP or
aicad.kernel."""
from aicad.thread.feature import Thread
from aicad.thread.help import threads_text
from aicad.thread.mate import engaged, threads_mate
from aicad.thread.power import clamp_checks, clamp_force, power_screw_force
from aicad.thread.spec import (FLOOR_D, ISO7, NH, NPT, RELIABLE_D, NutHex, ThreadError, ThreadForm,
                               ThreadSpec, UNF, mate_fault, metric, nh, npt, nut_hex, pipe, thread_of, trapezoidal, unified)

__all__ = ["FLOOR_D", "ISO7", "NH", "NPT", "NutHex", "RELIABLE_D", "Thread", "ThreadError",
           "ThreadForm", "ThreadSpec", "clamp_checks", "clamp_force", "engaged", "mate_fault", "metric", "nh", "npt", "nut_hex",
           "pipe", "power_screw_force", "thread_of", "threads_mate", "threads_text", "trapezoidal", "UNF", "unified"]
