# Desktop robot arm: the conventional design (the scorer's reference)

## Must-haves

### tree: The parts tree as given
- The main assembly is `arm`, and its tree has every sub-assembly and part named in the brief, with those names and counts.
- Source: U "Build it to exactly this parts tree"

### reach: 450mm reach
- The tool flange's face is 450mm (+-10mm) from the J2 axis with the arm stretched out level.
- Source: U "at a reach of 450mm"

### payload: Holds 1kg at full reach
- A structural check (`holds_ok` or equivalent) loads the flange with 1kg at full reach, and passes.
- Source: U "lift 1 kg at a reach of 450mm"

### tipping: Doesn't tip
- A check shows the arm stands (`stands` or equivalent) with the 1kg load at full reach in the worst direction.
- Source: U "it must not tip over with that load stretched out in any direction"

### footprint: Base in 250 x 250mm
- The base sub-assembly's footprint fits in 250 x 250mm.
- Source: U "its base must fit in a 250 x 250mm square"

### ranges: Joint ranges
- J1 turns at least +-150deg, J2 to J6 at least +-90deg each, declared as poses or travel the model checks.
- Source: U "at least ±150deg", "at least ±90deg each"

### belts: 4:1 belt reductions on J1 to J3
- Each of J1, J2 and J3 has a GT2 belt with a pulley ratio of at least 4:1.
- Source: U "a GT2 belt reduction of at least 4:1"

### bearings: Every joint on bearings
- Every one of the six joints turns on a bought bearing, seated in a bore made for it.
- Source: U "Every joint turns on bearings, never on a printed bore"

### gripper: A gripper opening 40mm
- The gripper's jaws open to at least 40mm, driven by a servo.
- Source: U "opens to at least 40mm"

## Done when
- It builds with no error, `aicad test` passes, and every check passes.
