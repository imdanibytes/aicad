"""R2 Task 9 review fixes (Batch E): every state a `reach` prints passes when pasted, the desk included; a state is
verified only if it can physically exist; the no-straight-escape fix names an option that works, or says there is
none and what to change.

- I1: a proposal is offered only when the targets pass with it, the desk under the feet included (a stand whose
  screws are driven up from below, a tray hung under them: taking the tray off leaves the desk in the way).
- I2: `without=` may not take off the part a target screw is driven into, and a target screw is never counted as the
  fastening screw of the part it is driven into.
- I3 (the controller's decision): no-straight-escape names a state that passes (the parts in its way taken off first,
  or a declared way dropped), verified, or says none does and which part to change; `out=` is never offered as a way
  round a bent path (it is a straight direction, swept like any other).
- Minors: a fastening screw's fix names a part that holds no target; a proposal starts from the verified state (its
  companions off); a part already off with an earlier one says so; `out=` on a placed, turned sub-assembly."""
from aicad import M3, Assembly, Box, Datum, Holes, Part, Pose, build, deg, hole, mm, reach, xyz
from tests.reach.test_a1_desk import PETG, Stand
from tests.reach.test_r2_states import Base, Bench, Bracket, Lid
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the whole approach


def _one(top, profile=None):
    [c] = [c for c in build(top, profile).checks if c.name.startswith("reach")]
    return c


def offered(message: str) -> str | None:
    """The arguments of the state a message offers, as printed ("without=[self.over, self.lid]", maybe with
    ", out=..." or ", desk=False"), or None when it offers none."""
    if "reach(..., without=" not in message:
        return None
    return "without=" + message.split("reach(..., without=", 1)[1].split(") clears it", 1)[0]


def paste(cls, target, args: str, profile=None, **kw):
    """`cls` with its one reach replaced by `reach(target(self), <args as printed>, **kw)`, built: the check."""

    class Pasted(cls):
        def checks(self):
            # the test's own text, as aicad printed it: eval reads `self.x` as the agent's build() would
            yield eval(f"reach(target(self), {args}, **kw)", {"reach": reach, "target": target, "kw": kw},
                       {"self": self})

    return _one(Pasted(), profile)


# --- I1: the desk ----------------------------------------------------------------------------------------------------


class Tray(Part):
    """60 x 20 x 2, hung under the base's two screws (z -11 to -9), above the desk under the feet."""

    def build(self):
        self.plate = Box(60 * mm, 20 * mm, 2 * mm).at(0 * mm, 0 * mm, -11 * mm)


class TrayStand(Stand):
    def build(self):
        super().build()
        self.tray = Tray()


def test_no_state_is_offered_while_the_desk_still_blocks_the_screws():
    """The review's repro: the tray off, the desk under the feet still blocks the key (it reaches below the plane the
    stand stands on), so `without=[self.tray]` is not offered; pasted, it fails on the desk."""
    c = _one(TrayStand(), PETG)
    assert not c.passed and "is blocked by tray" in c.message, c.message
    assert offered(c.message) is None, c.message
    d = paste(TrayStand, lambda s: s.base.up, "without=[self.tray]", PETG)
    assert not d.passed and "by the desk under the feet" in d.message, d.message


def test_at_the_bench_the_tray_off_is_offered_and_passes_pasted():
    c = _one(type("T", (TrayStand,), {"desk": False})(), PETG)
    assert not c.passed and offered(c.message) == "without=[self.tray]", c.message
    d = paste(TrayStand, lambda s: s.base.up, offered(c.message), PETG, desk=False)
    assert d.passed, d.message


# --- I2: the part a target screw is driven into ----------------------------------------------------------------------


def test_taking_off_the_part_a_target_screw_is_driven_into_is_refused():
    """The review's repro: the bracket's screw is driven into the base; with the base off it holds nothing (and was
    counted as the base's own "1 M3")."""

    class A(Bench):
        def checks(self):
            yield reach(self.bracket.screw, without=[self.lid, self.base])

    c = _one(A())
    assert not c.passed and c.code == "bad-check-args", c.message
    assert "takes off base, which bracket.screw is driven into" in c.message, c.message
    assert "leave base in" in c.message and "1 M3 reached" not in c.message, c.message


class Plug(Part):
    """A 10 x 10 x 6 block on the lid's top (z 23 to 29) at x 20, an M3 tap down its top for the clip's screw."""

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 6 * mm).at(20 * mm, 0 * mm, 23 * mm)
        self.tap = Holes(hole.tapped(M3), 5 * mm, at=[xyz(x=20 * mm, y=0 * mm)]).through(self.body.top)


class Strap(Part):
    """A 10 x 10 x 3 strap on the plug (z 29 to 32), an M3 through it into the plug's tap: the target."""

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 3 * mm).at(20 * mm, 0 * mm, 29 * mm)
        self.screw = Holes(hole.clearance(M3), at=[xyz(x=20 * mm, y=0 * mm)]).through(self.body.top)


def test_a_target_screw_is_never_counted_as_its_hosts_own():
    """The strap's screw is driven into the plug, which stands loose on the lid: taking the plug off is refused, so
    the target screw is never worded as one of the plug's own fastening screws."""

    class A(Assembly):
        def build(self):
            self.base = Base()
            self.lid = Lid()
            self.plug = Plug()
            self.strap = Strap()

        def checks(self):
            yield reach(self.strap.screw, without=[self.plug])

    c = _one(A())
    assert not c.passed and c.code == "bad-check-args", c.message
    assert "takes off plug, which strap.screw is driven into" in c.message, c.message


def test_the_limits_say_what_remains_is_not_checked_as_held():
    c = _one(type("A", (Bench,), {"checks": lambda self: [reach(self.bracket.screw, without=[self.lid])]})())
    assert c.passed and "(straight lines only, rigid parts, no flexing covers, what remains not checked as held)" \
        in c.message, c.message


# --- I3: no straight way out -----------------------------------------------------------------------------------------


def _caged(**kw):
    class A(Bench):
        cage = True
        knob = False

        def checks(self):
            yield reach(self.bracket.screw, without=[self.lid], **kw)

    return A


def test_a_caged_lid_is_offered_the_cage_off_first_and_that_passes_pasted():
    A = _caged()
    c = _one(A())
    assert not c.passed and c.code == "no-straight-escape", c.message
    assert "bent path" not in c.message and "declare out=" not in c.message, c.message
    assert offered(c.message) == "without=[self.walls, self.lid]", c.message
    assert "fix: reach(..., without=[self.walls, self.lid]) clears it, verified: walls (no screw holds it; along " \
           in c.message, c.message
    assert c.message.endswith("checked: straight lines only, rigid parts, no flexing covers, what remains not "
                              "checked as held"), c.message
    assert paste(A, lambda s: s.bracket.screw, offered(c.message)).passed


def test_a_declared_way_blocked_keeps_the_declaration_when_the_cage_off_clears_it():
    """Declared -x, blocked by the cage's end: the cage off first clears it, the declaration kept (the "..." of the
    offer), and so pasted."""
    A = _caged(out=None)
    d = _one(type("B", (Bench,), {"cage": True, "knob": False, "checks": lambda self: [
        reach(self.bracket.screw, without=[self.lid], out={self.lid: "-x"})]})())
    assert not d.passed and d.message.startswith("lid has the way declared out: it comes off -x past walls"), d.message
    assert offered(d.message) == "without=[self.walls, self.lid]", d.message
    assert "then lid (its 2 M3 reached; along -x)" in d.message, d.message
    e = paste(A, lambda s: s.bracket.screw, offered(d.message) + ', out={self.lid: "-x"}')
    assert e.passed and "along -x 75mm, declared" in e.message, e.message


def test_a_declared_way_blocked_where_the_inferred_one_is_clear_offers_it_dropped():
    class A(Bench):
        knob = False

        def checks(self):
            yield reach(self.bracket.screw, without=[self.lid], out={self.lid: "-z"})

    c = _one(A())
    assert not c.passed and c.message.startswith("lid has the way declared out: it comes off -z past "), c.message
    assert offered(c.message) == "without=[self.lid], out=None", c.message
    assert "verified: lid (its 2 M3 reached; along +z)" in c.message, c.message
    assert paste(A, lambda s: s.bracket.screw, offered(c.message)).passed


class HoodedBase(Base):
    """The base with a hood of its own round the lid (walls from its top, z 0 to 28, and a bar over the lid at z 26):
    the lid has no straight way out, and the base holds the target's tap, so nothing can be taken off for it."""

    def build(self):
        super().build()
        self.sides = Box(88 * mm, 4 * mm, 28 * mm).at_each([xyz(x=0 * mm, y=y * mm) for y in (-21, 21)])
        self.ends = Box(4 * mm, 50 * mm, 28 * mm).at_each([xyz(x=x * mm, y=0 * mm) for x in (-42, 42)])
        self.bar = Box(30 * mm, 46 * mm, 2 * mm).at(0 * mm, 0 * mm, 26 * mm)  # last: the sides join it to the body


class Hooded(Assembly):
    def build(self):
        self.base = HoodedBase()
        self.bracket = Bracket()
        self.lid = Lid()


def test_with_no_state_that_passes_it_says_so_and_names_the_part_to_change():
    c = _one(type("A", (Hooded,), {"checks": lambda self: [reach(self.bracket.screw, without=[self.lid])]})())
    assert not c.passed and c.code == "no-straight-escape", c.message
    assert "fix: none found: no state taking parts off first clears it (to 3 rounds); open a straight way out for " \
           "lid (move or cut base)" in c.message, c.message
    assert offered(c.message) is None and "declare out=" not in c.message, c.message


def test_no_offer_when_the_lid_is_hooded_by_the_base():
    """No state passes (the base can't come off: the target screw is driven into it), so the plain reach offers none."""
    c = _one(type("A", (Hooded,), {"checks": lambda self: [reach(self.bracket.screw)]})())
    assert not c.passed and c.code == "tool-blocked" and offered(c.message) is None, c.message


def test_a_blocked_fastening_screws_fix_is_verified_whole():
    """`take over off before it (without=[..., self.over, self.lid])`, and the whole state, verified, as pasted."""
    A = type("A", (Bench,), {"shelf": True, "checks": lambda self: [reach(self.bracket.screw, without=[self.lid])]})
    c = _one(A())
    assert not c.passed and c.code == "tool-blocked", c.message
    assert "fix: take over off before it (without=[..., self.over, self.lid]); reach(..., without=[self.over, " \
           "self.lid]) clears it, verified: over (" in c.message, c.message
    assert paste(A, lambda s: s.bracket.screw, offered(c.message)).passed


# --- minors -----------------------------------------------------------------------------------------------------------


class Junk(Part):
    """10 x 10 x 4 at z 50, over the bracket's screw, clear of the lid's."""

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 4 * mm).at(0 * mm, 0 * mm, 50 * mm)


def test_a_proposal_starts_from_the_verified_state_its_companions_off():
    """The lid off takes the knob with it; the junk still blocks the screw. The offer adds the junk, never the knob
    (already off: before, it was named as a blocker and added as a no-op "top (no screw holds it; along +z)")."""

    class A(Bench):
        def build(self):
            super().build()
            self.junk = Junk()

        def checks(self):
            yield reach(self.bracket.screw, without=[self.lid])

    c = _one(A())
    assert not c.passed and "is blocked by junk" in c.message, c.message
    assert offered(c.message) == "without=[self.lid, self.junk]", c.message
    assert paste(A, lambda s: s.bracket.screw, offered(c.message)).passed


def test_a_part_already_off_with_an_earlier_one_says_so():
    c = _one(type("A", (Bench,), {"checks": lambda self: [reach(self.bracket.screw, without=[self.lid, self.top])]})())
    assert c.passed and "; then top already off (it came off with an earlier part)" in c.message, c.message
    assert "along +z 0mm" not in c.message, c.message


def test_out_on_a_placed_turned_sub_assembly_is_read_in_its_own_axes():
    """The bench turned 90deg inside a machine: its lid slides off its posts along its own +x (75mm: the lid's 70 plus
    5), the machine's +y. Read in the machine's axes it would go along the bench's -y, 35mm."""

    class Own(Bench):
        knob = False

        def checks(self):
            yield reach(self.bracket.screw, without=[self.lid], out={self.lid: "+x"})

    class Machine(Assembly):
        def build(self):
            self.bench = Own().at(40 * mm, 0 * mm, 10 * mm, turn=90 * deg)

    [c] = [c for c in build(Machine()).checks if c.name.startswith("reach") and c.path == "machine.bench"]
    assert c.passed and "along +x 75mm, declared" in c.message, c.message


# --- Batch H2 (final review m9, m10; after-probe stuck point 7) ------------------------------------------------------


class Spacer(Part):
    """20 x 20 x 4 on the base's middle (z 0 to 4), an M3 clearance hole: the bracket's screw clamps it."""

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 4 * mm)
        self.hole = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


class Stacked(Assembly):
    """The bench's base and lid, the bracket on a spacer: its screw through both into the base's tap."""

    def build(self):
        self.base = Base()
        self.spacer = Spacer()
        self.bracket = Bracket().at(0 * mm, 0 * mm, 4 * mm)
        self.lid = Lid()


def test_a_ply_a_target_screw_clamps_cannot_be_taken_off():
    """Final review m9: the verified state could take off the spacer the bracket's screw clamps, leaving the bracket
    over a gap."""
    c = _one(type("A", (Stacked,), {"checks": lambda self: [reach(self.bracket.screw,
                                                                  without=[self.lid, self.spacer])]})())
    assert not c.passed and c.code == "bad-check-args", c.message
    assert "takes off spacer, which bracket.screw clamps: the screw would hold nothing" in c.message, c.message
    assert "leave spacer in" in c.message, c.message


def test_an_offered_state_says_what_it_does_not_check():
    """Final review m10: the offer is a verified state; its text carries the limits the verified text does."""
    A = type("A", (Bench,), {"shelf": True, "checks": lambda self: [reach(self.bracket.screw)]})
    c = _one(A())
    assert not c.passed and offered(c.message) is not None, c.message
    assert "off first; checked: straight lines only, rigid parts, no flexing covers, what remains not checked as " \
           "held" in c.message, c.message


class GridBase(Part):
    """The bench's base with wider posts (10 x 20 at x ±30, tops at z 20): an M3 tap 8 deep down each for a board's
    screw at y -5 and one 6 deep at y +5, the clamp grid; the bracket's tap at the plate's middle."""

    def build(self):
        self.plate = Box(120 * mm, 60 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.posts = Box(10 * mm, 20 * mm, 20 * mm).at_each([Pose(-30 * mm, 0 * mm, 0 * mm),
                                                              Pose(30 * mm, 0 * mm, 0 * mm)])
        self.deck = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.post_top = Datum.frame(at=(0 * mm, 0 * mm, 20 * mm), normal="+z")
        self.post_taps = Holes(hole.tapped(M3), 8 * mm, at=[xyz(x=x * mm, y=-5 * mm) for x in (-30, 30)]
                               ).through(self.post_top)
        self.grid = Holes(hole.tapped(M3), 6 * mm, at=[xyz(x=x * mm, y=5 * mm) for x in (-30, 30)]
                          ).through(self.post_top)
        self.tap = Holes(hole.tapped(M3), 8 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.deck)


class Board(Part):
    """A 70 x 30 x 3 board on the posts (z 20 to 23): its two M3 screws at y -5, and two clearance holes at y +5 over
    the grid's taps for work clamps (no screw in them as built)."""

    def build(self):
        self.plate = Box(70 * mm, 30 * mm, 3 * mm).at(0 * mm, 0 * mm, 20 * mm)
        self.fix = Holes(hole.clearance(M3), at=[xyz(x=x * mm, y=-5 * mm) for x in (-30, 30)]).through(self.plate.top)
        self.clamp = Holes(hole.clearance(M3), at=[xyz(x=x * mm, y=5 * mm) for x in (-30, 30)]).through(self.plate.top)


class Guard(Part):
    """A 70 x 6 x 3 bar at z 35, y 3 to 9: over the board's clamp holes, clear of its screws and the bracket's."""

    def build(self):
        self.bar = Box(70 * mm, 6 * mm, 3 * mm).at(0 * mm, 6 * mm, 35 * mm)


class Clamped(Assembly):
    def build(self):
        self.base = GridBase()
        self.bracket = Bracket()
        self.board = Board()
        self.guard = Guard()


def test_holes_left_empty_are_not_a_parts_fastening_screws():
    """After-probe stuck point 7: a spoilboard's clamp holes over the table's grid read as its own screws (36 M6), so
    the gantry had to come off first. `empty=` names holes no screw is in at that step: never fastening, said so."""
    base = type("A", (Clamped,), {"checks": lambda self: [reach(self.bracket.screw, without=[self.board])]})
    c = _one(base())
    assert not c.passed and "its own screw a.board.clamp hole 0 at xyz(x=-30mm, y=5mm) is blocked by guard" \
        in c.message, c.message
    assert "or, where no screw is in board.clamp at this step (a clamp grid, spare holes), say so: reach(..., " \
           "empty=[self.board.clamp])" in c.message, c.message  # the failure names the way to say so
    d = _one(type("B", (Clamped,), {"checks": lambda self: [
        reach(self.bracket.screw, without=[self.board], empty=[self.board.clamp])]})())
    assert d.passed and "board off first (its 2 M3 reached, 2 holes left empty (empty=); along" in d.message, d.message


def test_empty_takes_holes_and_never_a_targets():
    import pytest

    from aicad.core.graph import ModelError

    a = Clamped()
    a.record()
    with pytest.raises(ModelError, match="reach empty= takes the Holes no screw is in") as e:
        reach(a.bracket.screw, without=[a.board], empty=[a.board])
    assert e.value.code == "bad-check-args"
    with pytest.raises(ModelError, match="reach empty= names bracket.screw, a hole it reaches"):
        reach(a.bracket.screw, without=[a.board], empty=a.bracket.screw)
    assert reach(a.bracket.screw, without=[a.board], empty=a.board.clamp).empty == (a.board.clamp,)
