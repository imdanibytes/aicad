"""Fenced code blocks of a Markdown page, for the tests that build what the docs show (the README, docs/guide, the
help pages): `code_blocks` reads every fence, `project_blocks` each `python` block that must build with the
`toml project.toml` block before it."""

import os
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class CodeBlock:
    """A fenced block: `lang` the info string's first word, `info` the rest,
    `code` its lines (each ending in a newline), `line` the 1-based line of
    its opening fence."""

    lang: str
    info: str
    code: str
    line: int


# An opening fence (CommonMark): up to three spaces, then three or more backticks with an info string that
# has no backtick, or three or more tildes with any info string.
_OPEN = re.compile(r"( {0,3})(`{3,}(?=[^`]*$)|~{3,})(.*)")


def code_blocks(markdown: str, path: str | os.PathLike | None = None) -> list[CodeBlock]:
    """Every fenced block of `markdown`, in order: a line starting (after at
    most three spaces) with three or more backticks or tildes, then an
    info string or nothing. It closes on a line of at least as many of the
    same character and nothing else; its lines lose the opening fence's
    indent. An unclosed fence is a `ValueError` (naming `path` when given)."""
    out, lines, i = [], markdown.split("\n"), 0
    while i < len(lines):
        opened = _OPEN.fullmatch(lines[i])
        if opened is None:
            i += 1
            continue
        indent, fence = len(opened.group(1)), opened.group(2)
        words = opened.group(3).strip().split(None, 1)
        lang, info = (words + [""])[:2] if words else ("", "")
        start, body = i, []
        i += 1
        while i < len(lines):
            close = lines[i]
            stripped = close.lstrip(" ")
            if (len(close) - len(stripped) <= 3 and stripped.startswith(fence)
                    and not stripped.rstrip().strip(fence[0])):
                break
            body.append(close[indent:] if not close[:indent].strip() else close.lstrip())
            i += 1
        else:
            raise ValueError(f"{path or "markdown"}: unclosed code fence at line {start + 1}")
        out.append(CodeBlock(lang, info.strip(), "".join(f"{line}\n" for line in body), start + 1))
        i += 1
    return out


def project_blocks(markdown: str, path: str | os.PathLike | None = None) -> list[tuple[CodeBlock, str | None]]:
    """Each `python` block that must build (not `python fragment`), with the
    text of the `toml project.toml` block before it (the latest), or None."""
    out, project = [], None
    for block in code_blocks(markdown, path):
        if block.lang == "toml" and block.info == "project.toml":
            project = block.code
        elif block.lang == "python" and block.info != "fragment":
            out.append((block, project))
    return out
