"""Flexible bodies (open core spec §4.7): one hook, "re-solve this part at each sweep pose", for belts, cables,
sheaths, springs between two parts and drag chains. A part class whose body a sweep may not move rigidly declares it
once, as its `flexible` field (`aicad.core.part_fields`):

    class DragChain(Part):
        flexible = Flexible("aicad.kits.cnc.kernel.chain_body:ChainBody", rolled=True)

- `body`: the `"module:Class"` of its kernel re-solver (an `aicad.kernel.flexible_body.FlexibleBody`), read on first use,
  so a part's module stays pure; None for a body a sweep leaves out (`swept=False`).
- `rolled`: re-solved where a motion's `Roll` puts it (a slide rolls a drag chain's loop at half its travel), so a
  sweep finds every one below its node; else held: re-solved where its holders' moves put it (a belt's wraps and
  clamps, a cable's ends and clips, a member's two ports), when the check lists it (`RigidSweep.belts`).
- `holders`: the `"module:function"` that names the parts holding it, where the part's own `holders` does not (asked
  through `holders(part)`, by the pure checks and the kernel alike).
- `rests`: the `"module:function"`, `rests(part, top)`, that names the parts it is never swept against, since it lies on
  them by design (a belt's wraps), read through `rests(part, top)`.
- `swept`: False for a body whose own units stand for it (a sheath: its member cables).

A part with the `member` trait (two frame ports `ends` and `solve(a, b)`, `aicad.mechanism.member`) is held, by the
core's `MEMBER` re-solver, whether or not its class declares one. The core asks this module, never a part's class:
`of(part)`, `rolled(part)`, `held(part)`, `swept(part)`, and the kernel `body(part)`.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass
from importlib import import_module

from aicad.core.part import port_origin
from aicad.core.part_fields import optional
from aicad.errors import AicadError
from aicad.kit import per_registry
from aicad.traits import has


@dataclass(frozen=True)
class Flexible:
    """How a sweep re-solves a part at each pose (the module docstring)."""

    body: str | None = None
    rolled: bool = False
    swept: bool = True
    holders: str | None = None  # "module:function": the parts that hold it; None: the part's own `holders`
    rests: str | None = None  # "module:function", (part, top): the parts it lies on by design; None: none

    def __post_init__(self):
        """A rolled or held body needs its re-solver; `body` is `"module:Class"`; a rolled one is swept."""
        if self.body is None and (self.rolled or self.swept):
            kind = "rolled" if self.rolled else "held (swept, not rolled)"
            raise AicadError(f"Flexible: a {kind} body needs its re-solver: Flexible(\"module:Class\", ...) naming "
                             f"an aicad.kernel.flexible_body.FlexibleBody; only Flexible(swept=False) has none")
        if self.body is not None and (not isinstance(self.body, str) or self.body.count(":") != 1
                                      or not all(self.body.split(":"))):
            raise AicadError(f"Flexible: body {self.body!r} is not \"module:Class\" (its kernel re-solver)")
        if self.rolled and not self.swept:
            raise AicadError("Flexible: a rolled body is swept: Flexible(..., rolled=True) takes no swept=False")


MEMBER = Flexible("aicad.kernel.member_body:MemberBody", holders="aicad.flexible:end_owners",
                  rests="aicad.flexible:seats")  # the member trait's: its ends and solve(a, b)


def of(part) -> Flexible | None:
    """The part's `Flexible` (its class's `flexible`; a member's `MEMBER`), else None: a rigid body."""
    if part is None:
        return None
    found = optional(type(part), "flexible")  # its class's: never records the part
    if found is None and has(part, "member"):
        return MEMBER
    return found


def rolled(part) -> bool:
    """Whether a motion's roll re-solves `part` (a drag chain on its slide)."""
    found = of(part)
    return found is not None and found.rolled


def held(part) -> bool:
    """Whether `part` is re-solved where its holders' moves put it, when a sweep lists it (a belt, a cable, a
    member), not rolled and swept."""
    found = of(part)
    return found is not None and found.swept and not found.rolled


def end_owners(member) -> tuple:
    """The parts a member's two ports are declared on (a forwarded port followed down to its own)."""
    return tuple(port_origin(p).owner for p in member.ends)


def holders(part) -> tuple:
    """The parts whose moves place a held `part`: a belt's wraps' and clamps', a cable's ends', clips' and chains', a
    member's two ports'. The one answer for whoever asks what bends or carries it."""
    named = of(part).holders
    return tuple(part.holders if named is None else _named(named)(part))


def seats(member, top) -> tuple:
    """What a member is never swept against: its seats (E4: a compression spring's; an extension spring's loops alone
    are its pins', which the kernel's `_Bands.cleared` leaves out: its coil is swept against them), parts only."""
    return tuple(p for p in member.seated_on if p.kind != "assembly")


def rests(part, top) -> tuple:
    """The parts a held `part`, declared in `top` or below, is never swept against: it lies on them by design."""
    named = of(part).rests
    return () if named is None else _named(named)(part, top)


def swept(part) -> bool:
    """Whether a sweep measures `part`'s own units (False: a sheath, whose cables stand for it)."""
    found = of(part)
    return found is None or found.swept


def _named(name: str):
    module, _, attr = name.partition(":")
    return getattr(import_module(module), attr)


@per_registry
def _loaded(name: str):
    return _named(name)()


def body(part):
    """The kernel re-solver of `part` (one per class it names), else None: a rigid body, or one no sweep measures."""
    found = of(part)
    return None if found is None or found.body is None else _loaded(found.body)


__all__ = ["MEMBER", "Flexible", "body", "end_owners", "held", "holders", "of", "rests", "rolled", "seats", "swept"]
