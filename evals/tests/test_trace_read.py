"""Reading a session's trace file (`evals.trace`): what is kept, what is counted, and an absent file."""
import json

from evals.trace import TraceLog, read_trace


def line(**changes) -> str:
    return json.dumps({"trace": 1, "command": "build", "ok": True, **changes})


def test_a_bad_line_and_a_trace_2_line_are_counted_and_the_rest_kept(tmp_path):
    path = tmp_path / "trace.jsonl"
    path.write_text("\n".join([line(target="a"), "not json at all", line(target="b"), line(trace=2, target="c"),
                               line(target="d")]) + "\n")
    log = read_trace(path)
    assert isinstance(log, TraceLog)
    assert [r["target"] for r in log.records] == ["a", "b", "d"]
    assert log.bad_lines == 2


def test_a_missing_file_is_an_empty_log(tmp_path):
    log = read_trace(tmp_path / "nothing.jsonl")
    assert log.records == [] and log.bad_lines == 0


def test_a_line_that_is_json_but_not_a_record_is_counted(tmp_path):
    path = tmp_path / "trace.jsonl"
    # a list, a number, a record with no "trace" key, a "trace": true (not the integer 1), a "trace": "1"
    path.write_text("\n".join(["[1, 2]", "7", json.dumps({"command": "build"}), '{"trace": true}',
                               '{"trace": "1"}', line(target="kept")]) + "\n")
    log = read_trace(path)
    assert [r["target"] for r in log.records] == ["kept"]
    assert log.bad_lines == 5


def test_blank_lines_are_neither_kept_nor_counted(tmp_path):
    path = tmp_path / "trace.jsonl"
    path.write_text(line(target="a") + "\n\n   \n" + line(target="b") + "\n")
    log = read_trace(path)
    assert len(log.records) == 2 and log.bad_lines == 0


def test_a_file_that_is_not_text_is_read_as_far_as_it_goes(tmp_path):
    path = tmp_path / "trace.jsonl"
    path.write_bytes(line(target="a").encode() + b"\n\xff\xfe broken\n" + line(target="b").encode() + b"\n")
    log = read_trace(path)
    assert [r["target"] for r in log.records] == ["a", "b"]
    assert log.bad_lines == 1


def test_a_final_line_cut_short_is_counted(tmp_path):
    path = tmp_path / "trace.jsonl"
    path.write_text(line(target="a") + "\n" + line(target="b")[:-6])  # no newline, half a record
    log = read_trace(path)
    assert len(log.records) == 1 and log.bad_lines == 1
