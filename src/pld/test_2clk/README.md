# Two-clock video read test (rev A board)

Date: 2026-12-18

Test builds, not a release.  They find out whether the picture flicker
on the first rev A board comes from video reads that are too slow.

| Chip | File | Change |
|---|---|---|
| U15 Sync | `ATF22V10_SYNC.pld` (14T) | PIXEL_ENABLE is high for two clocks per read (H2:H0 = 111 and 000) |
| U2 Branch | `ATF22V10_BRANCH.pld` (15T) | the pixel buffer loads at the end of the second clock only |

Program both or neither.  Expected side effect: the pixel buffer loads
one clock late, so the first pixel of every byte is the previous byte's.
To go back, program U15 and U2 from `src/pld/jed`.
