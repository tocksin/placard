# Two-clock video read, aligned picture (rev A board)

Date: 2026-12-18

Test builds, not a release.  The first test (`../test_2clk`) showed that
two-clock video reads stop the picture flicker on the first rev A board,
but its pixel buffer loaded one clock late.  This set keeps the two-clock
read and puts the picture back in step.

| Chip | File | Change |
|---|---|---|
| U13 H counter | `ATF22V10_HCOUNT.pld` (08U) | the group advances on H2:H0 = 100, one clock earlier |
| U15 Sync | `ATF22V10_SYNC.pld` (14U) | PIXEL_ENABLE is high in 110 and 111 for every video read |
| U2 Branch | `ATF22V10_BRANCH.pld` (15T) | same file as in `../test_2clk`: the pixel buffer loads at the end of the second clock |

Program all three or none.  The CPU loses two clocks of every eight on
a shown line instead of one.  To go back, program U13, U15 and U2 from
`src/pld/jed`.
