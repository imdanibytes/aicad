"""The `thread-engagement` lint (every process, W1 relations spec §5.2, #64.1-2): every `thread` relation of the
build, declared or found (`kernel.related.of_kind`), read for how much thread it engages. A bolt, a plug, a spark
plug, a sensor's spigot and each end of a stud are read alike, with no declaration:

- in a tapped hole, the engaged length is at least `ENGAGE`·d (aicad's judgement, as `screw_fits`' tapped minimum:
  Nord-Lock's 1·d in steel), or the whole thread where the tapped thread is shorter than that; a threaded part
  that carries no load but its seal's (a screw plug, a breather) names its own least, `thread_least()` (mm);
- in a blind tapped hole (drilled to a depth that ends inside its material: one drilled to the far side of a plate
  runs through it, `Engaged.blind`), the threaded end's thread does not run past the hole's thread (it bottoms out:
  on the drill's floor, or in the unthreaded drill below a `thread_length`);
- in a nut, the screw engages the nut's whole thread and its end stands at least one pitch past the nut's far face (a
  cap nut's thread is blind: only the first).

Each finding is a warning at the pair's nearest common assembly, naming both parts, the engaged length against the
least, flagging both (so `allow("thread-engagement", on=<a child holding either>, reason=...)` takes one). A pair a
`threads_mate` declares is its check's (its `engagement=` the least asked): the build drops the lint's finding for it
once the checks are declared (`measured_by_mates`). Strip strength stays with `screw_fits(load=)` and
`thread.clamp_force`.

It reads the relations the build already resolved (`relations(built)`, made once per build): no geometry of its
own."""
from aicad.core.relations import end_part
from aicad.core.units import mm
from aicad.diagnostics import WARNING, Diagnostic
from aicad.kernel.overlaps import _common_path, _pair_under
from aicad.kernel.related import of_kind
from aicad.traits import has

CODE = "thread-engagement"
ENGAGE = 1.0  # ·d: the least engagement in a tapped hole (`aicad.hole.checks.min_engagement`'s tapped, Nord-Lock's)
TOL = 1e-6  # mm: float noise; a fit at its limit passes


def lint(built) -> list[Diagnostic]:
    out = []
    for r in of_kind(built, "thread"):
        e = r.thread
        if e is None:  # a declared pair not on one axis: nothing engaged to read
            continue
        male = end_part(e.threaded)
        female = r.b if male is r.a else r.a
        found = _finding(e, male, female)
        if found is None:
            continue
        message, measured, expected, at = found
        common = _common_path(male.path, female.path)
        out.append(Diagnostic(WARNING, CODE, common, message, source=r.relation._source,
                              measured=round(measured, 6) * mm, expected=expected, location=e.at(at),
                              flags=frozenset({male, female})))
    return out


def _finding(e, male, female) -> tuple | None:
    """`(message, engaged, expected, where along the axis)` of one thread relation's fault, None when it engages
    enough."""
    pitch, label = e.spec.pitch.value, e.spec.label
    engaged, tapped = e.length, e.tapped
    allow = (f"; or allow('{CODE}', on=<the child holding either>, reason=...) where it is meant")
    if has(female, "nut"):
        cap = female.spec.style == "cap"  # a `nut` is an `aicad.fastener` Nut
        short = tapped - engaged > TOL
        stands = e.reach - tapped
        if short or (not cap and stands < pitch - TOL):
            why = []
            if short:
                why.append(f"engages {engaged:.2f}mm of the nut's {tapped:.2f}mm {label} thread")
            if not cap and stands < pitch - TOL:
                why.append(f"its end stands {stands:.2f}mm past the nut's far face (at least a pitch, {pitch:g}mm)"
                           if stands >= 0 else f"its end stops {-stands:.2f}mm short of the nut's far face (it should "
                           f"stand at least a pitch, {pitch:g}mm, past it)")
            fix = (f"a screw {max(pitch - stands, tapped - engaged):.1f}mm longer, or the nut moved onto its thread"
                   if not cap else "a longer screw, or the nut moved onto its thread")
            return (f"{male.path} in {female.path}: {'; '.join(why)}: {fix}{allow}", engaged,
                    f">= {tapped:g}mm, its end a pitch past the far face" if not cap else f">= {tapped:g}mm",
                    min(e.reach, tapped))
        return None
    least, held = least_of(e, male)
    if engaged < least - TOL:
        return (f"{male.path} engages {engaged:.2f}mm of {label} in {_hole(e)}, under the "
                f"{least:.2f}mm it needs ({held}): run it {least - engaged:.2f}mm deeper (a longer thread, the part "
                f"seated further in), or tap the hole deeper{allow}", engaged, f">= {least:g}mm", e.end)
    if e.blind and e.reach > tapped + TOL:
        depth = float(e.hole[0].depth)
        into = ("the unthreaded drill below it" if depth > tapped + TOL else "its floor")
        return (f"{male.path} bottoms out in the blind {_hole(e)}: its {label} thread runs "
                f"{e.reach:.2f}mm in, {e.reach - tapped:.2f}mm past the hole's {tapped:.2f}mm thread into {into}: a "
                f"thread {e.reach - tapped:.1f}mm shorter, or the hole tapped (and drilled) deeper{allow}", e.reach,
                f"<= {tapped:g}mm", tapped)
    return None


def least_of(e, male) -> tuple[float, str]:
    """The least thread (mm) `male` engages in `e`, and where that comes from: `ENGAGE`·d or the part's own least, or
    the whole tapped thread where it is shorter."""
    own = male.thread_least() if callable(getattr(male, "thread_least", None)) else None
    needs = ENGAGE * e.spec.major_d.value if own is None else own
    if e.tapped < needs:
        return e.tapped, f"the hole's {e.tapped:.2f}mm thread"
    return needs, f"its own least, {own:g}mm" if own is not None else f"{ENGAGE:g}·d, Nord-Lock's least in steel"


def _hole(e) -> str:
    """The tapped hole as a message names it: its feature's path, its instance, its number in `at`."""
    holes, index, number = e.hole
    name = holes.path if index is None else f"{holes.path}[{index}]"
    return f"{name} hole {number}" if len(holes.at) > 1 else name


def measured_by_mates(diagnostics: list, mates: list) -> list:
    """`diagnostics` less each `thread-engagement` whose two parts lie, one in each, under a pair of `mates` (a
    declared `threads_mate`'s parts: it measures the engagement itself, its `engagement=` the least)."""
    if not mates:
        return diagnostics
    return [d for d in diagnostics if not (d.code == CODE and len(d.flags) == 2
                                           and any(_pair_under(*d.flags, a, b) for a, b in mates))]


__all__ = ["CODE", "ENGAGE", "lint", "least_of", "measured_by_mates"]
