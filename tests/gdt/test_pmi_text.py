"""`aicad.pmi_text.said`: sizes, datums and tolerances in the ways different systems write them, on small texts by hand."""
import pytest

from aicad.pmi_text import DatumFace, SizeMark, ZoneMark, said

UNITS = """#1=(LENGTH_UNIT() NAMED_UNIT(*) SI_UNIT(.MILLI.,.METRE.));
#2=DIMENSIONAL_EXPONENTS(1.,0.,0.,0.,0.,0.,0.);
#3=MEASURE_WITH_UNIT(LENGTH_MEASURE(25.4),#1);
#4=(CONVERSION_BASED_UNIT('INCH',#3) LENGTH_UNIT() NAMED_UNIT(#2));
#10=ADVANCED_FACE('it''s; a face',(#90),#91,.T.);
#11=ADVANCED_FACE('',(#90),#91,.T.);
#12=ADVANCED_FACE('',(#90),#91,.T.);
#20=SHAPE_ASPECT('hole','',#80,.T.);
#21=GEOMETRIC_ITEM_SPECIFIC_USAGE('','',#20,#81,#10);
#22=SHAPE_ASPECT('top','',#80,.T.);
#23=GEOMETRIC_ITEM_SPECIFIC_USAGE('','',#22,#81,#11);
"""
SIZE = """#30=DIMENSIONAL_SIZE(#20,'diameter');
#31=DIMENSIONAL_CHARACTERISTIC_REPRESENTATION(#30,#32);
#32=SHAPE_DIMENSION_REPRESENTATION('',({items}),#82);
"""
DATUM = """#40=DATUM('','',#80,.F.,'A');
#41=DATUM_FEATURE('','',#80,.T.);
#42=SHAPE_ASPECT_RELATIONSHIP('','',#41,#40);
#43=GEOMETRIC_ITEM_SPECIFIC_USAGE('','',#41,#81,#11);
"""
SYSTEM = """#50=DATUM_REFERENCE_COMPARTMENT('','',#80,.F.,#40,$);
#51=DATUM_SYSTEM('','',#80,.F.,(#50));
"""
WIDTH = "#60=LENGTH_MEASURE_WITH_UNIT(LENGTH_MEASURE(0.2),#1);\n"
SQUARE = "#61=PERPENDICULARITY_TOLERANCE('','',#60,#20,(#51));\n"


def measure(n: int, name: str, value: float, unit: int = 1) -> str:
    return (f"#{n}=(LENGTH_MEASURE_WITH_UNIT() MEASURE_REPRESENTATION_ITEM() "
            f"MEASURE_WITH_UNIT(LENGTH_MEASURE({value}),#{unit}) REPRESENTATION_ITEM('{name}'));\n")


def read(*parts) -> tuple:
    return said("ISO-10303-21;\nDATA;\n" + UNITS + "".join(parts) + "ENDSEC;\n")


@pytest.mark.parametrize("how, value, upper, lower", [
    (measure(33, "nominal value", 10.0) + "#34=PLUS_MINUS_TOLERANCE(#35,#30);\n#35=TOLERANCE_VALUE(#36,#37);\n"
     + measure(36, "lower", -0.02) + measure(37, "upper", 0.01), 10.0, 0.01, -0.02),
    (measure(33, "nominal value", 10.0) + "#34=PLUS_MINUS_TOLERANCE(#35,#30);\n#35=LIMITS_AND_FITS('H','','7','');\n",
     10.0, 0.015, 0.0),
    (measure(33, "nominal value", 1.0, 4) + "#34=PLUS_MINUS_TOLERANCE(#35,#30);\n#35=TOLERANCE_VALUE(#36,#37);\n"
     + measure(36, "lower", 0.0, 4) + measure(37, "upper", 0.01, 4), 25.4, 0.254, 0.0),
], ids=["deviations", "class", "inches"])
def test_a_size_and_its_limits(how, value, upper, lower):
    marks, notes = read(SIZE.format(items="#33"), how)
    assert marks == [SizeMark((10,), value, pytest.approx(upper), pytest.approx(lower))] and not notes


def test_a_size_by_its_two_limits():
    marks, notes = read(SIZE.format(items="#33,#34"), measure(33, "lower limit", 9.9), measure(34, "upper limit", 10.1))
    assert marks == [SizeMark((10,), 10.1, 0.0, -0.2)] and not notes


def test_a_size_with_no_limits_is_a_note():
    marks, notes = read(SIZE.format(items="#33"), measure(33, "nominal value", 10.0))
    assert not marks and "no limits" in notes[0]


@pytest.mark.parametrize("datum", [
    DATUM,
    "#40=DATUM('','',#80,.F.,'A');\n#43=GEOMETRIC_ITEM_SPECIFIC_USAGE('','',#40,#81,#11);\n",
], ids=["its feature's faces", "its own faces"])
def test_a_tolerance_to_a_datum_system(datum):
    marks, notes = read(datum, SYSTEM, WIDTH, SQUARE)
    assert marks == [DatumFace((11,), "A"), ZoneMark((10,), "perpendicular", 0.2, to=("A",))] and not notes


def test_a_tolerance_to_the_older_form_of_datum():
    marks, notes = read(DATUM, "#50=DATUM_REFERENCE(1,#40);\n", WIDTH, SQUARE.replace("#51", "#50"))
    assert marks[-1] == ZoneMark((10,), "perpendicular", 0.2, to=("A",)) and not notes


def test_a_common_datum():
    other = "#45=DATUM('','',#80,.F.,'B');\n#46=GEOMETRIC_ITEM_SPECIFIC_USAGE('','',#45,#81,#12);\n"
    common = """#52=DATUM_REFERENCE_ELEMENT('','',#80,.F.,#40,$);
#53=DATUM_REFERENCE_ELEMENT('','',#80,.F.,#45,$);
#50=DATUM_REFERENCE_COMPARTMENT('','',#80,.F.,COMMON_DATUM_LIST((#52,#53)),$);
#51=DATUM_SYSTEM('','',#80,.F.,(#50));
"""
    marks, notes = read(DATUM, other, common, WIDTH, SQUARE)
    assert marks[-1].to == ("A-B",) and not notes


def test_a_round_zone_at_maximum_material_on_a_group():
    group = """#25=COMPOSITE_GROUP_SHAPE_ASPECT('','',#80,.T.);
#26=SHAPE_ASPECT_RELATIONSHIP('','',#25,#20);
#27=SHAPE_ASPECT_RELATIONSHIP('','',#25,#22);
"""
    zone = """#61=(GEOMETRIC_TOLERANCE('','',#60,#25) GEOMETRIC_TOLERANCE_WITH_DATUM_REFERENCE((#51))
GEOMETRIC_TOLERANCE_WITH_MODIFIERS((.MAXIMUM_MATERIAL_REQUIREMENT.)) POSITION_TOLERANCE());
#62=TOLERANCE_ZONE('','',#80,.F.,(#61),#63);
#63=TOLERANCE_ZONE_FORM('cylindrical or circular');
"""
    marks, notes = read(DATUM, SYSTEM, WIDTH, group, zone)
    assert marks[-1] == ZoneMark((10, 11), "position", 0.2, True, ("A",), True) and not notes


@pytest.mark.parametrize("text, why", [
    ("#61=STRAIGHTNESS_TOLERANCE('','',#60,#20);\n", "straightness 0.2: aicad has no such tolerance"),
    ("#61=(GEOMETRIC_TOLERANCE('','',#60,#20) GEOMETRIC_TOLERANCE_WITH_MODIFIERS((.FREE_STATE.)) FLATNESS_TOLERANCE());\n",
     "flatness 0.2 (free state): aicad has no such tolerance"),
    ("#61=FLATNESS_TOLERANCE('','',#60,#80);\n", "flatness 0.2: on no face"),
    ("#40=DATUM('','',#80,.F.,'A');\n#41=PLACED_DATUM_TARGET_FEATURE('','',#80,.T.,'1');\n"
     "#42=FEATURE_FOR_DATUM_TARGET_RELATIONSHIP('','',#41,#40);\n#44=SHAPE_ASPECT_RELATIONSHIP('','',#41,#40);\n",
     "datum A: aicad has no datum targets"),
], ids=["kind", "modifier", "no face", "datum targets"])
def test_what_aicad_has_no_word_for_is_a_note(text, why):
    marks, notes = read(WIDTH, text)
    assert not marks and notes == [why]


def test_a_datum_at_maximum_material_is_said_to_be_held_tighter():
    system = SYSTEM.replace("#40,$", "#40,(SIMPLE_DATUM_REFERENCE_MODIFIER(.MAXIMUM_MATERIAL_REQUIREMENT.))")
    marks, notes = read(DATUM, system, WIDTH, SQUARE)
    assert marks[-1].to == ("A",) and "more tightly than the file asks" in notes[0]
