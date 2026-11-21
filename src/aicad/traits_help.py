"""`aicad help traits` (open core spec §4.6): the core's part traits, then each kit's, each with the catalogue's classes
that declare it, then the capabilities the core's checks read a kit's trait by. Pure Python: never imports OCP or the
kernel."""
import textwrap

from aicad import kit as registry, traits
from aicad.library.builtin import _parts
from aicad.traits import Trait


def declared_by() -> dict:
    """trait name -> the catalogue's part classes that declare it (`aicad.library`: aicad's, `aicad.parts`' and every
    kit's), by name, in the catalogue's order."""
    out: dict = {}
    for entry, cls in _parts():
        for name in getattr(cls, "traits", None) or ():
            if isinstance(cls, type) and "traits" in vars(cls):
                out.setdefault(name, []).append(entry.name)
    return out


def _entry(t: Trait, by: dict) -> list:
    lines = [t.name]
    texts = (t.means, *((f"provides: {t.provides}",) if t.provides else ()),
             *((f"catalogue: {', '.join(by[t.name])}",) if by.get(t.name) else ()),
             *((f"capabilities: {', '.join(sorted(t.capabilities))}",) if t.capabilities else ()))
    for text in texts:
        lines += textwrap.wrap(text, 116, initial_indent="    ", subsequent_indent="      ")
    return lines


def traits_text() -> str:
    """`aicad help traits`: the core's traits, then each kit's, then the capabilities the core's checks read."""
    traits.load()
    by = declared_by()
    lines = ["aicad part traits: what a part is to the engineering checks. A class declares its own, e.g.",
             '  traits = frozenset({"foot"})', "and provides what the trait lists; the catalogue's parts declare "
             "theirs.", "A kit adds its own (Kit(traits=...)); a check of the core reads a kit's by the capabilities "
             "it declares.", "", "The core's:"]
    for t in traits.CORE.values():
        lines += _entry(t, by)
    for kit in registry.KITS.values():
        if kit.traits:
            lines += ["", f"The {kit.name} kit's ({kit.module}):"]
            for t in kit.traits:
                lines += _entry(t, by)
    lines += ["", "Capabilities (a trait declares them; the core's checks ask for any trait declaring one):"]
    for name, means in traits.CAPABILITIES.items():
        lines.append(name)
        lines += textwrap.wrap(means, 116, initial_indent="    ", subsequent_indent="      ")
    return "\n".join(lines)
