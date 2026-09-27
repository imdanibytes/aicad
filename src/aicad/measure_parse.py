"""The expression language of `measure` (plan 1d Task 3), parsed by hand:
a tokenizer and a recursive descent, never `eval`. The kernel side
(`aicad.kernel.measure_expr`) evaluates the tree this gives.

    expr := path | path "." prop | func "(" expr ("," expr)* ")"

- A path is a dotted path in the form `aicad.paths.resolve` reads, derived
  refs included: `rig.plate.edge.face[rig.plate.base.front, rig.plate.base.left]`.
  Commas inside the brackets belong to the path, not to a function call.
- A trailing name that is a property (`PROPERTIES`) is the property, not
  part of the path: `rig.post.rod.side.diameter`. After a derived ref's
  brackets, only a property may follow.
- Functions (`FUNCTIONS`, with their arity): `distance(a, b)`,
  `angle(a, b)`, `bbox(x)`, `volume(x)`, `area(x)`, `mass(x)`.

A malformed expression raises `ParseError` (`bad-expression`), with the
1-based `column` of the offending character (one past the end for an
expression that stops too early).

Pure Python: never imports OCP or `aicad.kernel`."""
import difflib
import re
from dataclasses import dataclass

from aicad.errors import AicadError

# name -> number of arguments
FUNCTIONS = {"distance": 2, "angle": 2, "bbox": 1, "volume": 1, "area": 1, "mass": 1}
REF_PROPERTIES = ("area", "normal", "center", "diameter", "radius", "count")
PART_PROPERTIES = ("volume", "mass", "bbox")
PROPERTIES = REF_PROPERTIES + PART_PROPERTIES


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
_PUNCT = ".,()[]"


@dataclass(frozen=True)
class _Token:
    kind: str  # "name", one of _PUNCT, or "end"
    text: str
    column: int


def _tokens(text: str) -> list[_Token]:
    out, i = [], 0
    while i < len(text):
        c = text[i]
        if c.isspace():
            i += 1
            continue
        match = _NAME.match(text, i)
        if match is not None:
            out.append(_Token("name", match.group(), i + 1))
            i = match.end()
        elif c in _PUNCT:
            out.append(_Token(c, c, i + 1))
            i += 1
        else:
            raise ParseError(f"unexpected character {c!r} at column {i + 1}", i + 1)
    out.append(_Token("end", "", len(text) + 1))
    return out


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

    def names(self) -> list[_Token]:
        """`NAME ("." NAME)*`, stopping before a "." not followed by a name
        only when that is an error anyway."""
        names = [self.take()]
        while self.token.kind == ".":
            self.take()
            if self.token.kind != "name":
                self.fail("a name")
            names.append(self.take())
        return names

    def path(self) -> tuple[str, list[_Token], bool]:
        """`(canonical text, names, bracketed)` of the path here."""
        if self.token.kind != "name":
            self.fail("a name")
        names = self.names()
        text = ".".join(n.text for n in names)
        if self.token.kind != "[":
            return text, names, False
        self.take()
        sources = [self.path()[0]]
        while self.token.kind == ",":
            self.take()
            sources.append(self.path()[0])
        if self.token.kind != "]":
            self.fail("',' or ']'")
        self.take()
        return f"{text}[{', '.join(sources)}]", names, True

    def path_or_prop(self) -> PathExpr | Prop:
        column = self.token.column
        text, names, bracketed = self.path()
        if bracketed:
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
        if len(names) > 1 and names[-1].text in PROPERTIES:
            return Prop(PathExpr(text.rpartition(".")[0], column), names[-1].text, names[-1].column)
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
        raise ParseError(f"unexpected {_shown(token)} at column {token.column}", token.column)
    return expr
