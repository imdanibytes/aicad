"""The thing a route makes: one part's body, or a weldment's several, read in one frame (the part's own, or the
assembly's). Each body keeps its own exact faces; the numbering of `faces` runs over all of them."""
from dataclasses import dataclass

import numpy as np
from OCP.gp import gp_Trsf

from aicad.core.features import Holes
from aicad.core.graph import FeatureInstance, Ref
from aicad.hole.kernel.hole_checks import hole_axes
from aicad.kernel.faces import FaceKey, bounds
from aicad.kernel.lint_common import _face_names
from aicad.kits.cast.kernel.cast_lints import machined_test
from aicad.kits.making.kernel.shapes import box_of, cast_blank, triangles
from aicad.kits.making.route import AsCast, SawnBlock
from aicad.process import process_of
from aicad.refs.faceset import resolve


@dataclass
class PieceBody:
    """One body of a piece: its built `node`, `turn` and `shift` from the node's own frame to the piece's, its `faces`
    and the number of the first."""

    node: object
    turn: np.ndarray
    shift: np.ndarray
    faces: list
    first: int

    def moved(self, points) -> np.ndarray:
        return np.asarray(points, float) @ self.turn.T + self.shift


def _placed(root, node) -> tuple:
    """`(turn, shift)` from `node`'s own frame to `root`'s."""
    t = gp_Trsf() if node.placement is None else node.placement
    if root.placement is not None:
        t = root.placement.Inverted().Multiplied(t)
    m = np.array([[t.Value(i, j) for j in (1, 2, 3, 4)] for i in (1, 2, 3)])
    return m[:, :3], m[:, 3]


def _solid_nodes(node) -> list:
    own = [node] if node.local_body is not None else []
    return own + [n for c in node.children.values() for n in _solid_nodes(c)]


class Workpiece:
    """`node` (a part, or an assembly welded into one) as a route reads it."""

    def __init__(self, node):
        self.node = node
        self.bodies, self.faces, tris, on = [], [], [], []
        for n in _solid_nodes(node):
            faces, t, which = triangles(n.local_body.shape)
            body = PieceBody(n, *_placed(node, n), faces, len(self.faces))
            self.bodies.append(body)
            tris.append(body.moved(t))
            on.append(which + body.first)
            self.faces += faces
        self.tris, self.on = np.concatenate(tris), np.concatenate(on)
        self.owner = np.repeat(np.arange(len(self.bodies)), [len(b.faces) for b in self.bodies])
        self.keys = [{FaceKey(f): b.first + i for i, f in enumerate(b.faces)} for b in self.bodies]
        self._names = {}

    def name(self, i: int) -> str:
        """The face's name, from the piece down."""
        k = int(self.owner[i])
        if k not in self._names:
            self._names[k] = _face_names(self.bodies[k].node)
        return self.said(self._names[k](self.faces[i]))

    def said(self, path) -> str:
        return str(path).removeprefix(self.node.part.path + ".")

    def named(self, what) -> list:
        """The numbers of the faces a face ref names, or a feature or one of its instances made."""
        if isinstance(what, Ref):
            owner = self.node.owner_of(what)
            k = next(k for k, b in enumerate(self.bodies) if b.node is owner)
            return [self.keys[k][f] for f in resolve(owner.local_body.table, owner.selected(what).tag).keys]
        feature, index = (what.feature, what.index) if isinstance(what, FeatureInstance) else (what, None)
        return [i for keys, b in zip(self.keys, self.bodies) for key, i in keys.items()
                if any(t.feature is feature and index in (None, t.index)
                       for t in b.node.local_body.table.faces.get(key, ()))]

    def of_holes(self, i: int) -> bool:
        b = self.bodies[int(self.owner[i])]
        return any(isinstance(t.feature, Holes) for t in b.node.local_body.table.faces.get(FaceKey(self.faces[i]), ()))

    # --- the blank --------------------------------------------------------------------------------------------------

    def stock(self, blank) -> tuple:
        """`(faces, holes, drilled)`: the faces a casting's or a weldment's route must cut (None for a sawn block,
        whose stock says), those of them that are holes, and the `Holes` features they are of."""
        if isinstance(blank, SawnBlock):
            faces, holes = None, {i for i in range(len(self.faces)) if self.of_holes(i)}
        elif isinstance(blank, AsCast):
            holes = {i for i in range(len(self.faces)) if self.of_holes(i)}
            marks = [machined_test(b.node) for b in self.bodies]
            faces = holes | {i for i, f in enumerate(self.faces) if marks[int(self.owner[i])](f)}
        else:
            faces = {i for what, _ in self.node.part.machined_faces for i in self.named(what)}
            holes = {i for i in faces if self.of_holes(i)}
        made = {t.feature for i in holes for t in
                self.bodies[int(self.owner[i])].node.local_body.table.faces.get(FaceKey(self.faces[i]), ())
                if isinstance(t.feature, Holes)}
        return faces, holes, made

    def blank(self, blank, faces, holes) -> tuple:
        """`(triangles, unread faces)` of the route's `blank` at its thickest: a casting's or a weldment's bodies with
        `faces` proud and `holes` filled, or a sawn block round them."""
        if isinstance(blank, SawnBlock):
            ends = self.tris.reshape(-1, 3)
            return triangles(box_of(ends.min(axis=0), ends.max(axis=0), blank.extra))[1], []
        out, unread = [], []
        for k, b in enumerate(self.bodies):
            mine = self.keys[k]
            solids, missed = cast_blank(b.node.local_body.shape, lambda f: mine[FaceKey(f)] in faces,
                                       {key for key, i in mine.items() if i in holes}, blank.allowance + blank.varies)
            out += [b.moved(triangles(s)[1]) for s in solids]
            unread += [mine[FaceKey(f)] for f in missed]
        return np.concatenate(out), unread

    def ends(self) -> tuple:
        """The finished piece's box."""
        if len(self.bodies) == 1 and np.allclose(self.bodies[0].turn, np.eye(3)):
            lo, hi = np.asarray(bounds(self.bodies[0].node.local_body.shape)).reshape(2, 3) + self.bodies[0].shift
            return lo, hi
        p = self.tris.reshape(-1, 3)
        return p.min(axis=0), p.max(axis=0)

    # --- its holes --------------------------------------------------------------------------------------------------

    def holes(self, features, profile):
        """Each hole of `features`: `(name, mouth, way, the numbers of its faces, drill, thread, its spec)`."""
        for k, b in enumerate(self.bodies):
            for h in b.node.part.features:
                if not isinstance(h, Holes) or h not in features:
                    continue
                table = b.node.local_body.table.faces
                mine = [i for key, i in self.keys[k].items() if any(t.feature is h for t in table.get(key, ()))]
                d = 2 * h.r if h.spec is None else h.spec.resolve(process_of(b.node.part, profile).value,
                                                                  profile).segments[-1].d
                for a in hole_axes(b.node, h):
                    yield (self.said(a.name(h)), b.moved(a.point), b.turn @ np.asarray(a.direction, float), mine,
                           float(d), h.spec)
