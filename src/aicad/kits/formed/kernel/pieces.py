"""How the pieces that form a part draw off it: a casting's cope and drag, a mould's halves, segments, slides and lifters,
a forging's dies. Each face sample (3 x 3) is read against the piece that forms it there (`readings`):

- a face `Part.mould_slide()` or `Part.mould_lifter()` names: that action's way out (`actions_test`; a casting's loose piece
  is a slide);
- a two-plate mould with a parting surface (`Mould.two_plate(parting=...)`): the half its place says (`_placed`): a
  sample a nudge off its face above the surface is the half drawn along the pull's, below it the other's, unless the
  part shades it from that half (a ray from it along that half's way out meets another face of the part: the inside
  of a shell open below the surface, the other half's core reaching up into it); one both ways shade is neither's (an
  undercut); one within `ON` of the surface reads by its facing, as below;
- else (`Mould.piece`) a two-plate mould's half it faces, a segmented mould's tread segment beyond the split radius
  (out along the segment's centre line) or its side plate inside it."""
import math

import numpy as np
from OCP.TopAbs import TopAbs_IN
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt

from aicad.core.part_joints import allow_covers
from aicad.kernel.faces import FaceKey

BACK = -math.sin(math.radians(0.5))  # a sample leaning back past this from its piece's way out is not drawn by it
ON = 0.05  # mm: a sample this near the parting surface is on the parting line: read by its facing
OWN = 2.0  # mm: a ray's meeting with its own curved face this near its start grazes it (a drafted wall), not a shade
LEAN = 0.5  # sin 30deg
OFF = 1.0  # mm: how far off a face the shade rays start (less where the part lies nearer)


def shaded(body, rec, p, n, d):
    """The face (its `FaceKey`) that shades the mould's space just off the sample `p` (normal `n`) of the face `rec`
    from the piece drawn along `d`, or None: the first face a ray along `d` meets from a point `OFF` off the face
    (nearer where the part lies closer). A stretch of material the ray enters by the face itself is passed over when
    the face leans back from `d` by under 30deg there (`LEAN`) and is a plane (it shades its own sample only by
    leaning back over it, which its draft reads) or is met within `OWN` of the start (a curved face's lean)."""
    off = OFF
    q = p + off * n
    while off > 0.011 and body.inside(q) == TopAbs_IN:
        off /= 2
        q = p + off * n
    body.rays.Perform(gp_Lin(gp_Pnt(*map(float, q)), gp_Dir(*map(float, d))), 1e-7, 1e9)
    if not body.rays.IsDone() or body.rays.NbPnt() == 0:
        return None
    hits = sorted(((body.rays.WParameter(i), FaceKey(body.rays.Face(i))) for i in range(1, body.rays.NbPnt() + 1)),
                  key=lambda h: h[0])
    own = FaceKey(rec.face)
    i = 0
    while i < len(hits):
        w, key = hits[i]
        if key == own and float(n @ d) > -LEAN and (rec.kind == "plane" or w <= OWN):
            i += 2  # in by its own face and out again
            continue
        return key
    return None


def _placed(body, rec, p, n, mould, acted):
    """`(ways, piece, blocked)` of a sample of a two-plate mould with a parting surface (the module's docstring), or
    None for one on the parting line (read by its facing). A sample both halves are shaded from by a face a slide or
    lifter forms (`acted`: `{FaceKey: (way, piece)}`) is that action's: its steel fills the space between."""
    h, top = mould.parting_height(p)
    if abs(h - top) <= ON:
        return None
    pull = np.array(mould.pull, float)
    first, second = (pull, -pull) if h > top else (-pull, pull)
    name = {True: "the half drawn along the pull", False: "the half drawn against the pull"}
    a = shaded(body, rec, p, n, first)
    if a is None:
        return (tuple(first),), name[h > top], False
    b = shaded(body, rec, p, n, second)
    if b is None:
        return (tuple(second),), name[h <= top], False
    for key in (a, b):
        if key in acted:
            way, piece, clears = acted[key]
            d = np.array(way, float)
            return (tuple(way),), piece, clears and shaded(body, rec, p, n, d) is not None
    return (tuple(first),), f"{name[h > top]} (its place on the parting surface's side; the part shades it both ways)", True


def readings(body, faces, mould, brep, way_of=None) -> dict:
    """`{face index: (draft, blocked, piece)}`: each face's least draft (deg) over its samples to the piece that draws
    it there, whether some sample cannot be drawn (leans back from every piece it may be, or its rays meet the part),
    and the piece named at its worst sample. `way_of(face)` gives a face's own `(way, piece)` (a slide's, a lifter's)
    or None. A curved face drawn by both halves (or both side plates), a cylinder lying across the pull, parts at its
    silhouette: its draft is None there, as `cast-draft` reads none, so the reading does not hang on where its samples
    fall."""
    out = {}
    parted = mould.kind == "two_plate" and mould.parting is not None
    acted = {}
    if parted and way_of is not None:
        for f in body.faces:
            found = way_of(f.face)
            if found is not None:
                acted[FaceKey(f.face)] = found
    for f in faces:
        own = way_of(f.face) if way_of is not None else None
        least, blocked, name, sides = None, False, None, set()
        for p, n in brep.samples(f.face):
            forced = False
            placed = None
            if own is not None:
                ways, piece = (own[0],), own[1]
                if not own[2]:
                    placed = ((own[0],), own[1], False)  # a lifter's: its draft only
            elif parted and (placed := _placed(body, f, p, n, mould, acted)) is not None:
                ways, piece, forced = placed
            else:
                ways, piece = mould.piece(tuple(float(c) for c in p), tuple(float(c) for c in n))
            if own is None and len(ways) == 1 and piece.startswith(HALVES):
                sides.add("along" if piece.startswith(HALVES[::2]) else "against")
            best, drawn = None, False
            for d in ways:
                d = np.array(d, float)
                s = float(n @ d)
                draft = math.degrees(math.asin(max(-1.0, min(1.0, s))))
                if best is None or draft > best:
                    best = draft
                if placed is not None:
                    if s >= BACK and not forced:
                        drawn = True  # _placed found the way clear
                elif s >= BACK and body.leaves(p, d, n, grazing=False):
                    drawn = True
            if not drawn:
                blocked = True
            if least is None or best < least:
                least, name = best, piece
        if least is not None:
            if f.kind != "plane" and sides == {"along", "against"}:
                least = None
            out[f.index] = (least, blocked, name)
    return out


def actions_test(node, mould):
    """`face -> (way, piece, clears) | None`: the way out of the slide or lifter `node`'s part names the face for
    (`Part.slide`, `Part.lifter`), its name, and whether its way must clear the part (a slide's, drawn out of it;
    a lifter moves off the part only as far as its undercut is deep, so only its draft is read); the last one naming
    it wins."""
    from aicad.kits.formed.mould import lifter_way

    acts = node.part.actions
    table = node.local_body.table.faces
    if not acts:
        return lambda face: None

    def way(act):
        if act.kind == "slide":
            return act.way, f"the slide {act.name!r} drawn along {dir_text(act.way)}", True
        w = lifter_way(mould, act.toward, act.angle)
        return w, f"the lifter {act.name!r} (moving {dir_text(w)} off the part, at {act.angle:g}deg)", False

    def of(face):
        found = None
        for act in acts:
            if any(allow_covers(act.target, tag) for tag in table.get(FaceKey(face), ())):
                found = act
        return way(found) if found is not None else None

    return of


# the pieces a face's two sides are read between (a slide's or a pin's way, also "drawn along", is neither)
HALVES = ("the half drawn along the pull", "the half drawn against the pull", "the side plate drawn along the axis",
          "the side plate drawn against the axis")


def dir_text(v) -> str:
    from aicad.core.directions import direction_name

    return direction_name(tuple(float(c) for c in v))
