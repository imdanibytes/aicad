"""`aicad feedback` (`aicad.feedback`, `aicad.cli.feedback_command`) and the MCP `feedback` tool: drafts are scrubbed of
private details before they are saved, follow ISSUES.md's format, and are never sent without a person."""
import json

import pytest

from aicad import feedback
from aicad.cli import main
from aicad.feedback import FeedbackError, Scrubber, leftover, scrub

BODY = """## Where it was found
`aicad build parts/box.py` at 0.1.0

## What happens
It raises.

## Expected
It builds.

## Why it matters
Blocks the build.
"""

SCRUBBER = Scrubber(root="/home/dana/work/widget", home="/home/dana", names={"dana": "user", "dana-mbp": "host"})


@pytest.mark.parametrize("text, gone, kept", [
    ("see /home/dana/work/widget/parts/a.py", "/home/dana", "<project>/parts/a.py"),
    ("see /home/dana/other/x.py", "dana", "~/other/x.py"),
    ("in /opt/secret-client/proj/a.py", "secret-client", "<path>"),
    ("at /usr/lib/python3.13/site-packages/aicad/kernel/x.py", "/usr/lib", "<site-packages>/aicad/kernel/x.py"),
    (r"at C:\Users\dana\proj\a.py", "Users", "<path>"),
    ("mail dana@example.org", "dana@", "<email>"),
    ("on dana-mbp, as dana", "dana", "on <host>, as <user>"),
    ("token ghp_abcdefghijklmnopqrstuvwxyz0123456789", "ghp_", "<token>"),
    ("key sk-ant-api03-abcdefghijklmnopqrstuv", "sk-ant", "<token>"),
    ("AKIAABCDEFGHIJKLMNOP", "AKIA", "<token>"),
    ("password = hunter2", "hunter2", "password = <secret>"),
    ("https://bob:pw@git.example.com/x", "bob:pw", "https://<user>:<secret>@git.example.com/x"),
    ("host 10.0.4.17 up", "10.0.4.17", "<ip>"),
])
def test_scrub_replaces_private_details(text, gone, kept):
    out = scrub(text, SCRUBBER).text
    assert gone not in out
    assert kept in out


@pytest.mark.parametrize("text", ["N/mm and/or 3.2 mm", "`parts/box.py:Lid`", "commit 5f00793c, OCCT-082",
                                  "https://github.com/imdanibytes/aicad/issues/4", "aicad 0.1.0, OCP 7.8.1.1.post1",
                                  "a user's root part", "~/x/y.py", "<project>/parts/a.py"])
def test_scrub_keeps_ordinary_text(text):
    done = scrub(text, Scrubber(root=None, home="/home/user", names={"user": "user", "localhost": "host"}))
    assert done.text == text and done.replaced == {}


def test_leftover_catches_unknown_keys_but_not_hashes():
    assert leftover("x Zx9kQ2mT7vB4nR8pL3wY6cF1hJ5dS0gA y") == "Zx9k…"
    assert leftover("commit 5f00793c1e2a4b6c8d0e2f4a6b8c0d2e4f6a8b0c") is None
    assert leftover("a plain sentence") is None


def test_a_draft_is_scrubbed_saved_and_listed(tmp_path):
    body = BODY.replace("It raises.", "It raises in /home/dana/work/widget/parts/box.py for dana@example.org")
    draft = feedback.make(tmp_path, kind="bug", title="Box fails on dana-mbp", body=body, areas=["core"],
                          scrubber=SCRUBBER)
    saved = (tmp_path / ".aicad" / "feedback" / f"{draft.id}.json").read_text()
    assert "dana" not in saved and "<project>/parts/box.py" in saved
    assert draft.title == "Box fails on <host>"
    assert draft.replaced["email"] == 1 and draft.fields["env"].startswith("aicad ")
    assert [d.id for d in feedback.listing(tmp_path)] == [draft.id]
    assert feedback.load(tmp_path, draft.id) == draft


def test_the_url_fills_the_kind_s_issue_form(tmp_path):
    draft = feedback.make(tmp_path, kind="gap", title="No wire-EDM process", body=BODY, areas=["process"],
                          scrubber=SCRUBBER)
    url = draft.url()
    assert url.startswith("https://github.com/imdanibytes/aicad/issues/new?template=gap.yml&title=No%20wire-EDM")
    assert "env=" not in url  # the gap form has no env field: the version line goes under Related
    assert "Version and platform" in draft.fields["related"] and "Areas: process" in draft.fields["related"]
    assert "search_url" not in url and "is%3Aissue" in draft.search_url()


@pytest.mark.parametrize("kwargs, said", [
    ({"kind": "idea"}, "kind is one of"),
    ({"areas": ["gui"]}, "unknown area gui"),
    ({"title": "  "}, "title is empty"),
    ({"title": "x" * 200}, "under about 90"),
    ({"body": BODY.replace("## Expected", "## Steps")}, "unknown heading '## Steps'"),
    ({"body": "intro\n" + BODY}, "text before its first heading"),
    ({"body": BODY.replace("Blocks the build.", "")}, "'## Why it matters'"),
    ({"body": BODY + "\nkey Zx9kQ2mT7vB4nR8pL3wY6cF1hJ5dS0gA\n"}, "looks like a secret"),
    ({"body": BODY.replace("It raises.", "x" * 9000)}, "too long for a prefilled issue page"),
])
def test_bad_drafts_are_refused_and_not_saved(tmp_path, kwargs, said):
    args = {"kind": "bug", "title": "Box fails", "body": BODY, "areas": []} | kwargs
    with pytest.raises(FeedbackError, match=said):
        feedback.make(tmp_path, scrubber=SCRUBBER, **args)
    assert feedback.listing(tmp_path) == []


def test_an_included_file_is_attached_scrubbed(tmp_path):
    draft = feedback.make(tmp_path, kind="bug", title="Box fails", body=BODY, scrubber=SCRUBBER,
                          includes=[("parts/box.py", "# by dana@example.org\nclass Box: ...\n")])
    assert "`box.py`:\n```\n# by <email>\nclass Box: ...\n```" in draft.fields["what"]
    with pytest.raises(FeedbackError, match="attach at most"):
        feedback.make(tmp_path, kind="bug", title="Box fails", body=BODY, scrubber=SCRUBBER,
                      includes=[("big.py", "x" * (feedback.INCLUDE_MAX + 1))])


def test_cli_draft_list_show_delete(tmp_path, capsys, monkeypatch):
    body = tmp_path / "body.md"
    body.write_text(BODY)
    root = str(tmp_path)
    assert main(["feedback", "draft", "--root", root, "--kind", "slow", "--title", "Measure takes 6 min",
                 "--area", "cli", "--body-file", str(body)]) == 0
    out = capsys.readouterr().out
    assert "# Measure takes 6 min" in out and "nothing was sent" in out and "aicad feedback send 1" in out
    assert main(["feedback", "--root", root]) == 0
    assert "Measure takes 6 min" in capsys.readouterr().out
    assert main(["feedback", "show", "1", "--root", root, "--json"]) == 0
    record = json.loads(capsys.readouterr().out)
    assert record["kind"] == "slow" and record["url"].startswith("https://github.com/imdanibytes/aicad/issues/new")
    assert main(["feedback", "delete", "1", "--root", root]) == 0
    assert main(["feedback", "show", "1", "--root", root]) == 2
    assert "no draft 1" in capsys.readouterr().err


def test_cli_send_needs_a_person_at_a_terminal(tmp_path, capsys, monkeypatch):
    feedback.make(tmp_path, kind="bug", title="Box fails", body=BODY, scrubber=SCRUBBER)
    opened = []
    monkeypatch.setattr("webbrowser.open", lambda url: opened.append(url) or True)
    monkeypatch.setattr(feedback, "at_terminal", lambda: False)
    assert main(["feedback", "send", "1", "--root", str(tmp_path)]) == 2
    assert "ask them" in capsys.readouterr().err and opened == []

    monkeypatch.setattr(feedback, "at_terminal", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt: "n")
    assert main(["feedback", "send", "1", "--root", str(tmp_path)]) == 1
    assert opened == [] and feedback.load(tmp_path, 1).opened is None

    monkeypatch.setattr("builtins.input", lambda prompt: "y")
    assert main(["feedback", "send", "1", "--root", str(tmp_path)]) == 0
    assert opened == [feedback.load(tmp_path, 1).url()] and feedback.load(tmp_path, 1).opened is not None


def test_mcp_tool_drafts_but_cannot_send(tmp_path):
    pytest.importorskip("mcp")
    import anyio

    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    tools = AicadTools(WorkerClient())
    result = anyio.run(lambda: tools.feedback(action="draft", kind="bug", title="Box fails", body=BODY,
                                              areas=["core"], root=str(tmp_path)))
    assert not result.is_error
    assert result.structured_content["id"] == 1 and "aicad feedback send 1" in result.content[0].text
    refused = anyio.run(lambda: tools.feedback(action="draft", kind="bug", title="Box fails", body="no headings",
                                               root=str(tmp_path)))
    assert refused.is_error and "first heading" in refused.content[0].text
    listed = anyio.run(lambda: tools.feedback(root=str(tmp_path)))
    assert [d["id"] for d in listed.structured_content["drafts"]] == [1]


@pytest.mark.parametrize("value", ["off", "0", "false", "NO"])
def test_aicad_feedback_off_turns_it_off(tmp_path, capsys, monkeypatch, value):
    monkeypatch.setenv(feedback.ENV, value)
    assert not feedback.enabled()
    assert main(["feedback", "draft", "--root", str(tmp_path), "--kind", "bug", "--title", "x"]) == 2
    assert "turned off" in capsys.readouterr().err and feedback.listing(tmp_path) == []
    pytest.importorskip("mcp")
    import anyio

    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools, create_server

    server = create_server(AicadTools(WorkerClient()))
    assert "feedback" not in {t.name for t in anyio.run(server.list_tools)}
    assert "feedback" not in server.instructions
    monkeypatch.delenv(feedback.ENV)
    on = create_server(AicadTools(WorkerClient()))
    assert "feedback" in {t.name for t in anyio.run(on.list_tools)} and "aicad feedback send" in on.instructions


@pytest.mark.parametrize("text, gone, kept", [
    ("DB_PASSWORD=hunter2", "hunter2", "DB_PASSWORD=<secret>"),
    ("GH_TOKEN=supersecretvalue", "supersecretvalue", "GH_TOKEN=<secret>"),
    ('password = "my secret phrase"', "my secret phrase", "password = <secret>"),
    ("Authorization: Basic dXNlcjpwYXNz", "dXNlcjpwYXNz", "Authorization: <token>"),
    ("Authorization: Bearer abcdef123456", "abcdef123456", "Authorization: <token>"),
    ("bearer abcdef123456", "abcdef123456", "<token>"),
    ("https://tok123@git.example.com/x", "tok123", "https://<secret>@git.example.com/x"),
    ("addr 2001:db8::1 up", "2001:db8::1", "<ip>"),
    ("addr ::1 up", "::1", "<ip>"),
    ("addr fe80::1%eth0 up", "fe80::1", "<ip>"),
    ("addr ::ffff:192.0.2.1 up", "192.0.2.1", "<ip>"),
    ("open file:///opt/secret/a.py", "secret", "<path>"),
    ("on dana_workstation", "dana", "<user>_workstation"),
])
def test_scrub_catches_extra_secrets_and_addresses(text, gone, kept):
    out = scrub(text, SCRUBBER).text
    assert gone not in out
    assert kept in out
    assert scrub(out, SCRUBBER).text == out


@pytest.mark.parametrize("text", ["basic configuration", "token representation", "at 12:34:56"])
def test_scrub_preserves_plain_words_and_timestamps(text):
    done = scrub(text, Scrubber(root=None, home="/home/user", names={"user": "user", "localhost": "host"}))
    assert done.text == text and done.replaced == {}


def test_scrub_here_handles_symlinked_root(tmp_path):
    real = tmp_path / "real_proj"
    real.mkdir()
    link = tmp_path / "link_proj"
    link.symlink_to(real)
    scrubber = Scrubber.here(link)
    assert scrub(f"in {link}/a.py and {real}/b.py", scrubber).text == "in <project>/a.py and <project>/b.py"


def test_load_delete_and_url_validate_draft_data(tmp_path):
    draft = feedback.make(tmp_path, kind="bug", title="Box fails", body=BODY, areas=["core"], scrubber=SCRUBBER)
    assert feedback.load(tmp_path, "../1") is None
    assert feedback.load(tmp_path, -1) is None
    assert feedback.load(tmp_path, True) is None
    assert feedback.delete(tmp_path, "../1") is False
    assert feedback.delete(tmp_path, -1) is False
    assert feedback.delete(tmp_path, True) is False

    injected = feedback.FeedbackDraft(
        id=draft.id, kind="bug", title="Box fails", areas=["core"],
        fields={**draft.fields, "labels": "security", "template": "evil.yml", "title": "bad"},
        replaced={}, created=draft.created,
    )
    url = injected.url()
    assert "labels=" not in url and "evil.yml" not in url and "title=bad" not in url

    path = feedback.store(tmp_path) / f"{draft.id}.json"
    path.write_text("{not json")
    assert feedback.load(tmp_path, draft.id) is None
    path.write_text(json.dumps({"id": draft.id, "kind": "bug", "extra": 1}))
    assert feedback.load(tmp_path, draft.id) is None
    assert feedback.listing(tmp_path) == []


def test_cli_binary_body_eoferror_and_json_send(tmp_path, capsys, monkeypatch):
    bad = tmp_path / "bad.bin"
    bad.write_bytes(b"\xff\xfe\x00\x01")
    assert main(["feedback", "draft", "--root", str(tmp_path), "--kind", "bug", "--title", "x",
                 "--body-file", str(bad)]) == 2
    assert "not a text file" in capsys.readouterr().err

    feedback.make(tmp_path, kind="bug", title="Box fails", body=BODY, scrubber=SCRUBBER)
    monkeypatch.setattr("webbrowser.open", lambda url: True)
    monkeypatch.setattr(feedback, "at_terminal", lambda: True)

    def raise_eof(prompt):
        raise EOFError

    monkeypatch.setattr("builtins.input", raise_eof)
    assert main(["feedback", "send", "1", "--root", str(tmp_path)]) == 1
    assert "not opened" in capsys.readouterr().out

    monkeypatch.setattr("builtins.input", lambda prompt: "y")
    assert main(["feedback", "send", "1", "--root", str(tmp_path), "--json"]) == 0
    captured = capsys.readouterr()
    parsed = json.loads(captured.out)
    assert parsed["id"] == 1 and parsed["browser"] is True
    assert "Open this on GitHub" in captured.err


def test_a_linked_drafts_folder_is_refused(tmp_path, capsys):
    from aicad.cli import main
    from aicad.project_state import LinkedStateError

    other = tmp_path / "other"
    (other / "1.json").parent.mkdir()
    (other / "1.json").write_text("{}")
    (tmp_path / "proj" / ".aicad").mkdir(parents=True)
    (tmp_path / "proj" / ".aicad" / "feedback").symlink_to(other)
    with pytest.raises(LinkedStateError):
        feedback.delete(tmp_path / "proj", 1)
    assert main(["feedback", "list", "--root", str(tmp_path / "proj")]) == 2
    assert "is a link" in capsys.readouterr().err and (other / "1.json").exists()
