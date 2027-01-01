"""cfg.py : where the pre-order checks find their inputs.

Everything is read from a checkout of the boards as ordered (the rev-A tag), which
get_inputs.sh puts in inputs/reva.  Each path can be overridden by an environment variable.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
INPUTS = os.environ.get('PREORDER_INPUTS', os.path.join(HERE, 'inputs'))
# a checkout of the rev-A tag: boards, bring-up guide and the emulator as they were at the order
REVA = os.environ.get('PLACARD_REVA', os.path.join(INPUTS, 'reva'))
MAIN_PCB = os.environ.get('PCB', os.path.join(REVA, 'kicad', 'placard.kicad_pcb'))
CART_PCB = os.environ.get('CART_PCB', os.path.join(REVA, 'kicad', 'cartridge_32k', 'cartridge_32k.kicad_pcb'))
BRINGUP = os.path.join(REVA, 'docs', 'hardware', 'BRINGUP.md')
# the RAM maker's IBIS model; not in the repository (vendor file), see the README
SRAM_IBIS = os.environ.get('SRAM_IBIS', os.path.join(INPUTS, 'as7c256c_256Cp5.ibs'))
