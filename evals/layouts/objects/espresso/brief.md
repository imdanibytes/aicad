# A home espresso machine

I want a single-boiler home espresso machine I could have made: a stainless sheet-metal case, a brass boiler, an
E61-style group, a vibration pump and a removable water tank. It runs from UK mains (230V, 13A plug).

What it must do:

- **Brew at 9 bar**: the pump's side, from the pump to the group, holds 9 bar working pressure, every joint sealed,
  with an over-pressure valve set at 12 bar.
- **Boiler**: about **1.0 litre**, brass, heated by a 1200W element, working at 1.5 bar (steam), with a safety valve at
  2.0 bar. Its walls must be thick enough for that pressure with a sensible safety factor.
- **Mains safety**: the case and every exposed metal part is earthed; the inlet is fused; there is a power switch on
  the front; the element is switched through a thermostat.
- **Use**: at least **85mm** of clear height under the portafilter for a cup; the **2 litre** tank lifts out from the
  top without tools; the drip tray slides out from the front.
- **Footprint**: at most **300mm wide x 420mm deep**, and at most **400mm** tall.

Build it to exactly this parts tree, using these names (a name used more than once is one part class placed several
times):

```
espresso                    the whole machine (the main assembly)
  case                      sub-assembly: stainless sheet metal
    chassis                 the base pan
    side_panel (x2)
    top_cover               with the tank's opening
    front_fascia            holds the switch and the gauge
    back_panel              holds the mains inlet
    foot (x4)
    drip_tray
    drip_grate
  hydraulics                sub-assembly
    tank                    2 litre, removable
    tank_lid
    pump                    vibration pump (a bought part)
    opv                     over-pressure valve, 12 bar
    boiler                  sub-assembly
      boiler_shell          brass tube
      boiler_end (x2)       brass end caps
      element               1200W heating element
      safety_valve          2.0 bar
      pressurestat          the boiler's pressure switch
    steam_wand
    pipe (pump to boiler, boiler to group, boiler to wand: several placements)
  group                     sub-assembly: the brew group
    group_body              E61-style, brass
    shower_screen
    dispersion_block
    gasket
    lever                   the brew lever
  portafilter               sub-assembly
    portafilter_body
    handle
    basket
  electrics                 sub-assembly
    mains_inlet             IEC inlet with its fuse
    power_switch
    thermostat              the element's thermal cut-out
    pressure_gauge
    earth_stud
    cable (several placements)
```

Write down any size you choose that I haven't given, with your reason.
