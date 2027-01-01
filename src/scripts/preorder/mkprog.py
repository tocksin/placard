"""mkprog.py SRC.asm OUT.txt : assemble a test program into a cartridge image for run_sim.py.

Uses the project's own assembler (placard_sim.py, from the rev-A checkout).  The image is
32768 lines, one decimal byte per line, FF wherever the program has no byte.
"""
import sys, os
import cfg

sys.path.insert(0, os.path.join(cfg.REVA, 'src', 'scripts'))


def main():
    import placard_sim
    src, out = sys.argv[1], sys.argv[2]
    mem = placard_sim.assemble(open(src).read(), base_dir=os.path.join(cfg.REVA, 'src', 'scripts'))[0]
    img = [0xFF] * 32768
    for addr, byte in mem.items():
        img[addr & 0x7FFF] = byte
    open(out, 'w').write(''.join('%d\n' % b for b in img))
    print('%s: %d bytes of program, written to %s' % (os.path.basename(src), len(mem), out))


if __name__ == '__main__':
    main()
