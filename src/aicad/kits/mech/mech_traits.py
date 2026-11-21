"""The mech kit's part traits (open core spec §4.6; `Kit(traits=...)`): the guides, screws, drives, gears and keys its
parts declare, each with the capabilities the core's checks read it by (`aicad.traits.CAPABILITIES`). Pure Python."""
from aicad.traits import Trait

TRAITS = (
    Trait("rod", "a round guide: a bushing touching it slides along it (holds, the stiffness loop, part states); its "
          "riders' friction in drives; a member read by its section", "spec.d", frozenset({"guide-rod"})),
    Trait("bushing", "a linear bearing: slides on a rod (a sliding joint in holds and the stiffness loop; a rod's load "
          "in its path); its friction in drives", "spec.length, spec.bore", frozenset({"rod-runner"})),
    Trait("rail", "a profile rail: a carriage on it is a guide spring (the stiffness loop); its riders' friction; a "
          "guide pair in part states; cut to length in the fab pack; not a cnc-stock part's guide face", "spec",
          frozenset({"rail-track"})),
    Trait("carriage", "rides a rail: a guide spring with its preload's band (the stiffness loop); its friction in "
          "drives; a guide pair in part states", "spec, preload", frozenset({"rail-runner"})),
    Trait("ball-screw", "a ball screw: with its ball nut a guide pair in part states; cut to length", "spec",
          frozenset({"screw-track"})),
    Trait("ball-nut", "a ball screw's nut: with its screw a guide pair in part states", "spec",
          frozenset({"screw-runner"})),
    Trait("screw-support", "a screw's end support: a fixed one holds the screw's thrust (holds, the stiffness loop)",
          "spec.style", frozenset({"thrust-support"})),
    Trait("drive", "a drive train's part: on the stiffness loop as the drive", "", frozenset({"drive-train"})),
    Trait("flange-nut", "a flange nut: a load on its flange that hangs is a load-path note (lint)", "a flange port",
          frozenset({"hanging-flange"})),
    Trait("gear", "a gear about its own +z: meshed with another (axes parallel, at their centre distance), it slides "
          "along its axis out of mesh, turning if helical, a herringbone never (part states, build order)",
          "spec (a mech.GearSpec)", frozenset({"mesh-axis", "meshes"})),
    Trait("key", "a shaft key: jointed into its shaft's keyseat, it comes off with the shaft through the hub it "
          "also touches (build order)", "", frozenset({"goes-with-shaft"})),
    Trait("teeth", "meshes with another toothed part: their overlap at the mesh is by design (parts-overlap leaves it "
          "out)", "", frozenset({"meshes"})),
)
