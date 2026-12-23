"""A vapour compression circuit, as a kit of this project: the `"refrigerant"` kind of connection, a compressor, coils, a
capillary, a thermostat and a door, and the two analyses that work them out with the core's own heat paths.

    connect(self.compressor.discharge, self.condenser.inlet)
    connect(self.condenser.outlet, self.capillary.inlet)
    connect(self.capillary.outlet, self.evaporator.inlet)
    connect(self.evaporator.outlet, self.compressor.suction)

The refrigerant is saturated in each coil, leaves the evaporator as dry vapour and the condenser as liquid, and is never
superheated on purpose: a first design's cycle, not a maker's rating."""
from aicad.analysis.facets import Facet
from aicad.analysis.kits import KitView, Solver
from aicad.kit import Kit, register
from refrigeration.circuit import REFRIGERANT, Capillary, Coil, Compressor, Cycle
from refrigeration.control import Door, DoorOpen, Plug, Shut, Thermostat, ThermostatRule, Unplugged

KIT = register(Kit(
    name="refrigeration", module=__name__, requires=("thermal",),
    summary="a refrigerant circuit, its thermostat and its door",
    flows=(REFRIGERANT,),
    facets=(Facet("refrigerant_pressure", ("flow_port",), "bar", tol=1e-4, means="the refrigerant's pressure, absolute (a gauge reads 1.013 less); refrigeration"),
            Facet("refrigerant_flow", ("flow_port",), "kg/s", mapping="conservative", tol=1e-8,
                  means="the refrigerant that flows into a thing at a port; refrigeration"),
            Facet("draws", ("part",), "W", tol=1e-3, means="the electric power a compressor takes; refrigeration"),
            Facet("running", ("thing",), "1", tol=0.01, means="1 while a thermostat has its compressor on; refrigeration"),
            Facet("mains", ("thing",), "V", fallback=Unplugged.name, means="the voltage at a plug; 0 at rest"),
            Facet("openness", ("thing",), "1", fallback=Shut.name, span=(0.0, 1.0),
                  means="how far a door is open, 0 to 1; 0 at rest")),
    fallbacks=(Unplugged, Shut), plugins=(Cycle, ThermostatRule, DoorOpen),
    solvers=(Solver(None, "refrigeration.circuit:cycle_plugin", plugins=(Cycle.name,), writes=Cycle.writes,
                    reads=("running", "temperature")),
             Solver(None, "refrigeration.control:thermostat_plugin", plugins=(ThermostatRule.name,), writes=("running",),
                    reads=("mains", "temperature")),
             Solver(None, "refrigeration.control:door_plugin", plugins=(DoorOpen.name,), writes=("conductance",),
                    reads=("openness",))),
    views=(KitView("refrigerant_loops", "refrigeration.circuit:loops"),
           KitView("thermostats", "refrigeration.control:thermostats"), KitView("doors", "refrigeration.control:doors"),
           KitView("plugs", "refrigeration.control:plugs"))))

__all__ = ["Capillary", "Coil", "Compressor", "Door", "Plug", "Thermostat"]
