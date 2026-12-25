"""How the pieces that form a part draw off it: a casting's cope and drag, a mould's halves, segments, slides and lifters,
a forging's dies. Each face sample (3 x 3, and on a flat face one under each other face that hangs over it, `_overhung`; a
curved face's draft on a grid as fine as it turns, `_low`) is read against the piece that forms it there (`readings`):

- a face `Part.mould_slide()` or `Part.mould_lifter()` names: that action's way out (`actions_test`; a casting's loose piece
  is a slide);
- a two-plate mould with a parting surface (`Mould.two_plate(parting=...)`): the half its place says (`_placed`): a
  sample a nudge off its face above the surface is the half drawn along the pull's, below it the other's, unless the
  part shades it from that half (a ray from it along that half's way out meets another face of the part: the inside
  of a shell open below the surface, the other half's core reaching up into it); one both ways shade is neither's (an
  undercut); one within `ON` of the surface reads by its facing, as below;
- else (`Mould.piece`) a two-plate mould's half it faces, a segmented mould's tread segment beyond the split radius
  (out along the segment's centre line) or its side plate inside it."""
import functools
import math

import numpy as np
from OCP.TopAbs import TopAbs_IN
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt
from scipy import ndimage

from aicad.core.part_joints import allow_covers
from aicad.kernel import surfaces
from aicad.kernel.faces import FaceKey, on_face
from aicad.kernel.triangulate import face_triangles

LEANS = 0.5  # deg
BACK = -math.sin(math.radians(LEANS))  # a sample leaning back past this from its piece's way out is not drawn by it
ON = 0.05  # mm: a sample this near the parting surface is on the parting line: read by its facing
OWN = 2.0  # mm: a ray's meeting with its own curved face this near its start grazes it (a drafted wall), not a shade
LEAN = 0.5  # sin 30deg
STANDS, SPREADS = 0.25, 0.05  # of a curved face's height along its piece's way out, and of its area (`_low`)
OFF = 1.0  # mm: how far off a face the shade rays start (less where the part lies nearer)
SKIM = 0.05  # mm: what stands this far off a face can shade it
BESIDE = 1.0  # mm: how far under a thing that stands on a face the face is asked
SIDE = 1e-3  # the sine of the lean under which a face runs along its way out: only what stands on it shades it
TRIES = 3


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


def _seen(tris, d) -> tuple:
    """`(axes, low, high)`: two axes across the way `d`, and each triangle's box along them: what can hang over what."""
    axes = np.linalg.svd(np.array([d], float))[2][1:]
    flat = tris @ axes.T
    return axes, flat.min(axis=1), flat.max(axis=1)


def _overhung(tris, owner, seen, f, d) -> list:
    """Points of the flat face `f` under the other faces that hang over it along the way out `d`, up to `TRIES` a face (a lug on
    a wall that leans; #344). `tris` are the body's triangles, `owner` the index of each one's face, rising, `seen` their boxes
    along `d` (`_seen`): of those over `f`, the ones off it, and where the others come down to it, are laid back onto it."""
    lean = float(f.n @ d)
    if lean < BACK or not len(tris):
        return []  # it leans back from `d` all over, as its own samples say
    corners = tris[slice(*np.searchsorted(owner, (f.index, f.index + 1)))].reshape(-1, 3)
    if not len(corners):
        return []
    axes, low, high = seen
    flat, reach = corners @ axes.T, 2 * SKIM + BESIDE
    over = np.all((low < flat.max(axis=0) + reach) & (high > flat.min(axis=0) - reach), axis=1)
    tris, owner = tris[over], owner[over]
    lift = tris @ f.n - f.offset - SKIM
    near = (lift.max(axis=1) > 0) & (owner != f.index)
    tris, lift, owner = tris[near], lift[near], owner[near]
    off = (lift.min(axis=1) > 0) & (lean > SIDE)
    marks = [tris[off].mean(axis=1)]
    marks[0] -= (marks[0] @ f.n - f.offset)[:, None] / max(lean, SIDE) * d
    whose = [owner[off]]
    for i in range(3):  # a triangle that comes down through the skim: the middle of where it does
        turned = np.roll(np.arange(3), -i)
        (a, b, c), above = lift[:, turned].T, lift > 0
        alone = np.all(above[:, turned] == [[True, False, False]], axis=1) | np.all(above[:, turned] == [[False, True, True]], axis=1)
        one, two, three = (tris[alone, k] for k in turned)
        a, b, c = a[alone, None], b[alone, None], c[alone, None]
        marks.append(one + (a / (a - b) * (two - one) + a / (a - c) * (three - one)) / 2 - BESIDE * d)
        whose.append(owner[alone])
    points, whose = np.concatenate(marks), np.concatenate(whose)
    points -= (points @ f.n - f.offset)[:, None] * f.n
    within = np.all((points > corners.min(axis=0) - SKIM) & (points < corners.max(axis=0) + SKIM), axis=1)
    out = []
    for w in np.unique(whose[within]):
        found = points[within & (whose == w)]
        out += [p for p in found[:: math.ceil(len(found) / TRIES)] if on_face(f.face, p)]
    return out


def readings(body, faces, mould, brep, least: float, way_of=None) -> dict:
    """`{face index: (draft, point, blocked, piece)}`: each face's least draft (deg) where it is under `least`, else
    None, with the point it is at; whether some sample cannot be drawn (leans back from every piece it may be, or its
    rays meet the part); and the piece named there. `way_of(face)` gives a face's own `(way, piece)` (a slide's, a
    lifter's) or None. A curved face's draft is read all over it (`_low`), whatever its samples of the rest fall on."""
    @functools.cache
    def meshed() -> tuple:
        """The body's triangles and whose each is; none where OCCT can't mesh it, which leaves a face its own samples."""
        found = face_triangles([f.face for f in body.faces]) or [np.zeros((0, 3, 3))]
        return np.concatenate(found), np.repeat([f.index for f in body.faces][:len(found)], [len(t) for t in found])

    @functools.cache
    def seen(d) -> tuple:
        return _seen(meshed()[0], d)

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

        def formed(p, n) -> tuple:
            """`(ways, piece, forced, placed)` at the point `p` facing `n`: `forced`, no way is clear; `placed`, the
            way found is known clear."""
            if own is not None:
                return (own[0],), own[1], False, not own[2]  # a lifter's: its draft only
            placed = _placed(body, f, p, n, mould, acted) if parted else None
            if placed is not None:
                return *placed, True
            return *mould.piece(tuple(float(c) for c in p), tuple(float(c) for c in n)), False, False

        def draft_of(n, ways) -> float:
            return max(math.degrees(math.asin(max(-1.0, min(1.0, float(n @ np.array(d, float)))))) for d in ways)

        def suspect(p, n) -> bool:
            """Whether the draft here can be under `least` at all: beside a parting surface, a point with its draft to
            the half on its side needs no ray to say which piece forms it."""
            if own is not None or not parted:
                return True
            h, top = mould.parting_height(p)
            pull = np.array(mould.pull, float)
            return draft_of(n, (pull if h > top else -pull,)) < least

        worst, blocked, name, outs = None, None, None, set()

        def ask(p, n) -> None:
            nonlocal worst, blocked, name
            ways, piece, forced, placed = formed(p, n)
            outs.update(ways)
            draft = draft_of(n, ways)
            clear = not forced and any(float(n @ np.array(d, float)) >= BACK and (
                placed or body.leaves(p, np.array(d, float), n, grazing=False)) for d in ways)
            if not clear and blocked is None:
                blocked = tuple(map(float, p))
            if worst is None or draft < worst[0]:
                worst, name = (draft, tuple(map(float, p))), piece

        for p, n in brep.samples(f.face):
            ask(p, n)
        if f.kind == "plane" and blocked is None and (own is None or own[2]):
            for d in sorted(outs):
                for p in _overhung(*meshed(), seen(d), f, np.array(d, float)):
                    ask(p, f.n)
                    if blocked is not None:
                        break
        if worst is None:
            continue
        if f.kind != "plane":
            worst = _low(f.face, lambda p, n: formed(p, n)[:2] if suspect(p, n) else None, draft_of, least)
            if worst is not None:
                *worst, name = worst
                blocked = blocked or (worst[1] if worst[0] < -LEANS else None)
        out[f.index] = (*(worst if worst is not None and worst[0] < least else (None, None)), blocked, name)
    return out


def _low(face, formed, draft_of, least: float) -> tuple | None:
    """`(draft, point, piece)` where a curved face's draft is least, over its patches under `least` that stand at least
    `STANDS` of the face's own height along the way out, together at least `SPREADS` of its area; None when it has none.
    A round face passes through no draft at its silhouette (a ball at its parting line, a cylinder across the pull) on
    a band that is not tall, and a fillet in a sliver beside the wall it runs out on: neither drags. A lobe or a wall
    that stands straight does so over its height."""
    points, normals, inside = surfaces.turning_samples(face)
    area = np.linalg.norm(np.cross(np.gradient(points, axis=0), np.gradient(points, axis=1)), axis=2) * inside
    drafts, pieces, ways = np.full(inside.shape, np.inf), {}, {}
    for at in zip(*np.nonzero(inside)):
        found = formed(points[at], normals[at])
        if found is not None:
            drafts[at], ways[at], pieces[at] = draft_of(normals[at], found[0]), found[0][0], found[1]
    patches, count = ndimage.label(drafts < least, np.ones((3, 3)))
    tall, spread = [], 0.0
    for i in range(1, count + 1):
        patch = patches == i
        at = min(zip(*np.nonzero(patch)), key=lambda k: drafts[k])
        way = np.array(ways[at], float)
        if np.ptp(points[patch] @ way) >= STANDS * np.ptp(points[inside] @ way):
            tall.append(at)
            spread += area[patch].sum()
    if not tall or spread < SPREADS * area.sum():
        return None
    at = min(tall, key=lambda k: drafts[k])
    return float(drafts[at]), tuple(map(float, points[at])), pieces[at]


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
