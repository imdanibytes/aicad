"""A kernel shape together with its tag table."""
from collections.abc import Hashable, Mapping
from dataclasses import dataclass, field

from OCP.TopoDS import TopoDS_Shape

from aicad.errors import AicadError
from aicad.kernel.frames import Frame
from aicad.refs.faceset import FaceSet, resolve
from aicad.refs.tags import Tag, TagTable


class KernelOpError(AicadError):
    """A kernel op failed or had no effect. `code` is the diagnostic code:
    "feature-failed" (the kernel could not do it), "no-effect" (it ran but
    changed nothing, e.g. a hole cut into empty space), "not-planar" (a
    placement, hole or mate reference resolved to a curved face),
    "missing-frame" (a primitive face lost its nominal frame), or
    "invalid-solid" (the result is not one single solid).

    `feature` is a feature-graph node (its path becomes `path`, its source
    `source`) or, in kernel-level tests, a plain string.

    `cause` is the plain-language reason, when one could be found (spec
    §5.5, `aicad.kernel.explain`); the message then ends with it, and
    `to_dict()` carries it as `"cause"`.

    `builder_status` is what the OCCT builder reported when it was not done
    (`BRepFilletAPI_MakeFillet: IsDone()=False, NbFaultyContours()=2, ...`):
    such a builder raises no exception, so this is the only trace of it. A
    debug build shows it in the diagnostic's `detail` (spec §5.5).

    `edges` is the edge-by-edge report of a failed fillet or chamfer
    (`kernel.edge_retry`, L1); the message then names the failing edges and
    the size that works."""

    code = "feature-failed"
    cause: str | None = None
    builder_status: str | None = None
    edges = None

    def __init__(self, feature: Hashable, message: str, code: str = "feature-failed", *, source: str | None = None):
        self.feature = feature
        super().__init__(
            message, path=str(feature), code=code,
            source=source if source is not None else getattr(feature, "_source", None),
        )

    def explained(self, head: str, cause: str | None) -> "KernelOpError":
        """With a `cause`, set the message to `"<head>: <cause>"` and record
        the cause (in place, so the exception chain is kept). Without one,
        leave the error as it is."""
        if cause:
            self.cause = cause
            self.message = f"{head}: {cause}"
            self.args = (self.message,)
        return self

    def with_edges(self, head: str, report) -> "KernelOpError":
        """Record a fillet's or chamfer's edge report and reword the message to it (`EdgeReport.text`), keeping
        `cause`, or the message's own reason when it has no cause (in place, so the exception chain is kept)."""
        reason = self.cause
        if reason is None and self.message.startswith(f"{head}: "):  # its own: `result is not a valid solid`
            reason = self.message[len(head) + 2:]
        message = report.text(head, reason)
        self.edges, self.message, self.args = report, message, (message,)
        return self

    def to_dict(self) -> dict:
        out = super().to_dict()
        if self.cause is not None:
            out["cause"] = self.cause
        return out


@dataclass(frozen=True)
class TaggedShape:
    """`frames` holds each primitive face's *nominal* frame, keyed by its
    role tag: the frame the face had when its primitive created it, carried
    unchanged through every op and transformed by moves. Anchoring uses it so
    unrelated edits to a face never shift what is placed on it (spec §5.2).
    A shell's inner face offset from a framed face gets that frame moved in
    by the thickness (see `ops.shell`). Other derived faces (hole, fillet,
    blend and rim faces; curved sides) have none."""

    shape: TopoDS_Shape
    table: TagTable
    frames: Mapping[Tag, Frame] = field(default_factory=dict)

    def ref(
        self, feature: Hashable, role: str, source: "Tag | tuple[Tag, ...] | None" = None, *,
        key: str | int | None = None, index: int | None = None,
    ) -> FaceSet:
        return resolve(self.table, Tag(feature, role, source, key=key, index=index))


class ToolBox(tuple):
    """One tool's tight axis-aligned bounds `(xmin, ymin, zmin, xmax, ymax,
    zmax)`, a plain tuple to compare and sort, plus `solid`: the placed tool
    solid itself when it does not fill that box (a turned rect, a circle, a
    taper, a revolve; its volume short of the box's by more than the guard
    noise), else None. `bbox()` of a feature clips a face it shares to
    `solid` when there is one, else to the box (exact for a tool that is its
    box), so a turned or round tool never claims the corners of its box
    (harden 3). Only tools that are not boxes keep a solid, so the cache
    stores (and memory holds) no BRep for the common box-shaped tool."""

    solid: TopoDS_Shape | None

    def __new__(cls, box, solid: TopoDS_Shape | None = None):
        out = super().__new__(cls, (float(c) for c in box))
        out.solid = solid
        return out

    def __reduce__(self):  # copy keeps the solid
        return (ToolBox, (tuple(self), self.solid))


@dataclass(frozen=True)
class LocalBody:
    """A part's own evaluation, in its own frame, before any placement: its
    body (None: no body features) and its datum frames, keyed by
    `(datum, index)` (`index` None for a single datum, else the instance of
    a datum pattern). `roles` holds, by `(feature, index)`, `{(role, key):
    normal | "curved" | "several normals"}` for every face role each feature
    produced when it was applied (`evaluate.record_roles`): what scoped
    selectors choose from, whatever later features consume. What the build
    cache stores for a part. `notes` holds the warnings evaluation found,
    as `(feature, code, message)` (a `draft-reduces`, M2b Task 6 fix round
    1), kept through the cache so a hit reports them too. `tools` holds, by
    `(feature, index)`, a tuple of the tight axis-aligned bounds `(xmin,
    ymin, zmin, xmax, ymax, zmax)` of each tool the feature fused or cut
    (its placed solid before the boolean; one per hole of a `Holes`;
    `ops.tool_boxes`), each a `ToolBox` that also holds the tool solid when
    the tool does not fill its box: what `bbox()` of a feature clips the
    faces it shares to (M2c Task 1 fix rounds 1 and 2; harden 3). A plain
    6-tuple (a hand-built `LocalBody`) reads as a box tool. A feature that only changes faces
    (a fillet, draft, split or shell) has none. `drilled` holds, by
    `(holes, index)` (`index` None for a `Holes` that is no pattern, else
    its instance), the frame of the face each `Holes` was drilled through,
    as it was when the holes were cut: each hole's centre is
    `frame.point(u, v)` and its axis runs along -n. What the hole checks,
    `screw_fits` and a hole-pattern port read (M6a frames fix): a derived
    face anchors at its centroid, which the holes move once cut. `points`
    holds, by feature, each `xyz` its placement or holes resolved and the
    (u, v) it resolved to (L1), so inspect shows them on a cache hit too."""

    body: TaggedShape | None
    datums: Mapping[tuple[Hashable, int | None], Frame] = field(default_factory=dict)
    roles: Mapping[tuple[Hashable, int | None], Mapping[tuple[str, object], object]] = field(default_factory=dict)
    notes: tuple = ()
    tools: Mapping[tuple[Hashable, int | None], tuple] = field(default_factory=dict)
    drilled: Mapping[tuple[Hashable, int | None], Frame] = field(default_factory=dict)
    points: Mapping[Hashable, tuple] = field(default_factory=dict)


@dataclass(frozen=True)
class SavedStep:
    """A part part-way through its build: its body and what goes with it, the bodies beside it by the feature each
    started with, and which of them each feature went into (`aicad.core.multibody`)."""

    local: LocalBody
    apart: dict
    homes: dict


def frame_lies_on(ts: TaggedShape, tag: Tag, frame: Frame) -> bool:
    """Whether some face carrying `tag` lies on `frame`'s plane: planar,
    its normal within 1e-9 rad of `frame.n`, its centroid within 1e-6mm of
    the plane. Geometry only validates a drop (`drop_tilted_frames`); the
    tags decide which faces count."""
    import math

    from aicad.kernel.faces import centroid, is_planar, plane_normal

    for key in ts.table.faces_with(tag):
        if not is_planar(key.face):
            continue
        n = plane_normal(key.face)
        dot = sum(a * b for a, b in zip(n, frame.n))
        cross = (n[1] * frame.n[2] - n[2] * frame.n[1], n[2] * frame.n[0] - n[0] * frame.n[2],
                 n[0] * frame.n[1] - n[1] * frame.n[0])
        if math.atan2(math.sqrt(sum(c * c for c in cross)), dot) > 1e-9:
            continue
        if abs(sum((c - o) * x for c, o, x in zip(centroid(key.face), frame.origin, frame.n))) <= 1e-6:
            return True
    return False


def is_stale(ts: TaggedShape, tag: Tag, is_draft_tag) -> bool:
    """`tag`'s nominal frame no longer holds: every face carrying it (at
    least one) carries a tag `is_draft_tag` accepts (a draft's `faces`),
    and none of them lies on the frame (`frame_lies_on`). A tag whose face
    a coplanar fuse merged with a drafted face keeps its frame while that
    face still lies on it (fix round 2)."""
    frame = ts.frames.get(tag)
    keys = ts.table.faces_with(tag)
    return (frame is not None and bool(keys)
            and all(any(is_draft_tag(t) for t in ts.table.faces.get(k, ())) for k in keys)
            and not frame_lies_on(ts, tag, frame))


def drop_tilted_frames(ts: TaggedShape, is_draft_tag) -> TaggedShape:
    """`ts` without the nominal frames that no longer hold (`is_stale`):
    every face of the tag was drafted and none lies on the frame (M2b
    Task 6, fix rounds 1 and 2: a later cut that consumed a tag's undrafted
    face left its frame stale; a coplanar fuse that gave a face a draft's
    tag while it still lies on its own frame does not). Evaluation applies
    it after every feature; `faceops.draft` itself on its result."""
    stale = {tag for tag in ts.frames if is_stale(ts, tag, is_draft_tag)}
    if not stale:
        return ts
    return TaggedShape(ts.shape, ts.table, {t: f for t, f in ts.frames.items() if t not in stale})
