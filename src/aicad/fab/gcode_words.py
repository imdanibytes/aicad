"""The words of a G-code file, line by line, for any kit that reads a machine's file back (a mill's, a printer's). What the words
mean is the kit's to say: they differ from one machine to the next.

Pure Python: never imports OCP or `aicad.kernel`."""
import re

WORD = re.compile(r"([A-Z])\s*([-+]?(?:\d+\.?\d*|\.\d+))")


def gcode_lines(text: str):
    """`(line number, the line, its words)` of every line with something on it once comments are taken out, `(...)` and from `;`
    on: the words are `[(letter, number as written)]`, in order, and None where anything on the line is not a word."""
    for number, raw in enumerate(text.splitlines(), 1):
        line = re.sub(r"\([^)]*\)", " ", raw).split(";")[0].upper().strip()
        if line and line != "%":
            yield number, raw.strip(), None if WORD.sub("", line).strip() else WORD.findall(line)


__all__ = ["gcode_lines"]
