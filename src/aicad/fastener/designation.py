"""Reading a fastener's designation (`read`): its standard (or the words naming its kind, head or style), its size,
pitch, length and hand. `"ISO 4762 M8x30"`, `"DIN 912 M8x1.25x30"`, `"M8 x 30 button"`, `"1/4-20 x 3/4 SHCS"`,
`"#10-32 nyloc"`, `"M20 flange nut"`, `"ISO 7089 8"`. Pure Python."""
import re
from dataclasses import dataclass

from aicad.fastener import threads as th
from aicad.fastener.families import FAMILIES, Family, norm
from aicad.fastener.table import INCH, FastenerError, fraction

_X = r"\s*[xX×*]\s*"
_NUM = r"\d+(?:\.\d+)?"
METRIC = re.compile(rf"(?<![A-Za-z0-9])M\s*(?P<d>{_NUM})(?:{_X}(?P<a>{_NUM}))?(?:{_X}(?P<b>{_NUM}))?"
                    rf"(?:\s*mm)?(?![0-9.])", re.IGNORECASE)
_FRAC = r"\d+-\d+/\d+|\d+/\d+|\d+(?:\.\d+)?"
INCH_SIZE = re.compile(rf"(?<![\w/.-])(?P<size>\d+-\d+/\d+|\d+/\d+|#\d+|\d+)(?:\s*-\s*(?P<tpi>\d+))?"
                       rf"(?:{_X}(?P<len>{_FRAC})\s*(?:in\b|\"|inch\b)?)?(?![\w/])")
WASHER_D = re.compile(rf"(?<![\w.])(?P<d>{_NUM})(?![\w.])")
HANDS = re.compile(r"(?<![a-z])(LH|RH|left[- ]hand(?:ed)?)(?![a-z])", re.IGNORECASE)
KIND_WORDS = {"nut": ("nut", "nuts", "nyloc", "locknut"), "washer": ("washer", "washers")}


@dataclass(frozen=True)
class Read:
    """A designation read: its `family` (None: chosen by its kind's words), `kind`, `size` ("M8", "1/4"), `pitch`
    (mm; None: coarse), `length` (mm; None: none given), `hand`, and the words left over (`words`)."""

    family: Family | None
    kind: str | None
    size: str
    pitch: float | None
    length: float | None
    hand: str
    words: tuple


def _standard(text: str) -> tuple[Family | None, str]:
    """The family whose name (or a number it answers to) the text holds, and the text without it (as written: its
    size's hyphens kept)."""
    best = None
    for fam in FAMILIES.values():
        for name in fam.names:
            n = norm(name)
            pattern = r"[\s-]+".join(re.escape(t) for t in n.split())
            m = re.search(rf"(?<![A-Za-z0-9.]){pattern}(?![A-Za-z0-9.])", text, re.IGNORECASE)
            if m and (best is None or len(n) > len(best[1])):
                best = (fam, n, m)
    if best is None:
        return None, text
    fam, n, m = best
    return fam, (text[:m.start()] + " " + text[m.end():]).strip()


def read(text: str, kind: str | None = None) -> Read:
    """Read `text` as a designation; `kind` ("screw", "nut", "washer") when the caller knows it."""
    if not isinstance(text, str) or not text.strip():
        raise FastenerError(f"a fastener is named like \"ISO 4762 M8x30\", \"M8 nyloc\" or \"1/4-20 x 3/4 SHCS\", "
                            f"got {text!r}")
    hand = "left" if HANDS.search(text) else "right"
    text = HANDS.sub(" ", text)
    fam, rest = _standard(text)
    kind = kind or (fam.kind if fam is not None else None)
    m = METRIC.search(rest)
    if m is not None:
        size = f"M{float(m.group('d')):g}"
        nums = [float(x) for x in (m.group("a"), m.group("b")) if x is not None]
        pitch = length = None
        coarse, fines = (th.pitches(size) if th.METRIC_SIZE.fullmatch(size) and _listed(size) else (None, ()))
        if len(nums) == 2:
            pitch, length = nums
        elif len(nums) == 1:
            if any(abs(nums[0] - p) < 1e-9 for p in (coarse, *fines) if p is not None):
                pitch = nums[0]  # a listed pitch ("M8x1"); any other number is a length ("M8x30")
            else:
                length = nums[0]
        words = _words(rest[:m.start()] + " " + rest[m.end():])
        return Read(fam, kind or _kind(words), size, pitch, length, hand, words)
    m = INCH_SIZE.search(rest.replace("#", " #").replace("  #", " #"))
    if m is not None and (m.group("tpi") or "/" in m.group("size") or m.group("size").startswith("#")
                          or (fam is not None and fam.unit == "inch")):
        size = _inch_size(m.group("size"))
        pitch = INCH / float(m.group("tpi")) if m.group("tpi") else None
        length = fraction(m.group("len")) * INCH if m.group("len") else None
        words = _words(rest[:m.start()] + " " + rest[m.end():])
        return Read(fam, kind or _kind(words), size, pitch, length, hand, words)
    m = WASHER_D.search(rest)  # a metric washer by its bolt's d: "ISO 7089 8"
    if m is not None and (kind == "washer" or (fam is not None and fam.kind == "washer") or
                          _kind(_words(rest)) == "washer"):
        words = _words(rest[:m.start()] + " " + rest[m.end():])
        return Read(fam, "washer", f"M{float(m.group('d')):g}", None, None, hand, words)
    raise FastenerError(f"{text!r} names no size: a metric size \"M8\" (\"M8x1\" a fine pitch, \"M8x30\" its "
                        f"length), an inch one \"1/4-20\" or \"#10-32\" (\"1/4-20 x 3/4\" its length)")


def _listed(size: str) -> bool:
    from aicad.fastener import metric

    return metric.ISO_261.has(size)


def _inch_size(text: str) -> str:
    """`"#10"` or `"10"` (a gauge, up to #12) as "#10"; `"1/4"`, `"1-1/4"`, `"1"` as themselves."""
    text = text.strip()
    if text.startswith("#"):
        return text
    if "/" not in text and int(text) in (0, 1, 2, 3, 4, 5, 6, 8, 10, 12) and text != "1":
        return f"#{text}"
    return text


def _words(text: str) -> tuple:
    return tuple(w for w in re.split(r"[^a-z0-9.]+", text.lower()) if w)


def _kind(words: tuple) -> str | None:
    for kind, names in KIND_WORDS.items():
        if any(w in names for w in words):
            return kind
    return None
