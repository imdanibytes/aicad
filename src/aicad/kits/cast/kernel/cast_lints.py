"""The casting lints, on each `cast` part's body as modelled (`local_body`, the part as machined): the faces it casts
are every face but those a later step takes to size (`aicad.steps`: `Part.machined()`'s and its drilled `Holes`), and
those are what the lints read.
The rules are `[cast]`'s (`aicad.profile`), each typical, on its source in `aicad.kits.cast.cast_rules`; the pull direction is
the part's own (`aicad.process.pull_direction_of`, `[cast] pull_direction` by default, +z).

- `cast-draft`, `cast-undercut`, `cast-thin-wall`, `cast-inside-corner` (warnings): the lints every formed process shares
  (`aicad.kits.formed.kernel.formed`), in a sand mould of two parts, the cope and the drag, drawn along the pull. A part's
  class may give its own (`mould = Mould.two_plate(pull, parting=...)`: a parting surface that steps), and
  `self.mould_slide(..., toward=)` names a loose piece. A sharp inside corner is a hot spot that shrinks and cracks.
- `cast-closed-pocket` (error), shared too: a pocket shut inside the part as cast, before its holes are drilled: its core has
  no print to stand on and its sand no way out.
- `cast-hole-tilt` (warning): a `Holes` feature whose holes run a little off the part's axes, more than 0.01deg and
  under 10deg: drilled through a drafted face, a hole takes the face's normal (the vise's nut, first drilled 1.5deg off
  its screw). A larger tilt is taken as meant; drill square through a `Datum.frame`.

- `cast-look` (info): what makes the casting read as boxes (`aicad.kits.cast.kernel.cast_look`).

Each finding is grouped by its subject (`aicad.kits.formed.kernel.formed`); a corner between two features is scoped by
`allow(code, on=self.<feature>, with_=self.<other>, reason=...)`."""
import math

import numpy as np

from aicad.kits.cast.kernel.cast_look import look
from aicad.kits.cast.cast_rules import AICAD_UNDERCUT, ENGINEERS_EDGE, fillet_citation, wall_citation
from aicad.kits.grown.grow import Grow
from aicad.diagnostics import INFO, WARNING, Diagnostic
from aicad.kernel.faces import FaceKey
from aicad.kernel.common import findings_lint
from aicad.kits.formed.kernel.formed import Formed, Words

CODES = ("cast-draft", "cast-undercut", "cast-closed-pocket", "cast-thin-wall", "cast-inside-corner", "cast-hole-tilt",
         "cast-look")
TILT = (0.01, 10.0)  # deg: a hole this far off the part's nearest axis was drilled along a drafted face's normal
LEVELS = {"warning": WARNING, "info": INFO}
GROWN_WALL = " (a grown body's: raise its Grow's min_member=, or a Grow.hole's wall=)"


def findings(node, profile) -> list[Diagnostic]:
    """Every casting finding on `node`'s body, made once per node and profile."""
    memo = node.__dict__.get("_cast_findings")
    if memo is not None and memo[0] is profile:
        return memo[1]
    found = _made(node, profile)
    node.__dict__["_cast_findings"] = (profile, found)
    return found


def _made(node, profile) -> list[Diagnostic]:
    from aicad.process import mechanical_of, project_materials

    formed = Formed(node, profile, "cast", "two-part sand mould")
    material, project = mechanical_of(node.part, profile)[0], project_materials(profile)
    table = node.local_body.table.faces
    draft, fillet = float(formed.settings.draft.value), float(formed.settings.fillet.value)

    def _grown(faces) -> bool:  # every face a Grow's: its corners are the Grow's to draw, not a Fillet's
        return bool(faces) and all(any(isinstance(t.feature, Grow) for t in table.get(FaceKey(f), ()))
                                   for f in faces)

    out = formed.drawn(
        Words(f"{ENGINEERS_EDGE.title}: 2deg standard, about 1deg the least",
              f"Draft(faces, {max(draft, 1.0):g}*deg, neutral=...) on the faces the mould forms, or self.machined(...) on "
              f"those machined after casting"),
        Words(AICAD_UNDERCUT.title,
              "open it to the pull direction, machine it (self.machined(...)), name the core that forms it "
              "(self.cored(..., core=\"sand core\")) or the loose piece (self.mould_slide(..., toward=..., name=\"loose "
              "piece\")), or give the part's own parting (mould = Mould.two_plate(pull, parting=...))"))
    out += formed.closed_pockets(Words(
        "a core inside it has no print to stand on, and its sand can't be shaken out",
        "open it: a core print through the outside (plugged after, if it must be shut), or a passage to the cavity beside "
        "it; a hole drilled into it later comes after the core has to be out"))
    out += formed.thin_walls(Words(
        wall_citation(material, project),
        lambda faces: f"thicken it{GROWN_WALL if _grown(faces) else ''}, or allow('cast-thin-wall', on=..., reason=...) "
                      f"with the foundry's own figure"))
    # cast-hole-tilt
    for feature, tilt in _tilted_holes(node):
        faces = [f.face for f in formed.body.faces
                 if f.hole and any(t.feature is feature for t in table.get(FaceKey(f.face), ()))]
        name = getattr(feature, "name", None) or "a Holes feature"
        out.append(formed.diag("cast-hole-tilt",
                               f"{formed.text(faces) if faces else name}: drilled {tilt:.3g}deg off the part's nearest "
                               f"axis: through a drafted face, a hole takes the face's normal; fix: drill it through a "
                               f"Datum.frame(at=..., normal=...) square to the axis, or allow('cast-hole-tilt', on=..., "
                               f"reason=...) where the tilt is meant",
                               faces, measured=f"{tilt:.3g}deg", expected=f"0deg or >= {TILT[1]:g}deg"))
    out += formed.inside_corners(Words(
        f"{fillet_citation(material, project)}: the metal shrinks and cracks there",
        lambda faces: f"a grown body draws its inside corners at its rules' inside radius: give the Grow round={fillet:g}*mm "
                      f"(or more), or allow('cast-inside-corner', on=..., with_=..., reason=...) naming the features "
                      f"that meet there" if _grown(faces) else
                      f"Fillet({fillet:g}*mm, edges_between=(a, b)), or allow('cast-inside-corner', on=a, with_=b, "
                      f"reason=...)"))
    return out + look(formed)


def _tilted_holes(node) -> list:
    """`[(feature, tilt_deg)]`: each `Holes` feature of `node`'s part whose most tilted hole runs `TILT` off the
    part's nearest axis."""
    from aicad.hole.kernel.hole_checks import hole_axes
    from aicad.steps import drilled_holes

    out = []
    for feature in drilled_holes(node.part):
        worst = 0.0
        for a in hole_axes(node, feature):
            d = np.array(a.direction, float)
            d = d / float(np.linalg.norm(d))
            worst = max(worst, math.degrees(math.acos(min(1.0, float(np.max(np.abs(d)))))))
        if TILT[0] < worst < TILT[1]:
            out.append((feature, worst))
    return out


def lint(code: str):
    """`kernel.lint.body_lints()`' entry for `code`: the part's findings of that code (`findings`, once per node)."""
    return findings_lint(findings, code)


def blank(node, frame, text: str, material: str, profile) -> str:
    """A cast part's BOM blank (`aicad.process.Process.blank`): its size in its shop frame, sand cast."""
    return text if frame is None else text + ", sand cast (castings.md)"
