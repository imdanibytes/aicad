"""`StepFile`: a STEP file's solid as a part's body. Pure Python: the kernel reads it (`aicad.kernel.step_import`)."""
from aicad.core.features import SinglePlacement
from aicad.core.graph import Feature, Ref, SideRef, bad_feature_args
from aicad.core.spine import _point
from aicad.core.units import value_text
from aicad.errors import UnknownRoleError, caller_source

SUFFIXES = (".step", ".stp")
# The outermost flat faces, by the direction each looks along in the part's own axes (a `Box`'s names)
SIDES = {"top": (0.0, 0.0, 1.0), "bottom": (0.0, 0.0, -1.0), "front": (0.0, -1.0, 0.0), "back": (0.0, 1.0, 0.0),
         "left": (-1.0, 0.0, 0.0), "right": (1.0, 0.0, 0.0)}


class StepFile(Feature, SinglePlacement):
    """`StepFile("vendor/bracket.step")`: the solid in a STEP file, as a feature of the part (a maker's model, a part
    drawn in another CAD system). Assign it first, then cut, drill and round it like any body:

        self.body = StepFile("vendor/bracket.step", faces={"pad": (12*mm, 0*mm, 8*mm)})
        self.mounts = Holes(hole.clearance(M4), at=[(10*mm, 0*mm)]).through(self.body.top)

    `path` is a `.step` or `.stp` file inside the project, relative to its root; the part rebuilds when the file
    changes. Lengths are converted to mm from the file's own unit.

    `solid`: which solid to take from a file that holds several, counted from 0, or a list of touching ones to join
    (`solid=[0, 1]`: a motor's case and its shaft). Without it such a file is refused, listing its solids. For an
    assembly, write one part per solid: they share the file's axes, so they line up unplaced.

    It keeps the file's own axes; `.at(x, y, z, turn=, axis=)` or `.on(ref)` moves it, once, never as a pattern.

    Faces: `top` (+z), `bottom` (-z), `front` (-y), `back` (+y), `left` (-x) and `right` (+x), the flat faces at the
    body's outermost extent that way in the part's own axes, once placed (none where it ends in a round); `faces`,
    every face; and `faces["pad"]`, each one `faces=` names by a point, in the part's own axes: the face's centre as
    `aicad query FILE "faces(bracket)"` prints it, or any point on the face.

    A STEP file holds shape only. The lints and checks that measure the body (walls, overhangs, pockets, overlaps,
    mass) read it as any other; those that read features (a hole's depth and thread, `screw_fits`, a drawing's
    dimensions) see only what is added after it, and the info `step-file` says so. A file that cannot be used is
    `bad-step-file`, at this line."""

    ROLES = (*SIDES, "faces")

    def __init__(self, path: str, *, solid: "int | list[int] | None" = None, faces: "dict | None" = None):
        super().__init__()
        src = self._source
        if not isinstance(path, str) or not path.lower().endswith(SUFFIXES):
            raise bad_feature_args(f'StepFile takes the path of a .step or .stp file in the project, like '
                                   f'"vendor/bracket.step", got {value_text(path)}', src)
        picks = solid if isinstance(solid, (list, tuple)) else () if solid is None else (solid,)
        if (isinstance(solid, (list, tuple)) and not solid) or len(set(picks)) != len(picks) or any(
                isinstance(i, bool) or not isinstance(i, int) or i < 0 for i in picks):
            raise bad_feature_args(f"StepFile solid= is a solid's number, from 0, or a list of different ones to join, "
                                   f"got {value_text(solid)}", src)
        if faces is not None and not isinstance(faces, dict):
            raise bad_feature_args(f'StepFile faces= maps names to points, like {{"pad": (12*mm, 0*mm, 8*mm)}}, got '
                                   f"{value_text(faces)}", src)
        for name in faces or ():
            if not isinstance(name, str) or not name.isidentifier():
                raise bad_feature_args(f"StepFile faces= names are plain names like \"pad\", got {value_text(name)}", src)
        from aicad.project import project_file  # the loader imports the model layer

        self.file = path
        self.solids = tuple(picks)
        self.points = {name: _point(p, f"StepFile faces={{{name!r}: ...}}", src) for name, p in (faces or {}).items()}
        self.full_path, self.sha256 = project_file(path)
        self._placement = None

    @property
    def faces(self) -> SideRef:
        """Every face, or `faces["pad"]`: the one `faces=` names so."""
        return SideRef(self, "faces")

    def _side(self, key, index: int | None) -> Ref:
        if key not in self.points:
            known = ", ".join(self.points) or 'none: name one with faces={"pad": (x, y, z)}'
            raise UnknownRoleError(f"{self.path}.faces has no {value_text(key)} (named faces: {known})",
                                   source=caller_source())
        return Ref(self, "faces", key=key, index=index)

    def role_ref(self, role: str, key: str) -> Ref | None:
        return self.faces[key] if role == "faces" else None

    def role_names(self) -> list[str]:
        return [*self.ROLES, *(f"faces[{name}]" for name in self.points)]
