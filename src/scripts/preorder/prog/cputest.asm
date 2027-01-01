; cputest.asm - short program for the timing simulation (stage 2).
; Every kind of bus cycle once or twice: immediate, register-source ALU ops, zero-page
; store and read, [x] and [y,x] store and read, map register write, branches taken and not
; taken, a jump to another page.  Ends in a tight loop at "done".
;
; Date: 2027-01-01

#include "placard.asm"

#addr 0x0000
    nop
    ld   0x5A, ac           ; immediate
    ld   ac, x              ; register source: AC -> bus -> ALU -> X     (X = 5A)
    add  0x31, ac           ; AC = 8B, carry 0
    ld   ac, y              ; Y = 8B
    sub  0x0C, ac           ; AC = 7F
    xor  0xFF, ac           ; AC = 80
    shr  ac                 ; AC = 40
    shl  ac                 ; AC = 80 (add ac, ac)
    shl  ac                 ; AC = 00, carry 1
    bcc  bad                ; not taken
    or   0x3C, ac           ; AC = 3C
    and  0x0F, ac           ; AC = 0C
    ld   ac, [0x30]         ; zero-page store  x0030 = 0C (RAM)
    ld   0x50, y            ; I/O window
    ld   0x00, x
    ld   0xFE, ac
    ld   ac, [y,x]          ; map register = FE: sections 1 to 7 read RAM, section 0 stays ROM
    ld   0x20, y
    ld   0x10, x
    ld   0xA5, ac
    ld   ac, [y,x]          ; x2010 = A5
    ld   0x5A, ac
    ld   0x11, x
    ld   ac, [y,x]          ; x2011 = 5A
    ld   0x10, x
    ld   [y,x], ac          ; AC = A5 (RAM read)
    ld   0x11, x
    add  [y,x], ac          ; AC = A5 + 5A = FF
    bne  t1                 ; taken
bad:
    bra  bad
t1:
    add  0x01, ac           ; AC = 00, carry 1
    beq  t2                 ; taken
    bra  bad
t2:
    bcs  t3                 ; taken
    bra  bad
t3:
    ld   0x77, ac
    ld   0x40, x
    ld   ac, [x]            ; x0040 = 77 (RAM; reads of page 0 still come from ROM)
    ld   0x20, y
    ld   0x12, x
    ld   0x99, [y,x]        ; immediate store x2012 = 99
    ld   [0x30], x          ; zero-page read into X: page 0 reads ROM, so X = the ROM byte at x0030
    ld   0x01, y
    jmp  page1

#addr 0x0100
page1:
    ld   0x20, y
    ld   0x12, x
    ld   [y,x], ac          ; AC = 99
    sub  0x19, ac           ; AC = 80
    ld   ac, x              ; X = 80
    ld   0xFF, ac           ; longest carry chains: every bit of the sum waits for the bit below
    add  0x01, ac           ; AC = 00, carry 1
    sub  0x01, ac           ; AC = FF, borrow
    add  0x01, ac           ; AC = 00, carry 1
    ld   0x7F, ac
    add  ac, ac             ; AC = FE (source AC)
    add  0x02, ac           ; AC = 00, carry 1
    ld   0x55, ac
    add  0xAB, ac           ; AC = 00, carry 1
    ld   0x01, ac
    sub  0x02, ac           ; AC = FF, borrow
    ld   0xC3, ac
done:
    bra  done
