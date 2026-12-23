"""The forging lints, on each `forge` part's body as modelled (`local_body`, the part as machined): the faces it forges are
every face but those a later step takes to size (`aicad.steps`). The rules are `[forge]`'s, each typical, on its source in
`aicad.kits.forge.forge_rules`; the dies are two, drawn apart along the part's pull (`aicad.process.pull_direction_of`), parted
where its class's `mould = Mould.two_plate(pull, parting=...)` says, else wherever its up- and down-facing faces meet.

- `forge-draft`, `forge-undercut`, `forge-thin-wall`, `forge-inside-corner`, `forge-outside-corner` (warnings): the lints
  every formed process shares (`aicad.kits.formed.kernel.formed`).
- `forge-rib` (warning): a rib higher than `RIB_TALL` times its width: two forged faces that stand within `UPRIGHT` of the
  pull with metal between them, the lesser of their heights along it against the least width between them."""
import math

import numpy as np

from aicad.diagnostics import Diagnostic
from aicad.kits.formed.kernel.formed import Formed, Words, walls
from aicad.kernel import cnc_brep as brep
from aicad.kernel.common import findings_lint
from aicad.kernel.lint_common import unique_faces
from aicad.kits.forge.forge_process import CODES as CODES
from aicad.kits.forge.forge_rules import AICAD_DIES, FIA, RIB_TALL, SSG

UPRIGHT = math.sin(math.radians(20))  # a rib's side stands within this of the pull


def findings(node, profile) -> list[Diagnostic]:
    """Every forging finding on `node`'s body, made once per node and profile."""
    memo = node.__dict__.get("_forge_findings")
    if memo is not None and memo[0] is profile:
        return memo[1]
    found = _made(node, profile)
    node.__dict__["_forge_findings"] = (profile, found)
    return found


def _made(node, profile) -> list[Diagnostic]:
    formed = Formed(node, profile, "forge", "pair of closed dies")
    s = formed.settings
    draft, fillet, corner = (float(q.value) for q in (s.draft, s.fillet, s.corner))
    return [
        *formed.drawn(
            Words(f"{FIA.title}: 3deg to 7deg", f"Draft(faces, {max(draft, 3.0):g}*deg, neutral=...) from the parting line, or "
                                                f"self.machined(...) on those machined after forging"),
            Words(AICAD_DIES.title, "open it to the pull, move the parting line (mould = Mould.two_plate(pull, "
                                    "parting=...)), or machine it (self.machined(...))")),
        *formed.thin_walls(Words(f"{SSG.title}: 3 to 6mm", "thicken it, or allow('forge-thin-wall', on=..., reason=...) "
                                                           "with the forge's own figure")),
        *_ribs(formed),
        *formed.inside_corners(Words(f"{SSG.title}; {FIA.title}: 6mm at a 25mm rib: the metal laps there",
                                     f"Fillet({fillet:g}*mm, edges_between=(a, b)), or allow('forge-inside-corner', on=a, "
                                     f"with_=b, reason=...)")),
        *formed.outside_corners(Words(f"{FIA.title}: the die's corner cracks and does not fill",
                                      f"Fillet({corner:g}*mm, edges_of=...), or allow('forge-outside-corner', on=..., "
                                      f"reason=...)")),
    ]


def _ribs(formed: Formed) -> list[Diagnostic]:
    """`forge-rib` (the module's docstring)."""
    if formed.mould.kind != "two_plate":
        return []
    pull = np.array(formed.mould.pull, float)
    heights = {}
    for f in formed.shaped:
        if all(abs(float(n @ pull)) <= UPRIGHT for _, n in brep.samples(f.face)):
            lo, hi = brep._exact(f, pull)
            heights[f.index] = hi - lo
    sides = [f for f in formed.shaped if f.index in heights]
    found = []
    for t, fa, fb, mid in walls(formed.body, sides, set(heights), max(heights.values(), default=0.0) / RIB_TALL, brep):
        high = min(heights[fa.index], heights[fb.index])
        if high > RIB_TALL * t * (1 + 1e-6):
            found.append((formed.subject([fa.face, fb.face]), (high / t, high, t, fa, fb, mid)))
    out = []
    for group in formed.grouped(found):
        ratio, high, t, fa, fb, mid = max(group, key=lambda g: g[0])
        out.append(formed.diag("forge-rib",
                               f"{formed.text([fa.face, fb.face])}: a rib {high:.3g}mm high and {t:.3g}mm wide, {ratio:.3g} "
                               f"times its width, over {RIB_TALL:g} ({SSG.title}): the metal does not fill it; fix: make it "
                               f"wider or lower, or allow('forge-rib', on=..., reason=...) with the forge's own figure",
                               unique_faces(f for g in group for f in (g[3].face, g[4].face)),
                               measured=f"{ratio:.3g} x its width", expected=f"<= {RIB_TALL:g} x", location=mid))
    return out


def lint(code: str):
    """`kernel.lint.body_lints()`' entry for `code`: the part's findings of that code (`findings`, once per node)."""
    return findings_lint(findings, code)


def blank(node, frame, text: str, material: str, profile) -> str:
    """A forged part's BOM blank (`aicad.process.Process.blank`): its size in its shop frame, closed-die forged."""
    return text if frame is None else text + ", closed-die forged (forgings.md)"
