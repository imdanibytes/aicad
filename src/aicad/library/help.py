"""`aicad help catalog`: the parts catalog's page. Pure Python."""

PAGE = """\
The parts catalog (aicad.library): one catalog over every source of parts, searched and used the same way.

Sources, each with an origin:
  rows     builtin  aicad's catalogue rows: bolts, inserts, bearings, motors, rails, cables, clips, mains parts, ...
                    (aicad catalog QUERY finds them by its long-standing rules: m3 is the socket head)
  parts    builtin  every part class aicad, aicad.parts and each kit export (Nema, Screw, cabinet.Cabinet,
                    fluid.ORing, mech.CoilSpring, ...), with its params and their defaults; and the rows a kit
                    exports (cabinet.GLAND_M16). A kit is listed by its __all__ alone: nothing to register.
  project  local    your project's own part classes: every Part, Assembly or Tool subclass under the root, read
                    from source and never run ([catalog] local = ["parts", "lib"] in project.toml narrows it)
  remote   remote   the packages of the package indexes catalog.toml lists, as last fetched (--refresh): each part
                    class of a package's latest version, with the versions there are and those the project locked

On the command line:
  aicad catalog QUERY            the rows a query finds (with hole sizes), then the parts catalog's entries: each
                                 entry's kind, name, origin, summary and the line that imports it
  aicad catalog QUERY --origin local     only your project's parts (builtin: aicad's and its kits'; remote)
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

Remote catalogs: a package index, like a software catalog, of published, versioned parts.
  A package is a Python package folder whose __init__.py declares __version__ = "1.2.0" (its version is the part's
  own); it imports itself relatively (from .plates import Plate). Publishing freezes that version as a release: the
  same version again with other content is refused. The index is index.json plus files/<name>-<version>.zip, served
  by any HTTPS server, a shared folder, or aicad catalog --serve.
  aicad catalog --publish brackets --to acme      publish a release to a source (or --to an index folder)
  aicad catalog --add-source acme https://parts.example.com/catalog --token-env ACME_CATALOG_TOKEN
                --publish-token-env ACME_PUBLISH_TOKEN      writes catalog.toml (variable names, never tokens)
  aicad catalog --refresh                         fetch every source's index (a query searches it offline)
  aicad catalog --install acme/brackets@1.2.0     install a release (no @: the latest), checked against the index's
                                                  sha256, and lock it in catalog.lock
  aicad catalog --install                         install every locked release (a fresh checkout's first step)
  aicad catalog --update [acme/brackets]          install the latest beside the versions locked
  aicad catalog --uninstall acme/brackets@1.0.0   drop a release from the lock
  aicad catalog --serve DIR [--port 8765] [--token-env VAR] [--publish-token-env VAR]
                                                  serve an index folder (tests, small teams; TLS in front beyond them)
  A token goes as Authorization: Bearer, read from the variable a source names; a reader's token cannot publish;
  a token never goes over plain http but to this machine. Say which server a token is for in the variable's name
  with _ORIGIN after it, beside the token: ACME_CATALOG_TOKEN_ORIGIN=https://parts.example.com. It is sent nowhere
  else, whatever URL a project's catalog.toml gives, and not at all while that is unset.
  A package is at most 64 MiB (256 MiB and 10,000 files unpacked), and holds no links.

Pinning, in an assembly's own source:
  Plate = library.get("acme/brackets:Plate", version="1.2.0")
  The version must be in catalog.lock and its unpacked files as locked (their sha256), else catalog-pin names the
  install that fixes it: a pinned assembly builds from the same files on every machine, and an update changes no
  build that pins. Each version loads under a name of its own, so two assemblies can pin two versions. Keep
  catalog.toml and catalog.lock in the repository; .aicad/catalog/ is a cache that --install makes again.
  A remote package's code runs when it is got (as a pip package's does): install only sources you trust.

A source of your own (a kit's, an add-on's): library.register(library.Source(name, origin, entries, summary,
get)), `entries` a function of the project root giving Entry records, `get` of an entry and the root giving its
row or class. Another protocol (FTP, an object store) is a source type: library.remote.register_type(
SourceType(name, read, write)). The core names none of them."""


def catalog_text() -> str:
    return PAGE
