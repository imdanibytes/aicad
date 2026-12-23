"""Records: what a build() says about the things it holds, beyond their shape: a connection, a limit, a tolerance, a
kit's own declaration. One mechanism for all of them, so a kit adds a kind of record without a list of its own in the
core:

    @dataclass(frozen=True)
    class Flatness(Record):
        on: object
        within: float

    note(Flatness(self.base.top, 0.05))         # in a build(): kept by the part being recorded
    records_of(part, Flatness)                  # that part's own, in the order noted
    all_records(root, Flatness)                 # [(holder, record)] over the whole tree, holders before what they hold

A record is a frozen dataclass of plain values and references to nodes, and a part's are dropped with the rest of its
recording. It is immutable, so whatever reads it reads what the build said.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field

from aicad.core.graph import ModelError, walk
from aicad.errors import caller_source


@dataclass(frozen=True, kw_only=True)
class Record:
    """One statement of a build(): subclass it as a frozen dataclass. `source` is the line that made it."""

    source: str | None = field(default=None, compare=False)

    def __post_init__(self):
        if self.source is None:
            object.__setattr__(self, "source", caller_source())

    def check(self, holder) -> None:
        """Raise a `ModelError` where the record makes no sense in `holder`, the part whose build() notes it."""


def note(record: Record) -> Record:
    """Keep `record` with the part whose build() is running; it is returned."""
    from aicad.core.part import _recording

    holder = _recording.get()
    if not isinstance(record, Record):
        raise ModelError(f"note() takes an aicad.core.records.Record, got {type(record).__name__}",
                         code="bad-record", source=caller_source())
    if holder is None:
        raise ModelError(f"a {type(record).__name__} is noted in a build(), by the part it belongs to",
                         code="bad-record", source=record.source)
    record.check(holder)
    holder._records.append(record)
    return record


def records_of(holder, kind: type = Record) -> list:
    """The records of `kind` that `holder`'s own build() noted, in order."""
    return [r for r in holder.record()._records if isinstance(r, kind)]


def all_records(root, kind: type = Record) -> list:
    """`(holder, record)` for every record of `kind` in `root`'s tree, a holder before what it holds."""
    return [(p, r) for p in walk(root) for r in records_of(p, kind)]
