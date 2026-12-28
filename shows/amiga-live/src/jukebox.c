/* Jukebox: Attract (../../amiga-attract) with a jukebox: phones choose what comes next.
 *
 *   Jukebox LIST/A,LOG/K,STATE/K,BAD/K,GRACE/K/N,DELAY/K/N,ONCE/S,WATCHDOG/S,ALERTREBOOT/S,NATIVO/K,HOOK/K,REMOTE/K,PORT/N
 *
 *   Jukebox RAM:jukebox.list REMOTE 192.0.2.10,198.51.100.10 8091
 *
 * With REMOTE, before each item it asks the server (remote.py) /amiga/pick; if the answer names an item of the list,
 * that one runs next and then the list goes on where it was (without repeating the one just chosen). It also tells the server what is running and for how
 * long. Both together never take more than 2 s, and without an answer the list continues as before. In a command of
 * the list, %R becomes "HOSTS PORT" (nothing without REMOTE).
 *
 * Everything else is Attract: the list format, the flags and the safety are told in attract.c. Stop it with
 * S:Attract.stop or T:Attract.stop, both mouse buttons between two items, or Ctrl-C.
 */
#include <exec/types.h>
#include <exec/execbase.h>
#include <exec/ports.h>
#include <exec/memory.h>
#include <exec/interrupts.h>
#include <hardware/intbits.h>
#include <dos/dos.h>
#include <dos/dostags.h>
#include <intuition/intuitionbase.h>
#include <intuition/screens.h>
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/intuition.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct IntuitionBase *IntuitionBase;

#define CIA_PRA  (*(volatile UBYTE *)0xbfe001)
#define CIA_DDRA (*(volatile UBYTE *)0xbfe201)
#define POTINP   (*(volatile UWORD *)0xdff016)

#define MAXITEMS 100
struct item { char name[48], screen[8], flags[32], dir[128], cmd[200]; long secs; };
static struct item items[MAXITEMS];
static int nitems;

static const char *logfile = "RAM:Attract.log", *statefile = "RAM:Attract.state", *badfile = "RAM:Attract.bad";
static const char *nativo = "C:Nativo", *hook;
static struct Interrupt irq;
static long grace = 20, watchdog;

/* shared with the interrupt server; times in frames (50 per second on PAL) */
static volatile long v_frames, v_clickat, v_stuckat, v_clicks, v_down;

static ULONG ticks(void)     /* 50 per second; wraps, so only ever subtract two of them */
{
    struct DateStamp d; DateStamp(&d);
    return (ULONG)d.ds_Days * 4320000UL + (ULONG)d.ds_Minute * 3000UL + (ULONG)d.ds_Tick;
}

static void say(const char *what, const char *name, long n)
{
    char line[256]; struct DateStamp d; BPTR f; long s;
    DateStamp(&d); s = d.ds_Tick / 50;
    sprintf(line, "%02ld:%02ld:%02ld %-6s %s (%ld)\n", (long)(d.ds_Minute / 60), (long)(d.ds_Minute % 60), s, what, name, n);
    if ((f = Open((STRPTR)logfile, MODE_READWRITE))) { Seek(f, 0, OFFSET_END); Write(f, line, strlen(line)); Close(f); }
}

static void put_file(const char *path, const char *text, int append)
{
    BPTR f = Open((STRPTR)path, append ? MODE_READWRITE : MODE_NEWFILE);
    if (!f) return;
    if (append) Seek(f, 0, OFFSET_END);
    Write(f, (APTR)text, strlen(text)); Close(f);
}

static int exists(const char *p) { BPTR l = Lock((STRPTR)p, ACCESS_READ); if (l) UnLock(l); return l != 0; }

#include "remote.h"

/* the item the phones want next, or -1 */
static int picked(void)
{
    char body[128], *p;
    int i;
    if (!remote_get("/amiga/pick?v=1", body, sizeof body, ticks() + PATIENCE) || strncmp(body, "ITEM ", 5)) return -1;
    p = body + 5; p[strcspn(p, "\r\n")] = 0;
    for (i = 0; i < nitems; i++) if (!strcmp(items[i].name, p)) return i;
    return -1;
}

static void tell(int idx)
{
    char name[160], path[260], body[32];
    url_encode(name, items[idx].name, sizeof name);
    sprintf(path, "/amiga/state?v=1&item=%s&secs=%ld", name, items[idx].secs);
    remote_get(path, body, sizeof body, ticks() + PATIENCE / 2);
}

static int buttons_both(void) { return !(CIA_PRA & 0x40) && !(POTINP & 0x0400); }

static int stop_asked(void)
{
    return exists("S:Attract.stop") || exists("T:Attract.stop") || buttons_both() || (SetSignal(0, 0) & SIGBREAKF_CTRL_C);
}

/* The fire button line of port 0 is an input pulled high: making it an output at 0 reads as "pressed". */
static void press(int down)
{
    Disable();
    if (down) { CIA_PRA &= ~0x40; CIA_DDRA |= 0x40; } else CIA_DDRA &= ~0x40;
    Enable();
}

/* Called every frame by exec, also while multitasking is forbidden. */
void vbl_c(void)
{
    long f = ++v_frames;
    if (v_down) { if (!--v_down) CIA_DDRA &= ~0x40; }
    else if (v_clickat && f >= v_clickat) {
        CIA_PRA &= ~0x40; CIA_DDRA |= 0x40;
        v_down = 15; v_clicks++; v_clickat = f + 200;
    }
    if (v_stuckat && f >= v_stuckat) {
        v_stuckat = 0;
        if (watchdog) ColdReboot();
    }
}
void vbl_stub(void);
asm(".globl _vbl_stub\n"
    "_vbl_stub: movem.l d2-d7/a2-a6,-(sp)\n"
    " jsr _vbl_c\n"
    " movem.l (sp)+,d2-d7/a2-a6\n"
    " moveq #0,d0\n"                  /* Z set: the rest of the server chain runs too */
    " rts\n");

static long screens(void)
{
    struct Screen *s; long n = 0; ULONG l = LockIBase(0);
    for (s = IntuitionBase->FirstScreen; s; s = s->NextScreen) n++;
    UnlockIBase(l);
    return n;
}

/* The blank screen that Nativo opened: remembered by address, because a demo that writes over memory that is not its
 * own can spoil the name Nativo looks for (Concrete did, once in 40 runs, and the wall stayed black). */
static struct Screen *front(void)
{
    struct Screen *s; ULONG l = LockIBase(0);
    s = IntuitionBase->FirstScreen;
    UnlockIBase(l);
    return s;
}

static void close_blank(struct Screen *blank, const char *name)
{
    struct Screen *s; int there = 0; ULONG l;
    if (!blank) return;
    l = LockIBase(0);
    for (s = IntuitionBase->FirstScreen; s; s = s->NextScreen)
        if (s == blank) there = !s->FirstWindow && s->Width == 320 && s->Height == 256 && s->RastPort.BitMap->Depth == 1;
    UnlockIBase(l);
    if (there) say("BLANK", name, CloseScreen(blank));
}

static long shell(const char *cmd)
{
    BPTR in = Open((STRPTR)"NIL:", MODE_OLDFILE), out = Open((STRPTR)"NIL:", MODE_NEWFILE);
    long rc = SystemTags((STRPTR)cmd, SYS_Input, in, SYS_Output, out, SYS_UserShell, TRUE, NP_StackSize, 200000, TAG_DONE);
    if (in) Close(in);
    if (out) Close(out);
    return rc;
}

static int load_list(const char *path)
{
    static char line[512]; BPTR f = Open((STRPTR)path, MODE_OLDFILE);
    if (!f) return 0;
    while (nitems < MAXITEMS && FGets(f, (STRPTR)line, sizeof line - 1)) {
        char *field[6], *p = line; int i; struct item *it = &items[nitems];
        line[strcspn(line, "\r\n")] = 0;
        if (!line[0] || line[0] == '#' || line[0] == ';') continue;
        for (i = 0; i < 6 && p; i++) { field[i] = p; p = i < 5 ? strchr(p, '|') : 0; if (p) *p++ = 0; }
        if (i < 6) continue;
        strncpy(it->name, field[0], 47); it->secs = atol(field[1]); strncpy(it->screen, field[2], 7);
        strncpy(it->flags, field[3], 31); strncpy(it->dir, field[4], 127); strncpy(it->cmd, field[5], 199);
        if (it->secs > 0 && it->cmd[0]) nitems++;
    }
    Close(f);
    return nitems;
}

static int is_bad(const char *name)
{
    char line[64]; int found = 0; BPTR f = Open((STRPTR)badfile, MODE_OLDFILE);
    if (!f) return 0;
    while (!found && FGets(f, (STRPTR)line, sizeof line - 1)) { line[strcspn(line, "\r\n")] = 0; found = !strcmp(line, name); }
    Close(f);
    return found;
}

/* Where to go on: an unfinished "RUN" in the state file means that item took the machine down. */
static int resume(void)
{
    char line[96], name[64]; BPTR f = Open((STRPTR)statefile, MODE_OLDFILE); int i = -1;
    if (!f) return 0;
    if (FGets(f, (STRPTR)line, sizeof line - 1)) {
        char *p = strchr(line, ' ');
        line[strcspn(line, "\r\n")] = 0;
        if (p) {
            i = atoi(p + 1); p = strchr(p + 1, ' ');
            if (p && !strncmp(line, "RUN ", 4)) {
                sprintf(name, "%s\n", p + 1); if (!is_bad(p + 1)) put_file(badfile, name, 1);
                say("CRASH", p + 1, i);
            }
            /* a state left by another list does not count, and a finished pass starts over */
            if (!p || i < 0 || i >= nitems || strcmp(items[i].name, p + 1)) i = -1;
            else if (i + 1 >= nitems && !strncmp(line, "OK ", 3)) i = -1;
        }
    }
    Close(f);
    return i + 1;
}

static int held;

/* returns 0 if the machine can no longer be trusted: three programs have left something open */
static int run(int idx)
{
    struct item *it = &items[idx]; char state[96], cmd[520], full[440]; BPTR dir, old; long before, start, rc, waited; ULONG began;
    struct Screen *blank = 0;

    if (!(dir = Lock((STRPTR)it->dir, ACCESS_READ))) { say("NODIR", it->name, idx); Delay(50); return 1; }
    sprintf(state, "RUN %d %s\n", idx, it->name); put_file(statefile, state, 0);
    say("START", it->name, it->secs);
    if (hook) { sprintf(cmd, "%s \"%s\"", hook, it->name); if ((rc = shell(cmd))) say("HOOK", it->name, rc); }
    before = screens();
    if (strcmp(it->screen, "OWN")) {
        sprintf(cmd, "%s %s", nativo, strcmp(it->screen, "OCS") ? "ABRE" : "OCS");
        shell(cmd);
        if (screens() > before) blank = front();
    }
    if (strstr(it->flags, "NOCACHE")) shell("C:CPU NOCACHE NOBURST");
    {
        char *r = strstr(it->cmd, "%R"), where[220] = "";
        if (remote_hosts[0]) sprintf(where, "%s %ld", remote_hosts, remote_port);
        if (r) sprintf(full, "%.*s%s%s", (int)(r - it->cmd), it->cmd, where, r + 2);
        else strcpy(full, it->cmd);
    }
    if (strstr(it->flags, "WHD")) sprintf(cmd, "%s TimeOut=%ld SplashDelay=0 ConfigDelay=0", full, it->secs * 50);
    else strcpy(cmd, full);

    v_frames = v_clicks = v_down = 0;
    v_clickat = strstr(it->flags, "CLICK") ? it->secs * 50 : 0;
    v_stuckat = (it->secs + grace) * 50;
    AddIntServer(INTB_VERTB, &irq);

    old = CurrentDir(dir);
    began = ticks();
    rc = shell(cmd);
    start = (ticks() - began) / 50;
    CurrentDir(old); UnLock(dir);

    RemIntServer(INTB_VERTB, &irq);
    if (v_clicks) say("CLICK", it->name, v_clicks);
    if (v_frames > (it->secs + grace) * 50) say("LATE", it->name, v_frames / 50);
    press(0);
    if (strstr(it->flags, "NOCACHE")) shell("C:CPU CACHE BURST");
    if (strcmp(it->screen, "OWN")) { sprintf(cmd, "%s CIERRA", nativo); shell(cmd); close_blank(blank, it->name); }
    say(rc ? "FAIL" : start < 3 ? "SHORT" : "END", it->name, start);
    if (rc) say("RC", it->name, rc);

    for (waited = 0; screens() > before && waited < grace; waited++) Delay(50);
    if (screens() > before) {               /* it left something open: not again, and the list goes on (twice at most) */
        say("HELD", it->name, screens() - before);
        sprintf(cmd, "%s\n", it->name); if (!is_bad(it->name)) put_file(badfile, cmd, 1);
        if (++held > 2) return 0;
    }
    sprintf(state, "OK %d %s\n", idx, it->name); put_file(statefile, state, 0);
    Delay(100);                         /* let the display and the disk settle */
    return 1;
}

int main(void)
{
    long arg[13] = {0}, delay = 15, i, first, ran, j, k, voted = -1;
    struct RDArgs *rd; struct MsgPort *port; UWORD *stub = 0; APTR oldalert = 0;

    if (!(rd = ReadArgs((STRPTR)"LIST/A,LOG/K,STATE/K,BAD/K,GRACE/K/N,DELAY/K/N,ONCE/S,WATCHDOG/S,ALERTREBOOT/S,NATIVO/K,HOOK/K,REMOTE/K,PORT/N", arg, 0))) {
        PrintFault(IoErr(), (STRPTR)"Jukebox"); return 10;
    }
    if (arg[1]) logfile = (char *)arg[1];
    if (arg[2]) statefile = (char *)arg[2];
    if (arg[3]) badfile = (char *)arg[3];
    if (arg[4]) grace = *(long *)arg[4];
    if (arg[5]) delay = *(long *)arg[5];
    watchdog = arg[7] != 0;
    if (arg[9]) nativo = (char *)arg[9];
    if (arg[10]) hook = (char *)arg[10];
    if (arg[11]) {
        strncpy(remote_hosts, (char *)arg[11], sizeof remote_hosts - 1);
        if (arg[12]) remote_port = *(long *)arg[12];
        if ((SocketBase = OpenLibrary((STRPTR)"bsdsocket.library", 4))) SetErrnoPtr(&neterr, sizeof neterr);
    }
    if (!(IntuitionBase = (struct IntuitionBase *)OpenLibrary((STRPTR)"intuition.library", 39))) return 20;

    /* only one runner */
    Forbid();
    if (FindPort((STRPTR)"ATTRACT")) { Permit(); puts("Attract is already running"); return 5; }
    if ((port = CreateMsgPort())) { port->mp_Node.ln_Name = "ATTRACT"; port->mp_Node.ln_Pri = 0; AddPort(port); }
    Permit();
    if (!port) return 20;

    irq.is_Node.ln_Type = NT_INTERRUPT; irq.is_Node.ln_Pri = 9; irq.is_Node.ln_Name = "Attract";
    irq.is_Code = (void (*)())vbl_stub;

    if (!load_list((char *)arg[0])) { puts("Jukebox: empty or missing list"); goto out; }
    say("BOOT", (char *)arg[0], nitems);
    first = resume();

    if (arg[8] && (stub = AllocMem(4, MEMF_PUBLIC))) {
        stub[0] = 0x4eee; stub[1] = 0xfd2a;             /* jmp -726(a6) = ColdReboot */
        CacheClearU();
        Forbid(); oldalert = SetFunction((struct Library *)SysBase, -108, (ULONG (*)())stub); CacheClearU(); Permit();
    }

    for (i = 0; i < delay; i++) { if (stop_asked()) goto done; Delay(50); }
    for (;;) {
        for (ran = 0, j = 0; j < nitems; j++) {
            i = (first + j) % nitems;
            if (arg[6] && first + j >= nitems) break;
            if (stop_asked()) goto done;
            if (SocketBase && (k = picked()) >= 0 && !is_bad(items[k].name)) {
                say("PICK", items[k].name, k);
                tell(k);
                ran++;
                if (!run(k)) goto done;
                voted = k;
                j--;                                    /* the list has not moved */
                continue;
            }
            if (i == voted) { voted = -1; continue; }   /* the phones have just seen it: not twice in a row */
            voted = -1;
            if (is_bad(items[i].name)) { say("SKIP", items[i].name, i); continue; }
            ran++;
            if (SocketBase) tell(i);
            if (!run(i)) goto done;
        }
        if (arg[6] || !ran) break;
        first = 0;
    }
done:
    say("STOP", "", 0);
    if (oldalert) { Forbid(); SetFunction((struct Library *)SysBase, -108, (ULONG (*)())oldalert); CacheClearU(); Permit(); FreeMem(stub, 4); }
out:
    Forbid(); RemPort(port); Permit(); DeleteMsgPort(port);
    if (SocketBase) CloseLibrary(SocketBase);
    CloseLibrary((struct Library *)IntuitionBase);
    FreeArgs(rd);
    return 0;
}
