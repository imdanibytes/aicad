"""Sizes, datums and geometric tolerances ("semantic PMI") read from a STEP file's own text, whoever wrote it.

`said(text)` follows the file's graph (ISO 10303-242, and the CAx-IF recommended practices for PMI): from each size and
tolerance to the shape aspect it is of, through groups and patterns to the faces, by the numbers the file gives them;
from a tolerance to its datums, a system's or the older form's; every length in the units it is written in. What aicad
has no word for is a note, never a tolerance that says less or more than the file's.

It does not go through OpenCascade's document, which loses datums and turns limits (OCCT-1080 to OCCT-1082) and gives no
sign of it. `kernel.pmi` ties the faces' numbers to a body's.

Pure Python: no OCP import."""
import re
from dataclasses import dataclass

from aicad.core.iso286 import limits
from aicad.errors import AicadError


@dataclass(frozen=True)
class SizeMark:
    """The diameter of the round `faces`, `value` mm between `lower` and `upper` from it."""

    faces: tuple
    value: float
    upper: float
    lower: float


@dataclass(frozen=True)
class DatumFace:
    """The `faces` that are datum `letter`."""

    faces: tuple
    letter: str


@dataclass(frozen=True)
class ZoneMark:
    """A geometric tolerance on `faces`: its `kind` (`KINDS`), the zone's width `t` mm (`round_zone`: a diameter), its
    datums `to` in order (`"A-B"`: one made of two), `mmc` and `shift` as `gdt` says them."""

    faces: tuple
    kind: str
    t: float
    round_zone: bool = False
    to: tuple = ()
    mmc: bool = False
    shift: float = 0.0


KINDS = {"POSITION": "position", "SURFACE_PROFILE": "profile", "PERPENDICULARITY": "perpendicular",
         "PARALLELISM": "parallel", "ANGULARITY": "angular", "TOTAL_RUNOUT": "runout", "FLATNESS": "flat",
         "CYLINDRICITY": "round"}
_PREFIX = {None: 1000.0, "MILLI": 1.0, "CENTI": 10.0, "MICRO": 0.001, "DECI": 100.0}  # of a metre, in mm
_STATEMENT = re.compile(r"\s*#(\d+)\s*=\s*((?:[^;']|'[^']*')*);")
_PART = re.compile(r"\s*([A-Z][A-Z0-9_]*)\s*\(")
_TOKEN = re.compile(r"\s*(?:(#\d+)|('(?:[^']|'')*')|\.([A-Z0-9_]+)\.|([-+]?\d+\.?\d*(?:E[-+]?\d+)?)|"
                    r"([A-Z][A-Z0-9_]*)|([(),$*]))")


class _Ref(int):
    """The number of another entity."""


def _values(text: str) -> list:
    """The arguments in `text`, an entity's after its opening bracket: lists as lists, `NAME(x)` as its one value."""
    stack, i, typed = [[]], 0, []
    while m := _TOKEN.match(text, i):
        i = m.end()
        ref, string, enum, number, name, mark = m.groups()
        if ref:
            stack[-1].append(_Ref(ref[1:]))
        elif string is not None:
            stack[-1].append(string[1:-1].replace("''", "'"))
        elif enum:
            stack[-1].append(enum)
        elif number:
            stack[-1].append(float(number))
        elif mark == "(":
            stack.append([])
            typed.append(text[:m.start()].rstrip()[-1:].isalnum())
        elif mark == ")":
            if len(stack) == 1:
                break
            got = stack.pop()
            stack[-1].append(got[0] if typed.pop() and len(got) == 1 else got)
        elif mark in ("$", "*"):
            stack[-1].append(None)
    return stack[0]


class _File:
    """The entities of a STEP file by number, each a `{type: its arguments}` (several types where it is complex)."""

    def __init__(self, text: str):
        self.raw = {int(m[1]): m[2] for m in _STATEMENT.finditer(text, text.find("DATA;") + 5)}
        self.kinds: dict = {}
        for n, body in self.raw.items():
            name = _PART.match(body)
            if name:
                self.kinds.setdefault(name[1], []).append(n)
            else:  # complex: `( NAME(...) NAME(...) )`
                for part in re.findall(r"([A-Z][A-Z0-9_]*)\s*\(", re.sub(r"'[^']*'", "''", body)):
                    if n not in self.kinds.setdefault(part, []):
                        self.kinds[part].append(n)
        self._read: dict = {}

    def __getitem__(self, n) -> dict:
        if n not in self._read:
            body, got = self.raw.get(n, ""), {}
            if m := _PART.match(body):
                got[m[1]] = _values(body[m.end():])
            else:
                i = body.find("(") + 1
                while m := _PART.match(body, i):
                    depth, quoted, i = 1, False, m.end()
                    while depth and i < len(body):
                        c = body[i]
                        quoted ^= c == "'"
                        depth += 0 if quoted else (c == "(") - (c == ")")
                        i += 1
                    got[m[1]] = _values(body[m.end():i])
            self._read[n] = got
        return self._read[n]

    def all(self, *names) -> list:
        """`(number, arguments)` of every entity of those types, in the file's order."""
        return sorted((n, self[n][name]) for name in names for n in self.kinds.get(name, ()) if name in self[n])

    def length(self, n) -> float | None:
        """A measure in mm; None for one that is no length, or in units it does not say."""
        said = self[n]
        for name in ("MEASURE_WITH_UNIT", "LENGTH_MEASURE_WITH_UNIT"):
            if len(said.get(name, ())) == 2:
                value, unit = said[name]
                scale = self._scale(unit)
                return None if scale is None or not isinstance(value, float) else round(value * scale, 6)
        return None

    def _scale(self, unit) -> float | None:
        said = self[unit]
        if "SI_UNIT" in said:
            prefix, name = said["SI_UNIT"][-2:]
            return _PREFIX.get(prefix) if name == "METRE" else None
        if "CONVERSION_BASED_UNIT" in said and "LENGTH_UNIT" in said:
            return self.length(said["CONVERSION_BASED_UNIT"][1])
        return None


class _Aspects:
    """Which faces a shape aspect is."""

    def __init__(self, file: _File):
        self.file, self.items, self.parts, self.datums = file, {}, {}, {}
        for _, a in file.all("GEOMETRIC_ITEM_SPECIFIC_USAGE", "ITEM_IDENTIFIED_REPRESENTATION_USAGE"):
            self.items.setdefault(a[2], []).extend(a[4] if isinstance(a[4], list) else [a[4]])
        for _, a in file.all("SHAPE_ASPECT_RELATIONSHIP", "SHAPE_ASPECT_DERIVING_RELATIONSHIP"):
            if "DATUM" in file[a[3]]:
                self.datums.setdefault(a[3], []).append(a[2])
            else:
                self.parts.setdefault(a[2], []).append(a[3])

    def faces(self, aspect, seen=()) -> tuple:
        """The numbers of the `ADVANCED_FACE`s `aspect` is, its own and its members'."""
        if aspect in seen or not isinstance(aspect, _Ref):
            return ()
        out = [i for i in self._flat(self.items.get(aspect, ())) if "ADVANCED_FACE" in self.file[i]]
        size = self.file[aspect].get("DIMENSIONAL_SIZE")  # a tolerance on a size is on what the size is of
        for part in (*self.parts.get(aspect, ()), *(size[:1] if size else ())):
            out += self.faces(part, (*seen, aspect))
        return tuple(dict.fromkeys(out))

    def _flat(self, items):
        for i in items:
            if isinstance(i, list):
                yield from self._flat(i)
            elif isinstance(i, _Ref):
                yield i


def said(text: str) -> tuple:
    """`(marks, notes)` of the STEP file `text`: `SizeMark`s, `DatumFace`s and `ZoneMark`s whose `faces` are the numbers
    of the file's `ADVANCED_FACE`s, and what it says that they do not."""
    file = _File(text)
    aspects, notes = _Aspects(file), []
    marks = [*_sizes(file, aspects, notes), *_datums(file, aspects, notes), *_zones(file, aspects, notes)]
    return list(dict.fromkeys(marks)), list(dict.fromkeys(notes))


def _sizes(file: _File, aspects: _Aspects, notes: list):
    held, limited = {}, {}
    for _, (size, shown, *_) in file.all("DIMENSIONAL_CHARACTERISTIC_REPRESENTATION"):
        items = file[shown].get("SHAPE_DIMENSION_REPRESENTATION", [None, []])[1]
        held[size] = {file[i].get("REPRESENTATION_ITEM", [""])[0]: v for i in items if (v := file.length(i)) is not None}
    for _, (how, size) in file.all("PLUS_MINUS_TOLERANCE"):
        limited[size] = file[how]
    for n, a in file.all("DIMENSIONAL_SIZE"):
        values = held.get(n, {})
        what = f"{a[1]} {next(iter(values.values()), '')}".strip()
        if a[1] != "diameter":
            notes.append(f"{what}: only a diameter with its limits is read")
            continue
        try:
            found = _limits(file, values, limited.get(n, {}))
        except AicadError as err:
            notes.append(f"{what}: {err}")
            continue
        if found is None:
            notes.append(f"{what}: it has no limits of its own")
        elif faces := aspects.faces(a[0]):
            yield SizeMark(faces, *found)
        else:
            notes.append(f"{what}: on no face")


def _limits(file: _File, values: dict, how: dict) -> tuple | None:
    """`(value, upper, lower)` in mm of a size: its deviations, its ISO 286 class or its two limits."""
    named = {k: v for k, v in values.items() if "limit" in k}
    plain = [v for k, v in values.items() if k not in named]
    if len(plain) == 1 and "TOLERANCE_VALUE" in how:
        lower, upper = map(file.length, how["TOLERANCE_VALUE"][:2])
        return None if None in (lower, upper) else (plain[0], upper, lower)
    if len(plain) == 1 and "LIMITS_AND_FITS" in how:
        form, zone, grade = how["LIMITS_AND_FITS"][:3]
        fit = form if grade == "" or any(c.isdigit() for c in form) else f"{form}{grade}"
        return (plain[0], *limits(fit, plain[0]))
    low, high = (next((v for k, v in named.items() if k.startswith(w)), None) for w in ("lower", "upper"))
    if low is not None and high is not None:
        value = plain[0] if plain else high
        return value, round(high - value, 6), round(low - value, 6)
    return None


def _datums(file: _File, aspects: _Aspects, notes: list):
    for n, a in file.all("DATUM"):  # its faces are its feature's, or, as some systems write it, its own
        of = aspects.datums.get(n, ())
        faces = tuple(dict.fromkeys(i for f in (_Ref(n), *of) for i in aspects.faces(f)))
        if faces:
            yield DatumFace(faces, a[-1])
        else:
            targets = any("TARGET" in kind for f in of for kind in file[f])
            notes.append(f"datum {a[-1]}: {'aicad has no datum targets' if targets else 'on no face'}")


def _system(file: _File, n, notes: list) -> list:
    """The letters of one entry of a tolerance's datums, in order: a system's compartments, or the older form's one."""
    said = file[n]
    if "DATUM_SYSTEM" in said:
        return [d for c in said["DATUM_SYSTEM"][4] for d in _system(file, c, notes)]
    if "DATUM_REFERENCE" in said:
        return [file[said["DATUM_REFERENCE"][1]]["DATUM"][-1]]
    for name in ("DATUM_REFERENCE_COMPARTMENT", "DATUM_REFERENCE_ELEMENT"):
        if name in said:
            base, how = said[name][4], said[name][5] if len(said[name]) > 5 else None
            letters = [d for e in base for d in _system(file, e, notes)] if isinstance(base, list) else \
                [file[base]["DATUM"][-1]]
            if how:
                notes.append(f"datum {'-'.join(letters)}: held to more tightly than the file asks, which says "
                             f"{', '.join(str(h).lower().replace('_', ' ') if isinstance(h, str) else 'more' for h in how)}")
            return ["-".join(letters)]
    return []


def _zones(file: _File, aspects: _Aspects, notes: list):
    form = {}
    for _, a in file.all("TOLERANCE_ZONE"):
        shape = file[a[5]].get("TOLERANCE_ZONE_FORM", [""])[0]
        form.update({t: shape for t in a[4]})
    names = [k for k in file.kinds if k.endswith("_TOLERANCE") and k != "PLUS_MINUS_TOLERANCE"]
    every = sorted({n for k in names for n in file.kinds[k]})
    for n in every:
        said = file[n]
        word = next((k for k in said if k.endswith("_TOLERANCE") and k != "GEOMETRIC_TOLERANCE" and
                     not k.startswith(("MODIFIED_", "UNEQUALLY_"))), None)
        args = said.get("GEOMETRIC_TOLERANCE") or (said[word] if word else [])
        if word is None or len(args) < 4:
            continue
        t = file.length(args[2])
        kind = KINDS.get(word.removesuffix("_TOLERANCE"))
        what = f"{word.removesuffix('_TOLERANCE').lower().replace('_', ' ')} {t}"
        shape = form.get(n, "")
        how = said.get("GEOMETRIC_TOLERANCE_WITH_MODIFIERS", [[]])[0]
        others = [h.lower().replace("_", " ") for h in how if h != "MAXIMUM_MATERIAL_REQUIREMENT"]
        if kind is None or t is None or shape == "spherical" or others:
            why = f" ({', '.join(others)})" if others else f" ({shape})" if shape == "spherical" else ""
            notes.append(f"{what}{why}: aicad has no such tolerance")
            continue
        faces = aspects.faces(args[3])
        if not faces:
            notes.append(f"{what}: on no face")
            continue
        refs = said.get("GEOMETRIC_TOLERANCE_WITH_DATUM_REFERENCE", [args[4] if len(args) > 4 else []])[0]
        moved = said.get("UNEQUALLY_DISPOSED_GEOMETRIC_TOLERANCE")
        yield ZoneMark(faces, kind, t, shape in ("cylindrical or circular", "within a cylinder"),
                       tuple(d for r in refs for d in _system(file, r, notes)),
                       "MAXIMUM_MATERIAL_REQUIREMENT" in how,
                       (file.length(moved[0]) or 0.0) if moved else 0.0)
