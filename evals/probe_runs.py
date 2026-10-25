"""What a probe run cost and where its agent struggled to find things, from the run's Claude Code transcript.

A probe is a fresh Claude Code agent given a one-paragraph brief to build with aicad, learning only from what a user
sees: `aicad help`, `aicad catalog`, the guides in `docs/guide/`, the skills, `examples/`. Its transcript is JSON
Lines, one record a line, as Claude Code writes it: each record has a `type` (`user`, `assistant`, `attachment`, ...),
a `timestamp` and a `cwd`. An assistant record's `message` holds `content` blocks (a `tool_use` has an `id`, a `name`
and an `input`) and the message's `usage`; several records may carry one message (one `message.id`), each with its
usage so far. A user record's `message.content` holds the `tool_result` blocks (`tool_use_id`, `content`, `is_error`).

    uv run python -m evals.probe_runs <transcript.jsonl> [...] [--label NAME ...] [--json OUT] [--md OUT]

measures each run:

- **Calls by kind**, one kind a tool call. A Bash call is its heaviest `aicad` command (build, test, export, render,
  measure, inspect, query, compare, catalog, help, skill, card, guide), else `python+aicad` (Python that imports
  aicad), an edit (a redirect, `sed -i`, `cp`, a script that writes), `wait` (`sleep`), a read (`cat`, `sed -n`,
  `head`, ...), `grep/glob`, or `other`. A read is classed by its file: `guide` (`docs/guide/`), `skill`
  (`aicad/skills/`), `example` (`examples/`), `project` (under a project root: an aicad call's `--root`, else the
  folder holding its part file's `parts/`, else its working directory) or `other`; an edit is `project` or `other`.
- **Lookups**: each `aicad help [topic]` (and `--help`), `aicad catalog`, `aicad skill`, `aicad card`, `aicad guide`;
  each grep over the guides, skills, examples, `docs/` or a saved `help/` dump; each read of a guide, skill or example
  file; each `python` that imports aicad to call `help()`, `signature()`, `dir()` or read a `__doc__`. A lookup misses
  when aicad says so (`no catalog item matches`, an unknown topic, skill or card, a usage error), a grep (or a lookup
  piped into grep) prints nothing, a file is missing or the Python raised.
- **Re-search chains**: consecutive lookups, at most two other calls apart, each after a miss or sharing a word with
  the chain so far: an estimate of the calls it took to find something, or to give up.
- **Failures**: tool results that are errors, aicad diagnostic codes (each counted once a call) and failed builds.
- **Time**: the wall time from the first record to the last, and each call's time from its `tool_use` to its
  `tool_result` (a call run in the background is not timed: it returns at once).
- **Tokens and cost**: `message.usage` summed over the assistant messages, each message once with its largest
  figures, priced at `PRICES` ($ per million tokens, Sonnet-class list prices; the flags override them): an
  API-equivalent figure, not what a subscription paid. Of the cache writes, those of messages sent over five minutes
  after the one before (the prompt cache expired during a long call, so the context was written again).

Every figure comes from the transcript alone: nothing is re-run, and nothing here imports aicad. The shell is read as
far as these measures need: quotes, `&&`, `;`, pipes, redirections, here-documents, `cd`, variables set in the same
call, `for` loops (expanded), and `time`, `timeout`, `( ... )` and `sh -c` seen through."""
import argparse
import datetime
import json
import posixpath
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from evals.model import HarnessError

PRICES = {"input": 3.0, "output": 15.0, "cache_write": 3.75, "cache_read": 0.30}  # $ per million tokens
_TOKENS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
_PRICED = {"input": "input_tokens", "cache_write": "cache_creation_input_tokens",
           "cache_read": "cache_read_input_tokens", "output": "output_tokens"}
_PRICE_NAMES = {"input": "input", "output": "output", "cache_write": "cache writes", "cache_read": "cache reads"}

_BUILDING = ("build", "test", "export", "render", "drawing", "measure", "inspect", "query", "compare")
_AICAD_ORDER = (*_BUILDING, "catalog", "help", "skill", "card", "guide")
_LOOKUP_COMMANDS = ("help", "catalog", "skill", "card", "guide")
_HEAVY = {f"aicad {name}" for name in ("build", "test", "render", "export")}
_READ_ORDER = ("guide", "skill", "example", "project", "other")
_DOCS = ("guide", "skill", "example")
_KIND_ORDER = (*(f"aicad {name}" for name in _AICAD_ORDER), *(f"read {c}" for c in _READ_ORDER), "edit project",
               "edit other", "grep/glob", "web", "python+aicad", "wait", "other")
_GAP = 2  # a chain's lookups are at most this many other calls apart


# -- the transcript -----------------------------------------------------------------------------------------

def read_transcript(path) -> tuple[list[dict], int]:
    """The records of a transcript in order, and the count of lines that were not JSON objects (a blank line is
    neither). A file that cannot be read is refused."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        raise HarnessError(f"{path}: cannot read the transcript ({error.strerror})") from None
    records, bad = [], 0
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except ValueError:
            bad += 1
            continue
        if isinstance(record, dict):
            records.append(record)
        else:
            bad += 1
    return records, bad


def _time(stamp) -> datetime.datetime | None:
    if not isinstance(stamp, str):
        return None
    try:
        return datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return None


@dataclass
class Call:
    """One tool call: `n` (1-based, in the order made), the tool and its input, the working directory, when it was
    made and answered, the result's text and whether it was an error; a Bash call's simple commands in `cmds`."""
    n: int
    tool: str
    input: dict
    cwd: str
    start: datetime.datetime | None
    end: datetime.datetime | None = None
    text: str = ""
    error: bool = False
    answered: bool = False
    cmds: list = field(default_factory=list)

    @property
    def seconds(self) -> float | None:
        if self.start is None or self.end is None:
            return None
        return max(0.0, (self.end - self.start).total_seconds())

    @property
    def background(self) -> bool:
        return (self.input.get("run_in_background") is True or self.text.startswith("Command running in background")
                or any(cmd.background for cmd in self.cmds))


def _result_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(b.get("text") or "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return ""


def tool_calls(records: list[dict]) -> list[Call]:
    """Every tool call in the order made, each with its result (the first `tool_result` naming its id)."""
    calls, by_id = [], {}
    for record in records:
        message = record.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use" and record.get("type") == "assistant":
                given = block.get("input") if isinstance(block.get("input"), dict) else {}
                call = Call(len(calls) + 1, str(block.get("name") or "?"), given, str(record.get("cwd") or "/"),
                            _time(record.get("timestamp")))
                if call.tool == "Bash":
                    call.cmds = commands(str(given.get("command") or ""), call.cwd)
                calls.append(call)
                by_id[block.get("id")] = call
            elif block.get("type") == "tool_result":
                call = by_id.get(block.get("tool_use_id"))
                if call is None or call.answered:
                    continue
                call.end, call.text = _time(record.get("timestamp")), _result_text(block.get("content"))
                call.error, call.answered = block.get("is_error") is True, True
    return calls


# -- shell commands -----------------------------------------------------------------------------------------

_OPERATORS = sorted(["&&", "||", ";;", "|&", ">>", "<<<", "<<-", "<<", ">&", "<&", "&>>", "&>", ">|", "<>", ";", "|",
                     "&", "(", ")", "<", ">"], key=len, reverse=True)
_SEPARATORS = {";", "&&", "||", "|", "&", "|&", ";;", "(", ")"}
_PIPES = {"|", "|&"}
_OUTPUT = {">", ">>", ">|", "&>", "&>>"}
_HEREDOC = re.compile(r"(?<!<)<<(?!<)-?[ \t]*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
_KEYWORDS = {"if", "then", "else", "elif", "fi", "do", "done", "while", "until", "time", "!", "{", "}", "esac"}
_PREFIXES = {"time", "nice", "nohup", "command", "exec", "builtin"}
_ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_VAR = re.compile(r"\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))")
_LOOP_LIMIT = 64
_UV_VALUED = {"--project", "--directory", "--with", "--python", "-p", "--env-file", "--extra", "--group", "--package",
              "--with-requirements", "--index"}


@dataclass
class Cmd:
    """A simple command as it ran: `argv` with the variables filled in, the redirections taken out and `time`,
    `timeout`, `nice` dropped; `cwd` after the `cd`s before it; `body`, its here-document or `python -c` code;
    `writes`, the files it redirects into; `pipe`, the later stages of its pipeline; `op`, the separator after it."""
    argv: list[str]
    cwd: str
    body: str | None = None
    writes: list[str] = field(default_factory=list)
    pipe: list[list[str]] = field(default_factory=list)
    background: bool = False
    op: str | None = None


def _cut_heredocs(text: str) -> tuple[str, list[str]]:
    """The script without its here-documents' bodies, and the bodies in order."""
    lines, kept, bodies, i = text.split("\n"), [], [], 0
    while i < len(lines):
        line = lines[i]
        kept.append(line)
        i += 1
        for match in _HEREDOC.finditer(line):
            body = []
            while i < len(lines) and lines[i].strip() != match.group(2):
                body.append(lines[i])
                i += 1
            i += 1
            bodies.append("\n".join(body))
    return "\n".join(kept), bodies


def _tokens(text: str) -> list[tuple[str, bool]]:
    """`(text, is_operator)` pairs: quotes taken off words, an unquoted newline a `;`, a backslash-newline joining
    lines, a `#` that starts a word commenting out the line, an fd number glued to a redirection (`2>&1`) dropped."""
    out, word, started, i, n = [], [], False, 0, len(text)

    def flush():
        nonlocal word, started
        if started:
            out.append(("".join(word), False))
        word, started = [], False

    while i < n:
        c = text[i]
        if c == "\\" and i + 1 < n:
            if text[i + 1] != "\n":
                word.append(text[i + 1])
                started = True
            i += 2
        elif c == "'" or (c == "$" and text.startswith("$'", i)):
            start = i + (2 if c == "$" else 1)
            j = text.find("'", start)
            j = n if j < 0 else j
            word.append(text[start:j])
            started, i = True, j + 1
        elif c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                if text[j] == "\\" and j + 1 < n and text[j + 1] in '"\\$`\n':
                    word.append("" if text[j + 1] == "\n" else text[j + 1])
                    j += 2
                else:
                    word.append(text[j])
                    j += 1
            started, i = True, j + 1
        elif c in " \t\r":
            flush()
            i += 1
        elif c == "\n":
            flush()
            out.append((";", True))
            i += 1
        elif c == "#" and not started:
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif c in "|&;()<>":
            if c in "<>" and started and "".join(word).isdigit():
                word, started = [], False
            flush()
            op = next(o for o in _OPERATORS if text.startswith(o, i))
            out.append((op, True))
            i += len(op)
        else:
            word.append(c)
            started = True
            i += 1
    flush()
    return out


def _next_separator(tokens: list[tuple[str, bool]], k: int) -> str | None:
    """The separator a segment ends with, looking past a group's `)` and its redirections: in `(a > f) 2> g &`, `a`
    runs in the background."""
    for text, is_op in tokens[k:]:
        if is_op and text in _SEPARATORS and text not in ("(", ")"):
            return text
    return None


def _segments(tokens: list[tuple[str, bool]]) -> list[tuple[list[tuple[str, bool]], str | None]]:
    out, current = [], []
    for k, (text, is_op) in enumerate(tokens):
        if is_op and text in _SEPARATORS:
            out.append((current, _next_separator(tokens, k)))
            current = []
        else:
            current.append((text, is_op))
    out.append((current, None))
    return [(items, sep) for items, sep in out if items]


def _fill(word: str, env: dict) -> str:
    return _VAR.sub(lambda m: env.get(m.group(1) or m.group(2), m.group(0)), word)


def _resolve(path: str, cwd: str) -> str:
    if not path or path.startswith("~"):
        return path
    return posixpath.normpath(posixpath.join(cwd, path))


def _base(word: str) -> str:
    return posixpath.basename(word)


def _head(words: list[str]) -> list[str]:
    """The words without the keywords that start a branch or a loop's body (`do`, `then`, ...)."""
    k = 0
    while k < len(words) and words[k] in _KEYWORDS - {"done", "while", "until"}:
        k += 1
    return words[k:]


def _loop_end(segments, i: int) -> int:
    depth = 0
    for j in range(i + 1, len(segments)):
        head = _head([t for t, op in segments[j][0] if not op])
        if head and head[0] in ("for", "while", "until"):
            depth += 1
        elif head and head[0] == "done":
            if depth == 0:
                return j
            depth -= 1
    return len(segments)


def _unwrap(argv: list[str]) -> list[str]:
    """`argv` without `time`, `timeout N`, `nice`, `env A=b` and the like before the program."""
    while argv:
        if argv[0] in _PREFIXES:
            argv = argv[1:]
        elif argv[0] == "timeout":
            rest = argv[1:]
            while rest and rest[0].startswith("-"):
                rest = rest[2:] if rest[0] in ("-k", "-s", "--kill-after", "--signal") else rest[1:]
            argv = rest[1:]
        elif argv[0] == "env":
            rest = argv[1:]
            while rest and (rest[0].startswith("-") or _ASSIGN.match(rest[0])):
                rest = rest[1:]
            argv = rest
        else:
            break
    return argv


def _program(argv: list[str]) -> tuple[str, list[str]]:
    """The program's name and its arguments, seeing through `uv run [options]`."""
    if len(argv) > 1 and _base(argv[0]) == "uv" and argv[1] == "run":
        k = 2
        while k < len(argv) and argv[k].startswith("-"):
            k += 2 if argv[k] in _UV_VALUED else 1
        argv = argv[k:]
    if not argv:
        return "", []
    return _base(argv[0]), argv[1:]


def _one(items, sep, env: dict, cwd: list, out: list, depth: int) -> None:
    argv, writes, body, k = [], [], None, 0
    while k < len(items):
        text, is_op = items[k]
        if is_op:  # a redirection, and its target
            target = items[k + 1][0] if k + 1 < len(items) and not items[k + 1][1] else None
            k += 1 if target is None else 2
            if text in ("<<", "<<-"):
                body = target if body is None else f"{body}\n{target}"
            elif text in _OUTPUT and target and _fill(target, env) != "/dev/null":
                writes.append(_resolve(_fill(target, env), cwd[0]))
            continue
        argv.append(_fill(text, env))
        k += 1
    while argv and argv[0] in _KEYWORDS:
        argv = argv[1:]
    if argv and argv[0] in ("export", "local", "declare", "readonly"):
        argv = [w for w in argv[1:] if _ASSIGN.match(w)] or [""]
    if argv and all(_ASSIGN.match(w) for w in argv):  # NAME=value: the shell's own variables
        for word in argv:
            name, _, value = word.partition("=")
            env[name] = value
        return
    while argv and _ASSIGN.match(argv[0]):  # NAME=value cmd: that command's environment only
        argv = argv[1:]
    argv = _unwrap(argv)
    if not argv or argv == [""]:
        return
    if argv[0] == "cd":
        if len(argv) > 1 and not argv[1].startswith("-"):
            cwd[0] = _resolve(argv[1], cwd[0])
    elif _base(argv[0]) in ("sh", "bash", "zsh") and "-c" in argv and depth < 3:
        script = argv[argv.index("-c") + 1:]
        if script:
            out.extend(commands(script[0], cwd[0], depth + 1))
        return
    name, args = _program(argv)
    if name.startswith("python") and "-c" in args and args.index("-c") + 1 < len(args):
        body = args[args.index("-c") + 1]
    out.append(Cmd(argv, cwd[0], body, writes, background=sep == "&", op=sep))


def _run(segments, env: dict, cwd: list, out: list, depth: int) -> None:
    i = 0
    while i < len(segments):
        items, sep = segments[i]
        head = _head([t for t, op in items if not op])
        if len(head) >= 3 and head[0] == "for" and head[2] == "in":
            end = _loop_end(segments, i)
            for item in [_fill(w, env) for w in head[3:]][:_LOOP_LIMIT]:
                _run(segments[i + 1:end], {**env, head[1]: item}, cwd, out, depth)
            i = end + 1
            continue
        _one(items, sep, env, cwd, out, depth)
        i += 1


def commands(text: str, cwd: str, _depth: int = 0) -> list[Cmd]:
    """The simple commands of a Bash call's script, in the order they run, a `for` loop's body once per word."""
    script, bodies = _cut_heredocs(text)
    tokens, bodies = _tokens(script), iter(bodies)
    for k, (word, is_op) in enumerate(tokens):  # a here-document's tag stands for its body
        if is_op and word in ("<<", "<<-") and k + 1 < len(tokens) and not tokens[k + 1][1]:
            tokens[k + 1] = (next(bodies, ""), False)
    out: list[Cmd] = []
    _run(_segments(tokens), {}, [cwd], out, _depth)
    if _depth == 0:
        for k, cmd in enumerate(out):
            j = k
            while out[j].op in _PIPES and j + 1 < len(out):
                j += 1
                cmd.pipe.append(out[j].argv)
    return out


def aicad_args(argv: list[str]) -> list[str] | None:
    """The arguments of an `aicad` command (run as `aicad`, `bin/aicad` or `uv run [...] aicad`), else None."""
    name, args = _program(argv)
    return args if name == "aicad" else None


_AICAD_VALUED = {"--root", "-o", "--override", "--timeout", "--out", "--views", "--part", "--size", "--highlight",
                 "--section", "--format", "--option", "--view", "--strict-rebuilds"}


@dataclass
class _Aicad:
    kind: str  # the subcommand; help for `--help` and for a bare `aicad`
    pos: list[str]
    opts: dict
    flags: set
    asked: str | None = None  # `render --help`: the usage asked for


def _aicad(args: list[str]) -> _Aicad:
    sub, pos, opts, flags, k = None, [], {}, set(), 0
    while k < len(args):
        arg = args[k]
        if arg.startswith("-") and arg != "-":
            if arg.startswith("--") and "=" in arg:
                key, _, value = arg.partition("=")
                opts.setdefault(key, []).append(value)
            elif arg in _AICAD_VALUED and k + 1 < len(args):
                opts.setdefault(arg, []).append(args[k + 1])
                k += 1
            else:
                flags.add(arg)
        elif sub is None:
            sub = arg
        else:
            pos.append(arg)
        k += 1
    if flags & {"-h", "--help"}:
        return _Aicad("help", [], opts, flags, f"{sub} --help" if sub else "--help")
    return _Aicad(sub or "help", pos, opts, flags)


def _aicad_calls(call: Call) -> list[tuple[Cmd, _Aicad]]:
    return [(cmd, _aicad(args)) for cmd in call.cmds if (args := aicad_args(cmd.argv)) is not None]


_GREP_VALUED = {"-e", "-f", "-A", "-B", "-C", "-m", "-d", "-D", "--include", "--exclude", "--exclude-dir",
                "--max-count", "--context", "--after-context", "--before-context", "--regexp", "--file", "--label"}
_RG_VALUED = {"-e", "-f", "-g", "--glob", "--iglob", "-t", "--type", "-T", "--type-not", "-A", "-B", "-C", "-m",
              "--max-count", "-M", "--max-columns", "-r", "--replace", "-j", "--threads", "--type-add", "--regexp",
              "--file", "-E", "--encoding"}
_GREPS = {"grep", "egrep", "fgrep", "ggrep", "rg", "ag", "ack"}


def _grep_parts(argv: list[str]) -> tuple[str, list[str], list[str]] | None:
    name, args = _program(argv)
    if name == "git" and args[:1] == ["grep"]:
        name, args = "grep", args[1:]
    if name not in _GREPS:
        return None
    valued = _RG_VALUED if name in ("rg", "ag") else _GREP_VALUED
    patterns, positional, flags, k = [], [], [], 0
    while k < len(args):
        arg = args[k]
        if arg == "--":
            positional += args[k + 1:]
            break
        if arg.startswith("-") and len(arg) > 1:
            if arg in ("-e", "--regexp") and k + 1 < len(args):
                patterns.append(args[k + 1])
                k += 1
            elif arg.startswith("--regexp="):
                patterns.append(arg.partition("=")[2])
            elif arg in valued:
                k += 1
            else:
                flags.append(arg)
            k += 1
            continue
        positional.append(arg)
        k += 1
    if not patterns:
        if not positional:
            return None
        patterns, positional = [positional[0]], positional[1:]
    return "|".join(patterns), positional, [name, *flags]


def grep_args(argv: list[str]) -> tuple[str, list[str]] | None:
    """A grep's (or rg's) pattern, several joined by `|`, and its paths; None when it is not a grep."""
    parts = _grep_parts(argv)
    return None if parts is None else parts[:2]


def _short(flags: list[str], letter: str, long: str) -> bool:
    return any(f == long or (f.startswith("-") and not f.startswith("--") and letter in f[1:]) for f in flags)


_READERS = {"cat": set(), "head": {"-n", "-c"}, "tail": {"-n", "-c"}, "less": set(), "more": set(), "bat": set(),
            "nl": set(), "wc": set(), "column": {"-s", "-c"}, "diff": {"-x", "-X"}, "cut": {"-c", "-f", "-d", "-b"},
            "sed": {"-e", "-f"}, "awk": {"-F", "-v", "-f"}}
_GLOBS = {"ls", "find", "tree", "fd", "du", "file", "stat"}


def _positional(args: list[str], valued: set) -> list[str]:
    out, k = [], 0
    while k < len(args):
        if args[k].startswith("-") and len(args[k]) > 1:
            k += 2 if args[k] in valued else 1
            continue
        out.append(args[k])
        k += 1
    return out


def _in_place(name: str, args: list[str]) -> bool:
    return name == "sed" and any(a == "-i" or a.startswith(("-i", "--in-place")) for a in args)


def _read_files(argv: list[str]) -> list[str]:
    name, args = _program(argv)
    if name not in _READERS or _in_place(name, args):
        return []
    files = _positional(args, _READERS[name])
    if name in ("sed", "awk") and not any(a in ("-e", "-f") for a in args):
        files = files[1:]  # the script
    return [f for f in files if f and f != "-"]


_PY_WRITES = re.compile(r"\.write\(|write_text\(|write_bytes\(|open\([^)]*['\"][wa]b?\+?['\"]")
_IMPORTS_AICAD = re.compile(r"\b(?:from\s+aicad(?:\.\w+)*\s+import|import\s+aicad)\b")


def _python_code(cmd: Cmd) -> str | None:
    name, _ = _program(cmd.argv)
    return cmd.body if name.startswith("python") else None


def _edit_targets(cmd: Cmd) -> list[str]:
    targets = list(cmd.writes)
    name, args = _program(cmd.argv)
    if _in_place(name, args):
        files = [f for f in _positional([a for a in args if not a.startswith("-i")], {"-e", "-f"}) if f]
        targets += files if any(a in ("-e", "-f") for a in args) else files[1:]
    elif name in ("cp", "mv"):
        positional = _positional(args, set())
        targets += positional[-1:] if len(positional) > 1 else []
    elif name in ("rm", "touch", "tee"):
        targets += _positional(args, set())
    code = _python_code(cmd)
    if code and _PY_WRITES.search(code):
        targets.append(cmd.cwd)
    return [_resolve(t, cmd.cwd) for t in targets if t and t != "/dev/null"]


# -- kinds of call ------------------------------------------------------------------------------------------

def path_class(path: str, roots: list[str]) -> str:
    """`project` (under a project root), `guide`, `skill`, `example` or `other`."""
    if any(path == root or path.startswith(root.rstrip("/") + "/") for root in roots):
        return "project"
    padded = path.rstrip("/") + "/"
    if "/docs/guide/" in padded:
        return "guide"
    if "/aicad/skills/" in padded:
        return "skill"
    if "/examples/" in padded:
        return "example"
    return "other"


def _documentation(path: str, roots: list[str]) -> bool:
    """Whether a grep over `path` searches what a user reads: the guides, skills and examples, `docs/`, a README,
    or a folder of saved `aicad help` pages (`.../help/`)."""
    kind = path_class(path, roots)
    if kind != "other":
        return kind in _DOCS
    padded = path.rstrip("/") + "/"
    return "/docs/" in padded or "/help/" in padded or _base(path).lower().startswith("readme")


def _root_of(cmd: Cmd, aicad: _Aicad) -> str | None:
    if aicad.kind not in _BUILDING or aicad.asked:
        return None
    if aicad.opts.get("--root"):
        return _resolve(aicad.opts["--root"][-1], cmd.cwd)
    if aicad.kind == "test":
        return _resolve(aicad.pos[0], cmd.cwd) if aicad.pos else cmd.cwd
    target = next((p for p in aicad.pos if p.endswith(".py")), None)
    if target:
        dirs = _resolve(target, cmd.cwd).split("/")[:-1]
        if "parts" in dirs:
            return "/".join(dirs[:len(dirs) - 1 - dirs[::-1].index("parts")]) or "/"
    return cmd.cwd


def project_roots(calls: list[Call]) -> list[str]:
    """The project roots the run's building aicad calls named, in the order first seen."""
    roots = []
    for call in calls:
        for cmd, aicad in _aicad_calls(call):
            root = _root_of(cmd, aicad)
            if root and root not in roots:
                roots.append(root)
    return roots


def _rank(name: str) -> int:
    return _AICAD_ORDER.index(name) if name in _AICAD_ORDER else len(_AICAD_ORDER)


def call_kind(call: Call, roots: list[str]) -> str:
    """The call's one kind (the module's docstring lists them)."""
    if call.tool == "Bash":
        subs = [aicad.kind for _, aicad in _aicad_calls(call)]
        if subs:
            return "aicad " + min(subs, key=_rank)
        if any(_IMPORTS_AICAD.search(_python_code(cmd) or "") for cmd in call.cmds):
            return "python+aicad"
        edits = [path_class(t, roots) for cmd in call.cmds for t in _edit_targets(cmd)]
        if edits:
            return "edit project" if "project" in edits else "edit other"
        names = [_program(cmd.argv)[0] for cmd in call.cmds]
        if any(name in ("sleep", "wait") for name in names):
            return "wait"
        reads = [path_class(_resolve(f, cmd.cwd), roots) for cmd in call.cmds for f in _read_files(cmd.argv)]
        if reads:
            return "read " + min(reads, key=_READ_ORDER.index)
        if any(grep_args(cmd.argv) for cmd in call.cmds) or any(name in _GLOBS for name in names):
            return "grep/glob"
        return "other"
    path = _resolve(str(call.input.get("file_path") or call.input.get("notebook_path") or ""), call.cwd)
    if call.tool == "Read":
        return "read " + path_class(path, roots)
    if call.tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        return "edit project" if path_class(path, roots) == "project" else "edit other"
    if call.tool in ("Grep", "Glob"):
        return "grep/glob"
    if call.tool in ("WebSearch", "WebFetch"):
        return "web"
    if call.tool in ("TaskOutput", "BashOutput", "Monitor"):
        return "wait"
    return "other"


# -- lookups ------------------------------------------------------------------------------------------------

_STOP = frozenset({"the", "and", "or", "of", "to", "in", "is", "for", "on", "at", "py", "md", "txt", "aicad", "self",
                   "mm", "def", "class", "import", "from", "index", "help", "none"})
_REGEX_CLASS = re.compile(r"\\[bBsSwWdDAZz<>]")
_INTROSPECT = re.compile(r"\b(help|signature|getdoc|getsource|getmembers|getfullargspec|dir|fields|vars)\(\s*"
                         r"([A-Za-z_][\w.]*)|([A-Za-z_][\w.]*)\.(__doc__|__annotations__|__dataclass_fields__"
                         r"|__signature__)")
_PY_ERROR = re.compile(r"Traceback \(most recent call last\)|^\w*(Error|Exception): ", re.M)
_NOT_FOUND = re.compile(r"does not exist|No such file", re.I)
_QUIET = {"cd", "mkdir", "export", "set", "true", ":", "sleep", "rm", "cp", "mv", "touch", "unset", "source", "."}
_ZSH_ERROR = re.compile(r"^\(eval\):\d+: ", re.M)
_NOISE = re.compile(r"^\s*$|^Exit code \d+\s*$|^\(Bash completed with no output\)\s*$|^\s*[=#\-]{2,}.*$")


def word_list(text: str) -> list[str]:
    """The words a search used: lower case, regex classes and punctuation taken out, without one-letter words,
    numbers of fewer than three digits and noise (`the`, `py`, `aicad`, ...)."""
    words = re.findall(r"[a-z0-9_]+", _REGEX_CLASS.sub(" ", text).lower())
    return [w for w in words if len(w) >= 2 and w not in _STOP and not (w.isdigit() and len(w) < 3)]


def _stem(word: str) -> str:
    if len(word) > 4 and word.endswith(("ches", "shes", "xes", "sses")):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _path_words(path: str) -> list[str]:
    parts = path.rstrip("/").split("/")
    stem = posixpath.splitext(parts[-1])[0]
    if stem.upper() in ("SKILL", "README", "INDEX", "__INIT__") and len(parts) > 1:
        stem = parts[-2]
    return word_list(stem.replace("-", " "))


def _shown(path: str, cwd: str) -> str:
    """A path relative to the working directory, else from the repository's `docs/`, `examples/` or `src/aicad/`."""
    base = cwd.rstrip("/") + "/"
    if path.startswith(base):
        return path[len(base):]
    found = [k for k in (path.find(m) for m in ("/docs/", "/examples/", "/src/aicad/")) if k >= 0]
    return path[min(found) + 1:] if found else path


def _clean(text: str) -> str:
    """The output without blank lines, `Exit code N`, Claude Code's no-output note and echoed separators."""
    return "\n".join(line for line in text.splitlines() if not _NOISE.match(line))


def _aicad_query(aicad: _Aicad) -> tuple[str, list[str]]:
    if aicad.asked:  # a command's usage: read, not searched for
        return aicad.asked, []
    if aicad.kind == "catalog":
        if not aicad.pos:
            return "(none)", []
        query = " ".join(aicad.pos)  # quick fix 8: several words are one query
        return query or "''", word_list(query)
    if aicad.kind == "skill":
        query = "/".join(aicad.pos) or "(index)"
        return query + (" --example" if "--example" in aicad.flags else ""), word_list(" ".join(aicad.pos))
    if aicad.kind == "help" and "--find" in aicad.flags:  # aicad help --find WORD [WORD ...]
        return "--find " + " ".join(aicad.pos), word_list(" ".join(aicad.pos))
    if aicad.pos:
        return aicad.pos[0], word_list(aicad.pos[0])
    return "(index)", []


def _aicad_miss(aicad: _Aicad, text: str) -> str | None:
    """What aicad said when a lookup found nothing, else None."""
    if aicad.asked:
        return None
    topic = aicad.pos[0] if aicad.pos else None
    if topic is None:  # a catalog with no query, a skill --example with no name: usage errors
        return "usage error" if re.search(rf"^aicad {re.escape(aicad.kind)}: error: ", text, re.M) else None
    if aicad.kind == "catalog" and f"no catalog item matches {' '.join(aicad.pos)!r}" in text:
        return "no catalog match"
    if aicad.kind == "help" and "--find" in aicad.flags and f"no hits for {' '.join(aicad.pos)}:" in text:
        return "no find hits"
    if aicad.kind == "help" and (f"invalid choice: {topic!r}" in text
                                 or f"{topic} is no help topic and no exported name" in text):
        return "unknown help topic"  # argparse's refusal before `aicad help <Name>`, aicad's own since
    if aicad.kind == "help" and f"{topic} is a skill, not a help topic" in text:
        return "a skill, not a topic"
    if aicad.kind == "skill":
        if f"no skill named {topic!r}" in text:
            return "unknown skill"
        if len(aicad.pos) > 1 and f"has no resource {aicad.pos[1]!r}" in text:
            return "unknown skill resource"
        if f"skill {topic!r} has no example" in text:
            return "no skill example"
    if aicad.kind in ("card", "guide") and f"no {aicad.kind} named {topic!r}" in text:
        return f"unknown {aicad.kind}"
    return None


def _filter(cmd: Cmd) -> str | None:
    """The pattern of the first grep (not `-v`) a command's output is piped through, else None."""
    for stage in cmd.pipe:
        parts = _grep_parts(stage)
        if parts and not _short(parts[2], "v", "--invert-match"):
            return parts[0]
    return None


def _is_stage(cmds: list[Cmd], k: int) -> bool:
    return k > 0 and cmds[k - 1].op in _PIPES


def _introspected(code: str) -> list[tuple[str, str]]:
    """`(what was asked, the name asked about)` for each `help(X)`, `signature(X)`, `X.__doc__`, ... in the code."""
    out = []
    for match in _INTROSPECT.finditer(code):
        shown, name = ((f"{match.group(1)}({match.group(2)})", match.group(2)) if match.group(1)
                       else (f"{match.group(3)}.{match.group(4)}", match.group(3)))
        name = ".".join(p for p in name.split(".") if not p.startswith("__"))
        if (shown, name) not in out:
            out.append((shown, name))
    return out


def _lookup(call: Call, kind: str, query: str, words: list[str], why: str | None) -> dict:
    return {"call": call.n, "kind": kind, "query": query, "words": words, "found": why is None, "why": why}


def _echo_marks(call: Call) -> list[tuple[int, int]]:
    """`(command index, output line)` for each `echo` whose text is found in the output, in order: the separators
    agents print between searches (`echo "== $q"`), which split the output into each command's part."""
    lines, marks, start = call.text.splitlines(), [], 0
    for k, cmd in enumerate(call.cmds):
        name, args = _program(cmd.argv)
        if name != "echo" or cmd.writes or cmd.op in _PIPES or _is_stage(call.cmds, k):
            continue
        said = " ".join(a for a in args if a not in ("-n", "-e", "-E")).strip()
        if not said or "$" in said:
            continue
        for j in range(start, len(lines)):
            if lines[j].strip() == said:
                marks.append((k, j))
                start = j + 1
                break
    return marks


def _chunk(call: Call, marks: list[tuple[int, int]], k: int) -> tuple[int, int, str]:
    """The commands (exclusive bounds) and the output between the echoes around command `k`."""
    lines = call.text.splitlines()
    low, low_line = max((m for m in marks if m[0] < k), default=(-1, -1))
    high, high_line = min((m for m in marks if m[0] > k), default=(len(call.cmds), len(lines)))
    return low, high, "\n".join(lines[low_line + 1:high_line])


def _bash_lookups(call: Call, roots: list[str]) -> list[dict]:
    found = []  # (the command's index, the lookup, its filter's words or None, a grep -l's paths)
    for k, cmd in enumerate(call.cmds):
        args = aicad_args(cmd.argv)
        if args is not None:
            aicad = _aicad(args)
            if aicad.kind in _LOOKUP_COMMANDS:
                query, words = _aicad_query(aicad)
                pattern, extra = _filter(cmd), None
                if pattern is not None:
                    extra = word_list(pattern)
                    query, words = f"{query} | grep {pattern}", words + extra
                found.append((k, _lookup(call, aicad.kind, query, words, _aicad_miss(aicad, call.text)), extra, []))
            continue
        grep = _grep_parts(cmd.argv)
        if grep is not None:
            pattern, paths, flags = grep
            recursive = flags[0] in ("rg", "ag", "ack") or _short(flags, "r", "--recursive") or _short(flags, "R", "")
            targets = [_resolve(p, cmd.cwd) for p in paths] or ([cmd.cwd] if recursive else [])
            if not _is_stage(call.cmds, k) and any(_documentation(t, roots) for t in targets):
                lists = [re.split(r"[*?\[]", p)[0] for p in paths] if _short(flags, "l", "--files-with-matches") else []
                stopped = any(f"no matches found: {arg}" in call.text for arg in cmd.argv if re.search(r"[*?\[]", arg))
                found.append((k, _lookup(call, "grep", pattern, word_list(pattern),
                                         "shell glob error" if stopped else None), word_list(pattern), lists))
            continue
        for path in (_resolve(f, cmd.cwd) for f in _read_files(cmd.argv)):
            if path_class(path, roots) in _DOCS:
                missing = re.search(rf"{re.escape(_base(path))}: No such file", call.text)
                found.append((k, _lookup(call, "read", _shown(path, call.cwd), _path_words(path),
                                         "file not found" if missing else None), None, []))
        code = _python_code(cmd)
        if code and _IMPORTS_AICAD.search(code) and (asked := _introspected(code)):
            words = [w for _, name in asked for w in word_list(name)]
            # a python error, found later from its own part of the output
            found.append((k, _lookup(call, "python", ", ".join(s for s, _ in asked), words, None), None, []))
    marks, out = _echo_marks(call), []
    for k, lookup, extra, lists in found:
        low, high, part = _chunk(call, marks, k)
        text = _clean(part)
        mates = [j for j, _, _, _ in found if low < j < high]
        lone = len(mates) == 1 and all(_program(c.argv)[0] in _QUIET or c.writes for j, c in enumerate(call.cmds)
                                       if low < j < high and j not in mates and not _is_stage(call.cmds, j))
        if lookup["kind"] == "python" and _PY_ERROR.search(part):
            lookup.update(found=False, why="python error")
        elif lookup["why"] is None and extra is not None:  # a grep, or a lookup piped into one
            seen = (any(line.startswith(tuple(lists)) for line in text.splitlines()) if lists
                    else not extra or any(w in text.lower() for w in extra))
            if not text or not (lone or seen):  # after a zsh error, the grep may never have run
                lookup.update(found=False, why="shell error" if _ZSH_ERROR.search(call.text) else "no grep hits")
        out.append(lookup)
    return out


def lookups(calls: list[Call], roots: list[str]) -> list[dict]:
    """Every lookup in the order made: `call`, `kind` (help, catalog, skill, card, guide, grep, read, python),
    `query` (what was searched, as given), `words` (its words, `word_list`), `found` and `why` it missed."""
    out = []
    for call in calls:
        if call.tool == "Bash":
            out += _bash_lookups(call, roots)
        elif call.tool == "Read":
            path = _resolve(str(call.input.get("file_path") or ""), call.cwd)
            if path_class(path, roots) in _DOCS:
                why = ("file not found" if _NOT_FOUND.search(call.text) else "error") if call.error else None
                out.append(_lookup(call, "read", _shown(path, call.cwd), _path_words(path), why))
        elif call.tool == "Grep":
            path = _resolve(str(call.input.get("path") or "."), call.cwd)
            if _documentation(path, roots):
                pattern = str(call.input.get("pattern") or "")
                empty = call.error or not _clean(call.text) or re.match(r"No (matches|files) found", call.text.strip())
                out.append(_lookup(call, "grep", pattern, word_list(pattern), "no grep hits" if empty else None))
    return out


def chains(found: list[dict], gap: int = _GAP) -> list[dict]:
    """The re-search chains, made of the calls that looked things up (a call's lookups were sent together, so one
    call is one step): runs of such calls at most `gap` other calls apart, each one after a call with a miss or
    sharing a word (by stem) with the chain so far. Those of two lookup calls or more, each with its span of calls,
    its lookup calls, lookups and misses, whether its last call found something, and its queries in order."""
    steps = []
    for lookup in found:
        if steps and steps[-1][0]["call"] == lookup["call"]:
            steps[-1].append(lookup)
        else:
            steps.append([lookup])
    runs, current = [], []
    for step in steps:
        if current:
            near = step[0]["call"] - current[-1][0]["call"] - 1 <= gap
            seen = {_stem(w) for earlier in current for lk in earlier for w in lk["words"]}
            same = (any(not lk["found"] for lk in current[-1])
                    or bool(seen & {_stem(w) for lk in step for w in lk["words"]}))
            if near and same:
                current.append(step)
                continue
            runs.append(current)
        current = [step]
    if current:
        runs.append(current)
    out = []
    for run in runs:
        if len(run) < 2:
            continue
        flat = [lk for step in run for lk in step]
        out.append({"first_call": run[0][0]["call"], "last_call": run[-1][0]["call"],
                    "calls": run[-1][0]["call"] - run[0][0]["call"] + 1, "lookup_calls": len(run),
                    "lookups": len(flat), "misses": sum(not lk["found"] for lk in flat),
                    "found": any(lk["found"] for lk in run[-1]), "queries": [lk["query"] for lk in flat]})
    return out


# -- failures, time and tokens ------------------------------------------------------------------------------

_DIAG_ROW = re.compile(r"\s{2,}(error|warning|info)\s{2,}([a-z]+(?:-[a-z]+)*)\s{2,}")
_DIAG_ERROR = re.compile(r"(?<![\w-])error: ([a-z]+(?:-[a-z]+)*): ")
_USAGE = re.compile(r"^aicad(?: [a-z-]+)?: error: ", re.M)
_SEVERITY = {"error": 0, "warning": 1, "info": 2}


def _first(text: str, width: int = 160) -> str:
    text = re.sub(r"</?tool_use_error>", "", text)
    line = " · ".join(part.strip() for part in text.splitlines() if part.strip())
    return line if len(line) <= width else line[:width - 1] + "…"


def failures(calls: list[Call]) -> dict:
    """`tool_errors` and each one's call, tool and first lines; `diagnostics`, each aicad code with its worst level
    and the number of calls that showed it (codes are read from building commands' output; a usage error from any
    aicad command's, as `(usage error)`), most severe first; `failed_builds`, the building calls that said FAILED."""
    errors, diagnostics, failed = [], {}, 0
    for call in calls:
        if call.error:
            errors.append({"call": call.n, "tool": call.tool, "text": _first(call.text)})
        kinds = {aicad.kind for _, aicad in _aicad_calls(call)}
        if not kinds:
            continue
        seen: dict[str, str] = {}

        def note(code, level):
            if code not in seen or _SEVERITY[level] < _SEVERITY[seen[code]]:
                seen[code] = level

        if kinds & set(_BUILDING):
            for level, code in _DIAG_ROW.findall(call.text):
                note(code, level)
            for code in _DIAG_ERROR.findall(call.text):
                note(code, "error")
            failed += "FAILED —" in call.text
        if _USAGE.search(call.text):
            note("(usage error)", "error")
        for code, level in seen.items():
            entry = diagnostics.setdefault(code, {"level": level, "calls": 0})
            entry["calls"] += 1
            if _SEVERITY[level] < _SEVERITY[entry["level"]]:
                entry["level"] = level
    ordered = dict(sorted(diagnostics.items(), key=lambda kv: (_SEVERITY[kv[1]["level"]], -kv[1]["calls"], kv[0])))
    return {"tool_errors": len(errors), "errors": errors, "diagnostics": ordered, "failed_builds": failed}


def _r(seconds: float) -> float:
    return round(seconds, 1)


def _union(spans: list[tuple]) -> float:
    total, end = 0.0, None
    for start, stop in sorted(spans):
        if end is None or start > end:
            total += (stop - start).total_seconds()
            end = stop
        elif stop > end:
            total += (stop - end).total_seconds()
            end = stop
    return total


def timing(records: list[dict], calls: list[Call], kinds: list[str]) -> dict:
    """Seconds: `wall_s` from the first record to the last; `tools_s` summed over the calls and `tools_union_s` with
    calls made together counted once; `model_s` the rest of the wall time; `build_test_render_export_s`, `aicad_s`
    and `wait_s` in those kinds of call; `background_aicad`, the aicad calls run in the background (not timed)."""
    stamps = [t for t in (_time(r.get("timestamp")) for r in records) if t is not None]
    wall = (max(stamps) - min(stamps)).total_seconds() if stamps else 0.0
    spans = [(c.start, c.end) for c in calls if c.seconds is not None]
    union = _union(spans)

    def within(test) -> float:
        return _r(sum(c.seconds or 0.0 for c, k in zip(calls, kinds) if test(k)))

    return {"wall_s": _r(wall), "tools_s": _r(sum((e - s).total_seconds() for s, e in spans)),
            "tools_union_s": _r(union), "model_s": _r(wall - union),
            "build_test_render_export_s": within(lambda k: k in _HEAVY),
            "aicad_s": within(lambda k: k.startswith("aicad ")), "wait_s": within(lambda k: k == "wait"),
            "background_aicad": sum(1 for c, k in zip(calls, kinds) if k.startswith("aicad ") and c.background)}


def usage(records: list[dict]) -> dict:
    """The four token figures summed over the assistant messages, each message (`message.id`) once with the largest
    of each figure its records carry; `messages`, their count; `models`, the messages per model."""
    per, models = {}, {}
    for k, record in enumerate(records):
        message = record.get("message")
        if record.get("type") != "assistant" or not isinstance(message, dict) or not isinstance(
                message.get("usage"), dict):
            continue
        key = message.get("id") or f"record {k}"
        figures = per.setdefault(key, dict.fromkeys(_TOKENS, 0))
        for name in _TOKENS:
            value = message["usage"].get(name)
            if isinstance(value, int) and not isinstance(value, bool):
                figures[name] = max(figures[name], value)
        models.setdefault(key, str(message.get("model") or "?"))
    out = {name: sum(f[name] for f in per.values()) for name in _TOKENS}
    return {**out, "messages": len(per), "models": dict(Counter(models.values()))}


def cache_rewrites(records: list[dict], ttl: float = 300.0) -> dict:
    """The cache writes of the messages sent more than `ttl` seconds after the assistant record before them (a long
    tool call between): the prompt cache (5 minutes by default) has expired, so the whole context is written again.
    `messages` and their `tokens` (each message's largest `cache_creation_input_tokens`)."""
    written, late, last = {}, set(), None
    for k, record in enumerate(records):
        message = record.get("message")
        if record.get("type") != "assistant" or not isinstance(message, dict):
            continue
        key, when = message.get("id") or f"record {k}", _time(record.get("timestamp"))
        if key not in written and last is not None and when is not None and (when - last).total_seconds() > ttl:
            late.add(key)
        value = (message.get("usage") or {}).get("cache_creation_input_tokens")
        written[key] = max(written.get(key, 0), value if isinstance(value, int) and not isinstance(value, bool) else 0)
        last = when or last
    return {"ttl_s": ttl, "messages": len(late), "tokens": sum(written[key] for key in late)}


def cost(tokens: dict, prices: dict = PRICES) -> dict:
    """The tokens priced at `prices` ($ per million): each figure's dollars and the `total`, API-equivalent."""
    dollars = {name: tokens.get(figure, 0) * prices[name] / 1e6 for name, figure in _PRICED.items()}
    return {**{name: round(v, 4) for name, v in dollars.items()}, "total": round(sum(dollars.values()), 4)}


# -- a run --------------------------------------------------------------------------------------------------

def _by_kind(calls: list[Call], kinds: list[str]) -> dict:
    table = {}
    for call, kind in zip(calls, kinds):
        row = table.setdefault(kind, {"calls": 0, "seconds": 0.0})
        row["calls"] += 1
        row["seconds"] += call.seconds or 0.0

    def rank(kind):
        if kind in _KIND_ORDER:
            return _KIND_ORDER.index(kind)
        return len(_AICAD_ORDER) - 0.5 if kind.startswith("aicad ") else len(_KIND_ORDER)

    return {k: {"calls": v["calls"], "seconds": _r(v["seconds"])}
            for k, v in sorted(table.items(), key=lambda kv: (rank(kv[0]), kv[0]))}


def _lookup_summary(found: list[dict]) -> dict:
    kinds = {}
    for lookup in found:
        row = kinds.setdefault(lookup["kind"], {"total": 0, "missed": 0})
        row["total"] += 1
        row["missed"] += not lookup["found"]
    return {"total": len(found), "missed": sum(not lk["found"] for lk in found), "by_kind": kinds}


def _what(call: Call, base: str) -> str:
    given = call.input
    if call.tool == "Bash":
        text = _cut_heredocs(str(given.get("command") or ""))[0]
    elif "file_path" in given:
        text = str(given["file_path"])
    elif call.tool == "Grep":
        text = f"{given.get('pattern', '')} in {given.get('path', '.')}"
    else:
        text = str(given.get("query") or given.get("url") or given.get("pattern") or "")
    text = " ".join(text.replace(base.rstrip("/") + "/", "").split())
    return text if len(text) <= 240 else text[:239] + "…"


def run_metrics(path, label: str | None = None, prices: dict = PRICES) -> dict:
    """Everything measured of one transcript, as the JSON output keeps it (`label` defaults to the file's stem)."""
    path = Path(path)
    records, bad = read_transcript(path)
    calls = tool_calls(records)
    roots = project_roots(calls)
    kinds = [call_kind(call, roots) for call in calls]
    found = lookups(calls, roots)
    tokens, rewrites = usage(records), cache_rewrites(records)
    base = next((str(r["cwd"]) for r in records if r.get("cwd")), "/")
    return {
        "label": label or path.stem, "transcript": str(path), "records": len(records), "bad_lines": bad,
        "cwd": base, "roots": roots,
        "calls": {"total": len(calls), "by_kind": _by_kind(calls, kinds)},
        "lookups": found, "lookup_summary": _lookup_summary(found), "chains": chains(found),
        "failures": failures(calls), "time": timing(records, calls, kinds),
        "tokens": tokens, "cost": cost(tokens, prices),
        "cache_rewrites": {**rewrites, "cost": round(rewrites["tokens"] * prices["cache_write"] / 1e6, 4)},
        "call_log": [{"call": c.n, "tool": c.tool, "kind": k, "seconds": None if c.seconds is None else _r(c.seconds),
                      "error": c.error, "what": _what(c, base)} for c, k in zip(calls, kinds)],
    }


# -- the report ---------------------------------------------------------------------------------------------

def _dur(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.1f}s"
    hours, rest = divmod(int(round(seconds)), 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}h {minutes:02d}m" if hours else f"{minutes}m {secs:02d}s"


def _pct(part: float, whole: float) -> str:
    return f"{100 * part / whole:.0f}%" if whole else "n/a"


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def _code(text: str) -> str:
    return "`" + _cell(text).replace("`", "'") + "`"


def _prices_text(prices: dict) -> str:
    parts = [f"${prices[name]:.2f}/M {_PRICE_NAMES[name]}" for name in ("input", "output", "cache_write", "cache_read")]
    return ", ".join(parts[:-1]) + " and " + parts[-1] + (" (Sonnet-class list prices)" if prices == PRICES else "")


def _chains_text(found: list[dict]) -> str:
    if not found:
        return "none"
    mean = sum(c["calls"] for c in found) / len(found)
    gave_up = sum(not c["found"] for c in found)
    return (f"{len(found)}: {mean:.1f} calls on average, the longest {max(c['calls'] for c in found)}; "
            f"{gave_up} ended in a miss")  # a chain's calls: from its first lookup call to its last


def _aicad_calls_count(run: dict) -> int:
    return sum(row["calls"] for kind, row in run["calls"]["by_kind"].items() if kind.startswith("aicad "))


def _heavy_text(time: dict, of: str = "") -> str:
    heavy = time["build_test_render_export_s"]
    return f"{_dur(heavy)} ({_pct(heavy, time['wall_s'])}{of})"


def _side_by_side(runs: list[dict]) -> list[str]:
    rows = [
        ("Tool calls", lambda r: str(r["calls"]["total"])),
        ("aicad calls", lambda r: str(_aicad_calls_count(r))),
        ("Lookups, missed", lambda r: f"{r['lookup_summary']['total']}, {r['lookup_summary']['missed']}"),
        ("Re-search chains, ended in a miss",
         lambda r: f"{len(r['chains'])}, {sum(not c['found'] for c in r['chains'])}"),
        ("Tool errors", lambda r: str(r["failures"]["tool_errors"])),
        ("Failed builds", lambda r: str(r["failures"]["failed_builds"])),
        ("Wall time", lambda r: _dur(r["time"]["wall_s"])),
        ("In build/test/render/export", lambda r: _heavy_text(r["time"])),
        ("Output tokens", lambda r: f"{r['tokens']['output_tokens']:,}"),
        ("Cache reads", lambda r: f"{r['tokens']['cache_read_input_tokens']:,}"),
        ("Cost, API-equivalent", lambda r: f"${r['cost']['total']:.2f}"),
        ("of it cache rewrites after a long call", lambda r: f"${r['cache_rewrites']['cost']:.2f}"),
    ]
    out = ["## Side by side", "", "| | " + " | ".join(_cell(r["label"]) for r in runs) + " |",
           "|---|" + "---|" * len(runs)]
    out += [f"| {name} | " + " | ".join(value(r) for r in runs) + " |" for name, value in rows]
    return out + [""]


def _run_section(run: dict) -> list[str]:
    t, tokens, money, fails = run["time"], run["tokens"], run["cost"], run["failures"]
    summary = run["lookup_summary"]
    rows = [("**Tool calls**", str(run["calls"]["total"]))]
    rows += [(kind, f"{row['calls']} · {_dur(row['seconds'])}") for kind, row in run["calls"]["by_kind"].items()]
    rows.append(("**Lookups**", f"{summary['total']}, {summary['missed']} missed"))
    rows += [(f"lookup: {kind}", f"{row['total']}, {row['missed']} missed") for kind, row in summary["by_kind"].items()]
    rows.append(("**Re-search chains**", _chains_text(run["chains"])))
    rows.append(("**Failures**", f"{fails['tool_errors']} tool errors, {fails['failed_builds']} failed builds"))
    if fails["diagnostics"]:
        rows.append(("aicad diagnostics", ", ".join(f"`{code}` ({d['level']}) in {d['calls']}"
                                                    for code, d in fails["diagnostics"].items())))
    rows.append(("**Wall time**", _dur(t["wall_s"])))
    rows.append(("in build/test/render/export", _heavy_text(t, " of wall")))
    rows.append(("in all aicad calls", _dur(t["aicad_s"])))
    rows.append(("in tool calls; the model the rest", f"{_dur(t['tools_union_s'])}; {_dur(t['model_s'])}"))
    if t["wait_s"] or t["background_aicad"]:
        n = t["background_aicad"]
        rows.append(("waiting on background jobs", f"{_dur(t['wait_s'])}; {n} aicad call{'s' if n != 1 else ''} "
                                                   f"ran in the background, untimed"))
    rows.append(("**Tokens**", f"{tokens['input_tokens']:,} input, {tokens['cache_creation_input_tokens']:,} cache "
                               f"writes, {tokens['cache_read_input_tokens']:,} cache reads, "
                               f"{tokens['output_tokens']:,} output ({tokens['messages']} messages)"))
    rewrites = run["cache_rewrites"]
    if rewrites["messages"]:
        rows.append((f"cache writes after a gap over {rewrites['ttl_s'] / 60:g} min",
                     f"{rewrites['tokens']:,} tokens in {rewrites['messages']} messages, ${rewrites['cost']:.2f}: the "
                     f"prompt cache had expired during a long call, so the whole context was written again"))
    rows.append(("**Cost, API-equivalent**", f"${money['total']:.2f}: input ${money['input']:.2f}, cache writes "
                                             f"${money['cache_write']:.2f}, cache reads ${money['cache_read']:.2f}, "
                                             f"output ${money['output']:.2f}"))
    models = ", ".join(tokens["models"]) or "no model named"
    bad = f", {run['bad_lines']} unreadable lines" if run["bad_lines"] else ""
    out = [f"## {run['label']}", "", f"`{Path(run['transcript']).name}`: {models}, {run['records']} records{bad}.", "",
           "| Measure | Value |", "|---|---|", *(f"| {name} | {value} |" for name, value in rows)]
    if run["chains"]:
        out += ["", "Re-search chains:", ""]
        out += [f"- calls {c['first_call']}–{c['last_call']} ({c['lookup_calls']} of {c['calls']} calls looked "
                f"things up; {c['lookups']} lookups, {c['misses']} missed; "
                f"{'found' if c['found'] else 'ended in a miss'}): "
                + " → ".join(_code(q) for q in c["queries"]) for c in run["chains"]]
    return out + [""]


def _rollup(runs: list[dict], top: int = 25) -> list[str]:
    out = ["## Across runs", "", "### Missed lookups", ""]
    missed = [(run["label"], lk) for run in runs for lk in run["lookups"] if not lk["found"]]
    if missed:
        out += ["| Run | Call | Kind | Searched | Why |", "|---|---|---|---|---|"]
        out += [f"| {_cell(label)} | {lk['call']} | {lk['kind']} | {_code(lk['query'])} | {lk['why']} |"
                for label, lk in missed]
    else:
        out.append("None.")
    counts, misses, labels, surfaces = Counter(), Counter(), {}, {}
    for run in runs:
        for lookup in run["lookups"]:
            for stem in {_stem(w) for w in lookup["words"]}:
                counts[stem] += 1
                misses[stem] += not lookup["found"]
                labels.setdefault(stem, set()).add(run["label"])
            for word in lookup["words"]:
                surfaces.setdefault(_stem(word), Counter())[word] += 1
    out += ["", "### Most-repeated search words", "",
            f"Each lookup's words, folded to a stem (`cables` is `cable`), counted once a lookup; the {top} most used.",
            ""]
    ranked = sorted(counts, key=lambda s: (-counts[s], -misses[s], s))[:top]
    if ranked:
        out += ["| Word | Lookups | Missed | Runs |", "|---|---|---|---|"]
        out += [f"| {surfaces[s].most_common(1)[0][0]} | {counts[s]} | {misses[s]} | {len(labels[s])} |"
                for s in ranked]
    else:
        out.append("None.")
    return out + [""]


def markdown(runs: list[dict], prices: dict = PRICES) -> str:
    """The report: the side-by-side figures (with more than one run), one table per run, then the missed lookups
    and the most-repeated search words across the runs."""
    plural = "s" if len(runs) != 1 else ""
    lines = ["# Probe runs", "",
             f"Measured by `evals/probe_runs.py` from {len(runs)} Claude Code transcript{plural}. Each tool call has "
             f"one kind: a Bash call is its heaviest aicad command, else Python importing aicad, an edit, a wait, a "
             f"read, a grep or glob. A lookup is an `aicad help`, `catalog`, `skill`, `card` or `guide`, a grep over "
             f"the docs, guides, skills or examples, a read of a guide, skill or example, or Python asking aicad for "
             f"its docs. Costs are **API-equivalent**: the tokens priced at {_prices_text(prices)}, not what a "
             f"subscription paid.", ""]
    if len(runs) > 1:
        lines += _side_by_side(runs)
    for run in runs:
        lines += _run_section(run)
    lines += _rollup(runs)
    return "\n".join(lines).rstrip() + "\n"


# -- the command line ---------------------------------------------------------------------------------------

def _write(path: str, text: str) -> None:
    try:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(text, encoding="utf-8")
    except OSError as error:
        raise HarnessError(f"{path}: cannot write ({error.strerror})") from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m evals.probe_runs",
                                     description="measure probe runs from their Claude Code transcripts")
    parser.add_argument("transcripts", nargs="+", metavar="TRANSCRIPT", help="a run's transcript (.jsonl)")
    parser.add_argument("--label", action="append", default=[], metavar="NAME",
                        help="a run's name, one per transcript in order (default: the file's stem)")
    parser.add_argument("--json", metavar="OUT", help="write every figure as JSON")
    parser.add_argument("--md", metavar="OUT", help="write the report as markdown (without --json or --md it is "
                                                    "printed)")
    for name, default in PRICES.items():
        parser.add_argument(f"--price-{name.replace('_', '-')}", type=float, default=default, metavar="USD",
                            help=f"$ per million {_PRICE_NAMES[name]} tokens (default {default:g})")
    args = parser.parse_args(argv)
    prices = {name: getattr(args, f"price_{name}") for name in PRICES}
    try:
        if args.label and len(args.label) != len(args.transcripts):
            raise HarnessError(f"{len(args.label)} --label for {len(args.transcripts)} transcripts: give one label "
                               f"per transcript, or none")
        labels = args.label or [None] * len(args.transcripts)
        runs = [run_metrics(path, label, prices) for path, label in zip(args.transcripts, labels)]
        text = markdown(runs, prices)
        written = []
        if args.json:
            _write(args.json, json.dumps({"probe_runs": 1, "prices": prices, "runs": runs}, indent=1,
                                         ensure_ascii=False) + "\n")
            written.append(args.json)
        if args.md:
            _write(args.md, text)
            written.append(args.md)
    except HarnessError as error:
        print(f"probe_runs: {error}", file=sys.stderr)
        return 1
    if not written:
        print(text, end="")
    for path in written:
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
