"""ISO 286 generated whole (tolerance values spec §2.1): every class the rules make, against independent tables.

- **Table 3 as printed.** Every hole the rules make (A to ZC, every grade with a value, every size step to 3150mm)
  against ISO 286-1 Table 3's own cells and Δ column, transcribed apart from Table 2 (`data/iso286_reference.json`):
  the general rule, the special rule with Table 3's printed Δ (not IT's difference, which the rules use), the M6
  case and N above IT8.
- **Two older transcriptions of ISO 286-2's classes.** The hand tables aicad carried before (`data/
  iso286_hand_tables.json`, IT5 to IT11 up to 500mm) and the `isofits` 1.0 package's rows (`data/iso286_isofits.json`,
  3 to 400mm), cell for cell, apart from the cells listed where that source is wrong (each worked by hand below).
- **Annex A's formulas as a check on the transcription.** Each cell of Tables 1 and 2 within reach of its formula
  (12%, or a rounding step for the smallest), or listed as one the standard set by hand or smoothed: a slipped digit
  lands outside."""
import json
import math
from pathlib import Path

import pytest

from aicad.core import iso286_tables as tab
from aicad.core.iso286 import GRADES, SHAFT_LETTERS, ToleranceError, deviations_um, grade_rank

DATA = Path(__file__).parent / "data"
REF = json.loads((DATA / "iso286_reference.json").read_text())


ABOVE = SHAFT_LETTERS[:SHAFT_LETTERS.index("h") + 1]


def _size(over, up_to):
    """A size inside the step (over, up to]: its middle, 2mm in the first."""
    return 2.0 if over == 0 else (over + up_to) / 2


def _ref_at(rows, d):
    for over, up_to, v in rows:
        if (over < d or over == 0) and d <= up_to:
            return v
    return None


def _grades(d):
    """The grades with a standard tolerance at d."""
    return [g for g in GRADES if not (g in ("01", "0") and d > 500) and not (grade_rank(g) >= 14 and d <= 1)]


def test_table_1_is_the_reference():
    for g in GRADES:
        assert [v for *_, v in REF["IT"][f"IT{g}"]] == list(tab.IT[g]), g


def test_table_2_is_the_reference():
    for letter in SHAFT_LETTERS:
        if letter in ("j", "js"):
            continue
        rows = REF["SHAFT"]["k_IT4_to_IT7" if letter == "k" else letter]
        assert [tuple(r) for r in rows] == list(tab.SHAFT[letter]), letter
        for over, up_to, v in rows:  # and the classes read it: grade 7 has a k value
            d = _size(over, up_to)
            upper, lower = deviations_um(f"{letter}7", d)
            assert (upper if letter in ABOVE else lower) == v  # es for a to h, ei for k to zc


def _table_3_cells():
    """(class, d, which, value): each printed Table 3 cell as the class it governs."""
    holes, delta = REF["HOLE"], REF["DELTA"]
    for key, rows in holes.items():
        letter = key.split("_")[0]
        for over, up_to, v in rows:
            if v is None:
                continue
            d = _size(over, up_to)
            if letter[0] == "J" and letter != "J":  # J6, J7, J8: ES
                yield f"{letter}", d, 0, v
                continue
            for g in _grades(d):
                n = grade_rank(g)
                if letter in ("A", "B") and d <= 1:
                    continue
                if letter.lower() in ABOVE:
                    yield f"{letter}{g}", d, 1, v  # EI
                    continue
                if key.endswith("_le_IT8") or letter in ("P", "R", "S", "T", "U", "V", "X", "Y", "Z", "ZA", "ZB", "ZC"):
                    limit = 8 if key.endswith("_le_IT8") else 7
                    if key.endswith("_le_IT8") and n > 8:
                        continue
                    if n <= limit:
                        if 3 < d <= 500:
                            if n < 3:
                                continue  # no Δ finer than IT3
                            es = v + _ref_at(delta[f"IT{n}"], d)
                        else:
                            es = v
                        if letter == "M" and n == 6 and over == 250:
                            es = -9  # Table 3's special case
                        yield f"{letter}{g}", d, 0, es
                    else:
                        yield f"{letter}{g}", d, 0, v
                elif key.endswith("_gt_IT8") and n > 8:
                    yield f"{letter}{g}", d, 0, v


TABLE_3 = list(_table_3_cells())


def test_table_3_is_covered():
    assert len(TABLE_3) > 10_000
    assert {c[0].rstrip("0123456789") for c in TABLE_3} >= {s.upper() for s in SHAFT_LETTERS if s not in ("j", "js")}


def test_every_hole_is_table_3_as_printed():
    wrong = []
    for cls, d, which, value in TABLE_3:
        try:
            got = deviations_um(cls, d)[which]
        except ToleranceError as e:
            wrong.append((cls, d, str(e)))
            continue
        if got != value:
            wrong.append((cls, d, "ES" if which == 0 else "EI", got, value))
    assert not wrong, wrong[:20]


# Cells where a source is wrong, each worked by hand from ISO 286-1 (class, over mm)
ISOFITS_WRONG = {
    ("E7", 315.0): "EI +125 and IT7 57 give ES +182; isofits prints +185",
    ("E7", 355.0): "as at 315",
    ("K6", 6.0): "ES +2 and IT6 9 give EI -7; isofits prints -6",
    ("f6", 120.0): "es -43 and IT6 25 give ei -68; isofits prints -48",
    ("f6", 140.0): "as at 120",
    ("f6", 160.0): "as at 120",
}


@pytest.mark.parametrize("source", ["iso286_hand_tables", "iso286_isofits"])
def test_older_transcriptions(source):
    classes = json.loads((DATA / f"{source}.json").read_text())["classes"]
    checked, wrong = 0, []
    for cls, rows in classes.items():
        for over, up_to, upper, lower in rows:
            if source == "iso286_isofits" and (cls, over) in ISOFITS_WRONG:
                continue
            got = deviations_um(cls, _size(over, up_to))
            checked += 1
            if got != (upper, lower):
                wrong.append((cls, over, up_to, (upper, lower), got))
    assert not wrong, wrong
    assert checked > 1000


def test_isofits_wrong_cells_are_wrong():
    classes = json.loads((DATA / "iso286_isofits.json").read_text())["classes"]
    for (cls, over), why in ISOFITS_WRONG.items():
        row = next(r for r in classes[cls] if r[0] == over)
        assert deviations_um(cls, _size(row[0], row[1])) != (row[2], row[3]), why


# Annex A (ISO 286-1:1988 / IS 919-1, Tables 6, 7 and 9): D the step's geometric mean (1 to 3 for the first)
MULTIPLE = {5: 7, 6: 10, 7: 16, 8: 25, 9: 40, 10: 64, 11: 100, 12: 160, 13: 250, 14: 400, 15: 640, 16: 1000,
            17: 1600, 18: 2500}


def _mean(over, up_to):
    return math.sqrt((over or 1) * up_to)


def _it_formula(g, over, up_to):
    D = _mean(over, up_to)
    if D > 500:
        unit = 0.004 * D + 2.1
        return {1: 2, 2: 2.7, 3: 3.7, 4: 5}.get(int(g), MULTIPLE.get(int(g))) * unit
    i = 0.45 * D ** (1 / 3) + 0.001 * D
    it1 = 0.8 + 0.02 * D
    if g in ("01", "0", "1"):
        return {"01": 0.3 + 0.008 * D, "0": 0.5 + 0.012 * D, "1": it1}[g]
    n = int(g)
    return it1 * (7 * i / it1) ** ((n - 1) / 4) if n < 5 else MULTIPLE[n] * i  # IT2 to IT4 between IT1 and IT5


# cells the standard smoothed onto its preferred progression: (grade, over)
IT_SMOOTHED = {("1", 400), ("2", 315), ("2", 400), ("3", 18), ("4", 3), ("7", 0), ("9", 0), ("10", 0), ("12", 0),
               ("14", 0), ("15", 0), ("17", 0)}


def _near(value, formula, step=0.5):
    return abs(value - formula) <= max(0.12 * abs(formula), step)


def test_table_1_near_annex_a():
    off = {(g, over) for g in GRADES for (over, up_to), v in zip(tab.STEPS, tab.IT[g])
           if not _near(v, _it_formula(g, over, up_to))}
    assert off == IT_SMOOTHED


def _it(n, d):
    upper, lower = deviations_um(f"h{n}", d)
    return upper - lower


def _dev_formula(letter, over, up_to):
    D, d = _mean(over, up_to), _size(over, up_to)
    f = {
        "a": lambda: -(265 + 1.3 * D) if D <= 120 else -3.5 * D,
        "b": lambda: -(140 + 0.85 * D) if D <= 160 else -1.8 * D,
        "c": lambda: -52 * D ** 0.2 if D <= 40 else -(95 + 0.8 * D),
        "cd": lambda: -math.sqrt(_dev_formula("c", over, up_to) * _dev_formula("d", over, up_to)),
        "d": lambda: -16 * D ** 0.44,
        "e": lambda: -11 * D ** 0.41,
        "ef": lambda: -math.sqrt(_dev_formula("e", over, up_to) * _dev_formula("f", over, up_to)),
        "f": lambda: -5.5 * D ** 0.41,
        "fg": lambda: -math.sqrt(_dev_formula("f", over, up_to) * _dev_formula("g", over, up_to)),
        "g": lambda: -2.5 * D ** 0.34,
        "h": lambda: 0,
        "k": lambda: 0 if D > 500 else 0.6 * D ** (1 / 3),
        "m": lambda: 0.024 * D + 12.6 if D > 500 else _it(7, d) - _it(6, d),
        "n": lambda: 0.04 * D + 21 if D > 500 else 5 * D ** 0.34,
        "p": lambda: 0.072 * D + 37.8 if D > 500 else _it(7, d) + 2.5,  # IT7 + (0 to 5)
        "r": lambda: math.sqrt(_dev_formula("p", over, up_to) * _dev_formula("s", over, up_to)),
        "s": lambda: _it(8, d) + 2.5 if D <= 50 else _it(7, d) + 0.4 * D,  # IT8 + (1 to 4)
        "t": lambda: _it(7, d) + 0.63 * D,
        "u": lambda: _it(7, d) + D,
        "v": lambda: _it(7, d) + 1.25 * D,
        "x": lambda: _it(7, d) + 1.6 * D,
        "y": lambda: _it(7, d) + 2 * D,
        "z": lambda: _it(7, d) + 2.5 * D,
        "za": lambda: _it(8, d) + 3.15 * D,
        "zb": lambda: _it(9, d) + 4 * D,
        "zc": lambda: _it(10, d) + 5 * D,
    }[letter]
    return f()


# cells the standard set by hand (p to zc at the smallest sizes) or smoothed: (letter, over)
DEV_BY_HAND = {("c", 18), ("c", 30), ("p", 0), ("r", 0), ("u", 0), ("u", 3), ("u", 6), ("x", 0), ("x", 3), ("x", 6),
               ("z", 0), ("z", 3), ("z", 6), ("za", 0), ("za", 3), ("za", 6), ("zb", 0), ("zc", 0), ("zc", 3)}


def test_table_2_near_annex_a():
    off = {(letter, over) for letter, rows in tab.SHAFT.items() for over, up_to, v in rows
           if not _near(v, _dev_formula(letter, over, up_to), 2.5)}
    assert off == DEV_BY_HAND
