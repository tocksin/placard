# Pre-order checks

Tests that look for board faults before a board is ordered. They need the
layout, the compiled PLD files and the datasheets, and no physical board.
They were written on 2027-01-01 to answer one question: which of the faults
found on the rev A board could have been caught before the order? The
results are in [docs/timing/PREORDER_TESTS.md](../../../docs/timing/PREORDER_TESTS.md).

Every part figure the checks use is in `parts.py`, each with the datasheet it
was read from. None is from memory. Datasheets and vendor models are not in
this repository.

## What you need

- Python 3 with `numpy`, `scipy` and `matplotlib`
- `ngspice` (version 42 was used) for the waveform simulations
- `ghdl` (version 4.1 was used, run with `--std=08`) for the timing simulation
- For the signal-shape scan only: Alliance Memory's IBIS model of the
  AS7C256C, saved as `inputs/as7c256c_256Cp5.ibs` (or point `SRAM_IBIS` at it)

## Getting the inputs

```
./get_inputs.sh
```

This takes everything from this repository's own history and commits
nothing:

| Folder | What | From |
|---|---|---|
| `inputs/reva/` | boards, bring-up guide, PLD sources, emulator | the `rev-A` tag |
| `jed_reva/` | compiled PLD files exactly as ordered | commit 4025608 |
| `jed_fix/` | memory control r11 and Sync r14 (the clock-gating fix) | commit 9982031 |
| `jed_2clk/` | the two-clock video read test files (`src/pld/test_2clk2`) | commit 9982031 |
| `jed_whatif/` | simulation-only copies made by `jedmod.py` | generated |
| `prog/cputest.txt` | the test program image | `mkprog.py` from `prog/cputest.asm` |

The files in `jed_whatif/` have never been through WinCUPL. Never program a
chip from them.

To run the checks on another board, set `PCB` and `CART_PCB` to its
`.kicad_pcb` files, or `PLACARD_REVA` to another checkout (see `cfg.py`).
The chip roles, PLD file of each socket and part figures are in `parts.py`
and `nets.py` and must match that board.

## The checks

Run them from this folder.

| Check | Command | Rule it applies |
|---|---|---|
| Compiled PLD file against its source | `python3 eqcheck.py jed_reva/X.jed inputs/reva/src/pld/X.pld` | The fuse map must give the same equations as the source. |
| Two drivers on one net | `python3 nets.py` | No net may have two outputs that are never disabled. |
| PLD model against a second reading | `python3 pldref.py file.jed vectors.txt` and `vhdl/tb/tb_atf22v10c.vhd` | The VHDL 22V10 model and the Python reading of the fuse map must agree. |
| Clock limits, clock read as a level, load per output, first step at each receiver, logic levels, supply and fuse | `python3 static_checks.py` | Each against the datasheet figure in `parts.py`. |
| Power path | `python3 powerpath.py BOARD NET:PADA:PADB ...` | Resistance of the copper between two pads, solved on a grid. |
| Footprint source audit | `python3 fpaudit.py BOARD` | Every connector-type footprint must name the drawing it was made from. Exit code 1 if one does not. |
| Footprints against the library | `python3 fpdiff.py BOARD LIB.pretty` | Pads of each footprint on the board against the library's. |
| Which-way-fits | `python3 flipcheck.py BOARD [REF ...]` | A hole pattern that maps onto itself turned end for end or on the other face. |
| Fab file compare | `python3 fabdiff.py OLD.kicad_pcb NEW.kicad_pcb` | Count of text and shapes per layer, before and after a change. |
| Floating inputs per build step | `python3 floatcheck.py` | At each bring-up step every input needs a fitted driver or pull resistor. |
| Clock waveform | `python3 sim_clock.py [--fitted U13,U14,...]` | The clock net in SPICE from the real tracks: crossings per edge and pulse widths at every pin. |
| Clock buffer mod | `python3 clockmod.py --nres 4,2,1 [--tables]` | The hand-built ACT245 buffer on the rev A tracks. |
| Signal shapes | `python3 sim_nets.py --all --corner typ` | Every driven net in SPICE with its driver's datasheet output. |

## The timing simulation

Every chip is a VHDL model (`vhdl/`) with its datasheet minimum and maximum
delays. `gen_top.py` writes the top level from the layout: wire delays and
ledge waits from the signal-shape scan, clock arrival at each pin from the
clock simulation. `run_sim.py` builds and runs one simulation and summarizes
its log.

Before the first run, make the tables it reads:

```
for c in weak typ strong; do python3 sim_nets.py --all --corner $c; done   # out_nets/scan_cart_*.json
python3 clocksim.py                                                        # out_clock/clocktab_cart_*.json
python3 clockmod.py --nres 2 --tables                                      # buffered clock: buf2 and buf2n
```

Add `--nocart` to all three for stage 1 (the main board alone).

Then:

```
python3 run_sim.py NAME --stage 2 --mode nom --prog prog/cputest.txt --run-us 12 --vcd
python3 simlog.py out_vhdl/NAME        # violations and smallest margins
python3 cpucmp.py out_vhdl/NAME        # registers and memory writes against the emulator
```

One run of 40 microseconds of board time takes about 10 seconds.

**Modes.** `ideal` is the pre-order method of `docs/timing/TIMING.md`:
datasheet maximum delays, ideal edges, an ideal clock. `nom` uses mid-range
delays (assumed, see `parts.py`), switches at 1.5 V and leaves out clock
pulses shorter than 1.5 ns. `range` uses the full minimum to maximum range
and the 0.8 and 2.0 V thresholds; a signal is unknown between its earliest
and latest possible change.

**Builds.** `--jed U11=jed_fix/U11_MEM_CTRL_r11.jed` puts another file in
a socket. `sweep.py` and `pathsweep.py` know the builds by name: `asord`,
`fix`, `2clk`, `fixrw` and `2clkrw` (with the what-if), `2clkb` (two-clock
files on the buffered clock) and `2clkbn` (the same with the clock taken as
clean).

**Line-ups.** `--phase 0..7` sets where the 8-clock video group starts
against the program. Faults depend on which clock of an instruction the video
read lands on, so every sweep runs all eight.

**Slack at the real clock.** In `range` mode a run at 25.175 MHz derails as
soon as one path fails. `pathsweep.py` instead runs two slower clocks
(`--stretch 40` and `60`) where nothing fails, and `paths.py` carries each
margin back to the real period. `pathreport.py` prints the table.

```
python3 sweep.py                       # pass or fail against the emulator, every build and line-up
python3 pathsweep.py --stage 2         # margin of every kind of path
python3 pathreport.py out_vhdl/pathsweep.json
```

A run passes only if it follows the emulator and logs no late data. The
models let a late register catch its data, so a run can follow the emulator
and still be wrong on a real board.

## Limits

- Typical delays are assumptions: the middle of each chip's range and 0.75
  of the RAM's maxima. Results in `nom` mode carry about 4 ns either way.
- The oscillator and the ACT245 have no vendor model. Their outputs are
  bracketed weak, typical and strong from datasheet DC points (`spice.py`).
- Socket, via and connector capacitance, lead inductance and copper
  thickness are assumed values, each marked ASSUMED where it is set.
- After the first violation in a run, later figures in that run are less
  reliable.
- The CPU, memory, cartridge and video read are simulated. PS/2, audio,
  ports and expansion cards are not.

## Files

| File | What it does |
|---|---|
| `cfg.py` | where the inputs are |
| `brd.py`, `netgeom.py` | read a `.kicad_pcb`: nets, pads, tracks, per-net copper trees |
| `nets.py`, `system.py` | the netlist with a role for every chip pin; main board plus cartridge |
| `parts.py` | datasheet figures and their source documents |
| `jed.py`, `cupl.py`, `eqcheck.py`, `pldref.py`, `jedmod.py` | 22V10 fuse files and CUPL sources |
| `static_checks.py`, `powerpath.py`, `fpaudit.py`, `fpdiff.py`, `flipcheck.py`, `fabdiff.py`, `floatcheck.py` | the checks that need no simulator |
| `ibis.py`, `spice.py`, `sim_clock.py`, `clocksim.py`, `clockmod.py`, `sim_nets.py`, `plotstyle.py` | waveform simulation in ngspice |
| `gen_top.py`, `run_sim.py`, `vhdl/` | the whole-board timing simulation |
| `simlog.py`, `slack.py`, `paths.py`, `vcd.py`, `trace.py`, `cpustate.py`, `cputrace.py`, `cpucmp.py` | reading a run |
| `sweep.py`, `pathsweep.py`, `pathreport.py` | many runs at once |
| `mkprog.py`, `prog/cputest.asm` | the 60-instruction test program |
| `get_inputs.sh` | fetch the inputs from git |
