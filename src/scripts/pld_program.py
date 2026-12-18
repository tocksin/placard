#!/usr/bin/env python3
"""Program one Placard PLD (or the cartridge EEPROM) with minipro.

Runs on the Raspberry Pi that the XGecu programmer is plugged into
(docs/hardware/PLD_PROGRAMMER.md).  Python 3 standard library only.

    pld_program.py --list                 the chips and their JED files
    pld_program.py --check-jeds           every JED file matches its source?
    pld_program.py --check                is the programmer there?
    pld_program.py U15                    program and verify main board U15
    pld_program.py cart:U1                the cartridge's loader PLD
    pld_program.py U13 --rev b            the rev B equations
    pld_program.py U15 --test 2clk        a test build from src/pld/test_2clk
    pld_program.py U15 --verify-only      compare a chip, write nothing
    pld_program.py cart:U2 --rom rom_32k.bin    the cartridge EEPROM

A PLD's JED file is taken from src/pld/jed in this repository (rev B
files from its rev_b subfolder), under the name of its .pld source, for
example ATF22V10_SYNC.jed.  Before anything is written the JED file is
checked against the .pld source: the Name and Revision in its header
must match, and its fuse checksum must be right.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
PLD_DIR = os.path.join(REPO, "src", "pld")
JED_DIR = os.path.join(PLD_DIR, "jed")

# chip -> (.pld source, what it is).  Chips that share a source are
# programmed from the same JED file.
PLDS = {
    "U1": ("ATF22V10_STATE.pld", "State machine"),
    "U2": ("ATF22V10_BRANCH.pld", "Branch decode"),
    "U3": ("ATF22V10_PC_COUNTER8.pld", "Program counter, low byte"),
    "U4": ("ATF22V10_PC_COUNTER8.pld", "Program counter, high byte"),
    "U5": ("ALU_SHR.pld", "ALU, low nibble"),
    "U6": ("ALU_SHR.pld", "ALU, high nibble"),
    "U7": ("ATF22V10_QUAD_MUX.pld", "Address mux, bits 1:0 and 9:8"),
    "U8": ("ATF22V10_QUAD_MUX.pld", "Address mux, bits 3:2 and 11:10"),
    "U9": ("ATF22V10_QUAD_MUX.pld", "Address mux, bits 5:4 and 13:12"),
    "U10": ("ATF22V10_QUAD_MUX.pld", "Address mux, bits 7:6 and 15:14"),
    "U11": ("ATF22V10_MEM_CTRL.pld", "Memory control"),
    "U12": ("ATF22V10_IO_DECODE.pld", "I/O decode"),
    "U13": ("ATF22V10_HCOUNT.pld", "Video H counter"),
    "U14": ("ATF22V10_VCOUNT.pld", "Video V counter"),
    "U15": ("ATF22V10_SYNC.pld", "Video sync"),
    "U16": ("ATF22V10_COLORDECODER.pld", "Color decoder"),
    "U17": ("ATF22V10_IR.pld", "Instruction register"),
    "U35": ("ATF22V10_AUDIO.pld", "Audio and mode slots"),
    "U38": ("ATF22V10_PORT.pld", "Shared port"),
    "U42": ("ATF22V10_PS2.pld", "PS/2 receiver"),
    "CART:U1": ("ATF22V10_CART.pld", "Cartridge loader"),
    "MEMCARD:U1": ("ATF22V10_MEMCARD_HI.pld", "Memory card, page high"),
    "MEMCARD:U2": ("ATF22V10_MEMCARD_LO.pld", "Memory card, page low"),
    "WIFI:U1": ("ATF22V10_WIFI.pld", "WiFi card SPI port"),
}
EEPROM = "CART:U2"
EEPROM_DEVICE = "AT28C256"
EEPROM_SIZE = 32768

# minipro's name for the ATF22V10C, by the fuse count (QF) of the JED
# file: 5892 has the 64 user signature fuses, 5828 does not.
DEVICE_BY_QF = {5892: "ATF22V10C(UES)", 5828: "ATF22V10C"}


class Stop(Exception):
    pass


def die(msg):
    raise Stop(msg)


def pld_header(path):
    """Name and Revision from a .pld header."""
    out = {}
    with open(path, encoding="latin-1") as f:
        for line in f:
            m = re.match(r"\s*(Name|Revision)\s+(.*?)\s*;", line, re.I)
            if m:
                out[m.group(1).lower()] = m.group(2)
            if len(out) == 2:
                break
    return out


def source_for(chip, rev):
    """Path of the chip's .pld, the rev B one when asked for and present."""
    name = PLDS[chip][0]
    if rev == "b" and not chip.count(":"):
        p = os.path.join(PLD_DIR, "rev_b", name)
        if os.path.exists(p):
            return p, True
    return os.path.join(PLD_DIR, name), False


def read_jed(path):
    """Header fields, QF, the declared and the computed fuse checksum."""
    with open(path, "rb") as f:
        raw = f.read().decode("latin-1")
    stx = raw.find("\x02")
    etx = raw.find("\x03")
    if stx < 0 or etx < stx:
        die(f"{path} is not a JEDEC file (no STX/ETX marks)")
    head = {}
    for line in raw[stx:].splitlines()[:20]:
        m = re.match(r"\s*(Name|Revision|Device)\s+(\S+)", line, re.I)
        if m:
            head.setdefault(m.group(1).lower(), m.group(2))
    body = raw[stx + 1:etx]
    fields = body.split("*")[1:]          # [0] is the header text
    qf = None
    default = 0
    declared = None
    rows = []
    for fld in fields:
        fld = fld.strip()
        if fld.startswith("QF"):
            qf = int(fld[2:])
        elif fld.startswith("F") and fld[1:].strip() in ("0", "1"):
            default = int(fld[1:])
        elif fld.startswith("L"):
            m = re.match(r"L(\d+)\s+([01\s]+)$", fld)
            if not m:
                die(f"{path}: bad fuse row '{fld[:20]}'")
            rows.append((int(m.group(1)), re.sub(r"\s", "", m.group(2))))
        elif fld.startswith("C") and re.fullmatch(r"C[0-9A-Fa-f]{4}", fld):
            declared = int(fld[1:], 16)
    if qf is None:
        die(f"{path}: no QF (fuse count) field")
    fuses = [default] * qf
    for addr, bits in rows:
        if addr + len(bits) > qf:
            die(f"{path}: fuse row at {addr} runs past QF{qf}")
        for i, b in enumerate(bits):
            fuses[addr + i] = int(b)
    total = 0
    for i in range(0, qf, 8):
        byte = 0
        for j, b in enumerate(fuses[i:i + 8]):
            byte |= b << j
        total += byte
    return head, qf, declared, total & 0xFFFF


def check_jed(jed, src):
    """Stop unless the JED file is good and was made from this source.
    Returns (source header, fuse count, fuse checksum)."""
    want = pld_header(src)
    head, qf, declared, computed = read_jed(jed)
    if declared is None:
        die(f"{jed} has no fuse checksum (C field)")
    if declared != computed:
        die(f"{jed}: fuse checksum is wrong: file says {declared:04X}, "
            f"fuses add up to {computed:04X}")
    if "name" not in head or "revision" not in head:
        die(f"{jed}: the header has no Name/Revision lines, so it can't be "
            "matched to the source")
    if head["name"].strip('"').lower() != want.get("name", "").lower():
        die(f"{jed} is for '{head['name']}', the source "
            f"{os.path.basename(src)} is '{want.get('name')}'")
    if not same_rev(head["revision"], want.get("revision", "")):
        die(f"{jed} is revision {head['revision']}, the source is revision "
            f"{want.get('revision')}; compile the current source again")
    if qf not in DEVICE_BY_QF:
        die(f"{jed}: QF{qf} is not an ATF22V10C fuse count (expected 5892 "
            "or 5828); was it compiled for g22v10?")
    return want, qf, computed


def do_check_jeds(jed_dir):
    """Every .pld has a JED file made from its current revision?"""
    bad = 0
    pairs = []
    for sub in ("", "rev_b"):
        d = os.path.join(PLD_DIR, sub)
        for name in sorted(os.listdir(d)):
            if name.lower().endswith(".pld"):
                pairs.append((os.path.join(d, name),
                              os.path.join(jed_dir, sub, os.path.splitext(name)[0] + ".jed")))
    for src, jed in pairs:
        rel = os.path.relpath(jed, jed_dir)
        try:
            if not os.path.exists(jed):
                die(f"no JED file for {os.path.relpath(src, REPO)}")
            want, qf, csum = check_jed(jed, src)
            print(f"ok    {rel:<34} {want.get('name'):<14} rev {want.get('revision'):<3} "
                  f"QF{qf} checksum {csum:04X}")
        except Stop as e:
            bad += 1
            print(f"STALE {rel:<34} {e}")
    print(f"{len(pairs) - bad} of {len(pairs)} JED files match their sources")
    return bad


def same_rev(a, b):
    def norm(s):
        s = s.strip().strip('"')
        return str(int(s)) if s.isdigit() else s.lower()
    return norm(a) == norm(b)


def run(cmd, dry):
    print("$ " + " ".join(f'"{c}"' if "(" in c else c for c in cmd), flush=True)
    if dry:
        return
    r = subprocess.run(cmd)
    if r.returncode != 0:
        die(f"minipro failed (exit code {r.returncode}); nothing after this "
            "step was done")


def need_minipro(dry):
    if not dry and not shutil.which("minipro"):
        die("minipro is not installed (docs/hardware/PLD_PROGRAMMER.md)")


def do_list(jed_dir):
    print(f"{'Chip':<11} {'Rev':<4} {'JED file':<30} What")
    for chip, (name, what) in PLDS.items():
        rev = pld_header(os.path.join(PLD_DIR, name)).get("revision", "?")
        jed = os.path.splitext(name)[0] + ".jed"
        there = "" if os.path.exists(os.path.join(jed_dir, jed)) else " (no JED yet)"
        print(f"{chip.lower() if ':' in chip else chip:<11} {rev:<4} {jed:<30} {what}{there}")
        pb = os.path.join(PLD_DIR, "rev_b", name)
        if ":" not in chip and os.path.exists(pb):
            rb = pld_header(pb).get("revision", "?")
            there = "" if os.path.exists(os.path.join(jed_dir, "rev_b", jed)) else " (no JED yet)"
            print(f"{'  --rev b':<11} {rb:<4} {'rev_b/' + jed:<30} {what}, rev B{there}")
    print(f"{EEPROM.lower():<11} {'':<4} {'--rom FILE (32768 bytes)':<30} Cartridge EEPROM, {EEPROM_DEVICE}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("chip", nargs="?", help="U15, cart:U1, memcard:U2, wifi:U1, cart:U2 ...")
    ap.add_argument("--rev", choices=["a", "b"], default="a", help="board revision (default a)")
    ap.add_argument("--jed-dir", default=JED_DIR, help="JED folder (default src/pld/jed)")
    ap.add_argument("--jed", help="use this JED file instead of the one in the JED folder")
    ap.add_argument("--test", metavar="NAME",
                    help="a test build: source in src/pld/test_NAME, JED in its jed subfolder (e.g. --test 2clk)")
    ap.add_argument("--rom", help="ROM image for cart:U2")
    ap.add_argument("--verify-only", action="store_true", help="compare the chip, write nothing")
    ap.add_argument("--dry-run", action="store_true", help="do the checks and print the commands only")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--check-jeds", action="store_true",
                    help="check every JED file in the JED folder against its source")
    ap.add_argument("--check", action="store_true", help="show which programmer is plugged in")
    a = ap.parse_args()

    if a.list:
        do_list(a.jed_dir)
        return
    if a.check_jeds:
        sys.exit(1 if do_check_jeds(a.jed_dir) else 0)
    if a.check:
        need_minipro(False)
        sys.exit(subprocess.run(["minipro", "--version"]).returncode)
    if not a.chip:
        ap.error("name a chip, or use --list")
    chip = a.chip.upper()

    if chip == EEPROM:
        if not a.rom:
            die("cart:U2 needs --rom FILE")
        size = os.path.getsize(a.rom)
        if size != EEPROM_SIZE:
            die(f"{a.rom} is {size} bytes, the {EEPROM_DEVICE} holds {EEPROM_SIZE}")
        need_minipro(a.dry_run)
        print(f"cartridge U2 ({EEPROM_DEVICE}) from {a.rom}")
        if not a.verify_only:
            # -u: turn the chip's software write protection off first
            run(["minipro", "-p", EEPROM_DEVICE, "-u", "-w", a.rom], a.dry_run)
        run(["minipro", "-p", EEPROM_DEVICE, "-m", a.rom], a.dry_run)
        print("DONE: cartridge U2 " + ("verified" if a.verify_only else "programmed and verified"))
        return

    if chip not in PLDS:
        die(f"'{a.chip}' is not a programmable chip; see --list")
    src, is_b = source_for(chip, a.rev)
    base = os.path.splitext(os.path.basename(src))[0] + ".jed"
    jed = a.jed or os.path.join(a.jed_dir, "rev_b" if is_b else "", base)
    if a.test:
        # a test build keeps the release file names in its own folder
        tdir = os.path.join(PLD_DIR, "test_" + a.test)
        src, is_b = os.path.join(tdir, os.path.basename(src)), False
        if not os.path.exists(src):
            die(f"test build '{a.test}' has no {os.path.basename(src)} in {os.path.relpath(tdir, REPO)}")
        jed = a.jed or os.path.join(tdir, "jed", base)
        print(f"TEST BUILD {a.test}: not a release file")
    if not os.path.exists(jed):
        die(f"no JED file at {jed}; compile {os.path.relpath(src, REPO)} "
            "in WinCUPL and put the .jed there")

    label = chip.lower() if ":" in chip else chip
    print(f"{label}: {PLDS[chip][1]}" + (" (rev B)" if is_b else ""))
    want, qf, computed = check_jed(jed, src)
    print(f"  source {os.path.relpath(src, REPO)}: Name {want.get('name')}, Revision {want.get('revision')}")
    print(f"  JED    {jed}: QF{qf}, checksum {computed:04X}, matches the source")
    device = DEVICE_BY_QF[qf]

    need_minipro(a.dry_run)
    if not a.verify_only:
        run(["minipro", "-p", device, "-w", jed], a.dry_run)   # erases, writes, verifies
    run(["minipro", "-p", device, "-m", jed], a.dry_run)       # reads back and compares again
    print(f"DONE: {label} {'verified' if a.verify_only else 'programmed and verified'}: "
          f"{want.get('name')} revision {want.get('revision')}, checksum {computed:04X}.  "
          f"Label the chip {label} r{want.get('revision')}.")


if __name__ == "__main__":
    try:
        main()
    except Stop as e:
        print("STOP: " + str(e), file=sys.stderr)
        sys.exit(1)
