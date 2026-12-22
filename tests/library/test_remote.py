"""The parts catalog's remote side (phase 2, `aicad.library.remote` and `installs`): a package index of versioned
parts, published frozen, installed and locked, and pinned in an assembly so it builds from the same files."""
import http.client
import io
import json
import textwrap
import threading
import urllib.request
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from aicad import library
from aicad.cli import main
from aicad.library import installs, remote
from aicad.project_state import LinkedStateError

PACKAGE = {
    "__init__.py": '''
        """Brackets for 20mm extrusion."""
        __version__ = "{version}"
        from .plates import LBracket
        ''',
    "plates.py": '''
        from aicad import Box, Length, Part, mm


        class LBracket(Part):
            """An L bracket."""
            width: Length = {width} * mm
            thick: Length = 3 * mm

            def build(self):
                self.body = Box(self.width, self.width, self.thick)
        ''',
}


def _package(tmp_path, version="1.0.0", width=20, extra=""):
    folder = tmp_path / "src" / "brackets"
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in PACKAGE.items():
        (folder / name).write_text(textwrap.dedent(text.format(version=version, width=width)) + extra)
    return folder


def _project(tmp_path):
    root = tmp_path / "proj"
    root.mkdir(exist_ok=True)
    (root / "project.toml").write_text('[project]\nprocess = "cnc"\nmaterial = "aluminium_6061"\n')
    return root


@pytest.fixture
def server(tmp_path, monkeypatch):
    """An index served over HTTP on this machine, with a reader's and a publisher's token."""
    srv = remote.make_server(tmp_path / "served", port=0, read_token="reader-t", publish_token="publisher-t")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("T_READ", "reader-t")
    monkeypatch.setenv("T_PUB", "publisher-t")
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    monkeypatch.setenv("T_READ_ORIGIN", url)
    monkeypatch.setenv("T_PUB_ORIGIN", url)
    yield url
    srv.shutdown()
    srv.server_close()


def test_publish_install_and_pin_over_http(tmp_path, server):
    root = _project(tmp_path)
    installs.add_source(root, "acme", server, "T_READ", "T_PUB")
    assert "token_env = \"T_READ\"" in (root / "catalog.toml").read_text()
    assert "reader-t" not in (root / "catalog.toml").read_text()  # the variable's name, never the token
    out = installs.publish(root, _package(tmp_path), "acme")
    assert out["version"] == "1.0.0"
    assert installs.refresh(root) == {"acme": 1}
    [entry] = library.entries(root, origin="remote")
    assert entry.id == "acme/brackets:LBracket" and entry.version == "1.0.0" and "not installed" in entry.summary
    assert entry.params == (("width", "20mm"), ("thick", "3mm"))
    with pytest.raises(remote.CatalogPinError) as err:
        library.get(entry.id, root, version="1.0.0")
    assert err.value.code == "catalog-pin" and "aicad catalog --install acme/brackets@1.0.0" in str(err.value)
    row = installs.install(root, "acme/brackets")
    assert json.loads((root / "catalog.lock").read_text())["installed"] == [row]
    cls = library.get(entry.id, root, version="1.0.0")
    assert cls.__name__ == "LBracket" and cls._param_specs["width"][2].value == 20.0
    assert library.get(entry.id, root) is cls  # the one version locked


def test_two_versions_side_by_side_and_an_update_moves_no_pin(tmp_path, server):
    root = _project(tmp_path)
    installs.add_source(root, "acme", server, "T_READ", "T_PUB")
    installs.publish(root, _package(tmp_path), "acme")
    installs.refresh(root)
    installs.install(root, "acme/brackets@1.0.0")
    installs.publish(root, _package(tmp_path, "1.1.0", 25), "acme")
    [row] = installs.update(root)
    assert row["version"] == "1.1.0"
    old = library.get("acme/brackets:LBracket", root, version="1.0.0")
    new = library.get("acme/brackets:LBracket", root, version="1.1.0")
    assert old._param_specs["width"][2].value == 20.0 and new._param_specs["width"][2].value == 25.0
    with pytest.raises(remote.CatalogPinError, match="pin its version"):
        library.get("acme/brackets:LBracket", root)  # two locked: the assembly says which
    installs.uninstall(root, "acme/brackets@1.0.0")
    assert [r["version"] for r in installs.lock(root)] == ["1.1.0"]


def test_a_release_is_frozen(tmp_path, server):
    root = _project(tmp_path)
    installs.add_source(root, "acme", server, "T_READ", "T_PUB")
    installs.publish(root, _package(tmp_path), "acme")
    assert installs.publish(root, _package(tmp_path), "acme")["version"] == "1.0.0"  # the same bytes: nothing to do
    with pytest.raises(library.LibraryError, match="frozen"):
        installs.publish(root, _package(tmp_path, extra="# changed\n"), "acme")


def test_changed_files_are_refused_at_get(tmp_path, server):
    root = _project(tmp_path)
    installs.add_source(root, "acme", server, "T_READ", "T_PUB")
    installs.publish(root, _package(tmp_path), "acme")
    installs.refresh(root)
    installs.install(root, "acme/brackets")
    plates = installs.folder_of(root, "acme", "brackets", "1.0.0") / "brackets" / "plates.py"
    plates.write_text(plates.read_text().replace("20 * mm", "21 * mm"))
    with pytest.raises(remote.CatalogPinError, match="changed since install"):
        library.get("acme/brackets:LBracket", root, version="1.0.0")
    installs.install_locked(root)  # unpacks it again from the locked archive
    assert library.get("acme/brackets:LBracket", root, version="1.0.0")._param_specs["width"][2].value == 20.0


def test_tokens_read_and_publish_apart(tmp_path, server, monkeypatch):
    root = _project(tmp_path)
    installs.add_source(root, "acme", server, "T_READ", "T_READ")  # publishing with the reader's token
    with pytest.raises(library.LibraryError, match="HTTP 401"):
        installs.publish(root, _package(tmp_path), "acme")
    monkeypatch.setenv("T_READ", "wrong")
    with pytest.raises(library.LibraryError, match="HTTP 401"):
        installs.refresh(root, "acme")
    monkeypatch.delenv("T_READ")
    with pytest.raises(library.LibraryError, match=r"\$T_READ, which is not set"):
        installs.refresh(root, "acme")
    assert "error" in installs.refresh(root)["acme"]  # every source: one failing is reported, not raised


def test_a_token_never_goes_over_plain_http_to_another_host():
    with pytest.raises(library.LibraryError, match="https only"):
        remote._request("http://parts.example.com/index.json", "secret")


def test_a_token_env_is_a_name_not_a_token(tmp_path):
    with pytest.raises(library.LibraryError, match="NAME of an environment variable"):
        installs.add_source(_project(tmp_path), "acme", "https://x.example", "ghp_abc123secret")


def test_an_index_folder_is_a_source_and_a_target(tmp_path):
    root = _project(tmp_path)
    installs.publish(root, _package(tmp_path), str(tmp_path / "index"))
    installs.add_source(root, "team", "../index")  # relative to the project root
    assert installs.refresh(root) == {"team": 1}
    installs.install(root, "team/brackets")
    assert library.get("team/brackets:LBracket", root).__name__ == "LBracket"


def test_a_pinned_assembly_builds_from_the_locked_files(tmp_path):
    from aicad.project import build_file

    root = _project(tmp_path)
    installs.publish(root, _package(tmp_path), str(tmp_path / "index"))
    installs.publish(root, _package(tmp_path, "1.1.0", 25), str(tmp_path / "index"))
    installs.add_source(root, "team", "../index")
    installs.refresh(root)
    installs.install(root, "team/brackets@1.0.0")
    installs.install(root, "team/brackets@1.1.0")
    (root / "parts").mkdir()
    frame = root / "parts" / "frame.py"
    text = textwrap.dedent('''
        """A frame."""
        from aicad import Assembly
        from aicad import library

        LBracket = library.get("team/brackets:LBracket", version="{v}")


        class Frame(Assembly):
            def build(self):
                self.a = LBracket()
        ''')
    widths = []
    for v in ("1.0.0", "1.1.0", "1.0.0"):
        frame.write_text(text.format(v=v))
        result = build_file("parts/frame.py", root=root, checks=False)
        assert result.ok, result.diagnostics
        widths.append(result.built.part.a.width.value)
    assert widths == [20.0, 25.0, 20.0]


def test_an_archive_member_outside_its_package_is_refused(tmp_path):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("brackets/__init__.py", "__version__ = '1.0.0'\n")
        z.writestr("brackets/../../evil.py", "x = 1\n")
    with pytest.raises(library.LibraryError, match="outside its package"):
        remote.unpack(buffer.getvalue(), tmp_path / "out", "brackets")
    assert not (tmp_path / "evil.py").exists()


def test_a_package_declares_its_version(tmp_path):
    folder = tmp_path / "plain"
    folder.mkdir()
    (folder / "__init__.py").write_text("VERSION = '1.0'\n")
    with pytest.raises(library.LibraryError, match="__version__"):
        remote.package_version(folder)


def test_cli_publish_add_refresh_install_and_query(tmp_path, capsys):
    root = _project(tmp_path)
    package = _package(tmp_path)
    r = ["--root", str(root)]
    assert main(["catalog", "--publish", str(package), "--to", str(tmp_path / "index"), *r]) == 0
    assert main(["catalog", "--add-source", "team", "../index", *r]) == 0
    assert main(["catalog", "--refresh", *r]) == 0
    assert main(["catalog", "--install", "team/brackets", *r]) == 0
    out = capsys.readouterr().out
    assert "published brackets 1.0.0" in out and "index of team: 1 package" in out
    assert "installed and locked: team/brackets@1.0.0" in out
    assert main(["catalog", "bracket", "--origin", "remote", *r]) == 0
    out = capsys.readouterr().out
    assert out.startswith("parts catalog: 1 entry") and "library.get('team/brackets:LBracket', version='1.0.0')" in out
    assert main(["catalog", "--install", "nobody/x", *r]) == 1


# --- what a project, a source or a package may not do ----------------------------------------------------------------


def test_a_package_with_a_link_is_not_published(tmp_path):
    folder = _package(tmp_path)
    secret = tmp_path / "secret.txt"
    secret.write_text("private")
    (folder / "data.txt").symlink_to(secret)
    with pytest.raises(library.LibraryError, match="data.txt is a link"):
        installs.publish(None, folder, str(tmp_path / "index"))
    (folder / "data.txt").unlink()
    (folder / "sub").symlink_to(tmp_path)
    with pytest.raises(library.LibraryError, match="sub is a link"):
        installs.publish(None, folder, str(tmp_path / "index"))
    assert not (tmp_path / "index").exists()


def test_a_link_put_in_an_installed_package_is_a_change(tmp_path):
    root = _project(tmp_path)
    installs.publish(root, _package(tmp_path), str(tmp_path / "index"))
    installs.add_source(root, "team", "../index")
    installs.install(root, "team/brackets")
    plates = installs.folder_of(root, "team", "brackets", "1.0.0") / "brackets" / "plates.py"
    copy = tmp_path / "plates.py"
    copy.write_bytes(plates.read_bytes())
    plates.unlink()
    plates.symlink_to(copy)
    with pytest.raises(remote.CatalogPinError, match="changed since install"):
        library.get("team/brackets:LBracket", root)


@pytest.mark.parametrize("version", ["1/../../../..", "1/../../../../../x", "../1.0.0", "1.0.0/", ""])
def test_a_version_is_never_a_path(tmp_path, version):
    root = _project(tmp_path)
    index = tmp_path / "index"
    installs.publish(root, _package(tmp_path), str(index))
    data = json.loads((index / "index.json").read_text())
    versions = data["packages"]["brackets"]["versions"]
    release = versions["1.0.0"]
    versions[version] = versions.pop("1.0.0")
    (index / "index.json").write_text(json.dumps(data))
    installs.add_source(root, "team", "../index")
    with pytest.raises(library.LibraryError, match="write it as 1.2.0"):
        installs.install(root, "team/brackets")
    cached = root / ".aicad" / "catalog" / "team"
    cached.mkdir(parents=True, exist_ok=True)
    (cached / "index.json").write_text(json.dumps(data))  # a cached index that came with the project
    with pytest.raises(library.LibraryError, match="write it as 1.2.0"):
        installs.install(root, "team/brackets")
    row = {"source": "team", "package": "brackets", "version": version, "sha256": release["sha256"],
           "tree": release["tree"]}
    (root / "catalog.lock").write_text(json.dumps({"schema": 1, "installed": [row]}))
    for change in (lambda: installs.uninstall(root, "team/brackets"), lambda: installs.install_locked(root)):
        with pytest.raises(library.LibraryError, match="write it as 1.2.0"):
            change()
    assert (root / "project.toml").is_file() and (index / "index.json").is_file()


def test_nothing_is_installed_or_removed_through_a_link(tmp_path):
    root = _project(tmp_path)
    installs.publish(root, _package(tmp_path), str(tmp_path / "index"))
    installs.add_source(root, "team", "../index")
    row = installs.install(root, "team/brackets")
    other = tmp_path / "other"
    (root / ".aicad" / "catalog" / "team").rename(other)
    (root / ".aicad" / "catalog" / "team").symlink_to(other)
    for change in (lambda: installs.uninstall(root, "team/brackets"), lambda: installs.refresh(root, "team")):
        with pytest.raises(LinkedStateError, match="is a link"):
            change()
    assert (other / "brackets-1.0.0" / "brackets" / "plates.py").is_file() and installs.lock(root) == [row]


def test_a_token_goes_only_to_the_origin_the_environment_binds_it_to(monkeypatch):
    url = "https://parts.example.com/catalog"
    monkeypatch.setenv("SOME_KEY", "secret")
    with pytest.raises(library.LibraryError, match="set SOME_KEY_ORIGIN=https://parts.example.com in"):
        remote.token("SOME_KEY", url)
    monkeypatch.setenv("SOME_KEY_ORIGIN", "https://parts.example.com:443/")
    assert remote.token("SOME_KEY", url) == "secret"
    for other in ("https://evil.example", "http://parts.example.com", "https://parts.example.com:8443",
                  "https://parts.example.com@evil.example/", "https://parts.example.com.evil.example"):
        with pytest.raises(library.LibraryError, match="binds it to https://parts.example.com") as err:
            remote.token("SOME_KEY", other)
        assert "secret" not in str(err.value)
    assert remote.token("SOME_KEY", "../index") is None  # a folder takes no token


@pytest.fixture
def web():
    """Servers on this machine, `web(routes)` -> its URL: `routes[path]` a (code, headers, body); each request's path
    and Authorization kept in `web.seen`."""
    servers, seen = [], []

    def serve(routes):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                seen.append((self.server.server_address[1], self.path, self.headers.get("Authorization")))
                code, headers, body = routes[self.path]
                self.send_response(code)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        servers.append(srv)
        return f"http://127.0.0.1:{srv.server_address[1]}"

    serve.seen = seen
    yield serve
    for srv in servers:
        srv.shutdown()
        srv.server_close()


def test_a_redirect_keeps_the_token_at_its_origin(web):
    away = web({"/index.json": (200, {}, b"away")})
    here = web({"/a": (302, {"Location": "/b"}, b""), "/b": (200, {}, b"here"),
                "/c": (302, {"Location": away + "/index.json"}, b"")})
    assert remote._request(here + "/a", "secret") == b"here"
    assert [auth for *_, auth in web.seen] == ["Bearer secret"] * 2
    web.seen.clear()
    assert remote._request(here + "/c", "secret") == b"away"
    assert [auth for *_, auth in web.seen] == ["Bearer secret", None]


def test_a_redirect_never_leaves_https():
    request = urllib.request.Request("https://parts.example.com/index.json")
    with pytest.raises(library.LibraryError, match="redirected from https to http://parts.example.com"):
        remote._Redirects().redirect_request(request, None, 302, "Found", {}, "http://parts.example.com/index.json")


def test_what_a_source_sends_is_bounded(tmp_path, web, monkeypatch):
    monkeypatch.setattr(remote, "MAX_TRANSFER", 1024**2)
    big = web({"/index.json": (200, {}, b" " * (1024**2 + 1))})
    with pytest.raises(library.LibraryError, match="over 1 MiB"):
        remote._index_read(big, "index.json", None)
    (tmp_path / "index.json").write_bytes(b" " * (1024**2 + 1))
    with pytest.raises(library.LibraryError, match="over 1 MiB"):
        remote._index_read(str(tmp_path), "index.json", None)


def test_an_archive_that_expands_past_the_limit_is_not_unpacked(tmp_path, monkeypatch):
    monkeypatch.setattr(remote, "MAX_UNPACKED", 1024**2)
    monkeypatch.setattr(remote, "MAX_FILES", 5)

    def packed(sizes):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
            for i, size in enumerate(sizes):
                z.writestr(f"brackets/{i}.txt", b"\0" * size)
        return buffer.getvalue()

    for data in (packed([1024**2, 1]), packed([1] * 6)):
        with pytest.raises(library.LibraryError, match="holds at most 5 files"):
            remote.unpack(data, tmp_path / "out", "brackets")
    assert not (tmp_path / "out").exists()
    assert remote.unpack(packed([1024**2]), tmp_path / "out", "brackets").is_dir()


def test_the_server_refuses_a_body_it_will_not_hold(server, monkeypatch):
    monkeypatch.setattr(remote, "MAX_TRANSFER", 10)
    for length, code in (("11", 413), ("9" * 40, 413), ("-1", 411), ("", 411)):
        conn = http.client.HTTPConnection(server.removeprefix("http://"), timeout=30)
        conn.putrequest("PUT", "/publish/brackets/1.0.0")
        conn.putheader("Authorization", "Bearer publisher-t")
        conn.putheader("Content-Length", length)
        conn.endheaders()
        assert conn.getresponse().status == code
        conn.close()


def test_releases_published_at_once_are_all_in_the_index(tmp_path):
    """#132: each publication reads the index, adds to it and writes it with no other in between, whoever publishes
    (the folder is the lock's, not a server's)."""
    folder, versions = tmp_path / "index", [f"1.0.{i}" for i in range(8)]
    archives = {version: remote.archive(_package(tmp_path, version)) for version in versions}
    start, failed = threading.Barrier(len(versions)), []

    def push(version):
        start.wait()
        try:
            remote.add_release(folder, "brackets", version, archives[version])
        except Exception as err:  # noqa: BLE001 - shown by the assert
            failed.append(repr(err))

    threads = [threading.Thread(target=push, args=(version,)) for version in versions]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert failed == [] and sorted(remote.read_index(folder)["packages"]["brackets"]["versions"]) == versions
    assert not list(folder.glob("**/*.tmp"))
