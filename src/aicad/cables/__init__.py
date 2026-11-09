"""Cables, the clips that hold them and the sheaths they share, one domain in one package (the design audit's phase
4). The model: `cable` (`Cable`), `catalogue` (chain cables, leads, terminals), `path` (a cable's path arithmetic),
`rules` (the numbers `cables_ok` checks against), `ok` (`cables_ok` and its rules as declarations), `clips` (`Clip`),
`clip_catalogue` (bought clips and ties), `clip_rules` (a clip's mount and fit numbers), `sheaths` (`Sheath`) and
`crossing_path` (a crossing's hump). In `kernel`, what needs OpenCascade: `solve` (a cable solved and drawn),
`clip_bodies`, `sheath_bodies`, `crossings`, the rules measured (`measured`, `clip_measured`, `sheath_measured`,
`span_measured`, `clip_clear`, `clip_reach`), `shared` (what the cable and span rules both read) and `harness`
(`aicad export --format cables`).

The model modules are pure Python (never OCP or `aicad.kernel`); `aicad.cables.kernel` is the kernel side. The old
paths (`aicad.parts.cables`, `aicad.kernel.clip_checks`, ...) are the same modules, kept so existing imports work."""

# The cable model sits on the parts catalogue (drive factors, clips, sheaths, terminals), and `aicad.parts` re-exports
# the cable names: load the catalogue first, so either package can be imported first (the order they had as one).
import aicad.parts  # noqa: E402, F401
