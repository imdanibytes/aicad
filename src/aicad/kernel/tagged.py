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
    debug build shows it in the diagnostic's `detail` (spec §5.5)."""

    code = "feature-failed"
    cause: str | None = None
    builder_status: str | None = None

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
    1), kept through the cache so a hit reports them too."""

    body: TaggedShape | None
    datums: Mapping[tuple[Hashable, int | None], Frame] = field(default_factory=dict)
    roles: Mapping[tuple[Hashable, int | None], Mapping[tuple[str, object], object]] = field(default_factory=dict)
    notes: tuple = ()


def drop_tilted_frames(ts: TaggedShape, is_draft_tag) -> TaggedShape:
    """`ts` without the nominal frame of any tag whose every face (at least
    one) carries a tag `is_draft_tag` accepts (a draft's `faces`): no face
    of it lies on that frame any more (M2b Task 6, fix round 1: a later cut
    that consumed a tag's undrafted face left its frame stale). Evaluation
    applies it after every feature; `faceops.draft` itself on its result."""
    stale = {tag for tag in ts.frames
             if (keys := ts.table.faces_with(tag))
             and all(any(is_draft_tag(t) for t in ts.table.faces.get(k, ())) for k in keys)}
    if not stale:
        return ts
    return TaggedShape(ts.shape, ts.table, {t: f for t, f in ts.frames.items() if t not in stale})
