"""Cards in the build reply (M2e Task 4): a build that follows a spec lists its card under `"cards"`, the followed
specs' conventions as Check items, and the text ends with a `cards:` block after the skills block; the skill
`working-to-a-standard` is listed, why `follows ...`. A build that follows nothing has `"cards": []` and is
otherwise unchanged."""
import json
from pathlib import Path

from aicad import Box, Holes, Part, build, mm
from aicad.cli import main
from aicad.replies import cards_lines

RESULT_KEYS = {"schema", "ok", "diagnostics", "checks", "cache", "tree", "profile", "guides", "skills", "cards",
               "level", "above"}
CONVENTIONS = [
    {"id": "stops", "text": "a stop at each end of the pad", "source": "Toyco plate drawing, sheet 1"},
    {"id": "face-down", "text": "the pad prints face down", "source": "Toyco plate drawing, sheet 1"},
]


class Pad(Part):
    """A 110mm square pad with four holes on the 100mm square."""

    def build(self):
        self.base = Box(110 * mm, 110 * mm, 5 * mm)
        self.holes = Holes(4 * mm, at=[(-50 * mm, -50 * mm), (50 * mm, -50 * mm), (50 * mm, 50 * mm),
                                       (-50 * mm, 50 * mm)]).through(self.base.top)
        self.bind()

    def bind(self):
        pass


def following(*specs):
    def bind(self):
        for spec in specs:
            self.follows(spec, pad=self.base.top, holes=self.holes)

    return type("Pad", (Pad,), {"bind": bind})()


def test_a_part_that_follows_lists_its_card_with_the_conventions_as_checks(toy):
    reply = json.loads(json.dumps(build(following(toy.Plate(100))).to_dict()))
    assert set(reply) == RESULT_KEYS
    assert reply["cards"] == [{"name": "toy", "specs": ["toy T 100"], "why": ["follows on pad"],
                               "on": {"toy T 100": ["pad"]}, "checks": CONVENTIONS}]
    assert reply["ok"] is True


def test_two_specs_of_one_card_are_one_entry_and_the_conventions_are_not_repeated(toy):
    reply = build(following(toy.Plate(100), toy.Plate(75))).to_dict()
    assert reply["cards"] == [{"name": "toy", "specs": ["toy T 100", "toy T 75"], "why": ["follows on pad"],
                               "on": {"toy T 100": ["pad"], "toy T 75": ["pad"]}, "checks": CONVENTIONS}]


def test_working_to_a_standard_is_listed_because_the_part_follows(toy):
    skills = {s["name"]: s["why"] for s in build(following(toy.Plate(100))).to_dict()["skills"]}
    assert skills["working-to-a-standard"] == ["follows toy T 100 on pad"]


def test_without_follows_the_reply_has_an_empty_cards_list(toy):
    # (this file's own strings name the toy card, so its card-available hint lists working-to-a-standard here:
    # the project build below checks that a file naming no card lists nothing)
    reply = build(Pad()).to_dict()
    assert set(reply) == RESULT_KEYS and reply["cards"] == []
    assert "follows" not in reply["tree"]


def test_cards_lines():
    assert cards_lines([]) == []
    assert cards_lines([{"name": "toy", "specs": ["toy T 100", "toy T 75"], "why": ["follows on pad"],
                         "checks": CONVENTIONS}]) == [
        "cards: toy (aicad card NAME, aicad://cards/NAME)",
        "check toy T 100, toy T 75 (follows on pad):",
        "  [ ] stops: a stop at each end of the pad (Toyco plate drawing, sheet 1)",
        "  [ ] face-down: the pad prints face down (Toyco plate drawing, sheet 1)",
    ]


def test_a_card_on_many_parts_is_summarised_by_spec():
    """The shed: the timber card on 64 members listed each one; past `CARD_WHYS` parts the block counts them by
    spec and names the first two."""
    paths = [f"shed.joist_{i}" for i in range(6)] + ["shed.ridge"]
    card = {"name": "toy", "specs": ["toy T 100", "toy T 75"], "why": [f"follows on {p}" for p in paths],
            "on": {"toy T 100": paths[:6], "toy T 75": paths[6:]}, "checks": CONVENTIONS[:1]}
    assert cards_lines([card])[1] == ("check toy (toy T 100 on 6 parts: shed.joist_0, shed.joist_1 and 4 more; "
                                      "toy T 75 on shed.ridge):")
    few = dict(card, why=card["why"][:4], on={"toy T 100": paths[:4]})
    assert cards_lines([few])[1].startswith("check toy T 100, toy T 75 (follows on shed.joist_0; ")


PART = '''"""A pad on a square pattern."""
from aicad import Box, Holes, Part, mm
from aicad.cards import toy

SPEC = toy.Plate(100)


class Pad(Part):
    def build(self):
        self.base = Box(110 * mm, 110 * mm, 5 * mm)
        p = SPEC.pitch / 2
        self.holes = Holes(4 * mm, at=[(-p, -p), (p, -p), (p, p), (-p, p)]).through(self.base.top)
        self.follows(SPEC, pad=self.base.top, holes=self.holes)
'''


def project(tmp_path: Path, text: str) -> Path:
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "pad.py").write_text(text)
    return root


def test_the_build_text_ends_with_the_cards_block_after_the_skills_block(toy, tmp_path, capsys):
    root = project(tmp_path, PART)
    assert main(["build", "parts/pad.py", "--root", str(root)]) == 0
    lines = capsys.readouterr().out.splitlines()
    skills = next(i for i, line in enumerate(lines) if line.startswith("skills: "))
    cards = lines.index("cards: toy (aicad card NAME, aicad://cards/NAME)")
    assert skills < cards
    assert lines[cards:] == [
        "cards: toy (aicad card NAME, aicad://cards/NAME)",
        "check toy T 100 (follows on pad):",
        "  [ ] stops: a stop at each end of the pad (Toyco plate drawing, sheet 1)",
        "  [ ] face-down: the pad prints face down (Toyco plate drawing, sheet 1)",
    ]
    assert "check working-to-a-standard (follows toy T 100 on pad):" in lines


def test_a_build_that_follows_nothing_prints_no_cards_block(toy, tmp_path, capsys):
    root = project(tmp_path, PART.replace("        self.follows(SPEC, pad=self.base.top, holes=self.holes)\n", ""))
    assert main(["build", "parts/pad.py", "--root", str(root)]) == 0
    out = capsys.readouterr().out
    assert "cards:" not in out and "working-to-a-standard" not in out
    assert main(["build", "parts/pad.py", "--root", str(root), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["cards"] == []
