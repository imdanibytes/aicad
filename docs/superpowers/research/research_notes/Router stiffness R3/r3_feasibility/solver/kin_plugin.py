"""pytest plugin (-p kin_plugin, this dir on PYTHONPATH): installs kin.py's kinematic reference for the whole run,
to list which existing tests' outcomes it changes. Probe code."""
import kin

kin.install()
