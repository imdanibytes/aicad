"""`release.revisions_ok` measured: each numbered part against its release, face by face."""
from dataclasses import dataclass, field

import numpy as np

from aicad.checks import FAIL, PASS
from aicad.core.iso286 import limits_text, num
from aicad.errors import AicadError
from aicad.kernel.face_place import face_place, reach
from aicad.kernel.faces import area, bore_of, centroid, faces_of, volume
from aicad.kernel.measure.base import check_result
from aicad.kernel.nondestructive import nd_cut
from aicad.kernel.pmi import marks_of, places
from aicad.kits.gdt import WORDS
from aicad.kits.gdt.kernel.toleranced import Surfaces, leaves
from aicad.kits.release import file_of, number_of
from aicad.kits.release.kernel.frozen import made_of, thawed
from aicad.pmi_text import DatumFace, SizeMark, ZoneMark

SAME = 1e-4  # mm: a surface this near, read back from STEP, is the same
GROWN = 1e-3  # of a mm³ per mm² of its surface: less than this is no growth of a body
SHOWN = 6  # the differences a message lists


@dataclass
class Side:
    """One revision of a part: its body, its faces and the marks on them; `names`, what the model calls some."""

    shape: object
    marks: tuple
    made: str
    names: dict = field(default_factory=dict)

    def __post_init__(self):
        self.faces = faces_of(self.shape)
        self.where = [face_place(f) for f in self.faces]
        self.sizes = {m.faces: m for m in self.marks if isinstance(m, SizeMark)}
        self.zones = [m for m in self.marks if isinstance(m, ZoneMark)]
        self.datums = {m.letter: m.faces for m in self.marks if isinstance(m, DatumFace)}

    def name(self, i: int) -> str:
        """Face `i` in words: the feature the model names it by, else what it is and where."""
        if i in self.names:
            return self.names[i]
        at = "(" + ", ".join(num(c) for c in centroid(self.faces[i])) + ")"
        bore = bore_of(self.faces[i])
        return f"the {'face' if bore is None else 'bore' if bore else 'round'} at {at}"


def _twin(of: Side, i: int, among: Side) -> int | None:
    """Which face of `among` is where face `i` of `of` is: on the same plane or round, the nearest one of them."""
    here = of.where[i]
    same = [k for k, w in enumerate(among.where)
            if w[0] == here[0] and len(w[1]) == len(here[1]) and np.allclose(w[1], here[1], atol=SAME, rtol=0)]
    middle = np.array(centroid(of.faces[i]))
    return min(same, key=lambda k: np.linalg.norm(np.array(centroid(among.faces[k])) - middle), default=None)


def _same_reach(old: Side, i: int, new: Side, k: int) -> bool:
    return bool(np.allclose(reach(old.where[i]), reach(new.where[k], by=old.where[i]), atol=SAME, rtol=0))


def unlike(old: Side, new: Side) -> list:
    """Everything `new` says or is otherwise than `old`: a released revision's must be empty."""
    out = [] if old.made == new.made else [f"it was made of {old.made} and is now of {new.made}"]
    twins = {}
    for i in range(len(old.faces)):
        k = _twin(old, i, new)
        if k is None or not _same_reach(old, i, new, k) or abs(area(old.faces[i]) - area(new.faces[k])) > SAME * 10:
            out.append(f"{old.name(i)} is gone, moved or of another size")
        else:
            twins[i] = k
    out += [f"{new.name(k)} is new or changed" for k in range(len(new.faces)) if k not in twins.values()]
    if not out:
        then = {_moved(m, twins) for m in old.marks}
        now = set(new.marks)
        out = [f"{_said(m, new)} is no longer said" for m in then - now] + \
            [f"{_said(m, new)} was not said" for m in now - then]
    return sorted(out)


def _moved(mark, twins: dict):
    """An old mark on the new body's faces."""
    return type(mark)(tuple(sorted(twins[i] for i in mark.faces)), *(getattr(mark, f) for f in mark.__match_args__[1:]))


def _said(mark, side: Side) -> str:
    on = side.name(mark.faces[0])
    if isinstance(mark, DatumFace):
        return f"{on} as datum {mark.letter}"
    if isinstance(mark, SizeMark):
        return f"{on} ⌀{num(mark.value)} {limits_text(mark.upper, mark.lower)}"
    to = f" to {'|'.join(mark.to)}" if mark.to else ""
    return f"{on} {WORDS[mark.kind]} {num(mark.t)}{to}"


def breaks(old: Side, new: Side, met: list) -> list:
    """Why a part made to `new` may not do where one made to `old` did; empty where every one does. `met`: the new
    body's faces that other parts meet."""
    out, twins = [], {}
    if old.made != new.made:
        out.append(f"it was made of {old.made} and is now of {new.made}")
    promised = {i for m in old.marks for i in m.faces}
    for i in sorted(promised):
        k = _twin(old, i, new)
        if k is None:
            out.append(f"{old.name(i)}, which {file_word(old, i)}, is gone, moved or of another size")
        else:
            twins[i] = k
    for k in met:
        i = _twin(new, k, old)
        if i is None:
            out.append(f"{new.name(k)}, which another part meets, is new, moved or of another size")
        elif not _same_reach(old, i, new, k):
            out.append(f"{new.name(k)}, which another part meets, does not reach as far as it did")
    for faces, was in old.sizes.items():
        if not all(i in twins for i in faces):
            continue
        now = new.sizes.get(tuple(sorted(twins[i] for i in faces)))
        if now is None or now.upper > was.upper + 1e-9 or now.lower < was.lower - 1e-9:
            is_now = "has no limits" if now is None else limits_text(now.upper, now.lower)
            out.append(f"{new.name(twins[faces[0]])} was held to {limits_text(was.upper, was.lower)} and "
                       f"{'is now ' if now else ''}{is_now}")
    for was in old.zones:
        if all(i in twins for i in was.faces) and not any(_within(now, new, was, old, twins) for now in new.zones):
            out.append(f"nothing holds {_said(_moved(was, twins), new)} any more")
    return out


def file_word(side: Side, i: int) -> str:
    return next(("is a size's" if isinstance(m, SizeMark) else f"is datum {m.letter}" if isinstance(m, DatumFace) else
                 f"has a {WORDS[m.kind]}" for m in side.marks if i in m.faces))


def _within(now: ZoneMark, new: Side, was: ZoneMark, old: Side, twins: dict) -> bool:
    """Whether the zone `now` lies inside the zone `was`: the same kind, on the same faces, from the same datums."""
    def systems(mark, side, move):
        return [sorted(tuple(sorted(move(i) for i in side.datums[x])) for x in d.split("-")) for d in mark.to]

    if (now.kind, now.round_zone) != (was.kind, was.round_zone) or \
            set(now.faces) != {twins[i] for i in was.faces} or (now.mmc and not was.mmc):
        return False
    if any(i not in twins for d in was.to for x in d.split("-") for i in old.datums[x]) or \
            systems(now, new, int) != systems(was, old, twins.get):
        return False
    return abs(now.shift - was.shift) + now.t / 2 <= was.t / 2 + 1e-9


def grown(old: Side, new: Side) -> float:
    """mm³ of the new body where the old one had none."""
    more = volume(nd_cut(new.shape, old.shape).Shape())
    return more if more > GROWN * SAME * 10 * sum(map(area, new.faces)) else 0.0


# --- the check -------------------------------------------------------------------------------------------

def _side(node, profile) -> tuple:
    """The model of `node`'s part, in its own axes, and its faces other parts could meet named."""
    names = {}
    found = Surfaces(node)
    every = [f for f in node.part.features]
    for f in every:
        try:
            _, _, faces = found.meant(f)
        except AicadError:
            continue
        for i in places(node, [x for x, _ in faces]):
            names.setdefault(i, str(f))
    return Side(node.local_body.shape, marks_of(node), made_of(node.part, profile), names)


def _met(root, node) -> list:
    """The faces of `node`'s part that `root`'s relations name."""
    found, out = Surfaces(root), set()
    for r in root.relations():
        for end in (r.relation.a, r.relation.b):
            try:
                leaf, _, faces = found.meant(end)
            except AicadError:
                continue
            if leaf is node:
                out |= set(places(node, [f for f, _ in faces]))
    return sorted(out)


def _listed(items: list) -> str:
    return "; ".join(items[:SHOWN]) + (f"; and {len(items) - SHOWN} more" if len(items) > SHOWN else "")


def judged(root, node, number, profile) -> tuple:
    """`(code or None, what is said of it)` of one numbered part."""
    name = f"{node.part.path} ({number.number} {number.revision})"
    new = _side(node, profile)
    if number.frozen is not None:
        changed = unlike(Side(*thawed(number.frozen[0])), new)
        if changed:
            return "release-changed", (f"{name} was released as {file_of(number.number, number.revision)} and has "
                                       f"changed: {_listed(changed)}; give it its next revision, was=\"{number.revision}\"")
        return None, f"{name} is as released"
    if number.earlier is None:
        return None, f"{name} is not released yet"
    old = Side(*thawed(number.earlier[0]))
    broken = breaks(old, new, _met(root, node))
    if broken:
        return "release-breaks", (f"{name} does not do wherever {number.was} did: {_listed(broken)}; undo that, or give "
                                  "it a new part number")
    more = grown(old, new)
    grew = f", though it is larger by {num(more)}mm³, so the overlap checks of its assemblies are to be run" if more else ""
    back = breaks(new, old, [])  # and the other way: parts made to the old one, in stock
    stock = f"; it asks more than {number.was}, so parts made to {number.was} may not do for it" if back else ""
    return None, f"{name} is not released yet and does wherever {number.was} did{grew}{stock}"


def run(node, decl, call):
    said = []
    for leaf in leaves(node).values():
        number = number_of(leaf.part)
        if number is not None:
            said.append(judged(node, leaf, number, call.profile))
    failed = [(code, text) for code, text in said if code]
    if failed:
        return check_result(node, decl, FAIL, "; ".join(t for _, t in failed), code=failed[0][0])
    text = "; ".join(t for _, t in said) or f"no part of {node.part.path} has a part number (release.part_number)"
    return check_result(node, decl, PASS, text)
