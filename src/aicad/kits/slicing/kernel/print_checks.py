"""`slicing.prints_ok` and `slicing.least_touching_ok` measured, and what the export asks of the same slice: a printed
part's body turned the way it prints, sliced (`print_of`), the other ways up worth it (`other_ways`), and all that is wrong with the
file (`wrong_with`)."""
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import numpy as np

from aicad.checks import FAIL, PASS, Input
from aicad.core.graph import ModelError
from aicad.core.part import Port, port_origin
from aicad.core.units import mm2
from aicad.core.units import s as second
from aicad.errors import AicadError
from aicad.kernel.common import find_node
from aicad.kernel.export import print_trsf
from aicad.kernel.faces import FaceKey, faces_of
from aicad.kernel.lint_common import face_names
from aicad.kernel.measure.base import check_result
from aicad.kernel.plan_sections import joined, sections_at
from aicad.kernel.triangulate import face_meshes
from aicad.kits.slicing.laid_reading import PrintRules
from aicad.kits.slicing.printer_profiles import filament_config, resin_config
from aicad.kits.slicing.slicer_ask import PLAY, PRUSASLICER, SliceAsk, SlicedPart, sliced
from aicad.kits.slicing.ways_up import likely_ways, turn_to_fit, turned
from aicad.process import material_of, print_direction_of, process_of, processes
from aicad.profile import find_root
from aicad.strength.frame import usable_cores

CHORD, TURN = 0.01, 0.1  # mm, rad: the triangles sliced
PLACES = 1500  # at most, of where supports touch, whose faces are looked up
SMALLEST = 0.2, 1.0  # mm², mm³: what is less than this is a rounding of the cells, not a fault
TRIED = 4  # other ways up sliced, at most
LESS = 0.9, 1.0  # another way up touches less: under this share of it, and by this much (mm²) at least
UNTRIED = "checked in simulation only, never printed"


@dataclass(eq=False)
class Printing:
    """One part to slice: its `node`, the `ask` (`part`: what came back, sliced when it is first read); the `turn` and `shift` that stand
    it on the bed, turned there by `degrees` where it is too long for it as it is; its `faces`, their triangles and which face each is
    of; the `density` (g/mm³) of what it is printed in."""

    node: object
    ask: SliceAsk
    turn: np.ndarray
    shift: np.ndarray
    degrees: float
    faces: list
    owner: np.ndarray
    density: float
    direction: tuple

    @cached_property
    def part(self) -> SlicedPart:
        return sliced(self.ask)

    def in_part(self, at) -> tuple:
        """A place on the bed, on the part's own body."""
        return tuple((np.asarray(at, float) - self.shift) @ self.turn)

    def said(self) -> str:
        """The print in a line."""
        if not self.part.data:
            return "not sliced: it does not fit the printer"
        s, grams = self.part, self.part.solid * self.density
        held = f", {s.support * self.density:.3g}g of it supports" if s.support > 0 else ", no supports"
        spun = f", turned {self.degrees:g}deg on the bed to fit it" if self.degrees else ""
        return f"{hours(s.seconds)}, {grams:.3g}g{held}{spun}"

    @cached_property
    def touched(self) -> dict:
        """`{face number: mm² of it that supports touch}`."""
        return _touched(self)


def hours(seconds: float) -> str:
    h, m = divmod(round(seconds / 60), 60)
    return f"{h}h {m}min" if h else f"{m}min"


def _folder(part) -> Path | None:
    """The project's folder: the one with project.toml, from the file the part's class is in."""
    file = getattr(sys.modules.get(type(part).__module__), "__file__", None)
    return None if file is None else find_root(Path(file).parent)


def _config(part, profile) -> tuple:
    """`(the configuration, whether it is resin, the material's density (g/mm³), the rules, the degrees from upright past which it
    is held up)`."""
    kind, material = processes()[process_of(part, profile).value], material_of(part, profile)
    asked, tool = profile.settings("slicing"), profile.settings("slicing").tool.value
    if material.density is None:
        raise ModelError(f"{part.path} has no density to weigh its print by: give its material one", code="bad-check-args")
    density, program = material.density.value, PRUSASLICER.found()
    if kind.extruded:
        fdm = profile.settings("fdm")
        wide = fdm.nozzle.value
        rules = PrintRules(wide=2 * wide, near=0.75 * wide, gap=0.625 * wide, reach=asked.max_bridge.value / 2, tool=tool)
        return filament_config(asked, fdm, material.value, density, _folder(part), program), False, density / 1000, rules, \
            fdm.max_overhang.value
    if kind.settings == "sla":
        from aicad.kits.resin.resin_settings import for_part

        sla, _ = for_part(part, profile)
        rules = PrintRules(wide=0.0, near=0.15, gap=0.0, reach=sla.max_bridge.value / 2, tool=tool)
        return resin_config(asked, sla, density, _folder(part), program), True, density / 1000, rules, sla.max_overhang.value
    raise ModelError(f"slicing.prints_ok is for filament (\"fdm\") and resin (\"sla\") prints, and {part.path} is {kind.kind!r}"
                     + (": loose powder holds a sintered part up, so it needs no supports, and the shop that prints it slices it"
                        if kind.printed else ""), code="bad-check-args", path=part.path)


def print_of(node, profile, supports: str, direction=None) -> Printing:
    """`node`'s part sliced the way it prints (`direction`: another), once for what it is sliced with."""
    if node.local_body is None:
        raise ModelError(f"{node.part.path} has no body of its own to print: name the part itself", code="needs-body", path=node.part.path)
    direction = tuple(print_direction_of(node.part, profile).value) if direction is None else direction
    config, resin, density, rules, overhang = _config(node.part, profile)
    kept, key = node.__dict__.setdefault("_sliced", {}), (supports, direction, config.named, config.text(), density, rules, overhang)
    if key not in kept:
        kept[key] = _print_of(node, config, resin, density, rules, overhang, supports, direction)
    return kept[key]


def _print_of(node, config, resin: bool, density: float, rules, overhang: float, supports: str, direction: tuple) -> Printing:
    shape = node.local_body.shape
    t = print_trsf(shape, direction)
    place = np.array([[t.Value(i, j) for j in (1, 2, 3)] for i in (1, 2, 3)])
    faces, nodes, corners, owner, n = faces_of(shape), [], [], [], 0
    for i, mesh in enumerate(face_meshes(faces, CHORD, TURN)):
        if mesh is None:
            raise ModelError(f"{node.part.path}: a face of it gives no triangles to slice", code="needs-body", path=node.part.path)
        nodes.append(mesh[0])
        corners.append(mesh[1] + n)
        owner.append(np.full(len(mesh[1]), i))
        n += len(mesh[0])
    points, corners = joined(np.concatenate(nodes)), np.concatenate(corners)

    def stood(turn: np.ndarray) -> tuple:
        at = points @ turn.T
        low, high = at.min(axis=0), at.max(axis=0)
        shift = -np.array([(low[0] + high[0]) / 2, (low[1] + high[1]) / 2, low[2]])
        mesh = (at + shift)[corners]
        return SliceAsk(mesh, lambda heights: sections_at(mesh, heights), config, resin, supports, overhang, rules), turn, shift
    ask, turn, shift = stood(place)
    if degrees := turn_to_fit(ask.mesh, ask.past):
        ask, turn, shift = stood(turned(degrees) @ place)
    return Printing(node, ask, turn, shift, degrees, faces, np.concatenate(owner), density, direction)


def _touched(printing: Printing) -> dict:
    spots, found = printing.part.found.touches, {}
    if not len(spots):
        return found
    pick = np.linspace(0, len(spots) - 1, min(len(spots), PLACES)).astype(int)
    share = len(spots) * printing.part.found.cell / len(pick)
    for i in np.array_split(spots[pick], max(1, len(pick) // 100)):
        near = np.argmin(_from_triangles(i, printing.ask.mesh), axis=1)
        for face in printing.owner[near]:
            found[int(face)] = found.get(int(face), 0.0) + share
    return dict(sorted(found.items(), key=lambda f: -f[1]))


def _from_triangles(points: np.ndarray, triangles: np.ndarray) -> np.ndarray:
    """How far (squared, mm²) each of `points` (n, 3) is from each of `triangles` (m, 3, 3): (n, m)."""
    a, ab, ac = triangles[:, 0], triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    normal = np.cross(ab, ac)
    size = np.maximum(np.einsum("mk,mk->m", normal, normal), 1e-18)
    ap = points[:, None] - a
    v = np.einsum("nmk,mk->nm", np.cross(ap, ac), normal) / size
    w = np.einsum("nmk,mk->nm", np.cross(ab, ap), normal) / size
    out = np.where((v >= 0) & (w >= 0) & (v + w <= 1), np.einsum("nmk,mk->nm", ap, normal) ** 2 / size, np.inf)
    for i in range(3):
        start, along = triangles[:, i], triangles[:, (i + 1) % 3] - triangles[:, i]
        gone = points[:, None] - start
        t = np.clip(np.einsum("nmk,mk->nm", gone, along) / np.maximum(np.einsum("mk,mk->m", along, along), 1e-18), 0, 1)
        out = np.minimum(out, ((gone - t[..., None] * along) ** 2).sum(axis=2))
    return out


def clean_faces(root, decl, printing: Printing) -> dict:
    """`{face number: its name}` of the faces `decl` says no support may touch."""
    placed, name, out = {FaceKey(f): i for i, f in enumerate(faces_of(printing.node.body.shape))}, face_names(printing.node), {}
    for what in decl.clean:
        ref = port_origin(what).ref if isinstance(what, Port) else what
        if root.owner_of(ref) is not printing.node:
            raise ModelError(f"{decl.label}: clean= has {what!s}, which is no face of {printing.node.part.path}", code="bad-check-args",
                             source=decl.source)
        numbers = [placed[k] for k in printing.node.faces(ref)]
        if not numbers:
            raise ModelError(printing.node.no_face_message(ref), code="bad-check-args", source=decl.source)
        out |= {i: str(name(printing.faces[i])) for i in numbers}
    return out


def wrong_with(printing: Printing, clean: dict, within=None) -> list:
    """`[(code, words, a place on the body or None)]`: all that is wrong with the sliced file, the gravest first."""
    part, found, out = printing.part, printing.part.found, []
    area, volume = SMALLEST

    def add(code, words, at=None):
        out.append((code, words, None if at is None else printing.in_part(at)))
    if part.cut_off:
        add("print-off-bed", "its supports run off the edge of the screen, which the slicer doesn't say")
    if part.off_bed > PLAY:
        what = "it runs" if printing.ask.over > PLAY else "it fits, but its supports, skirt or brim run"
        add("print-off-bed", f"{what} {part.off_bed:.3g}mm past what the printer reaches")
    if found.missing.worst > area and found.missing.much > volume / 10:
        why = "under a dot of the screen" if printing.ask.resin else f"too thin for a {printing.ask.rules.wide / 2:g}mm nozzle"
        add("print-misses", f"{found.missing.much:.3g}mm³ of the part is not in the file: it is {why} there", found.missing.at)
    if found.adrift.worst > area:
        add("print-in-air", f"{found.adrift.much:.3g}mm² of it starts in mid-air, on nothing", found.adrift.at)
    if found.reaching.at is not None:
        add("print-in-air", f"a layer runs {found.reaching.worst:.3g}mm out over nothing (at most {printing.ask.rules.reach:g}mm: half a "
                            "bridge)", found.reaching.at)
    for name in dict.fromkeys(clean.values()):
        numbers = [i for i, called in clean.items() if called == name]
        much = sum(printing.touched.get(i, 0.0) for i in numbers)
        if much > area / 4:
            its = printing.ask.mesh[np.isin(printing.owner, numbers)]
            spot = found.touches[np.argmin(_from_triangles(found.touches[:PLACES], its).min(axis=1))]
            add("print-supports", f"supports touch {name} over {much:.3g}mm²", spot)
    if found.stuck.worst > volume:
        add("print-supports", f"{found.stuck.much:.3g}mm³ of support is where no straight {printing.ask.rules.tool:g}mm tool gets to it",
            found.stuck.at)
    if within is not None and part.seconds > within.value:
        add("print-slow", f"it takes {hours(part.seconds)}, over {hours(within.value)}")
    return out


def other_ways(printing: Printing, profile, supports: str, clean: dict, within=None) -> list:
    """The part sliced other ways up that fit the printer and leave nothing wrong, the one its supports touch least first."""
    ask, body = printing.ask, (printing.ask.mesh - printing.shift) @ printing.turn

    def fits(way: tuple) -> bool:
        side = np.linalg.svd(np.array([way]))[2][1:]
        across = body.reshape(-1, 3) @ np.vstack((side, way)).T
        return ask.past(np.ptp(across @ turned(turn_to_fit(across[None], ask.past)).T, axis=0)) <= 0
    others = []
    for way in likely_ways(body, ask.resin, ask.overhang, np.isin(printing.owner, list(clean)), TRIED, fits, printing.direction):
        way = tuple(int(v) if v == round(v) else v for v in np.round(way, 4).tolist())
        others.append(print_of(printing.node, profile, supports, way))

    def answered(other: Printing) -> bool:
        try:
            return bool(other.part.data)
        except AicadError:  # no answer that way up: not one to name
            return False
    with ThreadPoolExecutor(max_workers=max(1, usable_cores() - 1)) as pool:
        kept = list(pool.map(answered, others))
    good = [p for p, got in zip(others, kept) if got and not wrong_with(p, clean, within)]
    return sorted(good, key=lambda p: (p.part.found.touch, p.part.support))


def _named(other: Printing) -> str:
    return (f"print_direction = {other.direction} ({_touch(other)}; {other.said()}); it turns the layers too, so check its strength again")


def _touch(printing: Printing) -> str:
    much = printing.part.found.touch
    return f"supports touch {much:.3g}mm² of it" if much else "no support touches it"


def _inputs(printing: Printing) -> tuple:
    named, part = printing.ask.config.named, printing.part
    return (Input("printer", named or "a plain one of [fdm]'s or [sla]'s size", "derived" if named else "assumed",
                  "[slicing]" if named else "no printer is named in [slicing]: its time is a guess, and no file is written"),
            Input("print", printing.said(), "derived", "the sliced file"),
            Input("held by", part.held, "derived", "what was asked of the slicer"),
            Input("hangs free", f"{part.found.hangs:.2g}mm at most from what holds it", "derived", "the sliced file"),
            Input("touched", _touching(printing), "derived", "the sliced file, over the part's own faces"), *part.inputs)


def measure_least(node, decl, call):
    """`slicing.least_touching_ok`: no other way up sliced has supports that touch the part clearly less."""
    printing = print_of(find_node(node, decl.part), call.profile, decl.supports)
    clean = clean_faces(node, decl, printing)
    wrong, others, inputs = wrong_with(printing, clean), other_ways(printing, call.profile, decl.supports, clean), _inputs(printing)
    (share, much), touch = LESS, printing.part.found.touch
    if wrong or others and others[0].part.found.touch < min(share * touch, touch - much):
        now = "; ".join(words for _, words, _ in wrong) or _touch(printing)
        said = f"{now}. Less with {_named(others[0])}" if others else f"{now}. No other way up was found that is free of this"
        return check_result(node, decl, FAIL, said, code=wrong[0][0] if wrong else "print-way", inputs=inputs,
                            measured=touch * mm2)
    beside = f" (of the other ways up sliced, the best: {others[0].direction}, {_touch(others[0])})" if others else ""
    return check_result(node, decl, PASS, f"{_touch(printing)}{beside}. {UNTRIED[0].upper()}{UNTRIED[1:]}", touch * mm2, inputs=inputs)


def measure_prints(node, decl, call):
    printing = print_of(find_node(node, decl.part), call.profile, decl.supports)
    clean = clean_faces(node, decl, printing)
    wrong, inputs = wrong_with(printing, clean, decl.within), _inputs(printing)
    if wrong:
        code, _, at = next((w for w in wrong if w[2] is not None), wrong[0])
        said = "; ".join(words for _, words, _ in wrong)
        if {c for c, *_ in wrong} != {"print-slow"}:
            better = other_ways(printing, call.profile, decl.supports, clean, decl.within)
            said += f". None of this is so with {_named(better[0])}" if better else ". No other way up was found that is free of this"
        return check_result(node, decl, FAIL, said, code=wrong[0][0], inputs=inputs,
                            measured=printing.part.seconds * second if printing.part.data else None,
                            location=None if at is None else printing.node.to_world(at))
    return check_result(node, decl, PASS, f"{printing.said()}; {_touching(printing)}. {UNTRIED[0].upper()}{UNTRIED[1:]}",
                        printing.part.seconds * second, decl.within, inputs=inputs)


def _touching(printing: Printing) -> str:
    if not printing.touched:
        return "supports touch no face"
    name, areas = face_names(printing.node), {}
    for i, area in printing.touched.items():
        called = str(name(printing.faces[i]))
        areas[called] = areas.get(called, 0.0) + area
    listed = [f"{called} ({area:.2g}mm²)" for called, area in sorted(areas.items(), key=lambda a: -a[1])]
    return "supports touch " + ", ".join(listed[:3]) + (f" and {len(listed) - 3} more" if len(listed) > 3 else "")


__all__ = ["Printing", "UNTRIED", "clean_faces", "hours", "measure_least", "measure_prints", "other_ways", "print_of", "wrong_with"]
