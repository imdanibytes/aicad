"""Sheaths (sheaths spec §1): the body two or more cables share where they run together, at their bundle's D
(`clip_rules.bundle_d`, Glenair's), so a bundle is drawn as one wire that holds all its members' volumes and each
member breaks out of it on its own. Never written by hand: `Cable` registers one on assignment, as a `Clip` registers
its mount.

- A clip's sheath, `<clip>_sheath`, once two of the assembly's own cables pass a catalogue clip: the clip's straight.
- A span's sheath, `<clip a>_<clip b>_sheath`, once two of them run straight from clip a to clip b (consecutive in
  their `via`, either way round): that free span.

The kernel draws it after its members (`aicad.kits.wiring.kernel.sheath_bodies`), from their solved pieces. Pure Python."""
import math

from aicad.core.part import Part
from aicad.core.units import Quantity
from aicad.flexible import Flexible
from aicad.traits import has


class Sheath(Part):
    """A bundle's body (sheaths spec §1) over `clips`: one catalogue clip (its straight) or two (the span between
    them). Its members are its assembly's cables through it (`members`), its D their bundle's. A child part
    (`process = "none"`), drawn by the kernel; it weighs its members' g/m, so a member's body leaves out what it holds
    and the model weighs what it did."""

    traits = frozenset({"sheath"})  # `aicad.traits`

    process = "none"
    solved_by_owner = True  # the kernel draws it after its members (`cables.kernel.sheath_bodies.wiring_steps`)
    flexible = Flexible("aicad.kits.wiring.kernel.sheath_bodies:SheathBody", swept=False)  # a sweep measures its cables

    def __init__(self, clips):
        super().__init__()
        object.__setattr__(self, "_clips", tuple(clips))

    def build(self):
        """Nothing: the body is the kernel's."""

    def cache_mates(self) -> tuple:
        """Its members (`members`): its body is drawn from their solved pieces (`aicad.check_cache`)."""
        return self.members

    @property
    def clips(self) -> tuple:
        return self._clips

    @property
    def span(self) -> bool:
        """Whether it is a span's sheath (two clips), not a clip's."""
        return len(self._clips) == 2

    @property
    def members(self) -> tuple:
        """Its assembly's cables through it, in tree order: through its clip, or straight between its two clips."""
        owner = self.owner
        if owner is None:
            return ()
        return tuple(c for c in owner.children.values() if has(c, "cable") and passes(c, self._clips))

    @property
    def bundle(self) -> float:
        """mm: its D, `bundle_d` of its members' od (0 with none)."""
        from aicad.kits.wiring.clip_rules import bundle_d

        return bundle_d([c.spec.od.value for c in self.members])

    @property
    def material(self) -> str:
        return "sheath"

    def own_density(self, name: str):
        """Its members' g/m over its section (a member's weight unpublished counts 0, as its own body's does); None for
        any other material."""
        if name != "sheath":
            return None
        members = self.members
        return Quantity(density([c.spec.od.value for c in members],
                                [c.spec.g_per_m.value if c.spec.g_per_m is not None else 0.0 for c in members]),
                        "density")


def density(ods, g_per_m) -> float:
    """g/cm³: cables of `ods` (mm) weighing `g_per_m` each (g/m), over their bundle's section (g/m over mm² is
    g/cm³); 0 with none."""
    from aicad.kits.wiring.clip_rules import bundle_d

    d = bundle_d(ods)
    return sum(g_per_m) / (math.pi * (d / 2) ** 2) if d > 0 else 0.0


def passes(cable, clips) -> bool:
    """Whether `cable` passes `clips`: one clip in its `via`; two clips consecutive in it, either way round."""
    via = cable.via
    if len(clips) == 1:
        return any(v is clips[0] for v in via)
    a, b = clips
    return any((x is a and y is b) or (x is b and y is a) for x, y in zip(via, via[1:]))


def is_sheath(part) -> bool:
    return isinstance(part, Sheath)


def sheath_name(assembly, clips) -> str:
    """`<clip>_sheath`, `<clip a>_<clip b>_sheath`: each clip by its path below `assembly`, dots as underscores."""
    def below(clip):
        return clip.path[len(assembly.path) + 1:].replace(".", "_")

    return "_".join(below(c) for c in clips) + "_sheath"


def sheaths_of(assembly) -> tuple:
    """`assembly`'s own sheaths, in tree order."""
    return tuple(c for c in assembly.children.values() if is_sheath(c))


def register(assembly, cable) -> None:
    """Register the sheaths `cable` (just assigned to `assembly`) makes: one per catalogue clip it passes that another
    of `assembly`'s cables passes, one per pair of consecutive clips another runs straight between too; once each."""
    from aicad.kits.wiring.clips import is_clip

    others = [c for c in assembly.children.values() if has(c, "cable") and c is not cable]
    if not others:
        return
    have = {tuple(id(c) for c in s.clips) for s in sheaths_of(assembly)}
    via = cable.via
    wanted = [(v,) for v in via if is_clip(v)]
    wanted += [(x, y) for x, y in zip(via, via[1:]) if is_clip(x) and is_clip(y)]
    for clips in wanted:
        ids = tuple(id(c) for c in clips)
        if ids in have or ids[::-1] in have or not any(passes(o, clips) for o in others):
            continue
        setattr(assembly, sheath_name(assembly, clips), Sheath(clips))
        have.add(ids)
