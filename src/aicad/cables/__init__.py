"""Cables, one domain in one package (the design audit's phase 4): the model (`cable`: `Cable`; `catalogue`: chain
cables, leads and terminals; `path`: a cable's path arithmetic; `rules`: the numbers `cables_ok` checks against;
`ok`: `cables_ok` and its rules as declarations) and, in `kernel`, what needs OpenCascade (`solve`: a cable's
waypoints solved and its body drawn; `measured`: `cables_ok`'s rules measured; `shared`: what the cable and span rules
both read; `harness`: `aicad export --format cables`).

The model modules are pure Python (never OCP or `aicad.kernel`); `aicad.cables.kernel` is the kernel side. The old
paths (`aicad.cables.cable`, `aicad.cables.kernel.measured`, ...) are the same modules, kept so existing imports work."""

# The cable model sits on the parts catalogue (drive factors, clips, sheaths, terminals), and `aicad.parts` re-exports
# the cable names: load the catalogue first, so either package can be imported first (the order they had as one).
import aicad.parts  # noqa: E402, F401
