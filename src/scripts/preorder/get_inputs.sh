#!/bin/sh
# get_inputs.sh : fetch everything the pre-order checks read, from this repository's history.
#
#   inputs/reva      the boards, bring-up guide, PLD sources and emulator at the rev-A tag
#   jed_reva/        compiled PLD files exactly as ordered (commit 4025608, PR #380)
#   jed_fix/         memory control r11 and Sync r14, the clock-gating fix (commit 9982031)
#   jed_2clk/        the two-clock video read test files (src/pld/test_2clk2, commit 9982031)
#   jed_whatif/      simulation-only copies made by jedmod.py; never program a chip from these
#   prog/cputest.txt the test program image
#
# Nothing here is committed (see .gitignore).  Vendor files are not fetched: put the RAM
# maker's IBIS model at inputs/as7c256c_256Cp5.ibs yourself (see README.md).
#
# Date: 2027-01-01
set -e
cd "$(dirname "$0")"
ROOT=$(git rev-parse --show-toplevel)
ORDERED=4025608
FIXED=9982031

mkdir -p inputs/reva jed_reva jed_fix jed_2clk jed_whatif
git -C "$ROOT" archive rev-A kicad/placard.kicad_pcb kicad/cartridge_32k docs/hardware/BRINGUP.md \
    src/scripts/placard_sim.py src/pld | tar -x -C inputs/reva

for f in $(git -C "$ROOT" ls-tree --name-only $ORDERED src/pld/jed/ | grep '\.jed$'); do
  git -C "$ROOT" show $ORDERED:$f > jed_reva/$(basename $f)
done
git -C "$ROOT" show $FIXED:src/pld/jed/ATF22V10_MEM_CTRL.jed        > jed_fix/U11_MEM_CTRL_r11.jed
git -C "$ROOT" show $FIXED:src/pld/jed/ATF22V10_SYNC.jed            > jed_fix/U15_SYNC_r14.jed
git -C "$ROOT" show $FIXED:src/pld/test_2clk2/jed/ATF22V10_HCOUNT.jed > jed_2clk/U13_HCOUNT_08U.jed
git -C "$ROOT" show $FIXED:src/pld/test_2clk2/jed/ATF22V10_SYNC.jed   > jed_2clk/U15_SYNC_14U.jed
git -C "$ROOT" show $FIXED:src/pld/test_2clk2/jed/ATF22V10_BRANCH.jed > jed_2clk/U2_BRANCH_15T.jed

# what-if: ALU_DONE (Branch PLD pin 18) no longer holds through a video read
NOTE="ALU_DONE no longer holds through a video read, so an ADD/SUB whose second clock was taken by the video waits a clock again"
python3 jedmod.py jed_reva/ATF22V10_BRANCH.jed jed_whatif/U2_BRANCH_whatif_rewait.jed     --pin 18 --drop "9=1,18=0" --note "$NOTE"
python3 jedmod.py jed_2clk/U2_BRANCH_15T.jed   jed_whatif/U2_BRANCH_15T_whatif_rewait.jed --pin 18 --drop "9=1,18=0" --note "$NOTE"

python3 mkprog.py prog/cputest.asm prog/cputest.txt
echo "inputs ready"
