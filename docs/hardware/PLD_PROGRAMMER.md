# PLD programmer on a Raspberry Pi

Date: 2026-12-04

A Raspberry Pi 3 with an XGecu programmer plugged into it programs the
Placard's ATF22V10C PLDs and the cartridge EEPROM from the command line,
with the open-source [minipro](https://gitlab.com/DavidGriffith/minipro)
program.  The Pi has no screen or keyboard: the laptop reaches it over
SSH, so Claude (working through the laptop) can program a chip when
asked, and the only hands-on part is swapping the chip in the socket.

**Status:** in use.  The Pi, minipro 0.7.4 and an XGecu T48 (firmware
00.1.03) programmed and verified the first chip, U15 Sync, on
2026-12-04.  The EEPROM path has not been tried yet.

## What it needs

| Item | Note |
|---|---|
| Raspberry Pi 3 (B or B+) | With a 5 V 2.5 A supply; the programmer is powered from the Pi's USB port |
| microSD card, 8 GB or more | |
| XGecu programmer | **TL866II Plus, T48 or T56.**  See below for the older TL866A / TL866CS |
| The laptop | Windows' own `ssh` reaches the Pi |

The JED files are in the repository, in
[`src/pld/jed`](../../src/pld/jed/README.md), compiled from the current
sources.  Nothing has to be compiled to program a chip.

**Which programmer.**  minipro 0.7.4 lists the ATF22V10C for the
TL866II Plus, T48 and T56 (`Available on: TL866II, T48, T56`), and the
T76 has its own entry.  Its list for the older TL866A / TL866CS has the
Lattice GAL22V10 but **no ATF22V10C**, so those two can't program the
Placard's PLDs with minipro.  The AT28C256 EEPROM is in every list.

**Why the laptop is in the middle.**  Claude Code asks for 4 GB of
memory and the Pi 3 has 1 GB, so Claude does not run on the Pi itself.
The laptop has Remote Control, so it runs the programming command on
the Pi over SSH.

## Setup, hands-on part

1. **SSH key on the laptop** (once).  In PowerShell, if
   `%USERPROFILE%\.ssh\id_ed25519.pub` does not exist yet:

   ```
   ssh-keygen -t ed25519
   ```

   Press Enter at each question (no passphrase, so a command can log in
   by itself).
2. **Flash the card.**  In Raspberry Pi Imager choose the Raspberry
   Pi 3, then *Raspberry Pi OS (other)* > *Raspberry Pi OS Lite
   (64-bit)*, then the card.  In the settings it offers before writing:
   - hostname `placard-pi`
   - user name `pi` and a password
   - the WiFi name and password, and the WiFi country
   - time zone America/New_York
   - under Services: SSH on, *public-key authentication only*, and
     paste the one line of `id_ed25519.pub`
3. **Boot it.**  Card into the Pi, power on, wait about two minutes for
   the first boot.
4. **Plug the programmer** into one of the Pi's USB ports.
5. **Check from the laptop:**

   ```
   ssh pi@placard-pi.local hostname
   ```

   Answer `yes` to the question about the host key the first time.  It
   should print `placard-pi`.  If the name is not found, look up the
   Pi's address in the router's device list and use
   `ssh pi@192.168.x.x hostname`.

From here on everything is a command over SSH, which Claude can run.

## Setup, on the Pi

Run once, over SSH (`ssh pi@placard-pi.local`):

```
sudo apt-get update
sudo apt-get install -y build-essential pkg-config git libusb-1.0-0-dev zlib1g-dev
git clone https://gitlab.com/DavidGriffith/minipro.git
cd minipro
make
sudo make install
sudo cp udev/*.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
sudo udevadm trigger
sudo usermod -a -G plugdev pi
cd ~
git clone https://github.com/tocksin/placard.git
```

The build takes a few minutes on a Pi 3.  The udev rule lets the `pi`
user reach the programmer without `sudo`; the group change counts from
the next login, so log out and in again.  Then, with the programmer
plugged in:

```
minipro --version
minipro -L ATF22V10C
python3 ~/placard/src/scripts/pld_program.py --list
```

`minipro --version` names the programmer it found (`No programmer
found.` means the cable, the udev rule or the login).  `minipro -L
ATF22V10C` must list `ATF22V10C` and `ATF22V10C(UES)`.  If minipro says
the programmer's firmware is out of date, it still works; leave the
firmware alone unless a chip fails.

On a T48 minipro 0.7.4 also prints `Warning: T48 support is not yet
complete!` every time.  The ATF22V10C writes and verifies all the same,
and did so with firmware 00.1.03 where minipro expected 01.1.39.

## Programming a chip

`src/scripts/pld_program.py` runs on the Pi.  It knows which `.pld`
source each chip is made from, checks the JED file against that source,
and runs minipro: erase and write (minipro verifies as it writes), then
a second, separate read-back and compare.

| Step | Where | What |
|---|---|---|
| 1 | Pi | `cd ~/placard && git pull`, for the current JED files and sources |
| 2 | Bench | Blank chip into the ZIF socket, in the position the programmer's own drawing shows for a 24-pin chip, lever down |
| 3 | Pi | `python3 ~/placard/src/scripts/pld_program.py U15` |
| 4 | Bench | On `DONE`, take the chip out and label it as the last line says (`U15 r12`) |

Before it writes, the script stops if:

- there is no JED file for the chip,
- the `Name` in the JED header is not the source's `Name` (wrong file),
- the `Revision` in the JED header is not the source's `Revision` (the
  JED is stale and has to be compiled again, see
  [`src/pld/jed`](../../src/pld/jed/README.md)),
- the fuse checksum in the file does not match its fuses,
- the fuse count is not an ATF22V10C's.  WinCUPL's `g22v10` output has
  5892 fuses and is written as minipro's `ATF22V10C(UES)`; a 5828-fuse
  file (no user signature) is written as `ATF22V10C`.

If minipro reports an error the script stops there and says so; a chip
is only good after the `DONE` line.

### The chips

`pld_program.py --list` prints this table with each source's current
revision.  The JED files are in `src/pld/jed`.

| Chip | Command | JED file (from the `.pld` of the same name) |
|---|---|---|
| U1 State | `pld_program.py U1` | `ATF22V10_STATE.jed` |
| U2 Branch | `pld_program.py U2` | `ATF22V10_BRANCH.jed` |
| U3, U4 Program counter | `pld_program.py U3`, `U4` | `ATF22V10_PC_COUNTER8.jed` |
| U5, U6 ALU | `pld_program.py U5`, `U6` | `ALU_SHR.jed` |
| U7-U10 Address mux | `pld_program.py U7` ... `U10` | `ATF22V10_QUAD_MUX.jed` |
| U11 Memory control | `pld_program.py U11` | `ATF22V10_MEM_CTRL.jed` |
| U12 I/O decode | `pld_program.py U12` | `ATF22V10_IO_DECODE.jed` |
| U13 H counter | `pld_program.py U13` | `ATF22V10_HCOUNT.jed` |
| U14 V counter | `pld_program.py U14` | `ATF22V10_VCOUNT.jed` |
| U15 Sync | `pld_program.py U15` | `ATF22V10_SYNC.jed` |
| U16 Color decoder | `pld_program.py U16` | `ATF22V10_COLORDECODER.jed` |
| U17 Instruction register | `pld_program.py U17` | `ATF22V10_IR.jed` |
| U35 Audio slot | `pld_program.py U35` | `ATF22V10_AUDIO.jed` |
| U38 Shared port | `pld_program.py U38` | `ATF22V10_PORT.jed` |
| U42 PS/2 receiver | `pld_program.py U42` | `ATF22V10_PS2.jed` |
| Cartridge U1 loader | `pld_program.py cart:U1` | `ATF22V10_CART.jed` |
| Memory card U1, U2 | `pld_program.py memcard:U1`, `memcard:U2` | `ATF22V10_MEMCARD_HI.jed`, `ATF22V10_MEMCARD_LO.jed` |
| WiFi card U1 | `pld_program.py wifi:U1` | `ATF22V10_WIFI.jed` |
| Cartridge U2 EEPROM | `pld_program.py cart:U2 --rom FILE.bin` | a 32,768-byte ROM image, AT28C256 |

Rev B has its own equations for U13, U15, U16, U17 and U35
(`src/pld/rev_b/`).  Add `--rev b` for those; the JED file is then
taken from `src/pld/jed/rev_b/`.  The boards on order are rev A, so
the default is rev A.

Other options: `--verify-only` compares a chip and writes nothing,
`--dry-run` does the checks and prints the minipro commands without
running them, `--jed FILE` uses a JED file from somewhere else,
`--check` shows the programmer, `--check-jeds` checks every JED file
in the repository against its source.

### The cartridge EEPROM

```
scp rom_32k.bin pi@placard-pi.local:
ssh pi@placard-pi.local python3 placard/src/scripts/pld_program.py cart:U2 --rom rom_32k.bin
```

The image must be exactly 32,768 bytes (`src/hdl/rom_32k.bin`, or the
bring-up ROM `bringup.bin` from `src/scripts/gen_bringup.py`).  The
script writes it with `minipro -p AT28C256 -u -w` (`-u` turns the
chip's software write protection off first) and verifies it with
`-m`.

### By hand

The commands the script ends up running, for use without it:

```
minipro -p "ATF22V10C(UES)" -w src/pld/jed/ATF22V10_SYNC.jed
minipro -p "ATF22V10C(UES)" -m src/pld/jed/ATF22V10_SYNC.jed
minipro -p AT28C256 -u -w rom_32k.bin
minipro -p AT28C256 -m rom_32k.bin
```

The quotes keep the shell from reading the parentheses.

## With the bring-up plan

[BRINGUP.md](BRINGUP.md) programs each chip in the step that fits it,
just before it goes in.  That fits this setup: at each "Program first"
line, ask for that chip, put a blank one in the socket, and label it
from the `DONE` line.
