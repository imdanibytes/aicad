"""A standard's dimension table (`StandardTable`): its rows by size, its length range by size, the source each column was read
from. The generator (`aicad.fastener`) reads every fastener's numbers from these. Pure Python: imports nothing of aicad
but `aicad.core`."""
from dataclasses import dataclass, field

from aicad.core.sources import Source
from aicad.errors import AicadError

INCH = 25.4  # mm


class FastenerError(AicadError):
    """A fastener no standard here makes: an unknown standard, a size its standard does not list, a length outside its
    range, a designation that does not read. The message names what there is."""

    code = "bad-part"


@dataclass(frozen=True)
class StandardTable:
    """One standard's table: `standard` ("ISO 4762"), `title`, `columns` (the names of each row's values), `rows`
    {size: values} in the standard's own unit (`inch`: inches, else mm), `counts` the columns that are no length
    (threads per inch, a recess's number: never converted), `lengths` {size: (l min, l max)} the nominal
    lengths it lists (same unit), `source` the page its values were read from, `column_sources` a column read from
    another page, `stocked` {size: (lengths, Source)} a supplier's stock past the standard's range (sold to order),
    `notes`."""

    standard: str
    title: str
    columns: tuple
    rows: dict
    source: Source
    lengths: dict = field(default_factory=dict)
    column_sources: dict = field(default_factory=dict)
    inch: bool = False
    counts: tuple = ()
    notes: str = ""
    stocked: dict = field(default_factory=dict)

    @property
    def sizes(self) -> tuple:
        return tuple(self.rows)

    def has(self, size: str) -> bool:
        return size in self.rows

    def row(self, size: str) -> dict:
        """`{column: value}` of `size` in mm (an inch table's converted), None where the standard gives none."""
        if size not in self.rows:
            raise FastenerError(f"{self.standard} lists {', '.join(self.sizes)}, not {size}")
        scale = INCH if self.inch else 1.0
        return {c: (None if v is None else v * scale if isinstance(v, (int, float)) and c not in self.counts else v)
                for c, v in zip(self.columns, self.rows[size])}

    def source_of(self, column: str) -> Source:
        return self.column_sources.get(column, self.source)

    def length_range(self, size: str) -> tuple | None:
        """(l min, l max) in mm, or None when the table gives none."""
        found = self.lengths.get(size)
        if found is None:
            return None
        scale = INCH if self.inch else 1.0
        return found[0] * scale, found[1] * scale


def fraction(text: str) -> float:
    """`"1-1/4"` as 1.25, `"3/8"` as 0.375, `"#10"` stays a gauge (refused here: `inch_d` reads a gauge)."""
    text = text.strip()
    whole, _, part = text.partition("-") if "/" in text and "-" in text else ("0", "", text)
    if "/" in part:
        a, b = part.split("/")
        return float(whole) + float(a) / float(b)
    return float(whole) + float(part)
