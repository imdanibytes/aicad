"""The text of `aicad help fasteners`: the generator, its standards by kind, the designations it reads and the parts
it makes, written from the families themselves (`FAMILIES`), so a standard added is a standard listed. Pure Python."""
from aicad.fastener.families import FAMILIES
from aicad.fastener.stud import STUDS

_HEAD = """aicad fasteners: any standard screw, bolt, nut or washer, made from its standard's table (aicad.fastener)

  from aicad import fastener
  fastener.screw("ISO 4762 M8")            the catalog Bolt of a socket head cap screw (aicad's M8 is this one)
  fastener.screw("M8", head="hex")         by size and head: the default family of that head (ISO 4017)
  fastener.screw("M8x1 button")            a fine pitch (ISO 261's), named by its words
  fastener.screw("1/4-20 SHCS")            inch: ASME B18.3, its UNC or UNF pitch (ASME B1.1)
  fastener.nut("M8 nyloc")                 a NutSpec: ISO 7040; "M8 flange nut", "1/4-20 jam nut", "ISO 4032 M30"
  fastener.washer("ISO 7089 8")            a WasherSpec, by the bolt's d as the standard designates it; "M8 spring"
  fastener.parse("ISO 4017 M10x40")        (spec, length mm): a designation with its length
  fastener.stud("DIN 835 M8")              a StudSpec: its metal end (DIN 835's 2d), the nut end's b by length,
                                           its nut (ISO 4032); fastener.parse_stud("DIN 835 M8x40") with its length
  fastener.sizes("ISO 7380-1")             the sizes a standard lists
  fastener.families("nut")                 every standard of a kind

  A screw is the catalog Bolt every hole takes (hole.clearance(fastener.screw("M6 button"))): its d, pitch, head,
  head size, the nut it takes (its plain hex nut's across flats and height), its clearance holes (ISO 273's
  close/normal/loose; ASME B18.2.8's for inch), its `standard`, `drive`, stock `lengths` (the standard's range on
  its preferred lengths; inch sizes list none) and `form` (what only its geometry needs: a socket's key and depth, a
  hex head's across flats, a set screw's point, its thread length b by length band). Every value cites the page its
  table was read from: aicad catalog "ISO 4762 M8" prints them with their sources.

  The parts (aicad.parts): Screw("ISO 4762 M8", length=30*mm) or Screw("ISO 4017 M8x40"), Nut("ISO 7040 M8"),
  Washer("ISO 7089 8"), Stud("DIN 835 M8x40") (its metal end below z = 0, the face, its nut end of length l
  along +z; ports face, tip, axis). A screw's head bears at z = 0, its shank along +z (a flat or oval head's top face at z = 0,
  as its length is overall); its drive is cut (hex or hexalobular socket, cross recess, slot); thread=True models its
  thread as a true helix over its b (Nut(..., thread=True) taps its bore). Pivot(fastener=..., nut=..., washer=...)
  stacks any of them; grip_ok reads the grip.

  A designation reads: a standard (ISO, DIN, ASME; "DIN 912" is ISO 4762's), the size (M8, M8x1, 1/4-20, #10-32),
  a length (x 30, x 3/4), and words that pick a family when no standard is named (socket, button, flat, hex, set,
  cup point, pan, phillips, torx, nyloc, flange, cap, jam, square, spring, large, wide). A left-hand one (LH) is
  refused: these standards sell right-hand ones.
  A size or pitch a standard does not list is refused naming what there is; so is a length neither in its range nor
  longer on its preferred series (sold to order past the range: ISO 4014 M8x130).

  Made as fixed rows instead, as no standard here makes them: shoulder bolts (ISO 7379), Chicago screws, rivets,
  PEM clinch hardware, thread-forming screws for plastics (EJOT PT), wood screws, T-nuts, lead and ball screw nuts.

The standards"""


def _row(f) -> str:
    also = f" (also {', '.join(f.also)})" if f.also else ""
    sizes = f.sizes
    span = f"{sizes[0]} to {sizes[-1]}" if len(sizes) > 1 else sizes[0]
    words = ", ".join(f.words[:5])
    return f"  {f.standard:<20} {f.title}{also}; {span}; {words}"


def fasteners_text() -> str:
    """The text of `aicad help fasteners` and of `aicad://reference/fasteners` (no trailing newline)."""
    lines = [_HEAD]
    for kind in ("screw", "nut", "washer"):
        for unit in ("metric", "inch"):
            fams = [f for f in FAMILIES.values() if f.kind == kind and f.unit == unit]
            if fams:
                lines.append(f"\n  {kind}s, {unit}:")
                lines.extend(_row(f) for f in fams)

    lines.append("\n  studs, metric:")
    lines.extend(f"  {t.standard:<20} {t.title}; {t.sizes[0]} to {t.sizes[-1]}; stud, {', '.join(t.words)}"
                 for t in STUDS.values())
    return "\n".join(lines)
