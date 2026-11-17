"""`aicad help catalog`: the parts catalog's page. Pure Python."""

PAGE = """\
The parts catalog (aicad.library): one catalog over every source of parts, searched and used the same way.

Sources, each with an origin:
  rows     builtin  aicad's catalogue rows: bolts, inserts, bearings, motors, rails, cables, clips, mains parts, ...
                    (aicad catalog QUERY finds them by its long-standing rules: m3 is the socket head)
  parts    builtin  every part class aicad, aicad.parts and each kit export (Nema, HexBolt, cabinet.Cabinet,
                    fluid.ORing, mech.CoilSpring, ...), with its params and their defaults; and the rows a kit
                    exports (cabinet.GLAND_M16). A kit is listed by its __all__ alone: nothing to register.
  project  local    your project's own part classes: every Part, Assembly or Tool subclass under the root, read
                    from source and never run ([catalog] local = ["parts", "lib"] in project.toml narrows it)

On the command line:
  aicad catalog QUERY            the rows a query finds (with hole sizes), then the parts catalog's entries: each
                                 entry's kind, name, origin, summary and the line that imports it
  aicad catalog QUERY --origin local     only your project's parts (builtin: only aicad's and its kits')
  aicad catalog --show NAME      one entry: its id, summary, params with their defaults, file and use line
  aicad catalog --sources        the sources and their counts
  --json on any of them gives the entries as data (id, name, kind, origin, source, summary, use, params, words,
  file, version)

In Python (a part file, a script or an agent):
  from aicad import library
  library.search("gland m16")    entries, best first (a whole name first, then the rows lookup finds, then the
                                 rest by how many of the words they hold)
  library.get("Nema")            the class of a part class, the row of a row
  library.get("Knob")            your project's Knob: inside a build of the project, its module (parts.knob);
                                 elsewhere loaded as aicad build loads a file
  library.find(NAME)             the Entry; a name two entries share is refused (bad-catalog) with their ids:
                                 give an id (project:parts/knob.py:Knob, aicad.kits.cabinet:Cabinet, bolt:M3)
  library.entries(origin="local")   every entry of an origin or a source

A source of your own (a kit's, an add-on's): library.register(library.Source(name, origin, entries, summary,
get)), `entries` a function of the project root giving Entry records, `get` of an entry and the root giving its
row or class. The core names no source. The "remote" origin is kept for a package index of published,
versioned parts (not yet built)."""


def catalog_text() -> str:
    return PAGE
