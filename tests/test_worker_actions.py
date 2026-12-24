"""The worker's action registry (plan 1d Task 6, spec §5.6, §6): every IDE
action runs in the worker; the `needs_build` ones build first (normally a
cache hit) and act on that result in the same request. Parameters are
checked in one place; a user mistake is always `action.error`, never an
exception. `WorkerClient.cancel()` stops a request from another thread.
And a part's cache key holds only the profile fields it read."""
import base64
import io
import json
import shutil
import threading
from pathlib import Path

import pytest

from aicad.cache import BuildCache
from aicad.diagnostics import format_result
from aicad.project import build_file

FIXTURES = Path(__file__).parent / "fixtures" / "projects"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


@pytest.fixture
def enclosure(tmp_path) -> Path:
    return Path(shutil.copytree(FIXTURES / "enclosure", tmp_path / "enclosure"))


@pytest.fixture
def worker_project(tmp_path) -> Path:
    return Path(shutil.copytree(FIXTURES / "worker", tmp_path / "worker"))


@pytest.fixture
def worker():
    from aicad.worker import Worker

    return Worker(io.StringIO())


@pytest.fixture(scope="module")
def client():
    from aicad.client import WorkerClient

    with WorkerClient() as c:
        yield c


def _lines(worker, request) -> list[dict]:
    worker.out.seek(0)
    worker.out.truncate()
    worker.handle(request if isinstance(request, str) else json.dumps(request))
    return [json.loads(line) for line in worker.out.getvalue().splitlines()]


def _handle(worker, request) -> dict:
    return _lines(worker, request)[-1]


def _act(worker, enclosure, action, **params) -> dict:
    reply = _handle(worker, {"id": 1, "action": action, "target": "parts/enclosure.py", "root": str(enclosure),
                             **params})
    assert "error" not in reply, reply
    return reply


def _write(root: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    return root


# --- the registry ---------------------------------------------------------------------------------


def test_the_registry_names_every_action():
    from aicad.actions import ACTIONS

    assert set(ACTIONS) == {"build", "test", "inspect", "measure", "query", "render", "export", "catalog", "ping",
                            "compare", "card", "drawing"}  # compare: M2d Task 7; card: M2e Task 4; drawing: M9
    assert {name for name, a in ACTIONS.items() if a.needs_build} == {
        "build", "inspect", "measure", "query", "render", "export", "drawing"}


def test_build_keeps_its_reply_shape(worker, enclosure):
    reply = _act(worker, enclosure, "build")
    assert set(reply) == {"schema", "id", "result", "text", "cache"}
    local = build_file("parts/enclosure.py", root=enclosure, cache=BuildCache(None), level="edit")
    assert reply["result"] == json.loads(json.dumps(local.to_dict()))
    assert reply["text"] == format_result(local, root=enclosure)


def test_an_action_reply_is_the_build_plus_the_action(worker, enclosure):
    lines = _lines(worker, {"id": 3, "action": "measure", "target": "parts/enclosure.py", "root": str(enclosure),
                            "expr": "enclosure.lid.volume"})
    reply = lines[-1]
    assert set(reply) == {"schema", "id", "result", "text", "cache", "action"}
    assert reply["result"]["ok"] and reply["result"]["schema"] == 1
    assert reply["action"]["schema"] == 1
    # the last progress line says the worker was acting
    progress = [m["progress"] for m in lines if "progress" in m]
    assert progress[-1] == {"stage": "act", "action": "measure", "part": "enclosure", "source": None}


def test_ping_is_unchanged(worker):
    reply = _handle(worker, {"id": 2, "action": "ping"})
    assert set(reply) == {"schema", "id", "pong", "pid"} and reply["pong"] is True


# --- each action ----------------------------------------------------------------------------------


def test_measure(worker, enclosure):
    out = _act(worker, enclosure, "measure", expr="enclosure.lid.volume")["action"]
    assert out["schema"] == 1 and out["expr"] == "enclosure.lid.volume"
    assert out["value"] == {"value": 4800.0, "unit": "mm3"}


def test_a_bad_measure_expression_is_an_action_error(worker, enclosure):
    out = _act(worker, enclosure, "measure", expr="enclosure.lid.")["action"]
    assert out["error"]["code"] == "bad-expression"


def test_inspect_gives_the_tree(worker, enclosure):
    out = _act(worker, enclosure, "inspect")["action"]
    assert out["kind"] == "part" and out["path"] == "enclosure"
    assert [c["path"] for c in out["node"]["children"]] == ["enclosure.lid", "enclosure.pcb"]


@pytest.mark.parametrize("path, kind, full", [
    ("enclosure.lid", "part", "enclosure.lid"),
    ("lid", "part", "enclosure.lid"),
    ("lid.plate", "feature", "enclosure.lid.plate"),
    ("enclosure.top", "port", "enclosure.top"),
    ("enclosure.lid.plate.top", "ref", "enclosure.lid.plate.top"),
])
def test_inspect_a_path(worker, enclosure, path, kind, full):
    out = _act(worker, enclosure, "inspect", path=path)["action"]
    assert (out["kind"], out["path"]) == (kind, full)
    if kind == "part":
        assert out["node"]["params"]["thickness"] == {"value": 2.0, "unit": "mm"}
    if kind == "feature":
        assert out["node"]["source"].endswith("enclosure.py:12")


def test_inspect_an_unknown_path_is_an_action_error(worker, enclosure):
    out = _act(worker, enclosure, "inspect", path="enclosure.lidd")["action"]
    assert out["error"]["code"] == "unknown-path" and "enclosure.lid" in out["error"]["message"]


def test_inspect_works_on_a_failed_build(worker, tmp_path):
    root = _write(tmp_path / "p", {"project.toml": "", "parts/bad.py": (
        "from aicad import Box, Part, mm\n\n\nclass Bad(Part):\n    def build(self):\n"
        "        self.a = Box(5 * mm, 5 * mm, 5 * mm)\n        raise ValueError('nope')\n")})
    reply = _handle(worker, {"id": 1, "action": "inspect", "target": "parts/bad.py", "root": str(root),
                             "path": "bad.a"})
    assert not reply["result"]["ok"]
    assert reply["action"]["kind"] == "feature" and reply["action"]["path"] == "bad.a"


def test_query_returns_faces_and_a_base64_png(worker, enclosure):
    out = _act(worker, enclosure, "query", selector="faces(enclosure.lid, normal=+z)", render=True,
               size=[80, 60])["action"]
    [face] = out["faces"]
    assert face["part"] == "enclosure.lid" and "enclosure.lid.plate.top" in face["tags"]
    assert base64.b64decode(out["png"]).startswith(PNG_MAGIC)


def test_a_bad_query_is_an_action_error(worker, enclosure):
    out = _act(worker, enclosure, "query", selector="faces(enclosure.lid, colour=red)")["action"]
    assert out["error"]["code"] == "bad-query"


def test_render_returns_base64_pngs(worker, enclosure):
    out = _act(worker, enclosure, "render", views=["iso", "top"], size=[64, 48], labels=True)["action"]
    assert [v["view"] for v in out["views"]] == ["iso", "top"]
    for view in out["views"]:
        assert (view["width"], view["height"]) == (64, 48)
        assert base64.b64decode(view["png"]).startswith(PNG_MAGIC)
        assert isinstance(view["legend"], list) and isinstance(view["markers"], list)


@pytest.mark.parametrize("part", ["enclosure.lid", "lid"])
def test_render_takes_a_part_path_full_or_relative_to_the_root(worker, enclosure, part):
    out = _act(worker, enclosure, "render", views=["top"], size=[32, 32], part=part)["action"]
    assert "error" not in out, out
    assert [v["view"] for v in out["views"]] == ["top"]


def test_render_of_an_unknown_part_is_bad_target(worker, enclosure):
    out = _act(worker, enclosure, "render", views=["top"], size=[32, 32], part="lidd")["action"]
    assert out["error"]["code"] == "bad-target"
    assert out["error"]["message"].startswith("lidd: no such part in this build")


def test_a_render_error_is_an_action_error_not_an_exception(worker, enclosure):
    out = _act(worker, enclosure, "render", views=["sideways"])["action"]
    assert out["error"]["code"] == "bad-render-args"


def test_acting_on_a_failed_build_is_an_action_error(worker):
    root = FIXTURES / "errors"
    reply = _handle(worker, {"id": 1, "action": "render", "target": "parts/two.py", "root": str(root)})
    assert not reply["result"]["ok"]
    assert reply["action"]["error"]["code"] == "needs-body"


def test_export_writes_a_file_and_returns_its_path(worker, enclosure, tmp_path):
    out = _act(worker, enclosure, "export", format="stl", out_dir=str(tmp_path / "out"))["action"]
    [entry] = out["files"]
    assert Path(entry["path"]).is_absolute() and Path(entry["path"]).is_file()
    assert entry["path"] == str((tmp_path / "out" / "enclosure.stl").resolve())


def test_a_bad_export_format_is_an_action_error(worker, enclosure):
    out = _act(worker, enclosure, "export", format="obj")["action"]
    assert out["error"]["code"] == "bad-export-args"


def test_catalog(worker, enclosure):
    reply = _handle(worker, {"id": 1, "action": "catalog", "query": "m3", "root": str(enclosure)})
    assert set(reply) == {"schema", "id", "action"}
    items = {item["name"]: item for item in reply["action"]["items"]}
    assert set(items) == {"M3", "M3_HEATSET"}
    assert items["M3"]["d"] == {"value": 3.0, "unit": "mm"}
    assert items["M3"]["clearance"]["normal"] == {"value": pytest.approx(3.7), "unit": "mm"}
    assert items["M3_HEATSET"]["bolt"] == "M3"


def test_catalog_uses_the_projects_fits(worker, tmp_path):
    root = _write(tmp_path / "p", {"project.toml": '[fits]\nclearance = "0.5mm"\n'})
    reply = _handle(worker, {"id": 1, "action": "catalog", "query": "608", "root": str(root)})
    # D1: "608" also finds aicad.parts' bought-in 608 and F608; the catalog bearing carries the fits
    bearing = next(i for i in reply["action"]["items"] if i["name"] == "BEARING_608")
    assert bearing["fit"]["press"] == {"value": pytest.approx(21.9), "unit": "mm"}
    reply = _handle(worker, {"id": 1, "action": "catalog", "query": "M4", "root": str(root)})
    bolt = next(i for i in reply["action"]["items"] if i["name"] == "M4")
    assert bolt["clearance"]["normal"]["value"] == pytest.approx(5.0)


# --- `test` over a directory ----------------------------------------------------------------------

OK_PART = "from aicad import Box, Part, mm\n\n\nclass Good(Part):\n    def build(self):\n" \
          "        self.b = Box(5 * mm, 5 * mm, 5 * mm)\n"
HELPER = "WIDTH = 3\n"
AMBIGUOUS = OK_PART + "\n\nclass Other(Part):\n    def build(self):\n        self.b = Box(1 * mm, 1 * mm, 1 * mm)\n"


@pytest.fixture
def suite(tmp_path) -> Path:
    return _write(tmp_path / "suite", {"project.toml": "", "parts/good.py": OK_PART, "parts/helper.py": HELPER,
                                       "parts/two.py": AMBIGUOUS, "parts/__init__.py": ""})


def test_run_tests_builds_every_main_part_and_skips_helpers(suite):
    from aicad.actions import run_tests

    out = run_tests(suite, cache=BuildCache(None))
    assert [p["target"] for p in out["parts"]] == ["parts/good.py", "parts/two.py"]
    assert out["skipped"] == ["parts/helper.py"]
    good, two = out["parts"]
    assert good["ok"] and good["result"]["ok"] and good["text"].startswith("ok")
    assert not two["ok"] and two["result"]["diagnostics"][0]["code"] == "ambiguous-part"
    assert out["ok"] is False and out["root"] == str(suite.resolve())


def test_run_tests_all_green(tmp_path):
    from aicad.actions import run_tests

    root = _write(tmp_path / "green", {"project.toml": "", "parts/good.py": OK_PART})
    out = run_tests(root, determinism=True)
    assert out["ok"] is True and out["parts"][0]["determinism"] == []


def test_run_tests_without_a_parts_directory_is_an_error(tmp_path):
    from aicad.actions import run_tests
    from aicad.errors import AicadError

    with pytest.raises(AicadError, match="no parts/ directory"):
        run_tests(tmp_path)


def test_the_test_action(worker, suite):
    reply = _handle(worker, {"id": 1, "action": "test", "dir": str(suite)})
    assert set(reply) == {"schema", "id", "action"}
    assert reply["action"]["ok"] is False and reply["action"]["skipped"] == ["parts/helper.py"]
    again = _handle(worker, {"id": 2, "action": "test", "dir": str(suite)})
    assert again["action"]["parts"][0]["result"]["cache"] == {"hits": ["good"], "misses": []}


# --- validation -----------------------------------------------------------------------------------


@pytest.mark.parametrize("request_, message", [
    ({"action": "measure", "target": "x.py"}, "measure needs an 'expr' string (or 'clearances', a motion port's path)"),
    ({"action": "measure", "target": "x.py", "expr": 3}, "expr must be a string, a non-empty list of strings or null"),
    ({"action": "measure", "target": "x.py", "expr": "a", "clearances": "fold"},
     "measure takes an 'expr' or 'clearances', not both"),
    ({"action": "measure", "target": "x.py", "expr": "a", "all": True}, "measure takes 'all' with 'clearances' only"),
    ({"action": "measure", "target": "x.py", "clearances": 3},
     "clearances must be a motion port's path (cycle, x.travel), several comma-separated, or null"),
    ({"action": "measure", "expr": "a.volume"}, "measure needs a 'target' string"),
    ({"action": "render", "target": "x.py", "size": [10]}, "size must be [width, height] in whole pixels"),
    ({"action": "render", "target": "x.py", "views": [1]}, "views must be a view name or a list of them"),
    ({"action": "render", "target": "x.py", "labels": "yes"}, "labels must be true or false"),
    ({"action": "render", "target": "x.py", "section": "xy"}, "section must be an object or null"),
    ({"action": "query", "target": "x.py", "selector": "a", "render": 1}, "render must be true or false"),
    ({"action": "export", "target": "x.py"}, "export needs a 'format' string"),
    ({"action": "inspect", "target": "x.py", "path": 7}, "path must be a string, a non-empty list of strings or null"),
    ({"action": "catalog", "query": 3}, "query must be a string or null"),  # none lists the kinds (quick fix 8)
    ({"action": "test"}, "test needs a 'dir' string"),
    ({"action": "measure", "target": "x.py", "expr": "a", "colour": "red"},
     "measure takes no 'colour' (it takes: target, overrides, root, debug, expr, clearances, all, pose, checks, level)"),
    ({"action": "build", "target": "x.py", "overrides": [1]}, "overrides must be an object"),
])
def test_a_bad_parameter_is_a_worker_error_naming_it(worker, request_, message):
    reply = _handle(worker, {"id": 9, **request_})
    assert reply == {"schema": 1, "id": 9,
                     "error": {"type": "WorkerError", "code": "worker-error", "message": message, "traceback": None}}


def test_an_unknown_action_lists_the_actions(worker):
    reply = _handle(worker, {"id": 1, "action": "fly"})
    assert reply["error"]["message"].startswith("unknown action 'fly' (expected one of: build, test, inspect")


def test_an_aicad_bug_in_an_action_is_a_worker_error_with_its_traceback(worker, enclosure, monkeypatch):
    import aicad.actions

    def broken(result, params):
        raise RuntimeError("an aicad bug")

    monkeypatch.setitem(aicad.actions.ACTIONS, "measure", aicad.actions.ACTIONS["measure"]._replace(fn=broken))
    reply = _handle(worker, {"id": 1, "action": "measure", "target": "parts/enclosure.py", "root": str(enclosure),
                             "expr": "enclosure.volume"})
    assert reply["error"]["type"] == "RuntimeError" and "an aicad bug" in reply["error"]["traceback"]


# --- the client -----------------------------------------------------------------------------------


def test_call_is_the_generic_entry_point(client, enclosure):
    reply = client.call("measure", target="parts/enclosure.py", root=str(enclosure), expr="enclosure.pcb.volume")
    assert "id" not in reply
    assert reply["action"]["value"]["value"] == pytest.approx(40 * 25 * 1.6)
    assert client.call("catalog", query="608")["action"]["items"][0]["name"] == "BEARING_608"


def test_build_then_act_sees_an_edit_in_the_same_client(client, tmp_path):
    root = _write(tmp_path / "fresh", {"project.toml": "", "parts/blk.py": OK_PART})
    first = client.call("measure", target="parts/blk.py", root=str(root), expr="good.volume")
    assert first["action"]["value"]["value"] == pytest.approx(125)
    (root / "parts" / "blk.py").write_text(OK_PART.replace("Box(5 * mm, 5 * mm, 5 * mm)", "Box(5 * mm, 5 * mm, 7 * mm)"))
    second = client.call("measure", target="parts/blk.py", root=str(root), expr="good.volume")
    assert second["action"]["value"]["value"] == pytest.approx(175)
    assert second["result"]["cache"]["misses"] == ["good"]


def test_the_client_wrappers(client, enclosure):
    assert client.inspect("parts/enclosure.py", root=str(enclosure), path="lid")["action"]["kind"] == "part"
    measured = client.measure("parts/enclosure.py", "enclosure.lid.volume", root=str(enclosure))
    assert measured["action"]["value"]["value"] == pytest.approx(4800)
    queried = client.query("parts/enclosure.py", "faces(enclosure.pcb, largest)", root=str(enclosure))
    assert len(queried["action"]["faces"]) == 2
    rendered = client.render("parts/enclosure.py", root=str(enclosure), views=["front"], size=[32, 32])
    assert rendered["action"]["views"][0]["view"] == "front"
    exported = client.export("parts/enclosure.py", "step", root=str(enclosure))
    assert exported["action"]["files"][0]["path"] == str((enclosure / "out" / "enclosure.step").resolve())
    assert client.catalog("heat")["action"]["items"][0]["kind"] == "insert"


def test_a_crash_during_an_action_is_a_synthetic_reply_with_a_null_action(worker_project):
    from aicad.client import WorkerClient

    with WorkerClient(timeout=2) as client:
        reply = client.call("measure", target="parts/sleepy.py", root=str(worker_project), expr="sleepy.volume")
    assert reply["action"] is None
    assert reply["result"]["diagnostics"][0]["code"] == "kernel-timeout"


# --- cancellation ---------------------------------------------------------------------------------


def test_cancel_from_another_thread_stops_a_sleepy_build(worker_project, enclosure):
    from aicad.client import WorkerClient

    with WorkerClient(timeout=120) as client:
        client.ping()
        pid = client.pid
        timer = threading.Timer(1.5, client.cancel)
        timer.start()
        try:
            reply = client.build("parts/sleepy.py", root=str(worker_project))
        finally:
            timer.cancel()
        [d] = reply["result"]["diagnostics"]
        assert d["code"] == "cancelled" and d["level"] == "error"
        assert d["message"] == "the request was cancelled; the worker was restarted"
        assert d["path"] == "sleepy"
        assert reply["cache"] is None
        again = client.build("parts/enclosure.py", root=str(enclosure))
        assert again["result"]["ok"], again["text"]
        assert client.pid != pid


def test_cancel_with_nothing_in_flight_does_nothing():
    from aicad.client import WorkerClient

    with WorkerClient() as client:
        assert client.cancel() is False
        client.ping()
        pid = client.pid
        assert client.cancel() is False
        assert client.pid == pid and client.ping()["pong"] is True


def test_cancelled_is_a_stopping_code():
    from aicad.diagnostics import STOPPING

    assert "cancelled" in STOPPING


# --- profile-field keying -------------------------------------------------------------------------

KEYED = {
    "parts/asm.py": """\
from aicad import Box, Part, mm
from parts.plain import Plain
from parts.holed import Holed


class Asm(Part):
    def build(self):
        self.floor = Box(60 * mm, 40 * mm, 3 * mm)
        self.plain = Plain()
        self.holed = Holed()


__main_part__ = Asm
""",
    "parts/plain.py": """\
from aicad import Box, Part, mm


class Plain(Part):
    def build(self):
        self.block = Box(10 * mm, 10 * mm, 5 * mm)
""",
    "parts/holed.py": """\
from aicad import M3, Box, Holes, Part, clearance, mm


class Holed(Part):
    def build(self):
        self.block = Box(10 * mm, 10 * mm, 5 * mm)
        self.hole = Holes(clearance(M3), at=[(0 * mm, 0 * mm)]).through(self.block.top)
""",
}


def _stats(root: Path, cache: BuildCache) -> tuple[list[str], list[str]]:
    result = build_file("parts/asm.py", root=root, cache=cache)
    assert result.ok, str(result)
    return sorted(result.cache["hits"]), sorted(result.cache["misses"])


def test_a_lint_only_profile_change_keeps_every_part_a_hit(tmp_path):
    root = _write(tmp_path / "keyed", {**KEYED, "project.toml": '[fdm]\nmax_overhang = "45deg"\n'})
    cache = BuildCache(None)
    assert _stats(root, cache)[0] == []
    (root / "project.toml").write_text('[fdm]\nmax_overhang = "60deg"\nmin_wall = "1.2mm"\n'
                                       'build_volume = ["100mm", "100mm", "100mm"]\n'
                                       'print_direction = [0, 1, 0]\n\n[material]\ndensity = "1.05g/cm3"\n')
    assert _stats(root, cache) == (["asm", "asm.holed", "asm.plain"], [])


def test_a_fits_change_misses_only_the_parts_that_read_fits(tmp_path):
    root = _write(tmp_path / "keyed", {**KEYED, "project.toml": ""})
    cache = BuildCache(None)
    _stats(root, cache)
    (root / "project.toml").write_text('[fits]\nclearance = "0.5mm"\n')
    assert _stats(root, cache) == (["asm.plain"], ["asm", "asm.holed"])


def test_the_key_holds_only_the_fields_read_while_recording():
    from aicad import M3, Box, Part, clearance, mm
    from aicad.cache import key_material
    from aicad.profile import Profile, active_profile

    class Reads(Part):
        def build(self):
            self.b = Box(clearance(M3), 5 * mm, active_profile().density.value * mm)

    class Nothing(Part):
        def build(self):
            self.b = Box(5 * mm, 5 * mm, 5 * mm)

    assert [f[0] for f in key_material(Reads(), Profile())["profile"]] == ["density", "fits"]
    assert key_material(Nothing(), Profile())["profile"] == []


def test_a_childs_reads_are_its_own():
    from aicad import M3, Box, Part, clearance, mm
    from aicad.cache import key_material
    from aicad.profile import Profile

    class Child(Part):
        def build(self):
            self.b = Box(clearance(M3), 5 * mm, 5 * mm)

    class Parent(Part):
        def build(self):
            self.b = Box(5 * mm, 5 * mm, 5 * mm)
            self.c = Child()
            self.c.b  # records the child inside the parent's build()

    parent = Parent()
    assert key_material(parent, Profile())["profile"] == []
    assert [f[0] for f in key_material(parent.c, Profile())["profile"]] == ["fits"]


def test_reading_the_profile_outside_a_recording_records_nothing():
    from aicad.profile import Profile, recording_reads

    p = Profile()
    p.settings("fdm").nozzle
    with recording_reads() as reads:
        p.settings("fdm").min_wall
        with recording_reads() as inner:
            p.fits
        p.settings("fdm").nozzle
    assert reads == {"fdm.min_wall", "fdm.nozzle"} and inner == {"fits"}


# --- fix round 1 ----------------------------------------------------------------------------------

LEAK = """\
from aicad import M3, Box, Part, clearance, mm


class C(Part):
    def build(self):
        d = self.owner.d   # the parent's profile-derived value
        self.block = Box(d * 3, 10 * mm, 5 * mm)


class Asm(Part):
    def build(self):
        self.d = clearance(M3)
        self.c = C()


__main_part__ = Asm
"""


def test_a_child_reading_its_owner_while_it_records_is_an_owner_read_error(tmp_path):
    """The reviewer's leak.py: a child reading its parent's profile-derived
    value through `self.owner` hit the cache with stale geometry after a
    `[fits]` change. Values flow parent -> child through params only."""
    root = _write(tmp_path / "leak", {"project.toml": "", "parts/asm.py": LEAK})
    result = build_file("parts/asm.py", root=root, cache=BuildCache(None))
    [d] = [d for d in result.diagnostics if d.level == "error"]
    assert d.code == "owner-read" and d.path == "asm.c"
    assert d.source == f"{root / 'parts' / 'asm.py'}:6"
    assert "pass it in as a param" in d.message


def test_owner_still_reads_outside_the_childs_own_build():
    from aicad import Box, Part, build, mm

    class Kid(Part):
        def build(self):
            self.b = Box(5 * mm, 5 * mm, 5 * mm)

    class Mum(Part):
        def build(self):
            self.kid = Kid()
            assert self.kid.owner is self  # a parent may read its child's owner

    mum = Mum()
    result = build(mum)
    assert result.ok, str(result)
    assert mum.kid.owner is mum and mum.owner is None


def test_owner_read_is_a_stopping_code():
    from aicad.diagnostics import STOPPING

    assert "owner-read" in STOPPING


def _racy(cls_base, trigger):
    class Racy(cls_base):
        armed = False

        def _next_message(self, deadline):
            message = super()._next_message(deadline)
            if self.armed and trigger(message):
                self.armed = False
                self.fired = self.cancel()
            return message

    return Racy


def test_a_cancel_landing_as_the_reply_arrives_never_leaves_a_dead_worker(enclosure):
    """The reviewer's race.py: cancel() killed the worker after the final
    reply was read; the next request reused the dead process."""
    from aicad.client import WorkerClient

    Racy = _racy(WorkerClient, lambda m: isinstance(m, dict) and "result" in m)
    with Racy(timeout=300) as client:
        client.build("parts/enclosure.py", root=str(enclosure))
        client.armed = True
        first = client.build("parts/enclosure.py", root=str(enclosure))
        assert client.fired is True
        assert [d["code"] for d in first["result"]["diagnostics"]] == ["cancelled"]
        for _ in range(2):
            again = client.build("parts/enclosure.py", root=str(enclosure))
            assert again["result"]["ok"], again["text"]


def test_cancel_during_the_act_stage(enclosure):
    from aicad.client import WorkerClient

    Racy = _racy(WorkerClient, lambda m: isinstance(m, dict) and m.get("progress", {}).get("stage") == "act")
    with Racy(timeout=300) as client:
        client.ping()
        client.armed = True
        reply = client.measure("parts/enclosure.py", "enclosure.volume", root=str(enclosure))
        assert client.fired is True
        [d] = reply["result"]["diagnostics"]
        assert d["code"] == "cancelled" and d["path"] == "enclosure"
        assert reply["action"] is None
        assert client.measure("parts/enclosure.py", "enclosure.lid.volume",
                              root=str(enclosure))["action"]["value"]["value"] == pytest.approx(4800)


def test_cancelling_a_ping_reports_cancelled():
    from aicad.client import WorkerClient

    class Racy(WorkerClient):
        armed = False

        def _send(self, message):
            super()._send(message)
            if self.armed:
                self.armed = False
                assert self.cancel() is True

    with Racy() as client:
        client.ping()
        client.armed = True
        reply = client.ping()
        assert [d["code"] for d in reply["result"]["diagnostics"]] == ["cancelled"]
        assert reply["action"] is None
        assert client.ping()["pong"] is True


@pytest.mark.parametrize("key", ["id", "action"])
def test_call_rejects_protocol_keys(client, key):
    from aicad.client import WorkerError

    with pytest.raises(WorkerError, match=f"'{key}' is not a param"):
        client.call("catalog", query="m3", **{key: 99})
    assert client.ping()["pong"] is True


def test_export_to_an_out_dir_that_is_a_file_is_an_export_failed_action_error(worker, enclosure):
    blocker = enclosure / "blocker"
    blocker.write_text("")
    out = _act(worker, enclosure, "export", format="stl", out_dir=str(blocker / "sub"))["action"]
    assert out["error"]["code"] == "export-failed"
    assert str(blocker.resolve() / "sub") in out["error"]["message"]


def test_export_to_an_unwritable_out_dir_is_an_export_failed_action_error(worker, enclosure, tmp_path):
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0o500)
    try:
        (locked / "probe").touch()
    except OSError:
        pass
    else:
        locked.chmod(0o700)
        pytest.skip("cannot make a directory unwritable here (running as root?)")
    try:
        out = _act(worker, enclosure, "export", format="3mf", out_dir=str(locked))["action"]
    finally:
        locked.chmod(0o700)
    assert out["error"]["code"] == "export-failed"
    assert str(locked.resolve() / "enclosure.3mf") in out["error"]["message"]
    assert not list(locked.iterdir())  # no temporary file left behind


# --- fix round 2: external state is keyed only as plain data ---------------------------------------

C5_HEAD = """\
from types import SimpleNamespace
from aicad import M3, Box, Part, clearance, mm


class B(Part):
    def build(self):
        self.d = clearance(M3)
        self.block = Box(10 * mm, 10 * mm, 5 * mm)


class C(Part):
    def build(self):
        d = {read}
        self.block = Box(d * 3, 10 * mm, 5 * mm)


class Asm(Part):
    def build(self):
        {setup}


__main_part__ = Asm
"""
C5_VARIANTS = {
    "tuple": ("self.others[0].d", "self.b = B(); self.c = C(); self.c.others = (self.b,)", "others", "B"),
    "namespace": ("self.ns.p.d", "self.d = clearance(M3); self.c = C(); self.c.ns = SimpleNamespace(p=self)",
                  "ns", "SimpleNamespace"),
    "lambda": ("self.get()", "self.d = clearance(M3); self.c = C(); self.c.get = lambda: self.d", "get",
               "function"),
}


@pytest.mark.parametrize("variant", sorted(C5_VARIANTS))
def test_non_plain_external_state_is_never_a_stale_hit(tmp_path, variant):
    """The reviewer's c5 repro: state handed to a child wrapped in a tuple,
    a namespace or a lambda was keyed by a `repr` holding memory addresses,
    which a long-lived process reuses: a hit with stale geometry."""
    import gc

    from aicad.kernel.measure_expr import measure

    read, setup, attr, kind = C5_VARIANTS[variant]
    root = _write(tmp_path / variant, {"parts/asm.py": C5_HEAD.format(read=read, setup=setup)})
    cache = BuildCache(None)
    fits = ["", '[fits]\nclearance = "2mm"\n']
    expect = [(3.4 + 0.3) * 3 * 50, (3.4 + 2) * 3 * 50]
    for i in range(12):
        (root / "project.toml").write_text(fits[i % 2])
        result = build_file("parts/asm.py", root=root, cache=cache)
        assert measure(result, "asm.c.volume")["value"]["value"] == pytest.approx(expect[i % 2]), i
        assert "asm.c" not in result.cache["hits"] and "asm" not in result.cache["hits"]
        [info] = [d for d in result.diagnostics if d.code == "uncacheable-part"]
        assert info.path == "asm.c" and f"'{attr}'" in info.message and kind in info.message
        del result
        gc.collect()


PLAIN = """\
import enum
from dataclasses import dataclass
from aicad import M3, Box, Part, mm


class Colour(enum.Enum):
    RED = 1


@dataclass(frozen=True)
class Spec:
    size: object
    tags: tuple


class Leaf(Part):
    def build(self):
        self.block = Box(self.spec.size, 10 * mm, 5 * mm)


class Root(Part):
    def build(self):
        self.leaf = Leaf()
        self.leaf.spec = Spec(SIZE, ("a", 1, 2.5, None, True, b"x"))
        self.leaf.extra = {"k": [1, {2, 3}], "q": 3 * mm, "c": Colour.RED, "bolt": M3, "f": frozenset({"x"})}


SIZE = 7 * mm
__main_part__ = Root
"""


def test_plain_data_external_state_still_hits(tmp_path):
    root = _write(tmp_path / "plain", {"project.toml": "", "parts/root.py": PLAIN})
    cache = BuildCache(None)
    first = build_file("parts/root.py", root=root, cache=cache)
    assert first.ok, str(first)
    assert not [d for d in first.diagnostics if d.code == "uncacheable-part"]
    second = build_file("parts/root.py", root=root, cache=cache)
    assert sorted(second.cache["hits"]) == ["root", "root.leaf"]


def test_plain_data_external_state_is_keyed_by_value(tmp_path):
    root = _write(tmp_path / "plain", {"project.toml": "", "parts/root.py": PLAIN})
    cache = BuildCache(None)
    build_file("parts/root.py", root=root, cache=cache)
    (root / "parts" / "root.py").write_text(PLAIN.replace('"k": [1, {2, 3}]', '"k": [1, {2, 4}]'))
    assert sorted(build_file("parts/root.py", root=root, cache=cache).cache["misses"]) == ["root", "root.leaf"]


@pytest.mark.parametrize("value, ok", [
    (None, True), (True, True), (3, True), (2.5, True), ("s", True), (b"b", True),
    ((1, [2, {"a": frozenset({3})}], {4}), True),
    (object(), False), (lambda: 1, False), (io, False), ([1, object()], False), ({"k": print}, False),
])
def test_plain_key_whitelist(value, ok):
    from aicad.cache import plain_key

    if ok:
        assert json.dumps(plain_key(value, "x"))
    else:
        from aicad.cache import Unkeyable

        with pytest.raises(Unkeyable):
            plain_key(value, "x")


def test_plain_key_never_holds_an_address():
    from aicad import M3, mm
    from aicad.cache import plain_key

    text = json.dumps([plain_key(v, "x") for v in (3 * mm, M3, (1.5, "a"), {"b": {1}})])
    assert " at 0x" not in text and "0x" not in text


def test_plain_key_distinguishes_types():
    from aicad.cache import plain_key

    values = [1, 1.0, True, "1", b"1", (1,), [1], {1}, frozenset({1})]
    assert len({json.dumps(plain_key(v, "x")) for v in values}) == len(values)


def test_a_cyclic_value_is_unkeyable():
    from aicad.cache import Unkeyable, plain_key

    loop = []
    loop.append(loop)
    with pytest.raises(Unkeyable):
        plain_key(loop, "x")


def test_stop_forgets_the_killed_worker():
    from aicad.client import WorkerClient

    with WorkerClient() as client:
        client.ping()
        client._inflight = 1  # as if a request were in flight
        assert client.cancel() is True
        client._inflight = None
        assert client._killed is not None
        client._stop(kill=True)
        assert client._killed is None
        assert client.ping()["pong"] is True


# --- fix round 3: params through plain_key too -----------------------------------------------------

PARAM_HOLDER = """\
from dataclasses import dataclass
from types import SimpleNamespace
from aicad import M3, Box, Part, clearance, mm


@dataclass(frozen=True)
class Holder:
    kind = "holder"
    ref: object


class C(Part):
    h: Holder = Holder(1 * mm)

    def build(self):
        d = self.h.ref.p.d
        self.block = Box(d * 3, 10 * mm, 5 * mm)


class Asm(Part):
    def build(self):
        self.d = clearance(M3)
        self.c = C(h=Holder(SimpleNamespace(p=self)))


__main_part__ = Asm
"""


def test_a_param_holding_a_reference_is_never_a_stale_hit(tmp_path):
    """The reviewer's param_holder repro: a user hardware kind (a frozen
    dataclass) with an `object` field put an address into the key via the
    param's repr()."""
    import gc

    from aicad.kernel.measure_expr import measure

    root = _write(tmp_path / "holder", {"parts/asm.py": PARAM_HOLDER})
    cache = BuildCache(None)
    fits = ["", '[fits]\nclearance = "2mm"\n']
    expect = [(3.4 + 0.3) * 3 * 50, (3.4 + 2) * 3 * 50]
    for i in range(12):
        (root / "project.toml").write_text(fits[i % 2])
        result = build_file("parts/asm.py", root=root, cache=cache)
        assert measure(result, "asm.c.volume")["value"]["value"] == pytest.approx(expect[i % 2]), i
        assert "asm.c" not in result.cache["hits"] and "asm" not in result.cache["hits"]
        [info] = [d for d in result.diagnostics if d.code == "uncacheable-part"]
        assert info.path == "asm.c" and "param 'h'" in info.message and "SimpleNamespace" in info.message
        del result
        gc.collect()


def test_plain_params_still_hit_and_are_keyed_by_value():
    from aicad import M4, Box, Length, Part, build, mm
    from aicad.catalog import Bolt
    from aicad.cache import key_material
    from aicad.profile import Profile

    class Plate(Part):
        t: Length = 2 * mm
        bolt: Bolt = M4

        def build(self):
            self.b = Box(10 * mm, 10 * mm, self.t)

    cache = BuildCache(None)
    build(Plate(), cache=cache)
    assert build(Plate(), cache=cache).cache["hits"] == ["plate"]
    params = dict(key_material(Plate(), Profile())["params"])
    assert params["t"] == ["quantity", "2.0", "length"]
    assert params["bolt"][0] == "dataclass" and "0x" not in json.dumps(params)


def test_deep_nesting_is_unkeyable_not_a_crash():
    from aicad.cache import Unkeyable, plain_key

    deep = 1
    for _ in range(100_000):
        deep = [deep]
    with pytest.raises(Unkeyable, match="too deeply nested"):
        plain_key(deep, "x")


def test_address_free_value_types_are_plain():
    from decimal import Decimal
    from fractions import Fraction
    from pathlib import Path, PurePosixPath

    from aicad.cache import plain_key

    values = [Path("a/b"), PurePosixPath("a/b"), Decimal("1.10"), Fraction(1, 3), 1 + 2j, range(1, 9, 2)]
    keys = [json.dumps(plain_key(v, "x")) for v in values]
    assert "0x" not in "".join(keys)
    assert plain_key(Path("a/b"), "x") == plain_key(Path("a/b"), "y")
    assert plain_key(Path("a/b"), "x") != plain_key("a/b", "x")
    assert plain_key(Decimal("1.10"), "x") != plain_key(Decimal("1.1"), "x")
    assert plain_key(range(3), "x") != plain_key(range(4), "x")


# --- a relative target is relative to the request's cwd -----------------------------------------------


@pytest.fixture
def restore_cwd():
    import os

    before = os.getcwd()
    yield
    os.chdir(before)


@pytest.mark.parametrize("cwd, target", [
    ("parts", "enclosure.py"),  # below the root
    ("..", "enclosure/parts/enclosure.py"),  # above it
    (".", "parts/enclosure.py"),
])
def test_a_relative_target_is_resolved_against_the_cwd(worker, enclosure, restore_cwd, cwd, target):
    reply = _handle(worker, {"id": 1, "action": "measure", "target": target, "cwd": str((enclosure / cwd).resolve()),
                             "expr": "enclosure.lid.volume"})
    assert reply["result"]["ok"] is True, reply["text"]
    assert reply["action"]["value"] == {"value": 4800.0, "unit": "mm3"}
    assert "parts/enclosure.py:" in reply["text"] and str(enclosure) not in reply["text"]


def test_a_missing_relative_target_keeps_its_root_relative_path(worker, enclosure, restore_cwd):
    reply = _handle(worker, {"id": 1, "action": "build", "target": "nope.py", "cwd": str(enclosure / "parts")})
    (diagnostic,) = reply["result"]["diagnostics"]
    assert diagnostic["code"] == "bad-target" and diagnostic["path"] == "parts/nope.py"


@pytest.mark.parametrize("frames", [-5, 0, 1, 241, 2.0, True])
def test_a_frame_count_out_of_range_is_refused_before_anything_is_built(worker, enclosure, frames):
    from aicad.actions import ACTIONS, validate
    from aicad.client import WorkerError

    with pytest.raises(WorkerError, match="frames must be a whole number from 2 to 240 or null"):
        validate("render", ACTIONS["render"], {"target": str(enclosure), "frames": frames})


def test_a_param_sweep_too_large_to_draw_builds_no_frame(enclosure, monkeypatch):
    from aicad import actions
    from aicad.errors import AicadError

    params = actions.validate("render", actions.ACTIONS["render"], {
        "target": str(enclosure / "parts/enclosure.py"), "animate": "wall=2mm:3mm", "frames": 240, "size": [3840, 2160]})
    result = build_file(params["target"], checks=False)
    monkeypatch.setattr("aicad.project.build_file", lambda *a, **k: pytest.fail("built a frame"))
    with pytest.raises(AicadError, match="megapixels: an animation is at most"):
        actions._animate(result, params)
