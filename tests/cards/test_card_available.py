"""The `card-available` hint (M2e Task 4): a part file whose docstring, comments or string constants name a card's
keyword, in a build that follows no spec of that card, gets one info diagnostic naming the card and the `follows()`
line to add; it lists `working-to-a-standard`. Code identifiers, keywords shorter than 3 characters and a card's
`WEAK_KEYWORDS` alone never fire it. It is advisory: `allow("card-available")` is refused. A card module that does not
load, or a card that cannot be described, loses only its own hint."""
import json
import re
from pathlib import Path

import pytest

from aicad.cli import main
from aicad.diagnostics import ADVISORY, INFO

HEAD = '''"""A pad
made to the TOY 100 pattern."""
from aicad import Box, Holes, Part, mm
from aicad.cards import toy

SPEC = toy.Plate(100)
'''

BODY = '''

class Pad(Part):
    def build(self):
        self.base = Box(110 * mm, 110 * mm, 5 * mm)
        p = SPEC.pitch / 2
        self.holes = Holes(4 * mm, at=[(-p, -p), (p, -p), (p, p), (-p, p)]).through(self.base.top)
'''

FOLLOWS = "        self.follows(SPEC, pad=self.base.top, holes=self.holes)\n"
MESSAGE = ("parts/pad.py:2 names TOY 100: aicad has the card 'toy' (aicad card toy); follow it with "
           "self.follows(toy.Plate(...), ...) so the build checks it")


def built(tmp_path: Path, text: str, capsys) -> dict:
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True, exist_ok=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "pad.py").write_text(text)
    main(["build", "parts/pad.py", "--root", str(root), "--json"])
    return json.loads(capsys.readouterr().out)


def hints(reply: dict) -> list[dict]:
    return [d for d in reply["diagnostics"] if d["code"] == "card-available"]


def test_a_docstring_naming_the_card_without_follows_gets_one_hint(toy, tmp_path, capsys):
    reply = built(tmp_path, HEAD + BODY + "# a TOY plate, the TOY 100 one\n", capsys)
    [hint] = hints(reply)
    assert hint["level"] == INFO and hint["path"] == "pad"
    assert hint["source"] == f"{(tmp_path / 'proj' / 'parts' / 'pad.py').resolve()}:2"
    assert hint["message"] == MESSAGE
    assert reply["ok"] is True
    skills = {s["name"]: s["why"] for s in reply["skills"]}
    assert skills["working-to-a-standard"] == ["lint card-available"]
    assert reply["cards"] == []


def test_the_text_form_shows_the_hint(toy, tmp_path, capsys):
    root = tmp_path / "proj"
    built(tmp_path, HEAD + BODY, capsys)
    main(["build", "parts/pad.py", "--root", str(root)])
    out = capsys.readouterr().out
    assert f"parts/pad.py:2  pad  info  card-available  {MESSAGE}" in out


def test_following_the_card_silences_it(toy, tmp_path, capsys):
    reply = built(tmp_path, HEAD + BODY + FOLLOWS, capsys)
    assert hints(reply) == []
    assert [c["name"] for c in reply["cards"]] == ["toy"]
    skills = {s["name"]: s["why"] for s in reply["skills"]}
    assert skills["working-to-a-standard"] == ["follows toy T 100 on pad"]


def test_a_comment_or_string_constant_names_it_too(toy, tmp_path, capsys):
    text = '"""A pad."""\nfrom aicad import Box, Holes, Part, mm\nfrom aicad.cards import toy\n\nSPEC = toy.Plate(100)\n'
    reply = built(tmp_path, text + "NOTE = 'see the toy drawing'\n" + BODY, capsys)
    [hint] = hints(reply)
    assert hint["source"].endswith("pad.py:6") and " names toy: " in hint["message"]
    reply = built(tmp_path, text + BODY + "        # the Toy pattern\n", capsys)
    [hint] = hints(reply)
    assert " names Toy: " in hint["message"] and hint["source"].endswith(f":{len((text + BODY).splitlines()) + 1}")


def test_an_identifier_never_fires_it(toy, tmp_path, capsys):
    text = '"""A pad."""\nfrom aicad import Box, Holes, Part, mm\nfrom aicad.cards import toy\n\nSPEC = toy.Plate(100)\n'
    reply = built(tmp_path, text + "toy_width = 3 * mm\nTOY = 1\n" + BODY, capsys)
    assert hints(reply) == []
    assert "working-to-a-standard" not in [s["name"] for s in reply["skills"]]


def test_short_and_weak_keywords_alone_never_fire_it(toy, tmp_path, capsys):
    text = '"""A TP plate: a plate with holes."""\nfrom aicad import Box, Holes, Part, mm\n' \
           'from aicad.cards import toy\n\nSPEC = toy.Plate(100)\n'
    assert hints(built(tmp_path, text + BODY, capsys)) == []


def test_it_is_advisory_and_cannot_be_allowed(toy, tmp_path, capsys):
    assert "card-available" in ADVISORY
    allow = '        self.allow("card-available", reason="the hint is noise here")\n'
    reply = built(tmp_path, HEAD + BODY + allow, capsys)
    [refused] = [d for d in reply["diagnostics"] if d["code"] == "cannot-allow"]
    assert refused["level"] == "error" and "card-available" in refused["message"]


# --- one card's fault loses only its own hint --------------------------------------------------------------------

SPARE = """from dataclasses import dataclass
from typing import ClassVar

from aicad.cards import Card, Source, Sourced, Spec, register_card, sourced
from aicad.core.units import mm

SPARE_TABLE = Source("Spare standard", "table 1", "standard")
register_card(Card(name="spare", title="Spare", summary="A second card.", keywords=("SPARE",), specs=("Spare",),
                   module="aicad.cards.spare"))


@dataclass(frozen=True)
class SpareSpec(Spec):
    card: ClassVar[str] = "spare"
    width: Sourced = sourced(1 * mm, SPARE_TABLE)


def Spare() -> SpareSpec:
    return SpareSpec("S 1")


EXAMPLES = (Spare(),)
"""


def test_a_card_module_that_does_not_load_loses_only_its_own_hint(more_cards, tmp_path, capsys):
    more_cards(broken='raise RuntimeError("a card module with a bug")\n')
    reply = built(tmp_path, HEAD + BODY, capsys)
    assert [h["message"] for h in hints(reply)] == [MESSAGE]
    assert reply["ok"] is True


def test_a_card_that_cannot_be_described_loses_only_its_own_hint(more_cards, toy, monkeypatch, tmp_path, capsys):
    more_cards(spare=SPARE)

    def Rail(length: int = 200):  # unannotated: the toy card is a bad card now
        return toy.RailSpec(f"R {length}", length=toy.sourced(length * toy.mm, toy.TOY_MAKER))

    reply = built(tmp_path, HEAD + BODY + "# hangs on a SPARE rail\n", capsys)
    assert [re.search(r"the card '(\w+)'", h["message"])[1] for h in hints(reply)] == ["spare", "toy"]
    monkeypatch.setattr(toy, "Rail", Rail)
    reply = built(tmp_path, HEAD + BODY + "# hangs on a SPARE rail\n", capsys)
    [hint] = hints(reply)
    assert "aicad has the card 'spare'" in hint["message"] and "self.follows(spare.Spare(...), ...)" in hint["message"]
    assert reply["ok"] is True


# --- the real cards' keywords: a misleading one never names the wrong card (M2e final review) -----------------------

PLAIN = '''"""{doc}"""
from aicad import Box, Part, mm


class Thing(Part):
    def build(self):
        self.body = Box(40 * mm, 30 * mm, 10 * mm)
'''


@pytest.mark.parametrize("doc, cards", [
    # a Gridfinity size, a battery holder's layout, a brick's: none is lumber
    ("A 2x3 Gridfinity bin for screwdrivers", ["gridfinity"]),
    ("A 4x4 gridfinity baseplate padded to the drawer", ["gridfinity"]),
    ("A 1x2 AA battery holder", ["cells"]),
    ("A 2x4 brick adapter", []),
    # carpentry's wall plate is a framed wall's top plate, not a switch's cover
    ("Studs on a sole plate, a wall plate on top, sheathed in plywood", []),
    # the true cases still name their card
    ("A bench from 2x4 lumber", ["timber"]),
    ("A frame of dimensional lumber, 2x3 studs", ["timber"]),
    ("A switch plate for a toggle", ["nema_wd6"]),
    ("An outlet cover, WD 6 standard size", ["nema_wd6"]),
    # and with none of those words: a stock size beside a wood word, a wall plate named for its gang or device
    ("A sawhorse: 2x4 legs, a 2x6 top rail.", ["timber"]),
    ("Four 2x4 studs and a 3/4in plywood top.", ["timber"]),
    ("A shelf on 2x4s", ["timber"]),
    ("A 4x4 post cap", ["timber"]),
    ("A single-gang wall plate for a toggle switch.", ["nema_wd6"]),
    ("A blank wall plate, single gang.", ["nema_wd6"]),
    ("A duplex outlet wall plate.", ["nema_wd6"]),
])
def test_a_misleading_keyword_names_no_wrong_card(doc, cards, tmp_path, capsys):
    reply = built(tmp_path, PLAIN.format(doc=doc), capsys)
    named = [re.search(r"the card '(\w+)'", h["message"])[1] for h in hints(reply)]
    assert named == cards, doc
