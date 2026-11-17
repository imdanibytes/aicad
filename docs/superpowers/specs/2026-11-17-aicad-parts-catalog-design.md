# The parts catalog (2026-11-17)

Daniel (2026-11-17): "a catalog add on that allows the AI to manage a parts catalog from locally made and remotely
added and built in parts". He defined the parts: built-in means "built in like parametric parts". Remote means a
server that serves a protected catalog, "kinda like a software catalog", not Perforce-style versioning, which belongs
to project work rather than distribution. A part carries its own version, the catalog keeps every published version,
and "our assemblies need to be able to pin them". The work runs in two phases because the scope grew while he
thought it through: phase 1 is one catalog over the built-in and local parts, and phase 2 is the remote index,
versions and pins.

## 1. The model (phase 1, built)

`aicad.library` is a single catalog of `Entry` records collected from `Source`s.

- `Entry`: `id` (unique), `name`, `kind` (a row's kind, or "part"/"assembly"), `origin` ("builtin", "local",
  "remote"), `source`, `summary`, `use` (the import line), `params` (a part class's, with defaults), `words`, `file`,
  `version`.
- `Source(name, origin, entries, summary, get)`: `entries(root)` gives the records, and `get(entry, root)` gives the
  row or the class. A kit or an add-on adds one with `library.register`. The core names none.
- The built-in sources, in order:
  - `rows`: `catalog_search.all_items`, found by `lookup`'s existing rules.
  - `parts`: every `Part` class in the `__all__` of `aicad`, `aicad.parts` and each kit module (each module in
    `aicad.kits`, plus every registered analysis kit's module), and each frozen-dataclass row a kit exports (for
    example `cabinet.GLAND_M16`). A new kit is listed by its exports alone.
  - `project`: the project's own part classes, read by AST and never run. A class counts as a part when a chain of
    its bases reaches `Part`, `Assembly`, `Tool` or a part class aicad exports. Its params are its annotated quantity
    and catalogue-type attributes. `[catalog] local = [...]` in project.toml narrows the folders it reads.
- `search(query)` ranks a whole-name match first, then the rows `lookup` finds, then the remaining entries by how
  many query words they hold. Every query word has to appear in the entry's text.
- `find(name)` and `get(name)` accept an id or a name. A name that several entries share raises `bad-catalog`,
  naming their ids. A local class is imported by its module path while its own project is building, and is
  otherwise loaded the way `aicad build` loads a file.

Front ends: `aicad catalog QUERY` lists the rows as before, then the parts catalog's entries.
`aicad catalog --show NAME` shows one entry with its params. `aicad catalog --sources` lists the sources and their
counts. `--origin builtin|local` narrows a search. The MCP `catalog` tool takes the same options. There is a new
help topic, `aicad help catalog`, and `aicad help --find` searches the catalog's part entries (labelled
`catalog <name>`).

## 2. Phase 2 (built, Daniel's go 2026-11-17 22:01): the remote index, versions and pins

- **Index.** The server publishes a static `index.json` (schema, then each package's versions, and for each version
  its archive, sha256, publication time and entries), plus one zip per release. The entries are in the index, so a
  search works without downloading anything. Any HTTPS server with authentication can host it, and
  `aicad catalog --serve DIR` hosts one for tests and small teams. The token is sent as `Authorization: Bearer`. It
  is read from an environment variable that the source names (`token_env`), is never written into the project, and
  is never sent over plain HTTP except to localhost. Publishing to a server (Daniel, 2026-11-17: "publish to the
  remote repo too") is a `PUT publish/<name>/<version>` with a separate token (`publish_token_env`), so a reader
  can't publish.
- **Packages.** A package is a Python package folder whose `__init__.py` declares `__version__`. Its version lives
  in the part, not in the catalog. `aicad catalog --publish DIR --to SOURCE|INDEX_DIR` freezes that version as a
  release, and a published version can't be published again with different content. An archive is built from its
  files' bytes alone (sorted, with one time stamp), so the same files always give the same sha256.
- **Project side.** `catalog.toml` lists the sources (`[sources.acme] type = "index"`, `url`, `token_env`).
  `catalog.lock` pins each installed package to a version and a sha256. Installs go to
  `<root>/.aicad/catalog/<source>/<package>-<version>/`, one folder per version, so two versions can sit side by
  side. Each is loaded under a module name that includes its version, which means a package imports itself
  relatively.
- **Pins.** An assembly pins in its own source, for example
  `library.get("acme/brackets:LBracket", version="1.2.0")`. The pin checks the lock and the archive's sha256 before
  importing, so a pinned assembly either rebuilds identically or refuses with `catalog-pin`, naming the
  `aicad catalog --install` that fixes it. `--update` installs the latest version beside the locked ones and moves
  no pin. `--install` on its own reinstalls everything the lock lists, which is the first step on a fresh checkout.
- **Source types.** `index` is the built-in source type (http(s) URLs, `file://` URLs and folders). A new protocol, such as FTP or S3, is a
  registered source type and needs no core edit.

## Outcome (phase 1)

Phase 1 adds `aicad.library` (entry, builtin, scan, help), the `catalog` help topic, the `[catalog] local` key,
`bad-catalog`, and the `aicad catalog --show/--sources/--origin` options. The tests are `tests/library/` with
Hypothesis fuzz tests for search, ids and the part-class scan. OCCT IDs 670 to 679 are reserved and none was used.

## Outcome (phase 2)

Phase 2 adds `aicad.library.remote` (the index format, deterministic archives, tree hashes, safe unpacking,
`SourceType` with `register_type`, and `make_server`) and `aicad.library.installs` (`catalog.toml`, `catalog.lock`,
refresh, install, update, uninstall, publish, the `remote` source, and pinned loading). The CLI gains
`aicad catalog --add-source/--remove-source/--refresh/--install/--update/--uninstall/--publish --to/--serve`, and the
MCP `catalog` tool gains `manage`. There is a new error code, `catalog-pin`. Tests: `tests/library/test_remote.py`
covers publish, install and pin over HTTP, two versions side by side, frozen releases, tampered files, tokens, an
index folder, a pinned assembly rebuilt across versions, and archive traversal. The fuzz tests cover version order,
archives and tree hashes.

Carry-overs:
- An index lists the part classes of each package's latest version only. A class that exists only in an older
  version can still be pinned, but search doesn't show it.
- `catalog-pin` is raised when a part file is loaded, so it can't be allowed or turned into a lint.
- The bundled server is plain HTTP. Anything beyond localhost should run behind a TLS reverse proxy.
- There are no signatures yet: sha256 proves a release is the one locked, but not who published it.
- Checked after kit help landed (cd842a3): `builtin.kit_modules` already lists each registered analysis kit, a
  project's too, and `aicad.kit_help.kits()` gives the same modules and prefixes but for three helper modules with no
  parts (weld_frame, wood_common, wood_tenons). Left as it is: a kit without a help.toml still has its parts listed.
- Rows from a project, meaning catalogue rows the project defines itself, are not read yet. Only part classes are.
