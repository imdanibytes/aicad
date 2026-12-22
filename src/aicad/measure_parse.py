"""The expression language of `measure` (plan 1d Task 3), parsed by hand:
a tokenizer and a recursive descent, never `eval`. The kernel side
(`aicad.kernel.measure_expr`) evaluates the tree this gives.

    expr := path | path "." prop | func "(" expr ("," expr)* ")"

- A path is a dotted path in the form `aicad.paths.resolve` reads, derived
  refs included: `rig.plate.edge.face[rig.plate.base.front, rig.plate.base.left]`.
  Commas inside the brackets belong to the path, not to a function call.
  From M2a a path also takes an index or key in brackets
  (`bookshelf.posts[2].stock`, `post.stock.side[+u]`: a sign, a number or
  a name) and a selector (`post.stock.face(-z)`, `face((0, 0.6, 0.8))`),
  and names may follow them.
- A trailing name that is a property (`PROPERTIES`) is the property, not
  part of the path: `rig.post.rod.side.diameter`. After a derived ref's
  brackets (sources: paths with a dot), only a property may follow. A soft
  property (`SOFT_PROPERTIES`, L1: `axis`) parses as a property too, but
  the evaluator first tries it as a path, so a datum named `axis` keeps
  its name.
- Functions (`FUNCTIONS`, with their arity): `distance(a, b)`,
  `angle(a, b)`, `bbox(x)`, `volume(x)`, `area(x)`, `mass(x)`,
  `curvature(x)`, `continuity(a, b)` (the mouse: freeform faces).

A malformed expression raises `ParseError` (`bad-expression`), with the
1-based `column` of the offending character (one past the end for an
expression that stops too early).

Pure Python: never imports OCP or `aicad.kernel`."""
import difflib
import re
from dataclasses import dataclass

from aicad.errors import AicadError

# name -> number of arguments
FUNCTIONS = {"distance": 2, "angle": 2, "bbox": 1, "volume": 1, "area": 1, "mass": 1, "curvature": 1, "continuity": 2}
REF_PROPERTIES = ("area", "normal", "center", "diameter", "radius", "count", "axis", "bbox_center")
# what a bare face-set path reports (L1 keeps today's six; .axis and .bbox_center are asked for by name)
BARE_REF_PROPERTIES = REF_PROPERTIES[:6]
# a property name that is first tried as a path (L1): `axis` is a datum's or port's name in the kits and examples
SOFT_PROPERTIES = ("axis",)
PART_PROPERTIES = ("volume", "mass", "bbox", "bbox_center")
# what a bare part path reports (.bbox_center, as a face set's, is asked for by name: its bbox's location says it)
BARE_PART_PROPERTIES = PART_PROPERTIES[:3]
PROPERTIES = REF_PROPERTIES + tuple(p for p in PART_PROPERTIES if p not in REF_PROPERTIES)
# Names of other aicad calls an expression may try (friction 82, 89, 98): what to measure instead.
NOT_FUNCTIONS = {
    "gap": "gap() is a check (in checks()); measure the same value with distance(a, b), the nearest distance "
           "between two parts or face sets (a child's face by its path, no port needed)",
    "meeting": "a meeting is measured by its path, not called: box.fl_meeting.volume, .area, .center, "
               "bbox(box.fl_meeting)",
    "fits": "fits() is a check (in checks()); measure distance(a, b) or bbox(x)",
    "no_interference": "no_interference() is a check (in checks()); measure distance(a, b) (0 where they touch "
                       "or overlap)",
}


class ParseError(AicadError):
    """A malformed expression; `column` is 1-based."""

    code = "bad-expression"

    def __init__(self, message: str, column: int | None = None):
        super().__init__(message)
        self.column = column


@dataclass(frozen=True)
class PathExpr:
    """A dotted path, in canonical form (`", "` between bracketed sources,
    no other spaces), starting at 1-based `column`."""

    text: str
    column: int


@dataclass(frozen=True)
class Prop:
    """`path.name`; `column` is the property name's."""

    path: PathExpr
    name: str
    column: int


@dataclass(frozen=True)
class Call:
    """`func(args...)`; `column` is the function name's."""

    func: str
    args: tuple
    column: int


Expr = PathExpr | Prop | Call

_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
# a name may hold a "-" between its characters (a port of your own, port("mount-a", ...), which port()
# takes) at the top level and directly inside a function's parentheses (distance(a.mount-a, b.top)); inside an index's
# "[...]" or a selector's "(...)", where a sign comes (side[-u], face(-z)), a name is plain
_DASHED = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:-[A-Za-z0-9_]+)*")
_NUMBER = re.compile(r"(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?")
_PUNCT = ".,()[]"
MAX_NESTING = 64  # brackets open at once: more is a mistake, and deeper than the parser (which recurses) can go
_SIGNS = "+-"
_AXES = ("x", "y", "z")
_DIRECTION_HINT = "a direction (+x, -x, +y, -y, +z, -z or (x, y, z))"


@dataclass(frozen=True)
class _Token:
    kind: str  # "name", "number", one of _PUNCT or _SIGNS, or "end"
    text: str
    column: int


def _tokens(text: str) -> list[_Token]:
    """The tokens of `text`. Numbers and signs only come inside brackets or
    parentheses (an index, a key, a selector's direction); elsewhere they
    are unexpected characters. A name is `_DASHED` where no bracket is open or the innermost is a function call's
    "(" (`FUNCTIONS`), else `_NAME`."""
    out, i, depth = [], 0, 0
    opened: list[bool] = []  # each open bracket, innermost last: True for a function call's "("
    while i < len(text):
        c = text[i]
        if c.isspace():
            i += 1
            continue
        match = (_DASHED if not opened or opened[-1] else _NAME).match(text, i)
        number = _NUMBER.match(text, i) if depth and c != "." else None
        if match is not None:
            out.append(_Token("name", match.group(), i + 1))
            i = match.end()
        elif number is not None:
            out.append(_Token("number", number.group(), i + 1))
            i = number.end()
        elif c in _PUNCT or (depth and c in _SIGNS):
            depth += 1 if c in "([" else -1 if c in ")]" else 0
            if depth > MAX_NESTING:
                raise ParseError(f"nested more than {MAX_NESTING} brackets deep at column {i + 1}", i + 1)
            if c in "([":
                opened.append(c == "(" and _calls(out))
            elif c in ")]" and opened:
                opened.pop()
            out.append(_Token(c, c, i + 1))
            i += 1
        else:
            raise ParseError(f"unexpected character {c!r} at column {i + 1}", i + 1)
    out.append(_Token("end", "", len(text) + 1))
    return out


def _calls(out: list[_Token]) -> bool:
    """The tokens so far end in a function's name (`FUNCTIONS`), not a path's last name (`a.bbox(`)."""
    return (bool(out) and out[-1].kind == "name" and out[-1].text in FUNCTIONS
            and (len(out) < 2 or out[-2].kind != "."))


def _shown(token: _Token) -> str:
    return "the end" if token.kind == "end" else repr(token.text)


class _Parser:
    def __init__(self, text: str):
        self.tokens = _tokens(text)
        self.i = 0

    @property
    def token(self) -> _Token:
        return self.tokens[self.i]

    def take(self) -> _Token:
        token = self.tokens[self.i]
        self.i += 1
        return token

    def fail(self, expected: str):
        token = self.token
        raise ParseError(f"expected {expected} at column {token.column}, got {_shown(token)}", token.column)

    def expr(self) -> Expr:
        token = self.token
        if token.kind != "name":
            self.fail("a path")
        if self.tokens[self.i + 1].kind == "(":
            return self.call()
        return self.path_or_prop()

    def call(self) -> Call:
        name = self.take()
        arity = FUNCTIONS.get(name.text)
        if arity is None and name.text in NOT_FUNCTIONS:
            raise ParseError(f"unknown function {name.text}(): {NOT_FUNCTIONS[name.text]}", name.column)
        if arity is None:
            close = difflib.get_close_matches(name.text, FUNCTIONS, n=1)
            hint = f"; did you mean {close[0]}()?" if close else f"; functions: {', '.join(f'{f}()' for f in FUNCTIONS)}"
            raise ParseError(f"unknown function {name.text}(){hint}", name.column)
        self.take()  # "("
        args = [self.arg()]
        while self.token.kind == ",":
            self.take()
            args.append(self.arg())
        if self.token.kind != ")":
            self.fail("',' or ')'")
        self.take()
        if len(args) != arity:
            plural = "argument" if arity == 1 else "arguments"
            raise ParseError(f"{name.text}() takes {arity} {plural}, got {len(args)}", name.column)
        return Call(name.text, tuple(args), name.column)

    def arg(self) -> Expr:
        if self.token.kind != "name":
            self.fail("a path")
        return self.expr()

    def path(self) -> tuple[str, list[tuple[_Token, bool]], bool]:
        """`(canonical text, segments, sourced)` of the path here: each
        segment its name token and whether it is plain (no brackets, no
        selector); `sourced` when it ends in a derived ref's sources (a
        bracket holding a dotted path), after which only a property may
        follow."""
        if self.token.kind != "name":
            self.fail("a name")
        texts, segments = [], []
        while True:
            name = self.take()
            text, plain, sourced = name.text, True, False
            if self.token.kind == "(" and name.text == "face" and segments:
                text += f"({self.direction()})"
                plain = False
            elif self.token.kind == "[":
                items, sourced = self.bracket()
                text += f"[{', '.join(items)}]"
                plain = False
            texts.append(text)
            segments.append((name, plain))
            if sourced or self.token.kind != ".":
                return ".".join(texts), segments, sourced
            self.take()
            if self.token.kind != "name":
                self.fail("a name")

    def bracket(self) -> tuple[list[str], bool]:
        """The items of `[...]` here, as text: a key or index (`+u`, `2`,
        `arc`) or a path (a derived ref's source); and whether any is a
        dotted path."""
        self.take()  # "["
        items, sourced = [], False
        while True:
            token = self.token
            if token.kind in _SIGNS:
                self.take()
                if self.token.kind not in ("name", "number"):
                    self.fail("a key after the sign")
                items.append(token.text + self.take().text)
            elif token.kind == "number":
                items.append(self.take().text)
            else:
                text, segments, _ = self.path()
                sourced = sourced or len(segments) > 1
                items.append(text)
            if self.token.kind == ",":
                self.take()
                continue
            if self.token.kind != "]":
                self.fail("',' or ']'")
            self.take()
            return items, sourced

    def direction(self) -> str:
        """A selector's `(direction)` here, as text: `-z`, or `(0, 0.6, 0.8)`."""
        self.take()  # "("
        start = self.token
        if start.kind in _SIGNS and self.tokens[self.i + 1].kind == "name" and self.tokens[self.i + 1].text in _AXES:
            self.take()
            text = start.text + self.take().text
        elif start.kind == "(":
            self.take()
            numbers = []
            while True:
                sign = self.take().text if self.token.kind in _SIGNS else ""
                if self.token.kind != "number":
                    self.fail("a number")
                numbers.append(sign + self.take().text)
                if self.token.kind == "," and len(numbers) < 3:
                    self.take()
                    continue
                if self.token.kind != ")" or len(numbers) != 3:
                    self.fail("')' after three numbers" if len(numbers) == 3 else "','")
                self.take()
                break
            text = f"({', '.join(numbers)})"
        else:
            shown = start.text + (self.tokens[self.i + 1].text if start.kind in _SIGNS else "")
            raise ParseError(f"expected {_DIRECTION_HINT} at column {start.column}, got "
                             f"{repr(shown) if start.kind != 'end' else 'the end'}", start.column)
        if self.token.kind != ")":
            self.fail("')'")
        self.take()
        return text

    def path_or_prop(self) -> PathExpr | Prop:
        column = self.token.column
        text, segments, sourced = self.path()
        if sourced:
            if self.token.kind != ".":
                return PathExpr(text, column)
            self.take()
            if self.token.kind != "name":
                self.fail("a property")
            prop = self.take()
            if prop.text not in PROPERTIES:
                raise ParseError(
                    f"unknown property {prop.text!r} at column {prop.column}; properties: {', '.join(PROPERTIES)}",
                    prop.column,
                )
            return Prop(PathExpr(text, column), prop.text, prop.column)
        last, plain = segments[-1]
        if len(segments) > 1 and plain and last.text in PROPERTIES:
            return Prop(PathExpr(text.rpartition(".")[0], column), last.text, last.column)
        return PathExpr(text, column)


def parse(text: str) -> Expr:
    """The expression tree of `text`; `ParseError` (`bad-expression`, with
    a 1-based column) if it is malformed."""
    if not isinstance(text, str):
        raise ParseError(f"an expression is a string, got {type(text).__name__}")
    parser = _Parser(text)
    if parser.token.kind == "end":
        raise ParseError(f"empty expression at column {parser.token.column}; try a path like part.feature.top.area",
                         parser.token.column)
    expr = parser.expr()
    if parser.token.kind != "end":
        token = parser.token
        hint = ""
        derived = re.search(r"\.(inner|below|above|between)\s*$", text[:token.column - 1])
        if token.kind == "(" and derived:  # M2d Task 8 (friction 67): a derived face, written as in build()
            hint = (f"; a derived face is written with brackets and full paths in measure: "
                    f"{text[:derived.start()]}.{derived.group(1)}[<full path of the face>], as in "
                    "case.cavity.inner[case.body.front].area")
        raise ParseError(f"unexpected {_shown(token)} at column {token.column}{hint}", token.column)
    return expr
