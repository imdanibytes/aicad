"""The project's side of remote catalogs: its sources (`catalog.toml`), the releases it installed and pinned
(`catalog.lock`), the `remote` source's entries, and loading a pinned part (`aicad.library.remote` has the index).

    catalog.toml     [sources.acme]  type = "index", url = "https://parts.example.com/catalog",
                                     token_env = "ACME_CATALOG_TOKEN", publish_token_env = "ACME_PUBLISH_TOKEN"
    catalog.lock     {"schema": 1, "installed": [{"source", "package", "version", "sha256", "tree"}, ...]}
    .aicad/catalog/<source>/index.json              the index as last fetched (`refresh`): searched offline
    .aicad/catalog/<source>/<package>-<version>/    an installed release, unpacked

Both files are the project's, kept in its repository; `.aicad/` is a cache, made again from them by `install`.
An assembly pins in its own source, `library.get("acme/brackets:Plate", version="1.2.0")`: that version must be in
the lock, and its files as locked (the tree's sha256), else `catalog-pin` names the install that fixes it. So a pinned
assembly builds from the same files on every machine, and an `update` changes no build that pins.

Pure Python: never imports OCP or `aicad.kernel`."""
import hashlib
import importlib.util
import json
import re
import sys
import tomllib
from importlib import import_module
from pathlib import Path

from aicad.library import remote
from aicad.library.entry import CatalogEntry, LibraryError
from aicad.library.remote import CatalogPinError
from aicad.library.scan import project_root

CONFIG = "catalog.toml"
LOCK = "catalog.lock"
CACHE = Path(".aicad") / "catalog"
_KEYS = ("type", "url", "token_env", "publish_token_env")
_ENV = re.compile(r"[A-Z_][A-Z0-9_]*")
_MCP_TOKEN_ENV = re.compile(r"^(?:AICAD_CATALOG_[A-Z0-9_]+|[A-Z0-9_]+_CATALOG_(?:PUBLISH_)?TOKEN)$")


# --- catalog.toml --------------------------------------------------------------------------------------------------


def config(root: Path) -> dict:
    """name -> {type, url, token_env?, publish_token_env?}: the sources `catalog.toml` lists ({} without one)."""
    path = Path(root) / CONFIG
    if not path.is_file():
        return {}
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as err:
        raise LibraryError(f"{CONFIG}: {err}") from None
    out = {}
    for name, table in (data.get("sources") or {}).items():
        remote.check_name(name, "source")
        if not isinstance(table, dict) or set(table) - set(_KEYS) or not isinstance(table.get("url"), str):
            raise LibraryError(f"{CONFIG} [sources.{name}]: keys {', '.join(_KEYS)} (url required)")
        kind = table.get("type", "index")
        if kind not in remote.TYPES:
            raise LibraryError(f"{CONFIG} [sources.{name}]: type {kind!r} is none of {', '.join(remote.TYPES)}")
        out[name] = {"type": kind, **{k: v for k, v in table.items() if k != "type"}}
    return out


def _write_config(root: Path, sources: dict) -> None:
    lines = ["# the parts catalog's remote sources (aicad help catalog); tokens are read from the variables named",
             ""]
    for name, table in sources.items():
        lines.append(f"[sources.{name}]")
        lines += [f"{k} = {json.dumps(table[k])}" for k in _KEYS if table.get(k)]
        lines.append("")
    (Path(root) / CONFIG).write_text("\n".join(lines), encoding="utf-8")


def add_source(root: Path, name: str, url: str, token_env: str | None = None, publish_token_env: str | None = None,
               kind: str = "index") -> dict:
    remote.check_name(name, "source")
    for env in (token_env, publish_token_env):
        if env is not None and not _ENV.fullmatch(env):
            raise LibraryError(f"token_env {env!r}: the NAME of an environment variable (ACME_CATALOG_TOKEN), never "
                               "the token itself")
    if kind not in remote.TYPES:
        raise LibraryError(f"source type {kind!r} is none of {', '.join(remote.TYPES)}")
    sources = config(root)
    sources[name] = {"type": kind, "url": url, "token_env": token_env, "publish_token_env": publish_token_env}
    _write_config(root, sources)
    return sources[name]


def remove_source(root: Path, name: str) -> None:
    sources = config(root)
    if name not in sources:
        raise LibraryError(f"no catalog source {name!r} in {CONFIG}")
    del sources[name]
    _write_config(root, sources)
    (Path(root) / CACHE / name / remote.INDEX).unlink(missing_ok=True)


def _source(root: Path, name: str) -> dict:
    sources = config(root)
    if name not in sources:
        listed = ", ".join(sources) or "none yet: aicad catalog --add-source NAME URL"
        raise LibraryError(f"no catalog source {name!r} in {CONFIG} (sources: {listed})")
    return sources[name]


def _url(root: Path, url: str) -> str:
    """A folder given relative (`../index`) is relative to the project root, not the working directory."""
    local = remote._local(url)
    return str(Path(root) / local) if local is not None and not local.is_absolute() and "://" not in url else url


def _read(root: Path, name: str, path: str) -> bytes:
    s = _source(root, name)
    return remote.TYPES[s["type"]].read(_url(root, s["url"]), path, remote.token(s.get("token_env")))


# --- the index, cached ---------------------------------------------------------------------------------------------


def refresh(root: Path, name: str | None = None) -> dict:
    """Fetch each source's index (or `name`'s) into the cache: name -> its package count. `name`'s failure raises;
    with every source, one that fails is reported (name -> "error: ...") and the others are fetched."""
    if name is None:
        out = {}
        for source in config(root):
            try:
                out.update(refresh(root, source))
            except LibraryError as err:
                out[source] = f"error: {err}"
        return out
    out = {}
    for source in [name]:
        index = remote.check_index(json.loads(_read(root, source, remote.INDEX)), f"{source}'s {remote.INDEX}")
        folder = Path(root) / CACHE / source
        folder.mkdir(parents=True, exist_ok=True)
        (folder / remote.INDEX).write_text(json.dumps(index, sort_keys=True), encoding="utf-8")
        out[source] = len(index["packages"])
    return out


def cached(root: Path, name: str) -> dict | None:
    path = Path(root) / CACHE / name / remote.INDEX
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def _index(root: Path, name: str) -> dict:
    return cached(root, name) or (refresh(root, name) and cached(root, name))


def split(spec: str) -> tuple[str, str, str | None]:
    """`"acme/brackets@1.2.0"` -> ("acme", "brackets", "1.2.0"); the version optional."""
    m = re.fullmatch(r"([a-z][a-z0-9_-]*)/([a-z_][a-z0-9_]*)(?:@(\S+))?", spec or "")
    if not m:
        raise LibraryError(f"{spec!r}: a package is SOURCE/NAME, a release SOURCE/NAME@VERSION (acme/brackets@1.2.0)")
    return m.group(1), m.group(2), m.group(3)


def releases(root: Path, source: str, package: str) -> dict:
    index = _index(root, source)
    if package not in index["packages"]:
        have = ", ".join(sorted(index["packages"])) or "none"
        raise LibraryError(f"{source} has no package {package!r} (it has: {have}; aicad catalog --refresh fetches "
                           "its index again)")
    return index["packages"][package]["versions"]


def latest(versions) -> str:
    return max(versions, key=remote.version_key)


# --- catalog.lock --------------------------------------------------------------------------------------------------


def lock(root: Path) -> list[dict]:
    path = Path(root) / LOCK
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema") != 1 or not isinstance(data.get("installed"), list):
        raise LibraryError(f"{LOCK}: not a catalog lock (schema 1, installed)")
    return data["installed"]


def _write_lock(root: Path, rows: list[dict]) -> None:
    rows = sorted(rows, key=lambda r: (r["source"], r["package"], remote.version_key(r["version"])))
    (Path(root) / LOCK).write_text(json.dumps({"schema": 1, "installed": rows}, indent=1, sort_keys=True) + "\n",
                                   encoding="utf-8")


def folder_of(root: Path, source: str, package: str, version: str) -> Path:
    return Path(root) / CACHE / source / f"{package}-{version}"


def install(root: Path, spec: str) -> dict:
    """Install a release (`acme/brackets@1.2.0`; no version: the latest), check its archive against the index's
    sha256 and its files against the tree, and lock it. A release the lock has: unpacked again only if missing or
    changed, and refused if the index now gives it other bytes (a frozen release that changed)."""
    source, package, version = split(spec)
    versions = releases(root, source, package)
    version = version or latest(versions)
    if version not in versions:
        raise LibraryError(f"{source}/{package} has no version {version} (it has: {', '.join(versions)})")
    release = versions[version]
    rows = lock(root)
    held = next((r for r in rows if (r["source"], r["package"], r["version"]) == (source, package, version)), None)
    if held is not None and held["sha256"] != release["sha256"]:
        raise CatalogPinError(f"{source}/{package} {version}: the index's archive is not the one locked ({held['sha256'][:12]}"
                       f" locked, {release['sha256'][:12]} served): a published release changed; ask its publisher")
    target = folder_of(root, source, package, version)
    if held is None or not (target / package).is_dir() or remote.tree_hash(target / package) != held["tree"]:
        data = _read(root, source, release["file"])
        if hashlib.sha256(data).hexdigest() != release["sha256"]:
            raise CatalogPinError(f"{source}/{package} {version}: the archive's sha256 is not the index's")
        remote.remove_tree(target)
        remote.unpack(data, target, package)
        if remote.tree_hash(target / package) != release["tree"]:
            remote.remove_tree(target)
            raise CatalogPinError(f"{source}/{package} {version}: its files are not the index's tree")
    row = {"source": source, "package": package, "version": version, "sha256": release["sha256"],
           "tree": release["tree"]}
    _write_lock(root, [r for r in rows if r is not held] + [row])
    return row


def install_locked(root: Path) -> list[dict]:
    """Install every release the lock pins (a fresh checkout's first step)."""
    return [install(root, f"{r['source']}/{r['package']}@{r['version']}") for r in lock(root)]


def update(root: Path, spec: str | None = None) -> list[dict]:
    """Install the latest version of each locked package (or `spec`'s), beside the versions locked: an assembly that
    pins an older one still builds it; `uninstall` drops it."""
    if spec is not None:
        source, package, _ = split(spec)
        refresh(root, source)
        return [install(root, f"{source}/{package}")]
    pairs = sorted({(r["source"], r["package"]) for r in lock(root)})
    for source in sorted({s for s, _ in pairs}):
        refresh(root, source)
    return [install(root, f"{s}/{p}") for s, p in pairs]


def uninstall(root: Path, spec: str) -> dict:
    source, package, version = split(spec)
    rows = lock(root)
    gone = [r for r in rows if (r["source"], r["package"]) == (source, package) and version in (None, r["version"])]
    if not gone:
        raise LibraryError(f"{spec} is not in {LOCK}")
    for r in gone:
        remote.remove_tree(folder_of(root, source, package, r["version"]))
    _write_lock(root, [r for r in rows if r not in gone])
    return {"removed": [f"{r['source']}/{r['package']}@{r['version']}" for r in gone]}


def publish(root: Path | None, folder: Path, to: str) -> dict:
    """Publish a package folder's `__version__` as a frozen release: `to` a source in catalog.toml (its type's
    write, with its publish token) or an index folder."""
    folder = Path(folder).resolve()
    name = remote.check_name(folder.name)
    version = remote.package_version(folder)
    data = remote.archive(folder)
    sources = config(root) if root is not None else {}
    if to in sources:
        s = sources[to]
        kind = remote.TYPES[s["type"]]
        if kind.write is None:
            raise LibraryError(f"catalog source {to!r} ({s['type']}) cannot be published to")
        release = kind.write(_url(root, s["url"]), name, version, data, remote.token(s.get("publish_token_env")))
    else:
        if not Path(to).is_dir() and "/" not in to and "\\" not in to:
            raise LibraryError(f"--to {to!r}: a source in {CONFIG} or an index folder (sources: "
                               f"{', '.join(sources) or 'none'})")
        release = remote.add_release(Path(to), name, version, data)
    return {"package": name, "version": version, "sha256": release["sha256"], "to": to}


# --- the remote source ---------------------------------------------------------------------------------------------


def entries(root: Path | None) -> list[CatalogEntry]:
    """Each part class of each package of each source's cached index, at its latest version, saying the versions
    there are and the ones this project locked."""
    if root is None:
        return []
    out = []
    locked = {}
    for r in lock(root):
        locked.setdefault((r["source"], r["package"]), []).append(r["version"])
    for source in config(root):
        index = cached(root, source)
        if index is None:
            continue
        for package, info in sorted(index["packages"].items()):
            versions = list(info["versions"])
            if not versions:
                continue
            newest = latest(versions)
            release = info["versions"][newest]
            have = locked.get((source, package), [])
            note = f"{package} {newest}; versions {', '.join(versions)}" + (
                f"; locked {', '.join(have)}" if have else "; not installed")
            for e in release["entries"]:
                pin = have[-1] if have else newest
                out.append(CatalogEntry(
                    id=f"{source}/{package}:{e['name']}", name=e["name"], kind=e["kind"], origin="remote",
                    source=f"{source}/{package}", summary=f"{e['summary'] or release['summary']} ({note})".strip(),
                    use=f"library.get({source + '/' + package + ':' + e['name']!r}, version={pin!r})",
                    params=tuple(tuple(p) for p in e["params"]), words=(package, source, *e.get("words", ())),
                    file=e["file"], version=newest, ref=f"{e['file']}:{e['name']}"))
    return out


def _module_name(source: str, package: str, version: str, tree: str) -> str:
    """The installed package's module name: its source, name and version, and its files' tree hash, so a process that
    loaded one project's `acme/brackets@1.0.0` never hands it to another project whose `acme` serves other files."""
    return "aicad_catalog_" + "_".join(re.sub(r"\W", "_", x) for x in (source, package, version, tree[:12]))


def load(root: Path, entry: CatalogEntry, version: str | None):
    """The class a remote entry names, at `version` (None: the one version the lock holds of its package), checked
    against the lock: refused (`catalog-pin`) when not installed as pinned."""
    source, package = entry.source.split("/")
    have = [r for r in lock(root) if (r["source"], r["package"]) == (source, package)]
    if version is None:
        if len(have) != 1:
            raise CatalogPinError(f"{entry.id}: pin its version, library.get({entry.id!r}, version=...) ("
                           + (f"the lock has {', '.join(r['version'] for r in have)})" if have else
                              f"none installed: aicad catalog --install {source}/{package})"))
        version = have[0]["version"]
    row = next((r for r in have if r["version"] == version), None)
    if row is None:
        raise CatalogPinError(f"{entry.id} {version} is not installed: aicad catalog --install {source}/{package}@{version}")
    folder = folder_of(root, source, package, version) / package
    if not folder.is_dir() or remote.tree_hash(folder) != row["tree"]:
        raise CatalogPinError(f"{entry.id} {version}: its files are missing or changed since install: aicad catalog "
                       f"--install {source}/{package}@{version} unpacks them again")
    name = _module_name(source, package, version, row["tree"])
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, folder / "__init__.py",
                                                      submodule_search_locations=[str(folder)])
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        try:
            spec.loader.exec_module(module)
        except BaseException:
            sys.modules.pop(name, None)
            raise
    file, cls = entry.ref.rsplit(":", 1)
    inner = Path(file).with_suffix("").parts[1:]
    module = import_module(".".join((name, *inner))) if inner and inner != ("__init__",) else sys.modules[name]
    if not hasattr(module, cls):
        raise CatalogPinError(f"{entry.id} {version}: no class {cls} in that version (the index lists the latest's parts)")
    return getattr(module, cls)


OPS = ("add_source", "remove_source", "refresh", "install", "install_locked", "update", "uninstall", "publish")


def manage(root: Path | None, request: dict) -> dict:
    """One change to the project's remote catalogs, as `aicad catalog --add-source/--install/...` and the MCP tool
    ask it: `{"op": one of OPS, ...its arguments}` -> `{"op", "done": ...}`."""
    op = request.get("op") if isinstance(request, dict) else None
    if op not in OPS:
        raise LibraryError(f"manage: op is one of {', '.join(OPS)}, got {op!r}")
    if root is None and op != "publish":
        raise LibraryError(f"{op}: a project's catalog (no project.toml here; give --root)")

    def arg(name: str, required: bool = True):
        value = request.get(name)
        if required and not (isinstance(value, str) and value):
            raise LibraryError(f"{op}: {name} is a non-empty string")
        return value or None

    if op == "add_source":
        done = add_source(root, arg("name"), arg("url"), arg("token_env", False), arg("publish_token_env", False))
        done = {"name": request["name"], **{k: v for k, v in done.items() if v}}
    elif op == "remove_source":
        remove_source(root, arg("name"))
        done = {"name": request["name"]}
    elif op == "refresh":
        done = refresh(root, arg("name", False))
    elif op == "install":
        done = [install(root, arg("spec"))]
    elif op == "install_locked":
        done = install_locked(root)
    elif op == "update":
        done = update(root, arg("spec", False))
    elif op == "uninstall":
        done = uninstall(root, arg("spec"))
    else:
        done = publish(root, Path(arg("dir")), arg("to"))
    return {"op": op, "done": done}


def check_mcp_manage(start: Path, request: dict) -> dict:
    """Validate an MCP `catalog_manage` request and return a safe copy: restricts token env var names to catalog-scoped
    patterns and confines local `publish` source/target folders inside the project root."""
    if not isinstance(request, dict) or request.get("op") not in OPS:
        raise LibraryError(f"manage: op is one of {', '.join(OPS)}, got {request.get('op') if isinstance(request, dict) else request!r}")
    op = request["op"]
    out = dict(request)
    if op == "add_source":
        for key in ("token_env", "publish_token_env"):
            env = out.get(key)
            if env is not None and (not isinstance(env, str) or not _MCP_TOKEN_ENV.fullmatch(env)):
                raise LibraryError(f"add_source: {key} {env!r} must match AICAD_CATALOG_* or *_CATALOG_[PUBLISH_]TOKEN "
                                   "over MCP")
    elif op == "publish":
        proj = project_root(start)
        if proj is None:
            raise LibraryError("publish: requires a project (no project.toml here; give root)")
        proj_resolved = proj.resolve()
        raw_dir = out.get("dir")
        if not isinstance(raw_dir, str) or not raw_dir:
            raise LibraryError("publish: dir is a non-empty string")
        pkg = Path(raw_dir)
        pkg = (pkg if pkg.is_absolute() else proj_resolved / pkg).resolve()
        if not pkg.is_relative_to(proj_resolved):
            raise LibraryError(f"publish: dir {raw_dir!r} is outside project root {proj_resolved}")
        out["dir"] = str(pkg)
        to = out.get("to")
        if isinstance(to, str) and to and to not in config(proj):
            local = remote._local(to)
            if local is not None:
                dest = (local if local.is_absolute() else proj_resolved / local).resolve()
                if not dest.is_relative_to(proj_resolved):
                    raise LibraryError(f"publish: target {to!r} is outside project root {proj_resolved}")
                out["to"] = str(dest)
    return out

