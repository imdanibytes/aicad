"""F1 spec §2.1: a made part's shop frame (its blank's thickness on Z, the long side on X, its first setup's face
up, its least corner at the origin), and one file per made part written in it. Kernel."""
import re
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.gp import gp_Trsf

from aicad.errors import AicadError, caller_source
from aicad.kernel.common import short_path as _short
from aicad.kernel.pmi import marks_of

AXIS = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}
TIE = 1e-6  # mm: sides this close are equal, so the part's own axis order breaks the tie


@dataclass(frozen=True)
class ShopFrame:
    rotation: tuple   # 3x3, rows the shop's X, Y, Z in the part's own axes
    shift: tuple      # added after the turn: the least corner to the origin
    size: tuple       # (X, Y, Z) mm, the blank before allowance
    up: str           # the part's own face that looks +Z ("+y")
    long: str         # the part's own axis along X ("+x")

    def apply(self, p) -> tuple:
        """`p` (a point in the part's own axes) in the shop frame: R·p + shift."""
        q = np.array(self.rotation, float) @ np.asarray(p, float) + np.asarray(self.shift, float)
        return (float(q[0]), float(q[1]), float(q[2]))

    def trsf(self) -> gp_Trsf:
        """The same move as a `gp_Trsf`, for `BRepBuilderAPI_Transform`."""
        t = gp_Trsf()
        r, s = self.rotation, self.shift
        t.SetValues(r[0][0], r[0][1], r[0][2], s[0], r[1][0], r[1][1], r[1][2], s[1], r[2][0], r[2][1], r[2][2], s[2])
        return t


def _box_corners(shape) -> list:
    """The eight corners of `shape`'s tight box, as (x, y, z) tuples."""
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return [(x, y, z) for x in (lo.X(), hi.X()) for y in (lo.Y(), hi.Y()) for z in (lo.Z(), hi.Z())]


def _refused(node, got) -> AicadError:
    from aicad.core.units import value_text

    return AicadError(
        f"{node.part.path}: shop_frame is (the face that looks up, the long side), two different axes of the six "
        f"+x -x +y -y +z -z, got {value_text(got)}; fix: shop_frame=(\"+z\", \"+x\") puts its +z face up and its "
        f"+x side along X; or leave shop_frame unset for the frame aicad picks (the blank's thickness on Z)",
        path=node.part.path, code="bad-check-args", source=caller_source())


def _override(node):
    """`Part.shop_frame` as (up, long) names, or None when unset; refused unless two different axes."""
    given = getattr(node.part, "shop_frame", None)
    if given is None:
        return None
    try:
        up, long = (str(s).strip().lower() for s in given)
        ok = len(given) == 2 and up in AXIS and long in AXIS and up[1] != long[1]
    except (TypeError, ValueError):
        ok = False
    if not ok:
        raise _refused(node, given)
    return up, long


def setup_cover_of(node, profile) -> tuple:
    """`(body, cover)`: `node`'s `cnc_brep` body, read with its process's reach rules (`aicad.process.reach_of`), and
    its setup cover (`cnc_brep.setup_cover` over the faces' reaching sets and the floor edges' options, the
    `cnc-setups` lint's own cover), made once per node and reach: the frame and the hole tables both read it."""
    from aicad.kernel import cnc_brep as brep
    from aicad.process import reach_of

    reach = reach_of(node.part, profile)
    memo = node.__dict__.setdefault("_fab_cover", {})  # by the reach it was read with (a CutterReach is frozen)
    if reach not in memo:
        body = brep.read(node, reach)
        memo[reach] = (body, brep.setup_cover([brep.reached(body, f) for f in body.faces] + brep.required_setups(body)))
    return memo[reach]


def _first_up(node, axis: int, profile) -> str:
    """The sign of the first setup on `axis` (`setup_cover_of`; `AXES` puts + first); + when no setup is on it."""
    from aicad.kernel import cnc_brep as brep

    for k in setup_cover_of(node, profile)[1]:
        if brep.AXIS_NAMES[k][1] == "xyz"[axis]:
            return brep.AXIS_NAMES[k]
    return "+" + "xyz"[axis]


def shop_frame(node, profile) -> ShopFrame:
    """`Part.shop_frame` when set (refused unless two different axes, naming the six), else: the box's least side's
    axis, signed by the first setup on it (`setup_cover` of `reached` over `cnc_brep.read(node)`'s faces; neither
    reached: +), up; the longest of the other two along X (ties: the part's x, then y, then z), +; Y = Z × X."""
    corners = np.array(_box_corners(node.local_body.shape))
    ext = corners.max(axis=0) - corners.min(axis=0)
    given = _override(node)
    if given is not None:
        up, long = given
    else:
        order = sorted(range(3), key=lambda i: (round(float(ext[i]) / TIE), i))
        thin = order[0]
        a = min((i for i in range(3) if i != thin), key=lambda i: (-round(float(ext[i]) / TIE), i))
        up, long = _first_up(node, thin, profile), "+" + "xyz"[a]
    z, x = np.array(AXIS[up], float), np.array(AXIS[long], float)
    y = np.cross(z, x)
    rot = np.array([x, y, z])
    lo = (corners @ rot.T).min(axis=0)
    shift = tuple(float(-v) + 0.0 for v in lo)
    size = tuple(float(np.abs(rot @ ext)[i]) for i in range(3))
    return ShopFrame(tuple(tuple(float(v) + 0.0 for v in row) for row in rot), shift, size, up, long)


def file_label(short: str) -> str:
    """A short path as a file name: a pattern index `[0]` becomes `_0`, since shops' tools and shell globs trip on
    square brackets (`brackets_l[0]` -> `brackets_l_0`)."""
    return re.sub(r"\[(\d+)\]", r"_\1", short)


def write_parts(root, ids, out: Path, profile) -> list:
    """Each part whose pack file is a STEP (`process.part_file_of`: a machined part, or a sheet part, its formed
    shape; its flat is the pack's `sheet/`): its local body turned by its frame to `<id>-<short path>.step` (`_step`
    under `quiet` and `_step_settings`, named `<id> <designation>`), or, for a process with no shop frame
    (`Process.own_axes`: a moulded part), in its own axes; each printed part's (an `"stl"` file: fdm, sls) `.stl` and
    `.3mf` (`_stl`, `_3mf`, print pose as `--each`). The short path is the path below the root
    (`y.bed`). Tree order."""
    from aicad.kernel.export import _3mf, _stl, _step, _with_bodies, _write, print_pose, safe_path
    from aicad.process import part_file_of, print_direction_of, process_of, processes

    out = Path(out)
    written, seen = [], set()
    for node in _with_bodies(root):
        path = node.part.path
        if path not in ids or path in seen:
            continue
        seen.add(path)
        ident, short = ids[path], _short(root, path)
        stem = f"{ident}-{file_label(short)}"
        ext = part_file_of(node.part, profile)
        if ext == "step":
            # a moulded part has no shop frame: its STEP is in its own axes, as its mould is drawn
            own_axes = processes()[process_of(node.part, profile).value].own_axes
            moved = node.local_body.shape if own_axes else BRepBuilderAPI_Transform(
                node.local_body.shape, shop_frame(node, profile).trsf(), True).Shape()
            name = f"{ident} {getattr(node.part, 'designation', None) or short}"
            data = _step([(SimpleNamespace(part=SimpleNamespace(path=name)), SimpleNamespace(shape=moved))],
                         stem, marks_of(node))
            file = safe_path(out, f"{stem}.step")
            _write(file, data)
            written.append((ident, path, file))
        elif ext == "stl":
            posed = print_pose(node.local_body.shape, print_direction_of(node.part, profile).value)
            bodies = [(SimpleNamespace(part=SimpleNamespace(path=path)), SimpleNamespace(shape=posed))]
            for ext, writer in (("stl", _stl), ("3mf", _3mf)):
                data, _ = writer(bodies, profile)
                file = safe_path(out, f"{stem}.{ext}")
                _write(file, data)
                written.append((ident, path, file))
    return written
