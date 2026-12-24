"""Source lines in kept results: what a stored result says of the line something was made at (`file.py:12`), kept by
what was made there, so an edit that only moves lines (a comment, a new part above it) replays the result with the
lines as they are now.

A key holds a value with each source line in it left out (`aicad.check_cache._canon` adds it to a list instead, in the
order it is met). Two builds with one key met their lines in one order, so a line's place in that list names it in
both: `lifted` puts places for lines in a stored entry, `laid` the lines the build has now for the places. Which places
share a line is in the key (`pattern`): two features made on one line may be told together. An entry naming a line of no list is not stored, as nothing
would keep it true.

Pure Python: never imports OCP or the kernel."""
import functools
import json
import re

from aicad.errors import _PACKAGE

_WHOLE = re.compile(r"[^\n]+\.py:\d+")
_END = re.compile(r"\.py:\d+")
_PLACE = re.compile("\x01(\\d+):(\\d+)\x01")
# a line told without its file ("line 12"): nothing says which it is
_BARE = re.compile(r"\bline \d+\b")


class LineUnknown(Exception):
    """A result names a source line no list holds, or a place none has."""


def is_line(value: str) -> bool:
    """Whether `value` is a source line as `aicad.errors.caller_source` writes one, and nothing else."""
    return value.endswith(tuple("0123456789")) and _WHOLE.fullmatch(value) is not None


def pattern(lines) -> list[int]:
    """Which of `lines` are the same line, whatever line that is: findings are grouped by it, so a key holds it."""
    first: dict[str, int] = {}
    return [first.setdefault(line, len(first)) for line in lines]


def lifted(data: bytes, scopes: list) -> bytes | None:
    """The JSON entry `data` with each source line in its texts as its place, `scopes` lists of lines, the first that
    holds it naming it; None when one is in none of them (a line of aicad's own files stays: the key holds them)."""
    where = [_places(tuple(scope)) for scope in scopes]

    def lift(text: str) -> str:
        if _BARE.search(text):
            raise LineUnknown(text)
        out, done = [], 0
        for end in _END.finditer(text):
            before, number = text[done:end.start() + 3], text[end.start() + 4:end.end()]
            file = max((f for _, files in where for f in files if before.endswith(f)), key=len, default="")
            line = f"{file}:{number}"
            found = next(((s, places[line]) for s, (places, _) in enumerate(where) if line in places), None)
            if found is None:
                if _PACKAGE in before:
                    continue
                raise LineUnknown(line)
            out += [before[:len(before) - len(file)], f"\x01{found[0]}:{found[1]}\x01"]
            done = end.end()
        return "".join(out) + text[done:]

    return _rewritten(data, lift)


def laid(data: bytes, scopes: list) -> bytes | None:
    """The entry `lifted` made, with the lines `scopes` hold now; None when a place is gone."""
    return _rewritten(data, lambda text: _PLACE.sub(lambda at: scopes[int(at[1])][int(at[2])], text))


@functools.lru_cache(maxsize=256)
def _places(scope: tuple) -> tuple[dict, set]:
    """Each line of `scope` with its first place in it, and the files they are in: made once for the many checks of one
    assembly."""
    places: dict[str, int] = {}
    for i, line in enumerate(scope):
        places.setdefault(line, i)
    return places, {line.rpartition(":")[0] for line in places}


def _rewritten(data: bytes, text) -> bytes | None:
    def walk(value):
        if isinstance(value, str):
            return text(value)
        if isinstance(value, list):
            return [walk(v) for v in value]
        if isinstance(value, dict):
            return {k: walk(v) for k, v in value.items()}
        return value

    try:
        return json.dumps(walk(json.loads(data)), separators=(",", ":")).encode("utf-8")
    except (LineUnknown, IndexError, ValueError):
        return None
