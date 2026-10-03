"""The trace on the MCP surface (1e Task 1; 1e spec §2): each worker call and skill read appends the
record the same CLI call does (the same keys and values but `surface`, `time` and `duration_ms`); a
request refused before the call is not traced; unset, nothing is written."""
import json
from functools import partial
from pathlib import Path

import pytest

pytest.importorskip("mcp")

import anyio  # noqa: E402

from aicad import trace  # noqa: E402
from aicad.cli import main  # noqa: E402
from aicad.client import WorkerClient  # noqa: E402
from aicad.mcp_server import AicadTools, create_server  # noqa: E402
from tests.test_trace import PART, records  # noqa: E402

CASES = [
    ("build", {}, ["build", "parts/plate.py"]),
    ("build", {"overrides": {"width": "20mm"}}, ["build", "parts/plate.py", "-o", "width=20mm"]),
    ("measure", {"expr": "nothing.volume"}, ["measure", "parts/plate.py", "nothing.volume"]),
    ("measure", {"expr": "plate.volume"}, ["measure", "parts/plate.py", "plate.volume"]),
]


@pytest.fixture(scope="module")
def tools():
    client = WorkerClient(timeout=120)
    yield AicadTools(client)
    client.close()


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    root = (tmp_path / "plate").resolve()
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text('[project]\nprocess = "fdm"\nmaterial = "petg"\n')
    (root / "parts" / "plate.py").write_text(PART)
    monkeypatch.chdir(root)
    monkeypatch.delenv(trace.ENV, raising=False)
    return root


def same_record(cli_log: Path, mcp_log: Path) -> None:
    [cli], [mcp] = records(cli_log), records(mcp_log)
    for record in (cli, mcp):
        record.pop("time"), record.pop("duration_ms")
    assert (cli.pop("surface"), mcp.pop("surface")) == ("cli", "mcp")
    assert mcp == cli


@pytest.mark.parametrize("tool, extra, argv", CASES)
def test_an_mcp_call_is_recorded_as_the_same_cli_call(tools, project, tmp_path, monkeypatch, tool, extra, argv):
    cli_log, mcp_log = tmp_path / "cli.jsonl", tmp_path / "mcp.jsonl"
    monkeypatch.setenv(trace.ENV, str(cli_log))
    main(argv)
    monkeypatch.setenv(trace.ENV, str(mcp_log))
    anyio.run(partial(getattr(tools, tool), "parts/plate.py", **extra))
    same_record(cli_log, mcp_log)


def test_a_test_run_is_recorded_as_the_same_cli_call(tools, project, tmp_path, monkeypatch):
    cli_log, mcp_log = tmp_path / "cli.jsonl", tmp_path / "mcp.jsonl"
    monkeypatch.setenv(trace.ENV, str(cli_log))
    main(["test", str(project)])
    monkeypatch.setenv(trace.ENV, str(mcp_log))
    anyio.run(partial(tools.test, dir=str(project)))
    same_record(cli_log, mcp_log)


def test_a_skill_read_is_recorded_as_the_same_cli_call(tools, project, tmp_path, monkeypatch):
    cli_log, mcp_log = tmp_path / "cli.jsonl", tmp_path / "mcp.jsonl"
    monkeypatch.setenv(trace.ENV, str(cli_log))
    main(["skill", "designing-an-object"])
    monkeypatch.setenv(trace.ENV, str(mcp_log))
    anyio.run(create_server(tools).read_resource, "aicad://skills/designing-an-object")
    same_record(cli_log, mcp_log)


def test_the_skills_index_and_a_resource_are_recorded(tools, project, tmp_path, monkeypatch):
    log = tmp_path / "mcp.jsonl"
    monkeypatch.setenv(trace.ENV, str(log))
    server = create_server(tools)
    index = list(anyio.run(server.read_resource, "aicad://skills"))
    anyio.run(server.read_resource, "aicad://skills/designing-an-object/resources/numbers.md")
    anyio.run(server.read_resource, "aicad://skills/designing-an-object/example")
    assert index[0].content
    assert [(r["surface"], r["command"], r["target"], r["exit"]) for r in records(log)] == [
        ("mcp", "skill", "", 0), ("mcp", "skill", "designing-an-object/numbers.md", 0),
        ("mcp", "skill", "designing-an-object/example", 0)]


def test_the_skills_index_resource_is_the_cli_index(tools):
    from aicad.skills import index_text

    [content] = list(anyio.run(create_server(tools).read_resource, "aicad://skills"))
    assert content.content == index_text()


def test_unset_writes_nothing(tools, project, tmp_path):
    anyio.run(partial(tools.build, "parts/plate.py"))
    anyio.run(create_server(tools).read_resource, "aicad://skills/designing-an-object")
    assert not list(tmp_path.rglob("*.jsonl"))


def test_a_refused_request_is_not_traced(tools, project, tmp_path, monkeypatch):
    log = tmp_path / "mcp.jsonl"
    monkeypatch.setenv(trace.ENV, str(log))
    result = anyio.run(partial(tools.render, "parts/plate.py", size=[1, 2, 3]))
    assert result.is_error and result.structured_content["error"]["code"] == "bad-request"
    assert not log.exists()


def test_an_unknown_skill_is_not_traced(tools, project, tmp_path, monkeypatch):
    log = tmp_path / "mcp.jsonl"
    monkeypatch.setenv(trace.ENV, str(log))
    with pytest.raises(Exception):  # builtin-ok: the SDK's resource error
        anyio.run(create_server(tools).read_resource, "aicad://skills/no-such-skill")
    assert not log.exists()


@pytest.mark.parametrize("broken", ["exit_code", "start"])
def test_a_trace_side_failure_is_not_an_mcp_error(tools, project, tmp_path, monkeypatch, broken):
    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    log = tmp_path / "mcp.jsonl"
    monkeypatch.setenv(trace.ENV, str(log))
    monkeypatch.setattr(trace, broken, boom)
    result = anyio.run(partial(tools.build, "parts/plate.py"))
    assert not result.is_error and result.structured_content["ok"] is True
    assert not log.exists()
