"""Threads (G2a spec §2): `from aicad import thread`, then `thread.metric("M10")` (ISO 68-1, ISO 262's coarse
pitch), `thread.trapezoidal("Tr10x2")` or `thread.pipe("G3/4")` (ISO 228-1), a `ThreadSpec`; `Thread(t, length).on(face)`
an external thread,
`Holes(hole.tapped(t))` an internal one, `threads_mate(screw.thread, nut.tapped)` the proof that they mate;
`thread.nut_hex(t)` ISO 4032's nut; `thread.clamp_force(t, torque=)` the power-screw equation's axial force and
`thread.clamp_checks(t, torque=, rated=, engaged=)` a clamping screw's force, root, thread shear and buckling
(`aicad.thread.power`). `aicad help threads` (`threads_text()`, the MCP resource `aicad://reference/threads`) has
the rest. Pure Python: never imports OCP or
aicad.kernel."""
from aicad.thread.feature import Thread
from aicad.thread.help import threads_text
from aicad.thread.mate import threads_mate
from aicad.thread.power import clamp_checks, clamp_force, power_screw_force
from aicad.thread.spec import (COARSE, FLOOR_D, NUTS, RELIABLE_D, NutHex, ThreadError, ThreadForm, ThreadSpec, metric,
                               nut_hex, pipe, thread_of, trapezoidal)

__all__ = ["COARSE", "FLOOR_D", "NUTS", "NutHex", "RELIABLE_D", "Thread", "ThreadError", "ThreadForm", "ThreadSpec",
           "clamp_checks", "clamp_force", "metric", "nut_hex", "pipe", "power_screw_force", "thread_of", "threads_mate",
           "threads_text", "trapezoidal"]
