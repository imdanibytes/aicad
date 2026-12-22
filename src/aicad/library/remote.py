"""The parts catalog's remote side (phase 2): a package index of published, versioned parts, like a software catalog.

The index (served by any HTTPS server, a shared folder, or `aicad catalog --serve`):

    index.json                        {"schema": 1, "packages": {name: {"versions": {version: release}}}}
    files/<name>-<version>.zip        each release's archive

A release is `{"file", "sha256", "tree", "published", "summary", "entries": [entry dicts]}`: `sha256` the archive's,
`tree` its unpacked files' (`tree_hash`), `entries` its part classes (read by `scan`, never run), so a search needs
no download. A release is frozen: publishing a version again with other content is refused (`bad-catalog`).

A package is a Python package folder (`brackets/__init__.py` declaring `__version__ = "1.2.0"`): its version is the
part's own. It imports itself relatively (`from .plates import Plate`), since each installed version loads under a
name of its own, so two versions sit side by side.

Reading takes the token in the environment variable a source names (`token_env`), sent as `Authorization: Bearer`;
publishing to a server takes another (`publish_token_env`), so a reader cannot publish. A token is never written to
a file, never sent over plain http but to this machine, and sent only to the origin the person bound it to, in
`$<NAME>_ORIGIN` beside it (`token`): `catalog.toml` is the project's, so it can't say where a token goes. What a
source sends is bounded (`MAX_TRANSFER`, `MAX_UNPACKED`, `MAX_FILES`). A source type is a function pair (`SourceType`):
`index` reads http(s) URLs, `file://` URLs and folders; another protocol registers its own (`register_type`).

The project side (`aicad.library`): `catalog.toml` lists the sources, `catalog.lock` (JSON) pins each installed
release (source, package, version, sha256, tree), installed under `<root>/.aicad/catalog/<source>/<name>-<version>/`.
Pure Python: never imports OCP or `aicad.kernel`."""
import ast
import hashlib
import hmac
import io
import json
import os
import re
import shutil
import stat
import tempfile
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from aicad.library import builtin, scan
from aicad.library.entry import LibraryError
from aicad.project_state import opener, own
from aicad.whole import locked, replace

SCHEMA = 1
INDEX = "index.json"
LOCK = ".index.lock"  # held while a release is added
_NAME = re.compile(r"[a-z_][a-z0-9_]*")
_VERSION = re.compile(r"\d+(\.\d+){0,3}([a-z]+\d*)?")
_SOURCE = re.compile(r"[a-z][a-z0-9_-]*")
MAX_TRANSFER = 64 * 1024**2  # bytes: the largest index or archive read, published or served
MAX_UNPACKED = 256 * 1024**2  # bytes: a package's files together, unpacked
MAX_FILES = 10_000  # a package's files
_STAMP = (2020, 1, 1, 0, 0, 0)  # every archive member's time: an archive is its files' bytes alone


class CatalogPinError(LibraryError):
    """A pinned catalog part that is not installed as pinned: no such version locked, or its files changed since."""

    code = "catalog-pin"


# --- packages and archives -----------------------------------------------------------------------------------------


def package_version(folder: Path) -> str:
    """The `__version__` a package folder's `__init__.py` declares (a string literal, read, never run)."""
    init = Path(folder) / "__init__.py"
    if not init.is_file():
        raise LibraryError(f"{folder} is no package: a catalog package is a folder with an __init__.py declaring "
                           "__version__ = \"1.0.0\"")
    tree = ast.parse(init.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__version__" for t in node.targets):
            if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                return check_version(node.value.value)
    raise LibraryError(f"{init}: declare the package's version, __version__ = \"1.0.0\" (a string literal)")


def check_version(version: str) -> str:
    if not isinstance(version, str) or not _VERSION.fullmatch(version):
        raise LibraryError(f"version {version!r}: write it as 1.2.0 (numbers and dots, a pre-release tag after)")
    return version


def check_name(name: str, what: str = "package") -> str:
    pattern = _NAME if what == "package" else _SOURCE
    if not isinstance(name, str) or not pattern.fullmatch(name):
        raise LibraryError(f"{what} name {name!r}: lowercase letters, digits and underscores"
                           + (", a Python name" if what == "package" else ", starting with a letter"))
    return name


def version_key(version: str) -> tuple:
    """Sorts versions: 1.10.0 after 1.9.0, a pre-release (1.0.0rc1) before its release."""
    numbers = re.match(r"[\d.]+", version).group(0).rstrip(".")
    tag = version[len(numbers):]
    return (*(int(n) for n in numbers.split(".")), *(0,) * (4 - numbers.count(".") - 1), tag == "", tag)


def _members(folder: Path) -> list[Path]:
    """The package's files, in order (caches and dot files left out), and any link to a folder, which is not entered."""
    out = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d != "__pycache__")
        out += [Path(dirpath) / d for d in dirnames if (Path(dirpath) / d).is_symlink()]
        out += [Path(dirpath) / f for f in sorted(filenames) if not f.endswith((".pyc", ".pyo"))
                and not f.startswith(".")]
    return out


def _is_file(path: Path) -> bool:
    """A file itself: no link, device or pipe."""
    return stat.S_ISREG(path.lstat().st_mode)


def _bytes(path: Path) -> bytes:
    with open(path, "rb", opener=opener) as f:
        return f.read()


def _capped(stream, limit: int, what: str) -> bytes:
    """`stream`'s bytes, refused past `limit` (never read further)."""
    data = stream.read(limit + 1)
    if len(data) > limit:
        raise LibraryError(f"{what} is over {limit // 1024**2} MiB, the most a catalog transfers")
    return data


def _check_unpacked(name: str, sizes: list[int]) -> None:
    if len(sizes) > MAX_FILES or sum(sizes) > MAX_UNPACKED:
        raise LibraryError(f"package {name}: {len(sizes)} files, {sum(sizes) // 1024**2} MiB unpacked; a catalog "
                           f"package holds at most {MAX_FILES} files and {MAX_UNPACKED // 1024**2} MiB")


def archive(folder: Path) -> bytes:
    """The package folder as a zip whose bytes are its files' alone (sorted, one time stamp): the same files give the
    same archive, and so the same sha256. Refused: a link (it would publish a file from outside the package)."""
    folder = Path(folder)
    members = _members(folder)
    for path in members:
        if not _is_file(path):
            raise LibraryError(f"{path} is a link or no regular file: a package is published from its own files; put a "
                               "copy in its place")
    _check_unpacked(folder.name, [path.stat().st_size for path in members])
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for path in members:
            info = zipfile.ZipInfo(f"{folder.name}/{path.relative_to(folder).as_posix()}", _STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, _bytes(path))
    buffer.seek(0)
    return _capped(buffer, MAX_TRANSFER, f"package {folder.name}'s archive")


def tree_hash(folder: Path) -> str:
    """sha256 over a folder's files: each relative path and its bytes, in order (caches left out). A link
    counts as one, never as what it points to, so a tree with a link never has a release's hash."""
    digest = hashlib.sha256()
    folder = Path(folder)
    for path in _members(folder):
        digest.update(path.relative_to(folder).as_posix().encode() + b"\0")
        digest.update(hashlib.sha256(_bytes(path)).digest() if _is_file(path) else b"link")
    return digest.hexdigest()


def unpack(data: bytes, into: Path, name: str) -> Path:
    """Unpack an archive of package `name` into `into` (made); refused: a member outside `name/`, a link, or more
    than a package holds (`MAX_FILES`, `MAX_UNPACKED`: the sizes it declares, which zipfile reads no further than)."""
    into = Path(into)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        _check_unpacked(name, [info.file_size for info in z.infolist()])
        for info in z.infolist():
            parts = Path(info.filename).parts
            if not parts or parts[0] != name or ".." in parts or info.filename.startswith("/") or \
                    (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise LibraryError(f"archive of {name}: member {info.filename!r} is outside its package")
        into.mkdir(parents=True, exist_ok=True)
        z.extractall(into)
    return into / name


def release_of(data: bytes, name: str, version: str) -> dict:
    """The release record of an archive: its hashes and entries, read from it unpacked in a scratch folder (never
    run). Refused: no `name/__init__.py`, or a `__version__` other than `version`."""
    with tempfile.TemporaryDirectory() as scratch:
        folder = unpack(data, Path(scratch), name)
        declared = package_version(folder)
        if declared != version:
            raise LibraryError(f"{name}: its __init__.py declares {declared}, published as {version}")
        entries = [e.to_dict() for e in scan.entries(Path(scratch), _known())]
        for e in entries:
            for key in ("id", "origin", "source", "use", "version"):
                e.pop(key, None)
        init_doc = ast.get_docstring(ast.parse((folder / "__init__.py").read_text(encoding="utf-8"))) or ""
        return {"file": f"files/{name}-{version}.zip", "sha256": hashlib.sha256(data).hexdigest(),
                "tree": tree_hash(folder), "published": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "summary": init_doc.strip().splitlines()[0] if init_doc.strip() else "", "entries": entries}


def _known() -> frozenset:
    """The part classes aicad exports: a package's parts may subclass them."""
    return frozenset(e.ref.rsplit(":", 1)[-1] for e in builtin.parts() if e.kind in ("part", "assembly"))


# --- an index folder -----------------------------------------------------------------------------------------------


def read_index(folder: Path) -> dict:
    path = Path(folder) / INDEX
    if not path.is_file():
        return {"schema": SCHEMA, "packages": {}}
    return check_index(json.loads(path.read_text(encoding="utf-8")), str(path))


def check_index(data: object, where: str) -> dict:
    if not isinstance(data, dict) or data.get("schema") != SCHEMA or not isinstance(data.get("packages"), dict):
        raise LibraryError(f"{where}: not a catalog index (schema {SCHEMA}, packages)")
    for name, info in data["packages"].items():  # names and versions become folders: only ones we would publish
        check_name(name)
        if not isinstance(info, dict) or not isinstance(info.get("versions"), dict):
            raise LibraryError(f"{where}: package {name} has no versions")
        for version, release in info["versions"].items():
            check_version(version)
            if not isinstance(release, dict) or not all(isinstance(release.get(k), str) for k in ("file", "sha256", "tree")):
                raise LibraryError(f"{where}: {name} {version} is no release (file, sha256, tree)")
    return data


def add_release(folder: Path, name: str, version: str, data: bytes) -> dict:
    """Write a release into an index folder: its archive under files/, its record in index.json. One release at a time
    (`LOCK`), whoever publishes: a server's requests, or people sharing the folder. The same version again: nothing
    to do if its archive is the same, refused if not."""
    check_name(name)
    check_version(version)
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    with locked(folder / LOCK):
        return _add_release(folder, name, version, data)


def _add_release(folder: Path, name: str, version: str, data: bytes) -> dict:
    index = read_index(folder)
    versions = index["packages"].setdefault(name, {"versions": {}})["versions"]
    sha = hashlib.sha256(data).hexdigest()
    if version in versions:
        if versions[version]["sha256"] == sha:
            return versions[version]
        raise LibraryError(f"{name} {version} is published already, with other content: a release is frozen; "
                           "raise __version__ and publish again")
    release = release_of(data, name, version)
    (folder / "files").mkdir(parents=True, exist_ok=True)
    replace(folder / release["file"], data)
    versions[version] = release
    index["packages"][name]["versions"] = dict(sorted(versions.items(), key=lambda kv: version_key(kv[0])))
    replace(folder / INDEX, json.dumps(index, indent=1, sort_keys=True))
    return release


# --- reaching a source ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class SourceType:
    """How a source's index and files are reached: `read(url, path, token) -> bytes`; `write(url, name, version,
    data, token) -> release` (None: it cannot be published to)."""

    name: str
    read: Callable
    write: Callable | None = None


TYPES: dict[str, SourceType] = {}


def register_type(kind: SourceType) -> SourceType:
    """Add a source type (an FTP or object store add-on's); the core names none but `index`."""
    if kind.name in TYPES:
        raise LibraryError(f"a catalog source type named {kind.name!r} is registered already")
    TYPES[kind.name] = kind
    return kind


def _local(url: str) -> Path | None:
    if url.startswith("file://"):
        return Path(urllib.parse.unquote(urllib.parse.urlparse(url).path))
    if "://" not in url:
        return Path(url)
    return None


def _check_secure(url: str, token: str | None) -> None:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise LibraryError(f"catalog source {url!r}: an https:// or file:// URL, or a folder")
    if token and parsed.scheme == "http" and parsed.hostname not in ("localhost", "127.0.0.1", "::1"):
        raise LibraryError(f"catalog source {url!r}: a token goes over https only (plain http only to localhost)")


def origin(url: str) -> str:
    """A URL's scheme, host and port (a default port left out): what a token is bound to."""
    try:
        parsed = urllib.parse.urlparse(url)
        port = parsed.port
    except ValueError as err:
        raise LibraryError(f"{url!r}: {err}") from None
    default = {"https": 443, "http": 80}.get(parsed.scheme)
    return f"{parsed.scheme}://{parsed.hostname or ''}" + (f":{port}" if port not in (None, default) else "")


class _Redirects(urllib.request.HTTPRedirectHandler):
    """Every hop is checked as the first URL is: never from https to http, and the token stays with its origin."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is None:
            return None
        if req.type == "https" and new.type != "https":
            raise LibraryError(f"catalog source {req.full_url}: redirected from https to {origin(newurl)}: refused")
        if origin(newurl) != origin(req.full_url):
            new.remove_header("Authorization")
        _check_secure(newurl, new.get_header("Authorization"))
        return new


_OPENER = urllib.request.build_opener(_Redirects)


def _request(url: str, token: str | None, data: bytes | None = None, method: str = "GET") -> bytes:
    _check_secure(url, token)
    request = urllib.request.Request(url, data=data, method=method)
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    if data is not None:
        request.add_header("Content-Type", "application/zip")
    try:
        with _OPENER.open(request, timeout=60) as response:
            return _capped(response, MAX_TRANSFER, url)
    except urllib.error.HTTPError as err:
        body = err.read(1200).decode("utf-8", "replace")[:300]
        hint = " (the token in its token_env is missing or refused)" if err.code in (401, 403) else ""
        raise LibraryError(f"catalog source {url}: HTTP {err.code}{hint}: {body}") from None
    except urllib.error.URLError as err:
        raise LibraryError(f"catalog source {url}: {err.reason}") from None


def _join(url: str, path: str) -> str:
    return url.rstrip("/") + "/" + path


def _index_read(url: str, path: str, token: str | None) -> bytes:
    local = _local(url)
    if local is not None:
        target = (local / path).resolve()
        if not target.is_relative_to(local.resolve()):
            raise LibraryError(f"catalog source {url}: {path!r} is outside it")
        if not target.is_file():
            raise LibraryError(f"catalog source {url}: no {path}")
        with open(target, "rb") as f:
            return _capped(f, MAX_TRANSFER, str(target))
    return _request(_join(url, path), token)


def _index_write(url: str, name: str, version: str, data: bytes, token: str | None) -> dict:
    local = _local(url)
    if local is not None:
        return add_release(local, name, version, data)
    return json.loads(_request(_join(url, f"publish/{name}/{version}"), token, data, "PUT"))


TYPES["index"] = SourceType("index", _index_read, _index_write)


def token(env: str | None, url: str) -> str | None:
    """The token in environment variable `env`, for a request to `url` (None: no token, or a folder, which takes
    none). Refused unless `$<env>_ORIGIN` names the URL's origin: a project's `catalog.toml` gives both the variable
    and the URL, so only the environment, the person's, can say the two belong together."""
    if not env or _local(url) is not None:
        return None
    value = os.environ.get(env)
    if not value:
        raise LibraryError(f"the catalog source's token is read from ${env}, which is not set")
    bound, here = os.environ.get(f"{env}_ORIGIN"), origin(url)
    if not bound or origin(bound) != here:
        raise LibraryError(f"${env} is not sent to {here}: " + (f"${env}_ORIGIN binds it to {bound}" if bound else
                           f"if it is that server's token, set {env}_ORIGIN={here} in the environment, beside it"))
    return value


# --- serving -------------------------------------------------------------------------------------------------------


def make_server(folder: Path, host: str = "127.0.0.1", port: int = 8765, read_token: str | None = None,
                publish_token: str | None = None):
    """An HTTP server of an index folder: GET index.json and files/ (with `read_token`, when given, as a bearer
    token), PUT publish/<name>/<version> (with `publish_token`; none: publishing is off). For tests and small teams;
    behind TLS (a reverse proxy) for anything else."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)

    def allowed(handler, expected: str | None) -> bool:
        if expected is None:
            return True
        got = handler.headers.get("Authorization", "")
        return hmac.compare_digest(got.encode(), f"Bearer {expected}".encode())

    class Handler(BaseHTTPRequestHandler):
        timeout = 60  # seconds a client may stall

        def _send(self, code: int, body: bytes, kind: str = "application/json"):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # noqa: N802 - the http.server protocol
            if not allowed(self, read_token):
                return self._send(401, b'{"error": "a reader\'s token is needed"}')
            path = urllib.parse.unquote(self.path.split("?", 1)[0]).lstrip("/")
            target = (folder / path).resolve()
            if not (path == INDEX or path.startswith("files/")) or not target.is_relative_to(folder) or \
                    not target.is_file():
                return self._send(404, b'{"error": "not found"}')
            self._send(200, target.read_bytes(), "application/json" if path == INDEX else "application/zip")

        def do_PUT(self):  # noqa: N802
            if publish_token is None or not allowed(self, publish_token):
                return self._send(401 if publish_token else 403, b'{"error": "a publisher\'s token is needed"}')
            parts = urllib.parse.unquote(self.path).strip("/").split("/")
            if len(parts) != 3 or parts[0] != "publish":
                return self._send(404, b'{"error": "PUT publish/<name>/<version>"}')
            length = self.headers.get("Content-Length", "")
            if not (length.isascii() and length.isdigit()):
                return self._send(411, b'{"error": "a Content-Length is needed"}')
            if len(length) > 12 or int(length) > MAX_TRANSFER:
                return self._send(413, json.dumps({"error": f"an archive is at most {MAX_TRANSFER} bytes"}).encode())
            data = self.rfile.read(int(length))
            try:
                release = add_release(folder, parts[1], parts[2], data)
            except (LibraryError, zipfile.BadZipFile, SyntaxError) as err:
                return self._send(409, json.dumps({"error": str(err)}).encode())
            self._send(200, json.dumps(release).encode())

        def log_message(self, *args):  # quiet: the caller reports
            pass

    return ThreadingHTTPServer((host, port), Handler)


def remove_tree(path: Path) -> None:
    shutil.rmtree(own(path), ignore_errors=True)
