"""The probe-run analyser (`evals.probe_runs`): reading a Claude Code transcript, the shell commands in its Bash
calls, the kinds of call, the lookups and their re-search chains, the failures, the time and the tokens. The
transcripts are made by hand: `fixtures/probe-runs/probe.jsonl`, a whole run whose expected numbers each test says,
and small ones built here."""
import datetime
import json

import pytest

from evals import probe_runs
from evals.model import HarnessError
from evals.probe_runs import (PRICES, aicad_args, cache_rewrites, call_kind, chains, commands, cost, failures,
                              grep_args, lookups,
                              markdown, path_class, project_roots, read_transcript, run_metrics, timing, tool_calls,
                              usage, word_list)

from .conftest import FIXTURES

PROBE = FIXTURES / "probe-runs" / "probe.jsonl"
ROOT = "/work/aicad/probe/project"


def records(*uses, cwd="/w"):
    """Transcript records for tool calls given as `(tool, input, result, is_error)`, each answered a second after
    it was made, the next made a second later."""
    out, t = [], datetime.datetime(2026, 10, 13, 10, 0, 0, tzinfo=datetime.UTC)
    for n, (tool, given, result, error) in enumerate(uses, 1):
        stamp = t.isoformat().replace("+00:00", "Z")
        out.append({"type": "assistant", "timestamp": stamp, "cwd": cwd,
                    "message": {"id": f"m{n}", "role": "assistant",
                                "content": [{"type": "tool_use", "id": f"t{n}", "name": tool, "input": given}],
                                "usage": {"input_tokens": 1, "output_tokens": 1}}})
        t += datetime.timedelta(seconds=1)
        out.append({"type": "user", "timestamp": t.isoformat().replace("+00:00", "Z"), "cwd": cwd,
                    "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": f"t{n}",
                                                             "content": result, "is_error": error}]}})
        t += datetime.timedelta(seconds=1)
    return out


def bash(command, result="", error=False):
    return ("Bash", {"command": command}, result, error)


def read(path, result="text", error=False):
    return ("Read", {"file_path": path}, result, error)


def analysed(*uses, cwd="/w"):
    calls = tool_calls(records(*uses, cwd=cwd))
    roots = project_roots(calls)
    return calls, roots


# -- shell commands -----------------------------------------------------------------------------------------

def test_a_for_loop_runs_its_body_once_per_word_with_the_variables_filled_in():
    cmds = commands('R=a/b && for q in x "y z"; do uv run aicad catalog "$q" --root $R 2>&1 | head -3; done', "/w")
    assert [c.argv for c in cmds] == [["uv", "run", "aicad", "catalog", "x", "--root", "a/b"], ["head", "-3"],
                                      ["uv", "run", "aicad", "catalog", "y z", "--root", "a/b"], ["head", "-3"]]
    assert cmds[0].pipe == [["head", "-3"]]


def test_a_heredoc_body_is_the_command_s_input_not_a_command():
    cmds = commands("cd p && cat > lib/x.py <<'EOF'\nuv run aicad build parts/a.py\nEOF\nuv run aicad test", "/w")
    assert [c.argv[0] for c in cmds] == ["cd", "cat", "uv"]
    assert cmds[1].writes == ["/w/p/lib/x.py"] and "aicad build" in cmds[1].body
    assert aicad_args(cmds[2].argv) == ["test"] and cmds[2].cwd == "/w/p"


def test_redirections_and_their_fd_numbers_are_not_arguments():
    [cmd] = commands("uv run aicad catalog 608 2>&1 >/dev/null", "/w")
    assert aicad_args(cmd.argv) == ["catalog", "608"] and cmd.writes == []


def test_time_timeout_subshells_and_sh_c_are_seen_through():
    [build] = commands("(time uv run aicad build parts/a.py > /tmp/b.txt 2>&1) 2> /tmp/t.txt &", "/w")
    assert aicad_args(build.argv) == ["build", "parts/a.py"] and build.background
    inner = commands("timeout 280 sh -c 'until [ -s f ]; do sleep 5; done'", "/w")
    assert ["sleep", "5"] in [c.argv for c in inner]
    assert aicad_args(commands("bin/aicad help api", "/w")[0].argv) == ["help", "api"]
    assert aicad_args(commands("uv run --project /x aicad skill", "/w")[0].argv) == ["skill"]


def test_comments_and_continued_lines():
    cmds = commands('# look first\nuv run aicad measure p.py \\\n  "a.volume"  # the volume', "/w")
    assert [aicad_args(c.argv) for c in cmds] == [["measure", "p.py", "a.volume"]]


def test_a_grep_s_pattern_and_paths():
    assert grep_args(["grep", "-rn", "-i", "harness\\|loom", "docs/guide", "examples"]) == \
        ("harness\\|loom", ["docs/guide", "examples"])
    assert grep_args(["rg", "-n", "-g", "*.md", "cable", "docs"]) == ("cable", ["docs"])
    assert grep_args(["grep", "-A3", "-e", "x", "-e", "y", "f.md"]) == ("x|y", ["f.md"])
    assert grep_args(["cat", "f"]) is None


# -- kinds of call ------------------------------------------------------------------------------------------

def test_path_classes():
    assert path_class("/w/docs/guide/cables.md", []) == "guide"
    assert path_class("/w/src/aicad/skills/building-mechanisms/SKILL.md", []) == "skill"
    assert path_class("/w/examples/router/parts/router.py", []) == "example"
    assert path_class("/w/p/parts/a.py", ["/w/p"]) == "project"
    assert path_class("/tmp/scratch/x.txt", ["/w/p"]) == "other"


def test_the_project_root_comes_from_root_from_cd_or_from_the_part_file_s_folder():
    _, roots = analysed(bash("R=probe/a && uv run aicad build parts/x.py --root $R"),
                        bash("cd /w/probe/b && uv run aicad test"),
                        bash("uv run aicad render /w/probe/c/parts/x.py"),
                        bash("cd /w && uv run aicad help api"))
    assert roots == ["/w/probe/a", "/w/probe/b", "/w/probe/c"]


def test_a_call_is_its_heaviest_aicad_command_then_python_edit_read_grep_wait_other():
    calls, roots = analysed(
        bash("cd /w/p && cat > lib/a.py <<'EOF'\nx = 1\nEOF\nuv run aicad build parts/a.py && uv run aicad help"),
        bash("uv run aicad catalog M3; uv run aicad help api"),
        bash("uv run python - <<'EOF'\nfrom aicad import Box\nprint(Box)\nEOF"),
        bash("cd /w/p && sed -i '' 's/a/b/' lib/a.py"),
        bash("sed -n 1,40p examples/router/parts/router.py"),
        bash("grep -rn cable docs/guide"),
        bash("ls examples && find docs -name '*.md'"),
        bash("sleep 30; cat /tmp/out.txt"),
        bash("python3 lib/cables.py"),
        read("/w/p/out/a-iso.png"), read("/w/docs/guide/cables.md"),
        ("Edit", {"file_path": "/w/p/parts/a.py"}, "ok", False), ("Write", {"file_path": "/tmp/n.md"}, "ok", False),
        ("Grep", {"pattern": "x", "path": "/w/docs"}, "", False), ("WebFetch", {"url": "u"}, "", False),
        ("SubagentHandback", {"message": "m"}, "", False))
    assert [call_kind(c, roots) for c in calls] == [
        "aicad build", "aicad catalog", "python+aicad", "edit project", "read example", "grep/glob", "grep/glob",
        "wait", "other", "read project", "read guide", "edit project", "edit other", "grep/glob", "web", "other"]


# -- lookups ------------------------------------------------------------------------------------------------

def found(calls, roots):
    return [(lk["kind"], lk["query"], lk["found"], lk["why"]) for lk in lookups(calls, roots)]


def test_a_catalog_query_of_several_words_is_one_query():
    calls, roots = analysed(bash("uv run aicad catalog limit switch",
                                 "no catalog item matches 'limit switch'\nnot in the catalogue yet: limit switches"),
                            bash("uv run aicad catalog", "aicad catalog: 266 items of 38 kinds; ..."))
    assert found(calls, roots) == [("catalog", "limit switch", False, "no catalog match"),
                                   ("catalog", "(none)", True, None)]


def test_catalog_misses_are_named_by_their_query_even_in_a_loop():
    calls, roots = analysed(bash('for q in switch M3; do uv run aicad catalog "$q"; done',
                                 "no catalog item matches 'switch'\ncards: nema_wd6\nbolt M3  d=3mm"))
    assert found(calls, roots) == [("catalog", "switch", False, "no catalog match"), ("catalog", "M3", True, None)]


def test_help_skill_and_card_misses_and_usage_errors():
    calls, roots = analysed(
        bash("uv run aicad help cable", "aicad help: error: argument topic: invalid choice: 'cable' (choose from "
                                        "'features')", True),
        bash("uv run aicad help --find hot end", "no hits for hot end: no help page, exported name, guide, skill or "
                                                 "example mentions any of them, so aicad may have none yet"),
        bash("uv run aicad help --find Swing", "aicad help --find Swing: 28 hits, the best 15\nhelp mech.Swing:1  x"),
        bash("uv run aicad help Swnig", "aicad help: Swnig is no help topic and no exported name; did you mean "
                                        "mech.Swing? Search every page: aicad help --find Swnig.", True),
        bash("uv run aicad help building-mechanisms",
             "aicad help: building-mechanisms is a skill, not a help topic: aicad skill building-mechanisms", True),
        bash("uv run aicad skill cabling", "aicad skill: no skill named 'cabling' (skills: x)", True),
        bash("uv run aicad card vesa_x", "aicad card: no card named 'vesa_x'.", True),
        bash("uv run aicad catalog 2>&1 | head", "aicad catalog: error: the following arguments are required: query"),
        bash("uv run aicad render --help", "usage: aicad render [-h] ..."))
    assert found(calls, roots) == [
        ("help", "cable", False, "unknown help topic"), ("help", "--find hot end", False, "no find hits"),
        ("help", "--find Swing", True, None), ("help", "Swnig", False, "unknown help topic"),
        ("help", "building-mechanisms", False, "a skill, not a topic"),
        ("skill", "cabling", False, "unknown skill"), ("card", "vesa_x", False, "unknown card"),
        ("catalog", "(none)", False, "usage error"), ("help", "render --help", True, None)]


def test_a_lookup_piped_into_grep_is_found_only_when_the_filter_prints():
    calls, roots = analysed(bash("uv run aicad help api 2>&1 | grep -i 'terminal\\|ferrule'", "585:Terminal"),
                            bash("uv run aicad help api | grep -n -i loom", "Exit code 1", True))
    lks = lookups(calls, roots)
    assert [(lk["query"], lk["found"], lk["why"]) for lk in lks] == [
        ("api | grep terminal\\|ferrule", True, None), ("api | grep loom", False, "no grep hits")]
    assert lks[0]["words"] == ["api", "terminal", "ferrule"]


def test_greps_over_the_docs_are_lookups_and_greps_over_the_project_are_not():
    calls, roots = analysed(
        bash("cd /w/p && uv run aicad build parts/a.py"),
        bash("grep -rn -i 'endstop' docs/guide src/aicad/skills", "Exit code 1", True),
        bash("grep -n tray parts/a.py", "12: tray"),
        bash("grep -rl cable examples; grep -n loom docs/guide/cli.md", "examples/plotter/parts/plotter.py"),
        ("Grep", {"pattern": "harness", "path": "/w/src/aicad/skills"}, "No matches found", False))
    assert found(calls, roots) == [("grep", "endstop", False, "no grep hits"), ("grep", "cable", True, None),
                                   ("grep", "loom", False, "no grep hits"), ("grep", "harness", False, "no grep hits")]


def test_echoed_separators_give_each_lookup_its_own_output():
    # the second filter's hit is cut too short to show its word: only its own chunk of output tells
    calls, roots = analysed(bash("uv run aicad help api | grep -n loom; echo ----; "
                                 "uv run aicad help api | grep -n -i 'cable(' | cut -c1-6", "----\n18:aic"))
    assert found(calls, roots) == [("help", "api | grep loom", False, "no grep hits"),
                                   ("help", "api | grep cable(", True, None)]


def test_a_grep_that_zsh_stopped_at_a_glob_is_a_shell_error():
    calls, roots = analysed(bash("grep -rn 'Rail(' examples --include=*.py | head",
                                 "(eval):1: no matches found: --include=*.py"))
    assert found(calls, roots) == [("grep", "Rail(", False, "shell glob error")]
    # zsh's `=word` expansion: `echo ======` fails, and the grep after it never ran
    calls, roots = analysed(bash("cat docs/guide/cables.md; echo ======; grep -l cable docs/guide/*.md",
                                 "# Cable runs\n(eval):1: ===== not found"))
    assert found(calls, roots) == [("read", "docs/guide/cables.md", True, None),
                                   ("grep", "cable", False, "shell error")]


def test_paths_are_shown_from_the_repository_s_folders_when_outside_the_cwd():
    calls, roots = analysed(read("/r/docs/guide/cables.md"), read("/r/examples/plotter/lib/axis.py"),
                            cwd="/r/docs/superpowers/practice")
    assert [lk["query"] for lk in lookups(calls, roots)] == ["docs/guide/cables.md", "examples/plotter/lib/axis.py"]


def test_reads_of_guides_skills_and_examples_are_lookups():
    calls, roots = analysed(read("/w/docs/guide/cable.md", "File does not exist.", True),
                            read("/w/examples/router/parts/router.py"),
                            bash("cat docs/guide/cables.md", "# Cable runs"),
                            bash("cd /w/p && uv run aicad build parts/a.py"), read("/w/p/parts/a.py"))
    assert found(calls, roots) == [("read", "docs/guide/cable.md", False, "file not found"),
                                   ("read", "examples/router/parts/router.py", True, None),
                                   ("read", "docs/guide/cables.md", True, None)]
    assert lookups(calls, roots)[0]["words"] == ["cable"]


def test_python_introspection_of_aicad_is_a_lookup():
    calls, roots = analysed(
        bash("uv run python -c 'from aicad.parts import Cable; import inspect; print(inspect.signature(Cable))'",
             "(spec, a, b)"),
        bash("uv run python - <<'EOF'\nfrom aicad import parts\nhelp(parts.Terminal)\nprint(Box.__doc__)\nEOF",
             "Traceback (most recent call last):\nNameError: name 'Box' is not defined"),
        bash("uv run python - <<'EOF'\nfrom aicad import mm\nprint(3 * mm)\nEOF", "3mm"))
    assert found(calls, roots) == [("python", "signature(Cable)", True, None),
                                   ("python", "help(parts.Terminal), Box.__doc__", False, "python error")]


def test_words_drop_regex_syntax_short_words_and_noise():
    assert word_list("limit.switch\\|endstop\\|\\bramp\\b") == ["limit", "switch", "endstop", "ramp"]
    assert word_list("M2.5 the 23HS22 aicad py 12") == ["m2", "23hs22"]


# -- re-search chains ---------------------------------------------------------------------------------------

def lk(call, words, ok, query=None):
    return {"call": call, "kind": "catalog", "query": query or " ".join(words), "words": words, "found": ok,
            "why": None if ok else "no catalog match"}


def test_a_chain_runs_while_the_agent_misses_or_searches_the_same_words_nearby():
    found_ = [lk(1, [], True), lk(2, ["cable"], False), lk(2, ["wire"], True), lk(4, ["cables", "loom"], False),
              lk(5, ["harness"], True), lk(6, ["router"], True), lk(20, ["harness"], False), lk(21, ["x"], False)]
    assert chains(found_) == [
        {"first_call": 2, "last_call": 5, "calls": 4, "lookup_calls": 3, "lookups": 4, "misses": 2, "found": True,
         "queries": ["cable", "wire", "cables loom", "harness"]},
        {"first_call": 20, "last_call": 21, "calls": 2, "lookup_calls": 2, "lookups": 2, "misses": 2,
         "found": False, "queries": ["harness", "x"]}]


def test_lookups_more_than_two_calls_apart_are_separate_chains():
    assert chains([lk(1, ["cable"], False), lk(5, ["cable"], False)]) == []


def test_lookups_made_together_in_one_call_are_no_chain_by_themselves():
    # a loop's searches were sent at once: none of them followed a miss the agent had seen
    assert chains([lk(3, ["mgn15"], False), lk(3, ["sfu1204"], False), lk(3, ["nema23"], True)]) == []


# -- failures, time and tokens ------------------------------------------------------------------------------

def test_diagnostics_are_read_from_building_calls_only_once_per_call():
    calls, _ = analysed(
        bash("uv run aicad build p.py", "FAILED — 2 errors\np.py:3  a  error  bad-hole  x\n"
                                        "p.py:4  b  error  bad-hole  y\np.py:9  c  info  unused-port  port 'tip'"),
        bash("uv run aicad measure p.py a.bbox", "a.bbox: error: not-measurable: bbox is a property of parts"),
        bash("uv run aicad help lints", "  thin-wall  warning  a wall thinner than..\nerror: bad-hole: x"),
        bash("uv run aicad render p.py --highlight", "aicad render: error: argument --highlight: expected one", True))
    out = failures(calls)
    assert out["diagnostics"] == {"bad-hole": {"level": "error", "calls": 1}, "not-measurable": {"level": "error",
                                  "calls": 1}, "(usage error)": {"level": "error", "calls": 1},
                                  "unused-port": {"level": "info", "calls": 1}}
    assert out["failed_builds"] == 1 and out["tool_errors"] == 1
    assert out["errors"] == [{"call": 4, "tool": "Bash",
                              "text": "aicad render: error: argument --highlight: expected one"}]


def test_usage_keeps_each_message_s_largest_figures_once():
    first = {"input_tokens": 2, "cache_creation_input_tokens": 10, "cache_read_input_tokens": 100, "output_tokens": 5}
    recs = [{"type": "assistant", "message": {"id": "a", "model": "m", "usage": first}},
            {"type": "assistant", "message": {"id": "a", "model": "m", "usage": {**first, "output_tokens": 50}}},
            {"type": "assistant", "message": {"id": "b", "model": "m", "usage": {"input_tokens": 3,
                                                                                   "output_tokens": 7}}},
            {"type": "user", "message": {"id": "c", "usage": {"input_tokens": 1000}}}]
    assert usage(recs) == {"input_tokens": 5, "cache_creation_input_tokens": 10, "cache_read_input_tokens": 100,
                           "output_tokens": 57, "messages": 2, "models": {"m": 2}}


def test_cost_is_priced_per_million_tokens():
    tokens = {"input_tokens": 1_000_000, "cache_creation_input_tokens": 2_000_000,
              "cache_read_input_tokens": 10_000_000, "output_tokens": 100_000}
    assert cost(tokens) == {"input": 3.0, "cache_write": 7.5, "cache_read": 3.0, "output": 1.5, "total": 15.0}
    assert cost(tokens, {**PRICES, "output": 75.0})["output"] == 7.5


# -- a whole run: the fixture transcript --------------------------------------------------------------------

@pytest.fixture(scope="module")
def run():
    return run_metrics(PROBE, label="fixture run")


def test_the_fixture_s_records_and_its_bad_line():
    recs, bad = read_transcript(PROBE)
    assert len(recs) == 37 and bad == 1


def test_a_missing_transcript_is_refused():
    with pytest.raises(HarnessError, match="cannot read"):
        read_transcript(FIXTURES / "probe-runs" / "missing.jsonl")


def test_the_fixture_s_calls_by_kind(run):
    assert run["roots"] == [ROOT]
    assert run["calls"]["total"] == 17
    assert {k: v["calls"] for k, v in run["calls"]["by_kind"].items()} == {
        "aicad build": 2, "aicad export": 1, "aicad measure": 1, "aicad catalog": 1, "aicad help": 3,
        "read guide": 1, "read project": 1, "edit project": 2, "grep/glob": 1, "web": 1, "python+aicad": 1,
        "wait": 1, "other": 1}
    assert run["calls"]["by_kind"]["aicad build"]["seconds"] == 145.0
    assert list(run["calls"]["by_kind"])[:5] == ["aicad build", "aicad export", "aicad measure", "aicad catalog",
                                                 "aicad help"]


def test_the_fixture_s_lookups_and_its_one_chain(run):
    assert [(lk["call"], lk["kind"], lk["query"], lk["found"], lk["why"]) for lk in run["lookups"]] == [
        (1, "help", "(index)", True, None),
        (2, "catalog", "cable", False, "no catalog match"),
        (2, "catalog", "drag chain", True, None),
        (3, "read", "docs/guide/cable.md", False, "file not found"),
        (4, "grep", "harness\\|loom", False, "no grep hits"),
        (5, "help", "cable", False, "unknown help topic"),
        (6, "help", "cables | grep terminal", True, None),
        (14, "python", "signature(Cable)", True, None)]
    assert run["lookup_summary"]["total"] == 8 and run["lookup_summary"]["missed"] == 4
    assert run["chains"] == [{"first_call": 2, "last_call": 6, "calls": 5, "lookup_calls": 5, "lookups": 6,
                              "misses": 4, "found": True,
                              "queries": ["cable", "drag chain", "docs/guide/cable.md", "harness\\|loom", "cable",
                                          "cables | grep terminal"]}]


def test_the_fixture_s_failures(run):
    assert run["failures"]["tool_errors"] == 3
    assert [e["call"] for e in run["failures"]["errors"]] == [3, 4, 5]
    assert run["failures"]["diagnostics"] == {"unknown-param": {"level": "error", "calls": 1},
                                              "unknown-path": {"level": "error", "calls": 1},
                                              "(usage error)": {"level": "error", "calls": 1}}
    assert run["failures"]["failed_builds"] == 1


def test_the_fixture_s_time(run):
    assert run["time"] == {"wall_s": 320.5, "tools_s": 192.7, "tools_union_s": 192.4, "model_s": 128.1,
                           "build_test_render_export_s": 145.5, "aicad_s": 153.5, "wait_s": 30.0,
                           "background_aicad": 1}


def test_the_fixture_s_tokens_and_cost(run):
    assert run["tokens"] == {"input_tokens": 32, "cache_creation_input_tokens": 16000,
                             "cache_read_input_tokens": 320000, "output_tokens": 1560, "messages": 16,
                             "models": {"claude-sonnet-5-5": 16}}
    assert run["cost"] == {"input": 0.0001, "cache_write": 0.06, "cache_read": 0.096, "output": 0.0234,
                           "total": 0.1795}


def test_cache_rewrites_are_the_writes_of_messages_sent_after_a_long_gap():
    recs, _ = read_transcript(PROBE)
    assert cache_rewrites(recs) == {"ttl_s": 300.0, "messages": 0, "tokens": 0}
    # msg_08 comes 90s after msg_07 (a 75s build between), msg_10 75s after msg_09
    assert cache_rewrites(recs, ttl=60.0) == {"ttl_s": 60.0, "messages": 2, "tokens": 2000}


def test_the_fixture_s_cache_rewrites_are_priced_in_the_run(run):
    assert run["cache_rewrites"] == {"ttl_s": 300.0, "messages": 0, "tokens": 0, "cost": 0.0}


def test_timing_without_tool_calls_is_the_wall_time_alone():
    recs = [{"type": "user", "timestamp": "2026-10-13T10:00:00Z"},
            {"type": "user", "timestamp": "2026-10-13T10:01:00Z"}]
    assert timing(recs, [], [])["wall_s"] == 60.0


# -- the report and the command line ------------------------------------------------------------------------

def test_the_markdown_has_a_table_per_run_and_the_roll_ups(run):
    text = markdown([run, {**run, "label": "second run"}])
    assert "## fixture run" in text and "## second run" in text
    assert "| aicad build | 2 · 2m 25s |" in text
    assert "API-equivalent" in text and "$0.18" in text
    missed = text[text.index("### Missed lookups"):]
    assert "| fixture run | 2 | catalog | `cable` | no catalog match |" in missed
    words = text[text.index("### Most-repeated search words"):]
    assert "| cable | 10 | 6 | 2 |" in words


def test_the_command_line_writes_json_and_markdown(tmp_path, capsys):
    out_json, out_md = tmp_path / "runs.json", tmp_path / "runs.md"
    assert probe_runs.main([str(PROBE), "--label", "fixture run", "--json", str(out_json), "--md", str(out_md),
                            "--price-output", "75"]) == 0
    data = json.loads(out_json.read_text())
    assert data["prices"]["output"] == 75.0 and data["runs"][0]["label"] == "fixture run"
    assert data["runs"][0]["cost"]["output"] == 0.117
    assert out_md.read_text().startswith("# Probe runs")
    assert "wrote" in capsys.readouterr().out


def test_the_command_line_prints_markdown_without_outputs_and_refuses_a_label_count_mismatch(capsys):
    assert probe_runs.main([str(PROBE)]) == 0
    assert "## probe" in capsys.readouterr().out
    assert probe_runs.main([str(PROBE), "--label", "a", "--label", "b"]) == 1
    assert "label" in capsys.readouterr().err
