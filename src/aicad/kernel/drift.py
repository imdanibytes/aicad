"""Whether an edit moved a name onto another face: what a build's references mean now, against the build before.

A reference holds a name, and names come from what the author wrote, so most edits leave them where they were. One
kind does not: a name that counts (`side[3]` of an outline, instance `[2]` of a pattern). Put a corner in before it
and `side[3]` is another edge; the reference still resolves, and what stood on it goes elsewhere without a word.

`retargets()` finds that from the geometry of both builds: a name the design uses has left the surface it lay on, and
another name has taken that surface over. A name that only moves (a longer plate) leaves nobody in its place, so it
says nothing."""
import math
from dataclasses import dataclass

from aicad.core.graph import Ref
from aicad.kernel.fingerprint import describe

NEAR = 1e-4  # mm, and of a unit normal


@dataclass(frozen=True)
class Retarget:
    """`name`, used by `user` (a feature or port), lay where `now` lies: `turned` deg from where it lies now."""

    path: str
    user: str
    name: str
    now: str
    turned: float | None

    def __str__(self) -> str:
        turned = "" if not self.turned else f", turned {self.turned:.3g}deg"
        return (f"{self.user}: {self.name} names another face than in the build before{turned}: the face it named is "
                f"{self.now} now. Name the edge (key=), so it keeps its face when others come and go")


def _surface(face: dict) -> tuple:
    """What a face lies on, whatever its extent: its plane, else its kind and middle."""
    if face["normal"] is None:
        return (face["surface"], *(round(c / NEAR) for c in face["centroid"]))
    offset = sum(n * c for n, c in zip(face["normal"], face["centroid"]))
    return ("plane", *(round(n / NEAR) for n in face["normal"]), round(offset / NEAR))


def _by_name(solid: dict) -> dict[str, dict[tuple, dict]]:
    out: dict = {}
    for face in solid["faces"]:
        for tag in face["tags"]:
            out.setdefault(tag, {})[_surface(face)] = face
    return out


def asked(part) -> dict[str, str]:
    """Each face name `part`'s features and ports use, and the first that does."""
    out: dict = {}
    users = [(f, f.inputs()) for f in part.features] + [(p, [p.ref]) for p in part.ports.values()]
    for user, refs in users:
        for ref in refs:
            if isinstance(ref, Ref):
                for r in ref.refs():
                    out.setdefault(r.tag.canonical(), str(user))
    return out


def retargets(before: list[dict], built) -> list[Retarget]:
    """The names `built`'s parts use that lie on another face than in `before` (`fingerprint.describe` of the build
    before)."""
    was = {solid["path"]: _by_name(solid) for solid in before}
    parts, stack = {}, [built]
    while stack:
        node = stack.pop()
        parts[node.part.path] = node.part
        stack.extend(node.children.values())
    found = []
    for solid in describe(built):
        old, new = was.get(solid["path"]), _by_name(solid)
        if old is None:
            continue
        for name, user in asked(parts[solid["path"]]).items():
            here, there = old.get(name), new.get(name)
            if not here or not there or here.keys() & there.keys():
                continue
            now = next((other for other, faces in new.items()
                        if other != name and here.keys() & faces.keys() and not here.keys() & old.get(other, {}).keys()),
                       None)
            if now is not None:
                found.append(Retarget(solid["path"], user, name, now, _turned(here, there)))
    return found


def _turned(here: dict, there: dict) -> float | None:
    a, b = (next(iter(faces.values()))["normal"] for faces in (here, there))
    if a is None or b is None:
        return None
    return math.degrees(math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b))))))
