"""`library.toml`'s number pattern and required slots, written by scripts/write_version.py. Do not edit."""

from electrical_symbols.box_ports import marking_slot

NUMBER_PATTERN = "^[a-z][a-z0-9]*(-[a-z0-9]+)*$"
REQUIRED_SLOTS = ("tag", marking_slot("<port>"))
