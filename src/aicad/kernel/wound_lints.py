"""The winding lint, on each `wound` part's body as modelled (`local_body`): plies of fibre wound on a liner or a
mandrel turning about the part's winding axis (`aicad.process.turn_axis_of`: its class's `turn_axis`, else +z,
through its own origin), then cured (`aicad.kits.composite`).

- `wound-cut` (warning): the faces that are not surfaces of revolution about the axis (`turn_lints.turned`: a plane
  square to it, a cylinder, cone, sphere or torus on it, a revolved curve about it): a hole, a slot or a flat cut
  through the plies, which severs the fibres that carry the load. Grouped by feature, so
  `allow('wound-cut', on=self.<feature>, reason=...)` scopes it."""
import numpy as np

from aicad.diagnostics import WARNING, Diagnostic
from aicad.kernel.faces import faces_of
from aicad.kernel.turn_lints import _direction, turned

CODES = ("wound-cut",)


def findings(node, profile) -> list[Diagnostic]:
    """Every winding finding on `node`'s body, made once per node and profile."""
    memo = node.__dict__.get("_wound_findings")
    if memo is not None and memo[0] is profile:
        return memo[1]
    found = _made(node, profile)
    node.__dict__["_wound_findings"] = (profile, found)
    return found


def lint(code: str):
    """`BODY_LINTS`' entry for `code`: the part's findings of that code (`findings`, made once per node)."""
    def run(shape, part, names, sources, profile):
        node = getattr(sources, "node", None)
        if node is None:
            return []
        return [d for d in findings(node, profile) if d.code == code]

    return run


def _made(node, profile) -> list[Diagnostic]:
    from aicad.kernel.lint import _face_names, _face_sources
    from aicad.process import turn_axis_of

    part, shape = node.part, node.local_body.shape
    names, source = _face_names(node), _face_sources(node)
    axis = np.array(turn_axis_of(part, profile).value, float)
    axis = axis / float(np.linalg.norm(axis))
    groups: dict = {}
    for f in faces_of(shape):
        if not turned(f, axis, node):
            groups.setdefault(source.flags(f), []).append(f)
    out = []
    for faces in groups.values():
        text = " and ".join(dict.fromkeys(names(f) for f in faces))
        many = f" ({len(faces)} faces)" if len(faces) > 1 else ""
        out.append(Diagnostic(WARNING, "wound-cut", part.path,
                              f"{text}{many}: not a surface of revolution about the winding axis {_direction(axis)}: "
                              "a cut through the plies severs their fibres; wind the opening in (a boss the fibres "
                              "turn round), or allow('wound-cut', on=..., reason=...) naming what carries the cut "
                              "fibres' load",
                              source=source(*faces), flags=source.flags(*faces), measured="cut across the fibres",
                              expected="wound about the axis"))
    return out
