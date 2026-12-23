"""F1 Task 5: canonical_tail and renumber_nauo are idempotent, keep every entity, and depend only on content."""
import random

from hypothesis import given, settings
from hypothesis import strategies as st

from aicad.fab.canon import canonical_tail, renumber_nauo

HEAD = "ISO-10303-21;\nHEADER;\nENDSEC;\nDATA;\n"
TAIL = "ENDSEC;\nEND-ISO-10303-21;\n"


def _file(entities):
    return HEAD + "".join(f"#{n}={t};\n" for n, t in entities) + TAIL


@st.composite
def step_files(draw):
    """A geometry block, then a colour block whose entities refer into it and to each other, in a random order."""
    n_geo = draw(st.integers(1, 8))
    geo = [(i + 1, f"CARTESIAN_POINT('',({i}.,0.,0.))") for i in range(n_geo)]
    n_col = draw(st.integers(1, 8))
    colours = []
    for k in range(n_col):
        num = n_geo + 1 + 3 * k
        rgb = draw(st.sampled_from(["0.29,0.47,0.66", "0.91,0.54,0.17", "0.6,0.6,0.6"]))
        colours += [(num, f"COLOUR_RGB('',{rgb})"),
                    (num + 1, f"PRESENTATION_STYLE_ASSIGNMENT((#{num}))"),
                    (num + 2, f"STYLED_ITEM('',(#{num + 1}),#{1 + k % n_geo})")]
    seed = draw(st.integers(0, 2 ** 16))
    return geo, colours, seed


def _shuffled(geo, colours, seed):
    """The same content with the colour block's entities in another order and renumbered (another process)."""
    rnd = random.Random(seed)
    order = list(range(len(colours) // 3))
    rnd.shuffle(order)
    out, base = [], len(geo) + 1
    for slot, k in enumerate(order):
        old = colours[3 * k:3 * k + 3]
        new = base + 3 * slot
        mapping = {old[i][0]: new + i for i in range(3)}
        for i, (num, text) in enumerate(old):
            for a, b in mapping.items():
                text = text.replace(f"#{a})", f"#{b})").replace(f"#{a},", f"#{b},")
            out.append((new + i, text))
    return geo + out


@settings(deadline=None)
@given(step_files())
def test_any_order_of_the_colour_block_canonicalises_to_the_same_text(f):
    geo, colours, seed = f
    assert canonical_tail(_file(geo + colours)) == canonical_tail(_file(_shuffled(geo, colours, seed)))


@given(step_files())
def test_canonical_tail_is_idempotent_and_keeps_every_entity(f):
    geo, colours, _ = f
    once = canonical_tail(_file(geo + colours))
    assert canonical_tail(once) == once
    assert once.count(";\n#") + 1 >= len(geo) + len(colours) - 1


@given(step_files(), st.data())
def test_where_the_writer_breaks_its_lines_does_not_matter(f, data):
    """The writer wraps at a column, so an id one digit longer moves later breaks: `#3510 ,$` against `#3510, $`."""
    geo, colours, _ = f
    text = _file(geo + colours)
    commas = [i for i, c in enumerate(text) if c == "," and text[:i].count("'") % 2 == 0]
    picks = data.draw(st.lists(st.sampled_from(commas), unique=True)) if commas else []
    wrapped = text
    for i in sorted(picks, reverse=True):
        wrapped = wrapped[:i] + data.draw(st.sampled_from([" ", "\n  ", "\n"])) + wrapped[i:]
    assert canonical_tail(wrapped) == canonical_tail(text)


@given(st.lists(st.integers(1, 10 ** 6), min_size=1, max_size=20, unique=True))
def test_renumber_nauo_numbers_from_one_in_file_order(ids):
    text = HEAD + "".join(f"#{i + 1}=NEXT_ASSEMBLY_USAGE_OCCURRENCE('{n}','','',#1,#2,$);\n"
                          for i, n in enumerate(ids)) + TAIL
    got = renumber_nauo(text)
    assert [int(x) for x in __import__("re").findall(r"OCCURRENCE\('(\d+)'", got)] == list(range(1, len(ids) + 1))
    assert renumber_nauo(got) == got


@given(step_files(), st.text(st.sampled_from("abz._[]019 "), min_size=1, max_size=60), st.data())
def test_where_the_writer_breaks_a_quoted_string_does_not_matter(f, name, data):
    """The writer also breaks lines inside a long string (an instance's path), and a line break there is no part of
    the string (ISO 10303-21), so the id's digits moving it must not change the text either."""
    geo, colours, _ = f
    nauo = (len(geo) + 3 * (len(colours) // 3) + 1, f"NEXT_ASSEMBLY_USAGE_OCCURRENCE('1','{name}','',#1,#1,$)")
    text = _file([*geo, nauo, *colours])
    start = text.index(f"'{name}'") + 1
    cut = start + data.draw(st.integers(0, len(name)))
    wrapped = text[:cut] + data.draw(st.sampled_from(["\n", "\r\n"])) + text[cut:]
    assert canonical_tail(wrapped) == canonical_tail(text)
    assert f"'{name}'" in canonical_tail(wrapped)


def test_a_name_holding_the_section_marks_is_kept_whole():
    """#186: `DATA;` and `ENDSEC;` were found inside quoted names, and the file was cut there."""
    from aicad.fab.canon import share_values
    from aicad.fab.step_count import count

    text = """ISO-10303-21;
HEADER;
/* DATA; in a comment */
FILE_NAME('plate ENDSEC; DATA; it''s v1','2026-01-01',(''),(''),'','','');
ENDSEC;
DATA;
#1 = STYLED_ITEM('color',(#2),#3);
#2 = PRESENTATION_STYLE_ASSIGNMENT(());
#3 = PRODUCT('bracket ENDSEC; v2','bracket ENDSEC; v2','',(#4));
#4 = CARTESIAN_POINT('',(0.,0.,0.));
#5 = CARTESIAN_POINT('',(0.,0.,0.));
ENDSEC;
END-ISO-10303-21;
"""
    head = text[:text.index("#1")]
    for done, points in ((canonical_tail(text), 2), (share_values(text), 1)):
        assert done.startswith(head.rstrip()) and done.endswith("ENDSEC;\nEND-ISO-10303-21;\n")
        assert "PRODUCT('bracket ENDSEC; v2','bracket ENDSEC; v2','',(#" in done and done.count("CARTESIAN_POINT") == points
        assert count(done).products == ("bracket ENDSEC; v2",)
