/* Probe <mode> [seconds]: a stand-in program to test the runner without risk to anything.
 * SELF   ends by itself after <seconds>
 * CLICK  waits for the left mouse button, multitasking on; gives up after <seconds> (20) with return code 5
 * FORBID waits for the left mouse button with multitasking off (the software click cannot arrive)
 * HANG   never ends, ignores the mouse
 * CRASH  executes an illegal instruction
 * GURU   calls exec Alert() with a dead-end code */
#include <proto/exec.h>
#include <proto/dos.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#define PRA (*(volatile unsigned char *)0xbfe001)
int main(int argc, char **argv)
{
    const char *m = argc > 1 ? argv[1] : "SELF"; long s = argc > 2 ? atol(argv[2]) : 3;
    if (!strcmp(m, "SELF")) Delay(s * 50);
    else if (!strcmp(m, "CLICK")) {
        long i, n = (argc > 2 ? s : 20) * 50;
        for (i = 0; i < n && (PRA & 0x40); i++) Delay(1);
        if (i == n) return 5;
    }
    else if (!strcmp(m, "FORBID")) { Forbid(); while (PRA & 0x40) ; Permit(); }
    else if (!strcmp(m, "HANG")) for (;;) ;
    else if (!strcmp(m, "CRASH")) asm volatile("illegal");
    else if (!strcmp(m, "GURU")) Alert(0x80000000UL | 0x35000000UL);
    return 0;
}
