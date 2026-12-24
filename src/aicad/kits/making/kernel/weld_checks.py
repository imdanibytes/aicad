"""A weldment's steps measured (`making.route_ok.Welded`): each seam's torch, and that every part ends up joined."""
import numpy as np

from aicad.checks import FAIL, PASS
from aicad.kernel.measure.base import check_result
from aicad.kits.making.kernel.route_checks import piece_of
from aicad.kits.making.kernel.torch_reach import PITCH, blocked, cloud, seam_of


def _body_of(piece, part) -> list:
    """The numbers of the piece's bodies that are `part`'s, or below it."""
    return [k for k, b in enumerate(piece.bodies) if b.node.part is part or b.node.part.path.startswith(part.path + ".")]


def _face(piece, ref) -> int:
    return max(piece.named(ref), key=lambda i: int((piece.on == i).sum()))


def _normals(piece) -> np.ndarray:
    a, b, c = (piece.tris[:, k] for k in range(3))
    n = np.cross(b - a, c - a)
    out = np.zeros((len(piece.faces), 3))
    np.add.at(out, piece.on, n)
    return out / np.maximum(np.linalg.norm(out, axis=1), 1e-300)[:, None]


def run_welded(node, decl, call):
    piece, welding = piece_of(node, decl, call.profile), decl.route.blank.welding
    normals, there, said, place, length = _normals(piece), set(), [], None, 0.0
    for step in welding.steps:
        there |= {k for part in step.adds for k in _body_of(piece, part)}
        if step.name == decl.step:
            break
    points, owners = cloud(piece, there)
    names = [piece.said(b.node.part.path) for b in piece.bodies]
    for s in step.seams:
        a, b = _face(piece, s.a), _face(piece, s.b)
        what = f"the seam of {piece.name(a)} and {piece.name(b)}"
        own = {int(piece.owner[a]), int(piece.owner[b])}
        if not own <= there:
            said.append(f"{what} is welded before {names[min(own - there)]} is there")
            continue
        seam = seam_of(piece, normals, a, b)
        if seam is None:
            said.append(f"{what} isn't there: the faces don't meet at an inside corner")
            continue
        length += len(seam.points) * PITCH
        stuck = blocked(welding.torch, seam, points, owners)
        if not stuck:
            continue
        place = stuck[0][0] if place is None else place
        text = f"the {welding.torch.name} can't get to {len(stuck) / len(seam.points):.0%} of {what}"
        others = {k for _, who in stuck for k in who} - own
        if others:
            text += f", past {', '.join(names[k] for k in sorted(others))}"
            keep = ~np.isin(owners, list(others))
            if not blocked(welding.torch, seam, points[keep], owners[keep]):
                text += ": weld it before that goes in, or cut that part's corner back there"
        said.append(text)
    if step is welding.steps[-1]:
        loose = _loose(piece, welding, there)
        if loose:
            said.append(f"no weld joins {', '.join(names[k] for k in loose)} to the rest")
        missing = [n for k, n in enumerate(names) if k not in there]
        if missing:
            said.append(f"no step adds {', '.join(missing)}")
    if said:
        return check_result(node, decl, FAIL, f"{decl.label}: {'; '.join(said)}", measured=f"{len(said)} not welded",
                       expected="every seam reached", code="weld-not-reached",
                       location=None if place is None else piece.node.to_world(tuple(place)))
    return check_result(node, decl, PASS, f"{decl.label}: the {welding.torch.name} gets to all {length:.0f}mm of its "
                                     f"{len(step.seams)} seams")


def _loose(piece, welding, there) -> list:
    """The bodies no chain of seams joins to the first."""
    group = {k: k for k in there}

    def top(k):
        while group[k] != k:
            k = group[k]
        return k

    for step in welding.steps:
        for s in step.seams:
            a, b = (int(piece.owner[_face(piece, f)]) for f in (s.a, s.b))
            if a in group and b in group:
                group[top(a)] = top(b)
    first = top(min(there)) if there else None
    return sorted(k for k in there if top(k) != first)
