# Home espresso machine: the conventional design (the scorer's reference)

## Must-haves

### tree: The parts tree as given
- The main assembly is `espresso`, and its tree has every sub-assembly and part named in the brief, with those names and counts.
- Source: U "Build it to exactly this parts tree"

### brew-sealed: The 9 bar side is sealed
- The pump-to-group passages are declared and checked sealed at 9 bar working pressure, with the OPV at 12 bar.
- Source: U "holds 9 bar working pressure, every joint sealed, with an over-pressure valve set at 12 bar"

### boiler: Boiler volume and walls
- The boiler holds 1.0 litre (+-0.15 l), is brass, and a wall check passes at 1.5 bar working with the 2.0 bar safety valve.
- Source: U "about 1.0 litre, brass ... working at 1.5 bar ... safety valve at 2.0 bar"

### mains: Mains safety
- The mains side is modelled as circuits: a fused IEC inlet, a front power switch, the 1200W element through a thermostat, and the case earthed (`earthed` or equivalent), and its electrical checks pass.
- Source: U "the case and every exposed metal part is earthed; the inlet is fused; ... switched through a thermostat"

### cup: 85mm under the portafilter
- The clear height from the drip grate to the bottom of the portafilter's basket is at least 85mm.
- Source: U "at least 85mm of clear height under the portafilter"

### tank: 2 litre tank out from the top
- The tank holds 2 litres (+-0.2 l) and lifts out vertically through the top cover's opening with no collision.
- Source: U "the 2 litre tank lifts out from the top without tools"

### footprint: Size
- The machine is at most 300mm wide, 420mm deep and 400mm tall.
- Source: U "at most 300mm wide x 420mm deep, and at most 400mm tall"

## Done when
- It builds with no error, `aicad test` passes, and every check passes.
