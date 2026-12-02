# JED files

Date: 2026-12-02

One ready-to-program JEDEC file for every PLD in the Placard.  Each is
WinCUPL's output for the `.pld` source of the same name in
[`src/pld`](..) (rev B sources in `src/pld/rev_b`, their JED files in
[`rev_b`](rev_b)).  To program a chip, load its file into the
programmer's software as it is.  Nothing has to be compiled, and
WinCUPL is not needed.

Every chip is an **ATF22V10C** (ATF22V10C-7PX, DIP-24).  The files have
5892 fuses, which includes the chip's 64 user signature fuses, so where
the programmer's device list offers both, pick the entry with the
signature: `ATF22V10C(UES)` in minipro and in XGecu's lists.

| Chip | File |
|---|---|
| U1 State | `ATF22V10_STATE.jed` |
| U2 Branch | `ATF22V10_BRANCH.jed` |
| U3, U4 Program counter | `ATF22V10_PC_COUNTER8.jed` |
| U5, U6 ALU | `ALU_SHR.jed` |
| U7, U8, U9, U10 Address mux | `ATF22V10_QUAD_MUX.jed` |
| U11 Memory control | `ATF22V10_MEM_CTRL.jed` |
| U12 I/O decode | `ATF22V10_IO_DECODE.jed` |
| U13 H counter | `ATF22V10_HCOUNT.jed` |
| U14 V counter | `ATF22V10_VCOUNT.jed` |
| U15 Sync | `ATF22V10_SYNC.jed` |
| U16 Color decoder | `ATF22V10_COLORDECODER.jed` |
| U17 Instruction register | `ATF22V10_IR.jed` |
| U35 Audio slot | `ATF22V10_AUDIO.jed` |
| U38 Shared port | `ATF22V10_PORT.jed` |
| U42 PS/2 receiver | `ATF22V10_PS2.jed` |
| ROM cartridge U1 loader | `ATF22V10_CART.jed` |
| Memory card U1, U2 | `ATF22V10_MEMCARD_HI.jed`, `ATF22V10_MEMCARD_LO.jed` |
| WiFi card U1 | `ATF22V10_WIFI.jed` |

A rev A board (the board as ordered) uses the files in this folder for
all its chips.  A rev B board uses the files in `rev_b` for U13, U15,
U16, U17 and U35 and the files here for the rest.

The chips are in [CHIPS.md](../../../docs/architecture/CHIPS.md), the
build order in [BRINGUP.md](../../../docs/hardware/BRINGUP.md), and one
way to program them from the command line in
[PLD_PROGRAMMER.md](../../../docs/hardware/PLD_PROGRAMMER.md).

## Keeping them current

A JED file must be compiled again whenever its `.pld` changes.  Each
file's header carries the source's `Name` and `Revision`, and

```
python3 src/scripts/pld_program.py --check-jeds
```

compares every file with its source (name, revision, fuse checksum and
fuse count) and lists any that are stale or missing.

To compile one, with WinCUPL's command-line compiler (CUPL 5.0a):

```
cupl -j -l -x -f -u C:\Wincupl\Shared\cupl.dl FILE.PLD
```

run on a copy of the source with a short (8.3) file name, with
`LIBCUPL` set to `C:\Wincupl\Shared`.  CUPL names its output after the
`Name` field in the source (`VGA_SYNC.jed`), so rename it to the
source's file name (`ATF22V10_SYNC.jed`) and copy it here unchanged.
`.gitattributes` keeps git from touching the files' line endings, which
their checksums cover.
