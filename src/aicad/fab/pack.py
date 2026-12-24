"""What a kit adds to the fab pack (`aicad export --format fab`): the contract of a kit's `packs` modules
(`Kit(packs=("module",))`, `aicad.kit.process_section`), each with `pack_of(result)`, a `KitPack` or None where the
model has nothing of the kit's. The pack's writers read every kit's through
`aicad.kernel.fab_bom.kit_packs` and name none.

A process's own folder (`aicad.process.Process.pack`) is another thing: it is written from the parts it makes.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.fab.gaps import FabGap


@dataclass(frozen=True)
class Purchase:
    """How one drawn part is bought, where its spec's name and `length` do not say it (a cable, by the metre of its
    cut): the BOM row it adds to by `name` and `unit`, how much, the row's note, and what the pack could not read."""

    name: str
    unit: str
    qty: float
    note: str = ""
    gap: FabGap | None = None


@dataclass(frozen=True)
class Unheld:
    """A setting the design leans on that no part holds (a controller's soft limits): the build-order `note` at the
    part it is about, and the `gap` it stays until a kit's pack writes it (`KitPack.settled`)."""

    note: str
    gap: FabGap


class KitPack:
    """One kit's part of the pack; each member is what a kit with nothing to say leaves as it is."""

    settled = frozenset()  # the paths whose `Unheld` settings its files hold

    def purchase(self, part) -> Purchase | None:
        """How `part`, one its assembly solves last (`capable(part, "wiring")`), is bought; None: another row has it."""
        return None

    def bom(self) -> list:
        """Its own `aicad.fab.bom.Row`s, after the drawn parts' (what is bought and never drawn)."""
        return []

    def cuts(self) -> tuple:
        """`(rows, findings, gaps)`: its `aicad.fab.tables.CutRow`s, after the parts bought by length."""
        return [], [], []

    def cut_list(self, row_of: dict) -> str:
        """A cut list of its own, written after the rows in `cuts.tsv` and `cuts.md`; `row_of` a part's BOM row."""
        return ""

    def notes(self) -> dict:
        """`{a part's path: its note}` at the build-order step that fits it."""
        return {}

    def unheld(self) -> dict:
        """`{a part's path: Unheld}`."""
        return {}

    def note(self, note: str) -> str:
        """An `Unheld`'s `note` whose setting is `settled`, with where its files hold it."""
        return note

    def steps(self, plans: list, row_of: dict, first: int) -> list:
        """The lines of the build order's steps for the parts each plan fits last (`Plan.last`), numbered on from
        `first`."""
        return []

    def write(self, folder, write) -> None:
        """Its files, each by `write(path, bytes)` below `folder`, the pack's; the drawings are there already."""

    def gaps(self) -> list:
        """The `FabGap`s its files leave to the builder, read after `write`."""
        return []

    def readme(self) -> tuple:
        """`(rows, lines)`: its files' `(name, what it holds)` in the README's table, and what it says under it; read
        after `write`."""
        return [], []
