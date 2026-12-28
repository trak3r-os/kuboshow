/* Drag: the thing only an Amiga does. Two screens of its own chips: in front a waterfall and a fire that move by
 * nothing but their colours; it slides down and up and shows the Boing ball bouncing on the screen behind.
 *
 *   Drag SECONDS/K/N,CYCLE/S
 *
 *   CYCLE   only the picture, no sliding
 *
 * Ends on Ctrl-C, a mouse click or after SECONDS. Nothing is read from or written to a disk. */
#include <exec/types.h>
#include <exec/memory.h>
#include <dos/dos.h>
#include <graphics/modeid.h>
#include <graphics/view.h>
#include <graphics/gfxbase.h>
#include <intuition/intuition.h>
#include <intuition/screens.h>
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/graphics.h>
#include <proto/intuition.h>
#include <stdio.h>
#include <string.h>

#include "art_ball.h"
#include "art_fall.h"

void __chkabort(void) {}            /* Ctrl-C is ours: the screens have to be closed */

struct IntuitionBase *IntuitionBase;
struct GfxBase *GfxBase;

#define W 320
#define HT 256
#define BOXH 106
#define BOXL 5
#define FLOORY 182                  /* the front screen hides what is under it: the room stays above */

static struct Screen *back, *front;
static struct Window *wback, *wfront;
static struct ScreenBuffer *sb[2];
static struct MsgPort *safeport;
static UWORD *nopointer;
static ULONG *ballimg;

static int ball_bit(int f, int p, int x, int y)
{
    if (x < 0 || y < 0 || x >= BALL_SIZE || y >= BALL_SIZE) return 0;
    return ball_data[((long)f * 2 + p) * BALL_SIZE * (BALL_SIZE / 8) + y * (BALL_SIZE / 8) + x / 8] >> (7 - (x & 7)) & 1;
}

static void make_ball(void)
{
    int f, x, y;
    for (f = 0; f < BALL_FRAMES; f++) {
        ULONG *p0 = ballimg + (long)f * 2 * BOXH * BOXL, *p1 = p0 + BOXH * BOXL;
        for (y = 0; y < BOXH; y++)
            for (x = 0; x < 128; x++) {
                int v = ball_bit(f, 0, x, y) | ball_bit(f, 1, x, y) << 1;
                if (!v && (ball_bit(0, 0, x - 16, y - 8) | ball_bit(0, 1, x - 16, y - 8))) v = 3;
                if (v & 1) p0[y * BOXL + x / 32] |= 1UL << (31 - (x & 31));
                if (v & 2) p1[y * BOXL + x / 32] |= 1UL << (31 - (x & 31));
            }
    }
}

static struct Screen *screen(int depth, const char *title)
{
    static ULONG black[1 + 32 * 3 + 1] = { 32L << 16 };
    ULONG ids[2] = { PAL_MONITOR_ID | LORES_KEY, LORES_KEY };
    struct Screen *s = 0;
    int i;
    for (i = 0; i < 2 && !s; i++)
        s = OpenScreenTags(0, SA_DisplayID, ids[i], SA_Width, W, SA_Height, HT, SA_Depth, depth, SA_Quiet, TRUE,
                           SA_ShowTitle, FALSE, SA_Type, CUSTOMSCREEN, SA_Colors32, (ULONG)black,
                           SA_Title, (ULONG)title, TAG_DONE);
    return s;
}

static struct Window *window(struct Screen *s)
{
    struct Window *w = OpenWindowTags(0, WA_CustomScreen, (ULONG)s, WA_Width, W, WA_Height, HT, WA_Backdrop, TRUE,
                                      WA_Borderless, TRUE, WA_Activate, TRUE, WA_RMBTrap, TRUE,
                                      WA_IDCMP, IDCMP_MOUSEBUTTONS, TAG_DONE);
    if (w && nopointer) SetPointer(w, nopointer, 1, 16, 0, 0);
    return w;
}

static int clicked(struct Window *w)
{
    struct IntuiMessage *m;
    int yes = 0;
    while ((m = (struct IntuiMessage *)GetMsg(w->UserPort))) {
        if (m->Class == IDCMP_MOUSEBUTTONS && m->Code == SELECTDOWN) yes = 1;
        ReplyMsg((struct Message *)m);
    }
    return yes;
}

/* the floor and the wall of the Boing demo: purple lines on grey */
static void grid(struct RastPort *rp)
{
    int i;
    SetAPen(rp, 1);
    for (i = 0; i <= 15; i++) { Move(rp, 40 + i * 16, 6); Draw(rp, 40 + i * 16, 150); }
    for (i = 0; i <= 9; i++) { Move(rp, 40, 6 + i * 16); Draw(rp, 280, 6 + i * 16); }
    for (i = 0; i <= 15; i++) { Move(rp, 40 + i * 16, 150); Draw(rp, 4 + i * 104 / 5, 186); }
    Move(rp, 31, 158); Draw(rp, 289, 158);
    Move(rp, 20, 169); Draw(rp, 300, 169);
    Move(rp, 4, 186); Draw(rp, 316, 186);
}

static void palette_back(void)
{
    static UWORD c[16];
    int g;
    for (g = 0; g < 4; g++) {
        c[g] = g == 1 ? 0xa1a : 0xaaa;
        c[4 + g] = 0xd01;
        c[8 + g] = 0xfff;
        c[12 + g] = g == 1 ? 0x505 : 0x666;
    }
    LoadRGB4(&back->ViewPort, c, 16);
}

static void cycle(ULONG frame)
{
    static UWORD c[32];
    static int last = -1;
    int i, wt = frame / 2, ft = frame / 3;
    if (last >= 0 && !(wt != last && !(frame & 1))) return;
    last = wt;
    for (i = 0; i < 8; i++) c[i] = fall_pal[i];
    for (i = 0; i < 16; i++) c[8 + i] = fall_pal[8 + ((i - wt) & 15)];
    for (i = 0; i < 8; i++) c[24 + i] = fall_pal[24 + ((i - ft) & 7)];
    LoadRGB4(&front->ViewPort, c, 32);
}

/* 0..256, slow - fast - slow */
static long ease(long t, long n)
{
    long x;
    if (t <= 0) return 0;
    if (t >= n) return 256;
    x = t * 256 / n;
    return x * x / 256 * (768 - 2 * x) / 256;
}

int main(void)
{
    LONG arg[2] = {0};
    struct RDArgs *rd;
    ULONG frame = 0, limit = 0;
    struct DateStamp d0, d1;
    int rc = 20, i, p, y, running = 1, b = 1, bx = 30 << 4, bdx = 24, bt = 0, spin = 0, bframe = 0, at = 0;
    ULONG shown_at = 0;
    int oy[2] = { -1, -1 }, ox[2] = { 0, 0 }, rowbytes = 40;

    if (!(rd = ReadArgs((STRPTR)"SECONDS/K/N,CYCLE/S", arg, 0))) { PrintFault(IoErr(), (STRPTR)"Drag"); return 10; }
    if (arg[0]) limit = *(LONG *)arg[0];
    IntuitionBase = (struct IntuitionBase *)OpenLibrary((STRPTR)"intuition.library", 39);
    GfxBase = (struct GfxBase *)OpenLibrary((STRPTR)"graphics.library", 39);
    if (!IntuitionBase || !GfxBase) goto out;
    nopointer = AllocMem(16, MEMF_CHIP | MEMF_CLEAR);
    if (!(ballimg = AllocVec((long)BALL_FRAMES * 2 * BOXH * BOXL * 4, MEMF_ANY | MEMF_CLEAR))) goto out;
    make_ball();

    if (!arg[1]) {
        if (!(back = screen(4, "Boing")) || !(wback = window(back))) goto out;
        if (!(safeport = CreateMsgPort())) goto out;
        for (i = 0; i < 2; i++) {
            if (!(sb[i] = AllocScreenBuffer(back, 0, i ? SB_COPY_BITMAP : SB_SCREEN_BITMAP))) goto out;
            sb[i]->sb_DBufInfo->dbi_SafeMessage.mn_ReplyPort = safeport;
        }
        for (i = 0; i < 2; i++) {
            struct RastPort rp;
            InitRastPort(&rp);
            rp.BitMap = sb[i]->sb_BitMap;
            SetRast(&rp, 0);
            grid(&rp);
        }
        WaitBlit();
        rowbytes = sb[0]->sb_BitMap->BytesPerRow;
        palette_back();
    }
    if (!(front = screen(5, "Waterfall")) || !(wfront = window(front))) goto out;
    {
        struct BitMap *bm = front->RastPort.BitMap;
        for (p = 0; p < 5; p++)
            for (y = 0; y < HT; y++)
                memcpy(bm->Planes[p] + (long)y * bm->BytesPerRow, fall_data + ((long)p * HT + y) * (W / 8), W / 8);
    }
    cycle(0);
    DateStamp(&d0);

    while (running) {
        if (back) {                                          /* the ball, into the hidden buffer */
            int x, h, by, s, byte, k, sn;
            struct BitMap *bm = sb[b]->sb_BitMap;
            bx += bdx;
            if (bx > (W - 134) << 4) { bx = (W - 134) << 4; bdx = -bdx; }
            if (bx < 4 << 4) { bx = 4 << 4; bdx = -bdx; }
            bt = (bt + 3) % 360;
            sn = bt < 180 ? bt : bt - 180;                   /* a parabola for each bounce */
            h = sn * (180 - sn) * 256 / 8100;
            by = FLOORY - BOXH - ((h * (FLOORY - BOXH - 8)) >> 8);
            x = bx >> 4; s = x & 31; byte = (x >> 5) << 2;
            if (byte > 40 - BOXL * 4) byte = 40 - BOXL * 4;
            if (++spin & 1) bframe = (bframe + (bdx > 0 ? 1 : BALL_FRAMES - 1)) % BALL_FRAMES;
            for (p = 0; p < 2; p++) {
                const ULONG *src = ballimg + ((long)bframe * 2 + p) * BOXH * BOXL;
                UBYTE *plane = (UBYTE *)bm->Planes[2 + p];
                UBYTE *dst;
                if (oy[b] >= 0)
                    for (y = 0; y < BOXH; y++) memset(plane + (long)(oy[b] + y) * rowbytes + ox[b], 0, BOXL * 4);
                dst = plane + (long)by * rowbytes + byte;
                for (y = 0; y < BOXH; y++, src += BOXL, dst += rowbytes) {
                    ULONG *d = (ULONG *)dst, carry = 0;
                    for (k = 0; k < BOXL; k++) {
                        ULONG v = src[k];
                        d[k] = s ? (v >> s) | carry : v;
                        carry = s ? v << (32 - s) : 0;
                    }
                }
            }
            oy[b] = by; ox[b] = byte;
            while (!ChangeScreenBuffer(back, sb[b])) WaitTOF();
        }

        cycle(frame);
        if (back) {                                          /* 5 s still, down, 4 s there, a peek, up */
            long t = frame % 900, to = 0;
            if (t >= 250 && t < 360) to = 192 * ease(t - 250, 110) / 256;
            else if (t >= 360 && t < 640) to = 192;
            else if (t >= 640 && t < 690) to = 192 - 110 * ease(t - 640, 50) / 256;
            else if (t >= 690 && t < 740) to = 82 + 122 * ease(t - 690, 50) / 256;
            else if (t >= 740 && t < 860) to = 204 - 204 * ease(t - 740, 120) / 256;
            if (to != at) { MoveScreen(front, 0, to - at); at = front->TopEdge; }
        }
        /* one picture each frame: MoveScreen may have waited for the beam already */
        do { if (GfxBase->VBCounter != shown_at) break; WaitTOF(); } while (1);
        shown_at = GfxBase->VBCounter;
        if (back) {
            while (!GetMsg(safeport)) WaitPort(safeport);
            b ^= 1;
        }
        frame++;
        DateStamp(&d1);
        if (clicked(wfront) || (wback && clicked(wback))) running = 0;
        if (SetSignal(0, SIGBREAKF_CTRL_C) & SIGBREAKF_CTRL_C) running = 0;
        if (limit && (ULONG)((d1.ds_Minute - d0.ds_Minute) * 3000 + (d1.ds_Tick - d0.ds_Tick)) >= limit * 50) running = 0;
    }
    DateStamp(&d1);
    rc = 0;
    {
        long ticks = (d1.ds_Minute - d0.ds_Minute) * 3000 + (d1.ds_Tick - d0.ds_Tick);
        printf("Drag: %lu frames, %ld fps x10\n", (unsigned long)frame, ticks ? (long)frame * 500 / ticks : 0);
    }
out:
    if (wfront) { ClearPointer(wfront); CloseWindow(wfront); }
    if (front) CloseScreen(front);
    if (back && sb[0]) {
        if (b == 0) { while (!ChangeScreenBuffer(back, sb[0])) WaitTOF(); while (!GetMsg(safeport)) WaitPort(safeport); }
    }
    if (wback) { ClearPointer(wback); CloseWindow(wback); }
    if (back) { for (i = 1; i >= 0; i--) if (sb[i]) FreeScreenBuffer(back, sb[i]); CloseScreen(back); }
    if (safeport) DeleteMsgPort(safeport);
    if (nopointer) FreeMem(nopointer, 16);
    if (ballimg) FreeVec(ballimg);
    if (GfxBase) CloseLibrary((struct Library *)GfxBase);
    if (IntuitionBase) CloseLibrary((struct Library *)IntuitionBase);
    FreeArgs(rd);
    return rc;
}
