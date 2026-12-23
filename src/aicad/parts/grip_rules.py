"""The grip rules (hardware spec §2): a fastener's length held against the stack it passes, read from the build
(`kernel.grip`) or laid out by `Pivot`. Every length is in mm along the fastener's axis from its head's bearing face.

- A screw or bolt (ISO 4014/4017, or any `aicad.fastener` makes) through a nut: its thread past the nut by at least
  two pitches (ISO's usual one to three); a part-threaded one's thread starting before the nut's face (or the nut is not on thread), and, in a pivot,
  its plain shank through every layer that turns on it (so a fully threaded ISO 4017 bolt is never a pivot's).
- A shoulder bolt (ISO 7379) or a Chicago screw used as a pivot: its shoulder (post) longer than the stack it passes by
  at least the pivot's play (the nut, or the screw, seats on the shoulder's end and leaves the layers free); a shoulder
  bolt's thread then takes its nut with two pitches past it. A clamping Chicago screw's post the maker's 2mm shorter
  than the stack, and short of it by no more than its barrel's thread less one d (its screw must still engage).
- A solid rivet (DIN 660): its length the grip plus 1.3 to 1.6 d for its closing head.
- A blind rivet (ISO 15977): the grip within its length's range (the maker's table).

Each rule names the stock length that fits: the shortest that meets every minimum (a blind rivet's, the one whose range
holds the grip). A length past that one is long when that shorter one also fits. Pure Python."""
from dataclasses import dataclass, field
from aicad.fastener.screw_specs import designation as screw_designation

TOL = 1e-6  # mm: a rule's comparisons (a stack read from the build is good to about 1e-7mm)


@dataclass(frozen=True)
class GripStack:
    """What a fastener passes, along its axis from its head's bearing face (mm): `nut` the nut's bearing face (None:
    no nut), `nut_h` its height, `last` the far face of the last item before the nut (or the end: a rivet's or a
    shoulder's stack), `turning` the far face of the last layer that turns on it (None: none does, or not a pivot),
    `play` the free play a pivot asks for (a shoulder's or a post's over its stack)."""

    nut: float | None = None
    nut_h: float = 0.0
    last: float = 0.0
    turning: float | None = None
    play: float = 0.1


@dataclass(frozen=True)
class GripVerdict:
    """One fastener's grip: `ok`, `message` (plain sentences with numbers), `fits` the stock length that fits (None:
    none does), `grip` (mm) the length it is held against."""

    ok: bool
    message: str
    fits: float | None
    grip: float
    notes: tuple = field(default=())


def _mm(x: float) -> str:
    return f"{round(x, 2) + 0.0:g}mm"


def kind_of(spec) -> str:
    """The rule a spec follows: "hex", "shoulder", "chicago", "rivet" or "blind"."""
    name = type(spec).__name__
    return {"Bolt": "hex", "ShoulderBoltSpec": "shoulder", "ChicagoScrewSpec": "chicago", "RivetSpec": "rivet",
            "BlindRivetSpec": "blind"}[name]


def body_d(spec) -> float:
    """The diameter a fastener of `spec` passes its layers at (mm): a screw's thread, a shoulder, a post, a rivet's
    shank."""
    kind = kind_of(spec)
    return {"hex": lambda: spec.d.value, "shoulder": lambda: spec.shoulder.value,
            "chicago": lambda: spec.barrel.value}.get(kind, lambda: spec.d.value)()


def grip_of(spec, stack: GripStack) -> float:
    """The length a fastener is held against: a hex bolt's head face to nut face; any other's stack."""
    return stack.nut if kind_of(spec) == "hex" and stack.nut is not None else stack.last


def _hex(spec, length: float, s: GripStack, pivot: bool) -> list[tuple[bool, str]]:
    p = spec.pitch.value
    out = []
    if s.nut is None:
        return [(False, "no nut on its axis within its length: a bolt here is held by a nut (Nut), placed "
                        "with Pivot or on its axis")]
    past = length - (s.nut + s.nut_h)
    out.append((past >= 2 * p - TOL, f"its thread runs {_mm(past)} past the nut (at least {_mm(2 * p)}, two "
                                     f"{p:g}mm pitches)"))
    b = spec.b(length)
    if b is None and pivot and s.turning is not None:
        out.append((False, f"it is threaded to its head ({spec.name}), so the thread bears in the layers that turn "
                           f"on it: use ISO 4014 (a plain shank through them) or a shoulder bolt"))
    if b is not None:
        start = length - b
        if start > 0:
            out.append((start <= s.nut + TOL, f"its thread starts {_mm(s.nut - start)} before the nut's face"
                        if start <= s.nut + TOL else f"its thread starts {_mm(start - s.nut)} past the nut's face, "
                                                    f"so the nut cannot reach it"))
            if pivot and s.turning is not None:
                out.append((start >= s.turning - TOL, f"its plain shank ({_mm(start)}) runs past the last layer that "
                            f"turns on it (to {_mm(s.turning)})" if start >= s.turning - TOL else
                            f"its plain shank ({_mm(start)}) ends {_mm(s.turning - start)} inside a layer that turns "
                            f"on it (to {_mm(s.turning)}): the thread bears there"))
        elif pivot and s.turning is not None:
            out.append((False, f"it is threaded to its head ({b:g}mm of thread on a "
                               f"{length:g}mm bolt), so the thread bears in the layers that turn on it: a longer "
                               f"ISO 4014 bolt or a shoulder bolt"))
    return out


def _shoulder(spec, length: float, s: GripStack, pivot: bool, placed: bool = True) -> list[tuple[bool, str]]:
    free = length - s.last
    out = [(free >= s.play - TOL, f"its {length:g}mm shoulder is {_mm(free)} longer than the stack it passes "
                                  f"({_mm(s.last)}; at least the {_mm(s.play)} play)" if free >= -TOL else
            f"its {length:g}mm shoulder is {_mm(-free)} shorter than the stack it passes ({_mm(s.last)}), which it "
            f"would clamp")]
    if s.nut is not None:
        p = spec.pitch.value
        past = spec.thread_length.value - s.nut_h
        out.append((past >= 2 * p - TOL, f"its {spec.thread_length.value:g}mm thread runs {_mm(past)} past the nut "
                                         f"(at least {_mm(2 * p)}, two pitches)"))
        off = s.nut - length
        if placed and abs(off) > 0.1:  # where the nut is, not what length fits
            out.append((False, f"its nut sits {_mm(abs(off))} {'past' if off > 0 else 'short of'} the shoulder's end, "
                               f"where it seats"))
    return out


def _chicago(spec, length: float, s: GripStack, pivot: bool) -> list[tuple[bool, str]]:
    if pivot:
        free = length - s.last
        return [(free >= s.play - TOL, f"its {length:g}mm post is {_mm(free)} longer than the stack it passes "
                                       f"({_mm(s.last)}; at least the {_mm(s.play)} play)" if free >= -TOL else
                 f"its {length:g}mm post is {_mm(-free)} shorter than the stack ({_mm(s.last)}): it clamps the pivot")]
    want = s.last - spec.clamp.value
    out = [(length <= want + TOL, f"its {length:g}mm post is {_mm(s.last - length)} shorter than the stack it "
                                  f"clamps ({_mm(s.last)}; the maker's {spec.clamp.value:g}mm at least)")]
    engage = getattr(spec, "engage", None)
    if engage is not None:  # the screw spans the post's shortfall and still fills one d of the barrel's thread
        d = spec.thread.d.value
        left = engage.value - (s.last - length)
        out.append((left >= d - TOL, f"its screw engages {_mm(left)} of the barrel's {engage.value:g}mm thread (at "
                                     f"least one d, {_mm(d)})" if left > 0 else
                    f"its post is {_mm(s.last - length)} short of the stack, past the barrel's {engage.value:g}mm "
                    f"thread: its screw cannot reach it"))
    return out


def _rivet(spec, length: float, s: GripStack, pivot: bool) -> list[tuple[bool, str]]:
    d = spec.d.value
    lo, hi = spec.allowance
    past = length - s.last
    return [(past >= lo * d - TOL, f"it stands {_mm(past)} past the grip ({_mm(s.last)}) for its closing head "
                                   f"({lo:g} to {hi:g} d: {_mm(lo * d)} to {_mm(hi * d)})")]


def _blind(spec, length: float, s: GripStack, pivot: bool) -> list[tuple[bool, str]]:
    row = next((g for g in spec.grips if abs(g[0] - length) < TOL), None)
    if row is None:
        return [(False, f"{length:g}mm is not a stock length of {spec.name} ({', '.join(f'{g[0]:g}' for g in spec.grips)}mm)")]
    _, a, b = row
    ok = a - TOL <= s.last <= b + TOL
    return [(ok, f"the grip {_mm(s.last)} is {'within' if ok else 'outside'} its {length:g}mm length's range "
                 f"({a:g} to {b:g}mm)")]


RULES = {"hex": _hex, "shoulder": _shoulder, "chicago": _chicago, "rivet": _rivet, "blind": _blind}


def reasons(spec, length: float, stack: GripStack, pivot: bool = False, placed: bool = True) -> list[tuple[bool, str]]:
    """Each rule's `(passes, sentence)` for `spec` at `length` (mm) on `stack`; `placed` False leaves out where the
    parts sit (a shoulder bolt's nut off its shoulder's end), which no length mends."""
    if kind_of(spec) == "shoulder":
        return _shoulder(spec, float(length), stack, pivot, placed)
    return RULES[kind_of(spec)](spec, float(length), stack, pivot)


def meets(spec, length: float, stack: GripStack, pivot: bool = False) -> bool:
    return all(ok for ok, _ in reasons(spec, length, stack, pivot, placed=False))


def fits(spec, stack: GripStack, pivot: bool = False) -> float | None:
    """The stock length that fits: the shortest of `spec.lengths` that meets every rule (a clamping Chicago screw's,
    the longest), or None."""
    lengths = sorted(spec.lengths, reverse=kind_of(spec) == "chicago" and not pivot)
    return next((float(l) for l in lengths if meets(spec, l, stack, pivot)), None)


def designation(spec, length: float) -> str:
    """`ISO 4014 M8 x 80`, `ISO 7379 10 M8 x 40`, `DIN 660 5 x 12`."""
    if kind_of(spec) == "hex":
        return screw_designation(spec, length)
    return f"{spec.name} x {length:g}"


def judge(spec, length: float, stack: GripStack, pivot: bool = False) -> GripVerdict:
    """The grip check's verdict: each rule's sentence; a short or long one says which stock length fits."""
    length = float(length)
    said = reasons(spec, length, stack, pivot)
    fit = fits(spec, stack, pivot)
    grip = grip_of(spec, stack)
    what = "head face to nut face" if kind_of(spec) == "hex" else "the stack it passes"
    head = f"{designation(spec, length)}: grip {_mm(grip)} ({what})"
    bad = [text for ok, text in said if not ok]
    good = [text for ok, text in said if ok]
    if bad:
        where = (f"{designation(spec, fit)} fits, the {'longest' if kind_of(spec) == 'chicago' and not pivot else 'shortest'}"
                 f" stock length that does" if fit is not None else
                 none_fits(spec, stack, pivot))
        return GripVerdict(False, f"{head}; {'; '.join(bad)}: {where}", fit, grip)
    if fit is not None and fit < length - TOL and kind_of(spec) != "blind":
        return GripVerdict(False, f"{head}; {'; '.join(good)}; but it is long: {designation(spec, fit)} fits too, "
                              f"{length - fit:g}mm shorter", fit, grip)
    return GripVerdict(True, f"{head}; {'; '.join(good)}", fit, grip)


def none_fits(spec, stack: GripStack, pivot: bool) -> str:
    """Why no stock length of `spec` fits `stack`: none of its lengths does, or aicad has no stock lengths for it."""
    if not spec.lengths:
        least = "" if stack.nut is None else f" (at least {_mm(stack.nut + stack.nut_h + 2 * spec.pitch.value)}, two " \
                                             f"pitches past its nut)"
        return f"aicad has no stock lengths for {spec.name}: give the length it is sold in, length=...{least}"
    lengths = ", ".join(f"{l:g}" for l in spec.lengths)
    hint = ""
    if kind_of(spec) == "hex" and spec.thread_length is not None and pivot:
        hint = ("; a washer more under the nut moves its face out, so a longer bolt's thread reaches it while its "
                "shank still passes the turning layers")
    return f"no stock length of {spec.name} fits ({lengths}mm){hint}"
