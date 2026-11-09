"""The manufacturing processes, one package each (the design audit's phase 4: one domain, one package):
`aicad.processes.<kind>` holds a process's rules on their sources (`<kind>_rules`) and its kernel side,
`aicad.processes.<kind>.kernel` (its body lints and the fab pack writer). The registry every process is wired through
stays `aicad.process.PROCESSES`; a part names its process with `process = "<kind>"`."""
import aicad.parts  # noqa: E402, F401  (the parts package first: the rules read its catalogue)
