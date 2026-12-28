/* Hands: keys and mouse for an Amiga that has neither.
 *
 *   Hands WATCH              waits in the background and answers the notices that stop a list: "Quit" for WHDLoad (its first
 *                            button, Left Amiga + V; the last one writes a core dump to disk), "Cancel" for a
 *                            System Request (the last one, Left Amiga + B). Ends with Ctrl-C.
 *                            With RAM:verpantalla there it first keeps a picture of it in RAM:notice.ppm.
 *   Hands DO "script"        plays a script:  Hands FILE name  reads it from a file (lines; # comment)
 *        w<n>     wait n/50 seconds             m<x>,<y>  glide the pointer to x,y of the front screen
 *        c  cc    click, double click           k<hex>[,<hex qualifier>]  one raw key
 *        "text"   type it (\" for a quote)       r         Return
 *
 *   Hands TALK file          opens a 320x256 screen of the Amiga's own chips with a Shell on it, plays the script there
 *                            and closes everything (the script must end the Shell with endcli).
 *
 * Everything goes through input.device, as if somebody pressed it. It cannot reach a program that owns the machine. */
#include <exec/types.h>
#include <exec/memory.h>
#include <dos/dos.h>
#include <dos/dostags.h>
#include <devices/input.h>
#include <devices/inputevent.h>
#include <devices/keymap.h>
#include <intuition/intuitionbase.h>
#include <intuition/screens.h>
#include <graphics/modeid.h>
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/intuition.h>
#include <proto/keymap.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

struct IntuitionBase *IntuitionBase;
struct Library *KeymapBase;
static struct MsgPort *port;
static struct IOStdReq *io;

static void event(UBYTE class, UWORD code, UWORD qual, WORD x, WORD y)
{
    struct InputEvent e; memset(&e, 0, sizeof e);
    e.ie_Class = class; e.ie_Code = code; e.ie_Qualifier = qual; e.ie_X = x; e.ie_Y = y;
    io->io_Command = IND_WRITEEVENT; io->io_Flags = 0; io->io_Length = sizeof e; io->io_Data = &e;
    DoIO((struct IORequest *)io);
}
static void key(UWORD code, UWORD qual) { event(IECLASS_RAWKEY, code, qual, 0, 0); Delay(2); event(IECLASS_RAWKEY, code | IECODE_UP_PREFIX, qual, 0, 0); }

static void place(WORD x, WORD y)
{
    struct IEPointerPixel p; struct InputEvent e; memset(&e, 0, sizeof e);
    p.iepp_Screen = IntuitionBase->FirstScreen; p.iepp_Position.X = x; p.iepp_Position.Y = y;
    e.ie_Class = IECLASS_NEWPOINTERPOS; e.ie_SubClass = IESUBCLASS_PIXEL; e.ie_EventAddress = (APTR)&p;
    io->io_Command = IND_WRITEEVENT; io->io_Flags = 0; io->io_Length = sizeof e; io->io_Data = &e;
    DoIO((struct IORequest *)io);
}
static void glide(WORD x, WORD y)
{
    struct Screen *s = IntuitionBase->FirstScreen; long x0 = s->MouseX, y0 = s->MouseY, i, n = 40;
    for (i = 1; i <= n; i++) {                       /* slow, fast, slow */
        long t = i * 1000 / n, e = t * t / 1000 * (3000 - 2 * t) / 1000;
        place(x0 + (x - x0) * e / 1000, y0 + (y - y0) * e / 1000); Delay(1);
    }
}
static void click(void) { event(IECLASS_RAWMOUSE, IECODE_LBUTTON, IEQUALIFIER_RELATIVEMOUSE | IEQUALIFIER_LEFTBUTTON, 0, 0); Delay(4); event(IECLASS_RAWMOUSE, IECODE_LBUTTON | IECODE_UP_PREFIX, IEQUALIFIER_RELATIVEMOUSE, 0, 0); }

static void type(char c)
{
    UBYTE b[8]; LONG n = MapANSI((STRPTR)&c, 1, (STRPTR)b, 4, 0), i;
    for (i = 0; i < n; i++) key(b[i * 2], b[i * 2 + 1]);
    Delay(2);
}

static int stop(void) { return (SetSignal(0, 0) & SIGBREAKF_CTRL_C) != 0; }

static void play(char *p)
{
    long x, y;
    while (*p && !stop()) {
        if (*p == '#') return;
        if (isspace((unsigned char)*p)) { p++; continue; }
        if (*p == '"') { for (p++; *p && *p != '"' && !stop(); p++) { if (*p == '\\' && p[1]) p++; type(*p); } if (*p) p++; continue; }
        if (*p == 'w') { Delay(strtol(p + 1, &p, 10)); continue; }
        if (*p == 'r') { key(0x44, 0); p++; continue; }
        if (*p == 'c') { click(); p++; Delay(3); continue; }
        if (*p == 'm') { x = strtol(p + 1, &p, 10); y = *p == ',' ? strtol(p + 1, &p, 10) : 0; glide(x, y); continue; }
        if (*p == 'k') { x = strtol(p + 1, &p, 16); y = *p == ',' ? strtol(p + 1, &p, 16) : 0; key(x, y); continue; }
        printf("Hands: what is '%c'?\n", *p); return;
    }
}

static int notice(char *title)
{
    struct Screen *s; struct Window *w; int found = 0; ULONG l = LockIBase(0);
    for (s = IntuitionBase->FirstScreen; s && !found; s = s->NextScreen)
        for (w = s->FirstWindow; w && !found; w = w->NextWindow)
            if (w->Title && (!strncmp((char *)w->Title, "WHDLoad", 7) || !strcmp((char *)w->Title, "System Request"))) {
                strncpy(title, (char *)w->Title, 79); found = 1;
            }
    UnlockIBase(l);
    return found;
}
static void watch(void)
{
    char title[80] = {0}, line[128]; int seen = 0; BPTR f, in, out; struct MsgPort *me;
    Forbid();
    if (FindPort((STRPTR)"HANDS")) { Permit(); return; }
    if ((me = CreateMsgPort())) { me->mp_Node.ln_Name = "HANDS"; AddPort(me); }
    Permit();
    if (!me) return;
    in = Open((STRPTR)"NIL:", MODE_OLDFILE); out = Open((STRPTR)"NIL:", MODE_NEWFILE);
    while (!stop()) {
        Delay(25);
        if (!notice(title)) { seen = 0; continue; }
        if (++seen < 6) continue;                    /* on screen for 3 s: nobody is going to answer it */
        SystemTags((STRPTR)"RAM:verpantalla WB RAM:notice.ppm", SYS_Input, in, SYS_Output, out, NP_StackSize, 40000, TAG_DONE);
        sprintf(line, "NOTICE closed: %s\n", title);
        if ((f = Open((STRPTR)"RAM:Attract.log", MODE_READWRITE))) { Seek(f, 0, OFFSET_END); Write(f, line, strlen(line)); Close(f); }
        key(strncmp(title, "WHDLoad", 7) ? 0x35 : 0x34, IEQUALIFIER_LCOMMAND); seen = 0; Delay(50);
    }
    if (in) Close(in);
    if (out) Close(out);
    Forbid(); RemPort(me); Permit(); DeleteMsgPort(me);
}

static int play_file(char *name)
{
    static char line[512]; BPTR f = Open((STRPTR)name, MODE_OLDFILE);
    if (!f) return 10;
    while (!stop() && FGets(f, (STRPTR)line, sizeof line - 1)) play(line);
    Close(f);
    return 0;
}

static int talk(char *name)
{
    static const ULONG colours[] = { 8L << 16,                       /* the blue, white, black and orange of 1985 */
        0x00000000, 0x33333333, 0x99999999,  0xffffffff, 0xffffffff, 0xffffffff,  0x00000000, 0x00000000, 0x11111111,
        0xffffffff, 0x88888888, 0x00000000,  0x55555555, 0xddddddff, 0xffffffff,  0xffffffff, 0xeeeeeeee, 0x44444444,
        0xffffffff, 0x55555555, 0x77777777,  0x66666666, 0xffffffff, 0x77777777,  0 };
    static const UWORD pens[] = { 0, 1, 1, 2, 1, 3, 1, 0, 2, 1, 2, 1, (UWORD)~0 };
    int i, rc; struct Screen *s = OpenScreenTags(0, SA_DisplayID, PAL_MONITOR_ID | LORES_KEY, SA_Width, 320, SA_Height, 256, SA_Depth, 3,
        SA_Title, (ULONG)"AMIGA 4000", SA_PubName, (ULONG)"KUBOSHOW", SA_Colors32, (ULONG)colours, SA_Pens, (ULONG)pens, SA_ShowTitle, FALSE, TAG_DONE);
    if (!s) return 20;
    PubScreenStatus(s, 0);
    SystemTags((STRPTR)"NewShell \"CON:8/8/304/240//BACKDROP/NOBORDER/NOCLOSE/SCREENKUBOSHOW\"", TAG_DONE);
    Delay(50);
    rc = play_file(name);
    for (i = 0; i < 40 && !CloseScreen(s); i++) Delay(25);           /* the Shell needs a moment to leave */
    return i < 40 ? rc : 20;
}

int main(void)
{
    LONG arg[4] = {0}; struct RDArgs *rd; int rc = 20;
    if (!(rd = ReadArgs((STRPTR)"WATCH/S,DO/K,FILE/K,TALK/K", arg, 0))) { PrintFault(IoErr(), (STRPTR)"Hands"); return 10; }
    IntuitionBase = (struct IntuitionBase *)OpenLibrary((STRPTR)"intuition.library", 39);
    KeymapBase = OpenLibrary((STRPTR)"keymap.library", 37);
    if (IntuitionBase && KeymapBase && (port = CreateMsgPort()) && (io = (struct IOStdReq *)CreateIORequest(port, sizeof *io))
        && !OpenDevice((STRPTR)"input.device", 0, (struct IORequest *)io, 0)) {
        rc = 0;
        if (arg[0]) watch();
        else if (arg[1]) play((char *)arg[1]);
        else if (arg[2]) rc = play_file((char *)arg[2]);
        else if (arg[3]) rc = talk((char *)arg[3]);
        CloseDevice((struct IORequest *)io);
    }
    if (io) DeleteIORequest((struct IORequest *)io);
    if (port) DeleteMsgPort(port);
    if (KeymapBase) CloseLibrary(KeymapBase);
    if (IntuitionBase) CloseLibrary((struct Library *)IntuitionBase);
    FreeArgs(rd);
    return rc;
}
