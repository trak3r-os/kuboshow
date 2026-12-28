/* Wall: the big scroller of an Amiga demo, showing what people write on their phones.
 *
 *   Wall HOST,PORT/N,SECONDS/K/N,TYPE/S,GURU/S,OFFLINE/S,LOG/K
 *
 *   Wall 192.0.2.10 8091 SECONDS 60        HOST may be several addresses separated by commas
 *   Wall                                      no server: its own lines
 *
 *   TYPE    every message is typed letter by letter on a blue console instead of scrolled
 *   GURU    start with the fake Guru Meditation
 *   LOG     where the frame counts go at the end (default RAM:Wall.log)
 *
 * It ends on Ctrl-C, a mouse click, after SECONDS, or when the server says QUIT.
 *
 * The screen is its own: 320x256 PAL lores, 5 bitplanes, double buffered, AGA or ECS. A copper list of ours turns it
 * into two playfields: planes 0,2,4 hold the letters (face, outline with depth, rim of light), planes 1,3 the stars or
 * the Boing ball and the small text. The copper then gives every line its own colours (those are the copper bars in the
 * letters and the raster bars behind them) and shows the lines above the floor again upside down and darker.
 * Nothing is read from or written to a disk (LOG is in RAM:). */
#include <exec/types.h>
#include <exec/memory.h>
#include <exec/interrupts.h>
#include <hardware/intbits.h>
#include <dos/dos.h>
#include <graphics/gfxbase.h>
#include <graphics/copper.h>
#include <graphics/gfxmacros.h>
#include <graphics/modeid.h>
#include <graphics/text.h>
#include <graphics/view.h>
#include <intuition/intuition.h>
#include <intuition/screens.h>
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/graphics.h>
#include <proto/intuition.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "art_font.h"
#include "art_ball.h"
#include "net.h"

struct IntuitionBase *IntuitionBase;
struct GfxBase *GfxBase;

#define W 320
#define HT 256
#define ROWB 40                     /* bytes of a line */
#define TOPROW 16                   /* the letters live in these lines */
#define SCROLLH 212
#define FLOOR (TOPROW + SCROLLH)    /* from here on: the reflection */
#define MIRROR 204                  /* the line the reflection starts at, under the feet of the letters */
#define NCOL 80                     /* columns of 4 pixels across the screen */
#define COLH 256                    /* bytes of one layer of a cached column */
#define COLB (6 * COLH + 4)         /* a cached column: three layers as the left half of a byte, three as the right, and
                                     * the first and last line + 1 that have anything */
#define RING 4096
#define MSGMAX 100

/* ------------------------------------------------------------------ small things */
void __chkabort(void) {}            /* libnix must not leave on Ctrl-C by itself: the screen has to be closed first */

static const WORD sine[65] = {
    0, 6, 13, 19, 25, 31, 38, 44, 50, 56, 62, 68, 74, 80, 86, 92, 98, 104, 109, 115, 121, 126, 132, 137, 142, 147,
    152, 157, 162, 167, 172, 177, 181, 185, 190, 194, 198, 202, 206, 209, 213, 216, 220, 223, 226, 229, 231, 234,
    237, 239, 241, 243, 245, 247, 248, 250, 251, 252, 253, 254, 255, 255, 256, 256, 256 };

static int isin(int a)              /* a: 256 = a turn; result -256..256 */
{
    a &= 255;
    if (a < 64) return sine[a];
    if (a < 128) return sine[128 - a];
    if (a < 192) return -sine[a - 128];
    return -sine[256 - a];
}

static ULONG rnd_state = 0x1234567;
static UWORD rnd(void) { rnd_state = rnd_state * 1103515245 + 12345; return rnd_state >> 16; }

static UWORD mix(UWORD a, UWORD b, int t)          /* 12 bit colours, t 0..16 */
{
    int r = (a >> 8) & 15, g = (a >> 4) & 15, bl = a & 15;
    r += ((((b >> 8) & 15) - r) * t) >> 4;
    g += ((((b >> 4) & 15) - g) * t) >> 4;
    bl += (((b & 15) - bl) * t) >> 4;
    return (r << 8) | (g << 4) | bl;
}

/* ------------------------------------------------------------------ the screen */
static struct Screen *scr;
static struct Window *win;
static struct ScreenBuffer *sbuf[2];
static struct MsgPort *safeport;
static UWORD *nopointer;
static UBYTE *plane[2][5];
static int rowbytes, back = 1, safe_pending;
static struct TextFont *topaz;
static struct BitMap *tmpbm;
static struct RastPort tmprp;

static volatile ULONG vblanks;
static struct Interrupt vbl_irq;
void vbl_code(void);
asm(".globl _vbl_code\n_vbl_code: addq.l #1,(a1)\n moveq #0,d0\n rts\n");

/* The copper: for every line COPY registers in this order */
#define NREG 7
static const UWORD regs[NREG] = { 0x180, 0x184, 0x186, 0x18e, 0x192, 0x194, 0x196 };
/*                                 sky   outline face light  star  text/bright mid/shadow */
static UWORD *slot[HT][NREG], *modslot[HT - FLOOR][2], *cprbase;
static WORD normalmod;

static void copper_install(void)
{
    struct UCopList *u = AllocMem(sizeof *u, MEMF_PUBLIC | MEMF_CLEAR);
    int y, r;
    if (!u) return;
    UCopperListInit(u, HT * (NREG + 1) + 2 * (HT - FLOOR) + 16);
    CWait(u, 0, 0); CBump(u);
    CMove(u, (APTR)0xdff100, 0x5601); CBump(u);              /* five planes, two playfields */
    for (y = 0; y < HT; y++) {
        if (y) { CWait(u, y, 0); CBump(u); }
        for (r = 0; r < NREG; r++) { CMove(u, (APTR)(0xdff000 + regs[r]), 0); CBump(u); }
        if (y >= FLOOR - 1 && y < HT - 1) {
            CMove(u, (APTR)0xdff108, 0); CBump(u);
            CMove(u, (APTR)0xdff10a, 0); CBump(u);
        }
    }
    CWAIT(u, 10000, 255); CBump(u);
    Forbid(); scr->ViewPort.UCopIns = u; Permit();
    RethinkDisplay();
}

/* where our words ended up in the list the copper really runs */
static int copper_find(void)
{
    struct cprlist *cl;
    UWORD *p, *end, *q;
    int y, r, got_mod = 0;
    cprbase = 0;
    if (!GfxBase->ActiView || !(cl = GfxBase->ActiView->LOFCprList) || !(p = cl->start)) return 0;
    end = p + 2 * cl->MaxCount;
    for (q = p; q < end; q += 2) if (!got_mod && q[0] == 0x108) { normalmod = (WORD)q[1]; got_mod = 1; }
    for (q = p; q < end && !(q[0] == 0x100 && q[1] == 0x5601); q += 2) ;
    if (q >= end) return 0;
    q += 2;
    for (y = 0; y < HT; y++) {
        for (r = 0; r < NREG; r++) {
            while (q < end && q[0] != regs[r]) q += 2;
            if (q >= end) return 0;
            slot[y][r] = q + 1; q += 2;
        }
        if (y >= FLOOR - 1 && y < HT - 1) {
            for (r = 0; r < 2; r++) {
                while (q < end && q[0] != 0x108 + 2 * r) q += 2;
                if (q >= end) return 0;
                modslot[y - FLOOR + 1][r] = q + 1; q += 2;
            }
        }
    }
    cprbase = cl->start;
    return 1;
}

static UWORD linecol[HT][NREG];
static int floormode = 1;

static void copper_poke(void)
{
    int y, r;
    if (IntuitionBase->FirstScreen != scr) return;           /* another screen in front: its copper list, not ours */
    if (!cprbase || !GfxBase->ActiView->LOFCprList || GfxBase->ActiView->LOFCprList->start != cprbase ||
        slot[0][0][-1] != 0x180 || slot[HT - 1][NREG - 1][-1] != 0x196) {
        if (!copper_find()) return;
    }
    for (y = 0; y < HT; y++)
        for (r = 0; r < NREG; r++) *slot[y][r] = linecol[y][r];
    /* the floor: after line FLOOR-1 the picture runs backwards, two lines for one */
    for (y = FLOOR; y < HT; y++) {
        UWORD m = normalmod;
        /* the modulo written on a line is used when it ends: the one of line FLOOR-1 is in slot 0 */
        if (floormode && y < HT - 1) m = (UWORD)(normalmod - (y == FLOOR ? FLOOR - MIRROR : 3) * rowbytes);
        *modslot[y - FLOOR][0] = m; *modslot[y - FLOOR][1] = m;
    }
}

static int open_screen(void)
{
    static ULONG black[1 + 32 * 3 + 1] = { 32L << 16 };      /* all 32 colours black until the copper says */
    ULONG ids[2] = { PAL_MONITOR_ID | LORES_KEY, LORES_KEY };
    static struct TextAttr ta = { (STRPTR)"topaz.font", 8, 0, 0 };
    int i, p;
    for (i = 0; i < 2 && !scr; i++)
        scr = OpenScreenTags(0, SA_DisplayID, ids[i], SA_Width, W, SA_Height, HT, SA_Depth, 5, SA_Quiet, TRUE,
                             SA_ShowTitle, FALSE, SA_Type, CUSTOMSCREEN, SA_Draggable, FALSE, SA_Colors32, (ULONG)black,
                             SA_Title, (ULONG)"Amiga Wall", TAG_DONE);
    if (!scr) return 0;
    if (!(win = OpenWindowTags(0, WA_CustomScreen, (ULONG)scr, WA_Width, W, WA_Height, HT, WA_Backdrop, TRUE,
                               WA_Borderless, TRUE, WA_Activate, TRUE, WA_RMBTrap, TRUE, WA_IDCMP, IDCMP_MOUSEBUTTONS,
                               TAG_DONE))) return 0;
    if ((nopointer = AllocMem(16, MEMF_CHIP | MEMF_CLEAR))) SetPointer(win, nopointer, 1, 16, 0, 0);
    if (!(safeport = CreateMsgPort())) return 0;
    for (i = 0; i < 2; i++) {
        if (!(sbuf[i] = AllocScreenBuffer(scr, 0, i ? 0 : SB_SCREEN_BITMAP))) return 0;
        sbuf[i]->sb_DBufInfo->dbi_SafeMessage.mn_ReplyPort = safeport;
        rowbytes = sbuf[i]->sb_BitMap->BytesPerRow;
        for (p = 0; p < 5; p++) {
            plane[i][p] = (UBYTE *)sbuf[i]->sb_BitMap->Planes[p];
            memset(plane[i][p], 0, (long)rowbytes * HT);
        }
    }
    if (!(topaz = OpenFont(&ta))) return 0;
    if (!(tmpbm = AllocBitMap(W, 8, 1, BMF_CLEAR, 0))) return 0;
    InitRastPort(&tmprp);
    tmprp.BitMap = tmpbm;
    SetFont(&tmprp, topaz);
    SetAPen(&tmprp, 1);
    copper_install();
    return 1;
}

static void close_screen(void)
{
    int i;
    if (safe_pending) { while (!GetMsg(safeport)) WaitPort(safeport); safe_pending = 0; }
    if (scr && sbuf[0] && back == 0) {                       /* show the screen's own bitmap before letting go */
        while (!ChangeScreenBuffer(scr, sbuf[0])) WaitTOF();
        while (!GetMsg(safeport)) WaitPort(safeport);
    }
    if (win) { ClearPointer(win); CloseWindow(win); }
    if (scr) { for (i = 1; i >= 0; i--) if (sbuf[i]) FreeScreenBuffer(scr, sbuf[i]); CloseScreen(scr); }
    if (safeport) DeleteMsgPort(safeport);
    if (nopointer) FreeMem(nopointer, 16);
    if (tmpbm) { WaitBlit(); FreeBitMap(tmpbm); }
    if (topaz) CloseFont(topaz);
}

/* show what has been drawn and wait until the other buffer is free */
static void flip(void)
{
    static ULONG shown_at;
    while (!ChangeScreenBuffer(scr, sbuf[back])) WaitTOF();
    safe_pending = 1;
    /* one picture each frame and no more: not every system holds the "safe" message until the beam has passed */
    do WaitTOF(); while (vblanks == shown_at);
    shown_at = vblanks;
    while (!GetMsg(safeport)) WaitPort(safeport);
    safe_pending = 0;
    back ^= 1;
    copper_poke();
}

/* topaz text, n characters (at most 40) as 8 rows of bits */
static const UBYTE *text_bits(const char *s, int n, int *stride)
{
    SetAPen(&tmprp, 0); RectFill(&tmprp, 0, 0, W - 1, 7); SetAPen(&tmprp, 1);
    Move(&tmprp, 0, topaz->tf_Baseline);
    Text(&tmprp, (STRPTR)s, n > 40 ? 40 : n);
    WaitBlit();
    *stride = tmpbm->BytesPerRow;
    return (const UBYTE *)tmpbm->Planes[0];
}

/* ------------------------------------------------------------------ the letters */
static UBYTE *glyph_cache[256], glyph_cols[256];
static UBYTE blank_col[COLB];
static const UBYTE *ring[RING];

static int glyph_find(int code)
{
    int i;
    for (i = 0; i < FONT_N; i++) if (font_index[i].code == code) return i;
    return -1;
}

/* the columns of a letter, unpacked the first time it is used */
static const UBYTE *glyph(int code, int *cols)
{
    int i, c, p;
    const unsigned char *d;
    UBYTE *to;
    if (!glyph_cache[code]) {
        if ((i = glyph_find(code)) < 0) return 0;
        if (!(to = AllocVec((long)font_index[i].cols * COLB, MEMF_ANY | MEMF_CLEAR))) return 0;
        glyph_cache[code] = to;
        glyph_cols[code] = font_index[i].cols;
        d = font_data + font_index[i].at;
        for (c = 0; c < glyph_cols[code]; c++, to += COLB) {
            int y, top = COLH, bottom = 0;
            for (p = 0; p < 3; p++) {
                UBYTE *row = to + p * COLH + 44;             /* room above and below for the wave */
                while (d[0]) { memset(row, d[1], d[0]); row += d[0]; d += 2; }
                d++;
            }
            for (y = 0; y < 3 * COLH; y++) {
                UBYTE v = to[y];
                if (!v) continue;
                to[y] = v & 0xf0;
                to[3 * COLH + y] = v & 0x0f;
                if ((y & (COLH - 1)) < top) top = y & (COLH - 1);
                if ((y & (COLH - 1)) >= bottom) bottom = (y & (COLH - 1)) + 1;
            }
            to[6 * COLH] = top < bottom ? top : COLH - 1;
            to[6 * COLH + 1] = bottom;
        }
    }
    *cols = glyph_cols[code];
    return glyph_cache[code];
}

static void glyphs_free(void) { int i; for (i = 0; i < 256; i++) if (glyph_cache[i]) FreeVec(glyph_cache[i]); }

/* ISO-8859-1 to what the demo font has: capitals */
static int shout(int c)
{
    if (c >= 'a' && c <= 'z') return c - 32;
    if (c >= 0xe0 && c <= 0xfe && c != 0xf7) return c - 32;
    if (c == 0xff) return 'Y';
    return c;
}

/* ------------------------------------------------------------------ the message stream */
struct msg { long seq; char name[20], text[MSGMAX]; };

struct item { long start, end, seq; int theme, fresh; char label[44]; };
#define NITEMS 8
static struct item items[NITEMS];
static int nitems, cur_theme, old_theme, theme_fade = 32, flash, boing, label_dirty;
static long pos, filled, shown_seq, msgs_shown;
static char label[44], addr[44];

static void push_col(const UBYTE *c) { if (filled - pos < RING - 1) ring[filled++ & (RING - 1)] = c; }
static void push_space(int n) { while (n--) push_col(blank_col); }

static void push_text(const char *s)
{
    int cols, i, code, spaced = 0;
    const UBYTE *g;
    for (; *s; s++) {
        code = shout((UBYTE)*s);
        if (code == 0xdf) { push_text("SS"); continue; }
        g = code == ' ' ? 0 : glyph(code, &cols);
        if (!g) { if (!spaced) push_space(13); spaced = 1; continue; }
        spaced = 0;
        for (i = 0; i < cols; i++) push_col(g + (long)i * COLB);
    }
}

static void add_item(const char *text, const char *name, long seq, int fresh)
{
    struct item *it;
    if (nitems == NITEMS) { memmove(items, items + 1, sizeof items[0] * (NITEMS - 1)); nitems--; }
    it = &items[nitems++];
    memset(it, 0, sizeof *it);
    if (filled < pos + 24) push_space(pos + 24 - filled);
    it->start = filled;
    it->seq = seq; it->fresh = fresh;
    if (name && name[0]) sprintf(it->label, "%.6s %.16s", seq ? "FROM" : "", name);
    else strcpy(it->label, seq ? "NEW MESSAGE" : "AMIGA WALL");
    push_text(text);
    if (name && name[0]) { push_text("  - "); push_text(name); }
    push_space(8);
    push_text("  \x81  ");
    it->end = filled;
}

/* drop the letters from column "from" on, at once */
static void cut(long from)
{
    int i;
    if (from < pos) from = pos;
    if (from < filled) filled = from;
    for (i = 0; i < nitems; i++) if (items[i].end > filled) items[i].end = filled;
}

static void skip_seq(long seq)
{
    int i;
    for (i = 0; i < nitems; i++)
        if (items[i].seq == seq && items[i].end > pos) { cut(items[i].start > pos + NCOL ? items[i].start : pos); break; }
}

/* ------------------------------------------------------------------ messages from the server */
#define PENDING 4
static struct msg pending[PENDING], history[8];
static int npending, nhistory, hist_at, idle_at, idle_turn;
static ULONG me;                                             /* tells the server one run of the Wall from another */
static long last_seq, gen = -1, skip_no = -1, quit_no = -1, guru_no = -1;
static char boot[16];
static int style, want_quit, want_guru;                     /* style 0 wall, 1 typed, 2 one of each */
static int now_drop;

static const char *const idle_lines[] = {
    "WRITE TO ME FROM YOUR PHONE!", 0, "\xa1" "ESCR\xcd" "BEME DESDE TU M\xd3" "VIL!", "HELLO! I AM AN AMIGA 4000 \x80",
    "\xa1HOLA A TODOS! \x82", "GREETINGS FROM 1992 \x81", 0, "ONLY AMIGA MAKES IT POSSIBLE \x83",
    "SALUDOS A LOS DEMOSCENERS \x80" };
#define NIDLE (int)(sizeof idle_lines / sizeof idle_lines[0])

static void remember(const struct msg *m)
{
    int i;
    for (i = 0; i < nhistory; i++) if (history[i].seq == m->seq) return;
    if (nhistory == 8) { memmove(history, history + 1, sizeof history[0] * 7); nhistory--; }
    history[nhistory++] = *m;
}

static void forget(long seq)
{
    int i, j;
    for (i = j = 0; i < nhistory; i++) if (history[i].seq != seq) history[j++] = history[i];
    nhistory = j;
    for (i = j = 0; i < npending; i++) if (pending[i].seq != seq) pending[j++] = pending[i];
    npending = j;
}

static void copy(char *to, const char *from, int size) { strncpy(to, from, size - 1); to[size - 1] = 0; }

static void answer(char *p)
{
    struct msg m; int have = 0, now = 0, fresh_boot = 0;
    char *line, *v;
    long n;
    memset(&m, 0, sizeof m);
    for (line = p; line && *line; line = p) {
        if ((p = strchr(line, '\n'))) *p++ = 0;
        line[strcspn(line, "\r")] = 0;
        if (!(v = strchr(line, ' '))) v = line + strlen(line); else *v++ = 0;
        n = atol(v);
        if (!strcmp(line, "BOOT")) {
            if (strcmp(boot, v)) {                           /* a new server: its numbers start again */
                int i;
                copy(boot, v, sizeof boot); last_seq = 0; shown_seq = 0; npending = 0; fresh_boot = 1;
                for (i = 0; i < nhistory; i++) history[i].seq = -1 - i;
                for (i = 0; i < nitems; i++) if (items[i].seq > 0) items[i].seq = -100;
            }
        } else if (!strcmp(line, "GEN")) {
            if (!fresh_boot && gen >= 0 && n != gen) { npending = nhistory = 0; cut(pos); }
            gen = n;
        } else if (!strcmp(line, "SKIP")) {
            if (!fresh_boot && skip_no >= 0 && n != skip_no) { skip_seq(n); forget(n); }
            skip_no = n;
        } else if (!strcmp(line, "QUIT")) {
            if (!fresh_boot && quit_no >= 0 && n != quit_no) want_quit = 1;
            quit_no = n;
        } else if (!strcmp(line, "GURU")) {
            if (!fresh_boot && guru_no >= 0 && n != guru_no) want_guru = 1;
            guru_no = n;
        } else if (!strcmp(line, "STYLE")) style = !strcmp(v, "type") ? 1 : !strcmp(v, "mix") ? 2 : 0;
        else if (!strcmp(line, "ADDR")) { if (strcmp(addr, v)) { copy(addr, v, sizeof addr); label_dirty = 3; } }
        else if (!strcmp(line, "MSG")) {
            char *w = strchr(v, ' ');
            m.seq = n; now = w ? atoi(w + 1) : 0; have = 1;
        } else if (!strcmp(line, "NAME")) copy(m.name, v, sizeof m.name);
        else if (!strcmp(line, "TEXT")) copy(m.text, v, sizeof m.text);
    }
    if (have && m.seq != last_seq && m.text[0]) {
        if (now) {                                           /* the host wants it at once */
            memmove(pending + 1, pending, sizeof pending[0] * (PENDING - 1));
            pending[0] = m;
            if (npending < PENDING) npending++;
            now_drop = 1;
            last_seq = m.seq;
        } else if (npending < PENDING) {
            pending[npending++] = m;
            last_seq = m.seq;
        }
    }
}

static void poll_server(ULONG now)
{
    char path[160], *body;
    if ((body = net_step(now))) answer(body);
    if (net_due(now)) {
        sprintf(path, "/amiga/next?v=1&wall=1&me=%08lx&boot=%s&got=%ld&show=%ld&full=%d", (unsigned long)me,
                boot[0] ? boot : "0", last_seq, shown_seq > 0 ? shown_seq : 0, npending >= 2);
        net_get(path, now);
    }
}

/* ------------------------------------------------------------------ colours */
#define NTHEMES 6
static const UWORD theme_stops[NTHEMES][4] = {
    { 0xf80, 0xfd0, 0xfe9, 0xf70 }, { 0x0bf, 0x0fc, 0xaff, 0x39f }, { 0xf3a, 0xf7d, 0xfce, 0xb5f },
    { 0x4f3, 0xcf0, 0xff8, 0x0d9 }, { 0xf43, 0xf90, 0xfe3, 0xf37 }, { 0x9bf, 0xfff, 0x7df, 0xc9f } };
static const UWORD theme_sky[NTHEMES][2] = {
    { 0x103, 0x426 }, { 0x002, 0x036 }, { 0x102, 0x415 }, { 0x011, 0x043 }, { 0x103, 0x612 }, { 0x013, 0x158 } };
static const UWORD theme_bar[NTHEMES][3] = {
    { 0x73f, 0x35f, 0xb2c }, { 0x06a, 0x10a, 0x087 }, { 0x61b, 0x928, 0x35b }, { 0x075, 0x054, 0x470 },
    { 0x815, 0xa30, 0x529 }, { 0x25a, 0x537, 0x077 } };
static UWORD facet[NTHEMES][64], lightt[NTHEMES][64], skyt[NTHEMES][HT];

static void make_themes(void)
{
    int t, i;
    for (t = 0; t < NTHEMES; t++) {
        for (i = 0; i < 64; i++) {
            UWORD c = mix(theme_stops[t][i / 16], theme_stops[t][(i / 16 + 1) & 3], i & 15);
            int glint = (i & 15) < 3 ? 12 - 4 * (i & 15) : 0;
            facet[t][i] = mix(c, 0xfff, glint);
            lightt[t][i] = mix(c, 0xfff, 11);
        }
        for (i = 0; i < HT; i++) skyt[t][i] = mix(theme_sky[t][0], theme_sky[t][1], i * 16 / HT);
    }
}

static void colours_wall(ULONG frame)
{
    static const UBYTE bar[13] = { 2, 4, 7, 10, 13, 15, 16, 15, 13, 10, 7, 4, 2 };
    static UWORD bars[HT];
    static UBYTE barmix[HT];
    int y, i, t = cur_theme, o = old_theme, f = theme_fade * 16 / 32;
    int roll = frame / 2, wob = isin(frame) >> 5;
    memset(barmix, 0, sizeof barmix);
    for (i = 0; i < 3; i++) {                                /* raster bars bouncing behind the letters */
        int c = 122 + ((isin(frame * 2 + i * 26) * 96) >> 8), k;
        UWORD col = theme_bar[t][i];
        for (k = 0; k < 13; k++) {
            y = c - 6 + k;
            if (y >= TOPROW && y < FLOOR) { bars[y] = k == 6 ? mix(col, 0xfff, 6) : col; barmix[y] = bar[k]; }
        }
    }
    for (y = 0; y < HT; y++) {
        int src = y < FLOOR ? y : MIRROR - (y - FLOOR) * 2;
        int idx = (src + roll + wob) & 63;
        UWORD face = facet[t][idx], light = lightt[t][idx], sky = skyt[t][y], edge = 0x001, a, b, c;
        if (theme_fade < 32) {
            face = mix(facet[o][idx], face, f); light = mix(lightt[o][idx], light, f); sky = mix(skyt[o][y], sky, f);
        }
        if (barmix[src]) sky = mix(sky, bars[src], barmix[src]);
        if (flash > 0 && y < FLOOR) sky = mix(sky, 0xfff, flash / 2);
        edge = mix(face, 0x000, 13);                        /* the depth of the letters, in their own colour */
        if (boing) { a = 0xd12; b = 0xeee; c = mix(sky, 0x000, 9); }
        else { a = 0x769; b = 0xfff; c = 0xbbe; }
        if (y < TOPROW) b = mix(facet[t][(roll + 8) & 63], 0xfff, 7);
        if (y >= FLOOR) {                                    /* the reflection: darker, bluer, striped like water */
            int k = 4 + (y - FLOOR) / 4 + ((y + roll / 3) & 1) * 3;
            sky = mix(skyt[t][y], 0x012, 9);
            if (y == FLOOR) sky = mix(facet[t][roll & 63], 0xfff, 8);
            face = mix(face, sky, k); light = mix(light, sky, k); edge = mix(edge, sky, 9);
            a = mix(a, sky, k); b = mix(b, sky, k); c = mix(c, sky, k);
        }
        linecol[y][0] = sky; linecol[y][1] = edge; linecol[y][2] = face; linecol[y][3] = light;
        linecol[y][4] = a; linecol[y][5] = b; linecol[y][6] = c;
    }
}

/* ------------------------------------------------------------------ the wall: stars, Boing, labels, letters */
#define NSTARS 96
static struct { WORD x, y, v; } stars[NSTARS];
static struct { UWORD at; UBYTE bit, on; } oldstar[2][NSTARS];
static int drawn_boing[2], boing_old_y[2], boing_old_x[2];
static ULONG *ballimg;                                       /* 8 turns x 2 planes x BOXH rows x 5 longs */
#define BOXH 106
#define BOXL 5
static int bx = 40 << 4, bdx = 26, bt, bframe;

static int ball_bit(int f, int p, int x, int y)
{
    if (x < 0 || y < 0 || x >= BALL_SIZE || y >= BALL_SIZE) return 0;
    return ball_data[((long)f * 2 + p) * BALL_SIZE * (BALL_SIZE / 8) + y * (BALL_SIZE / 8) + x / 8] >> (7 - (x & 7)) & 1;
}

static void make_ball(void)
{
    int f, x, y;
    if (!(ballimg = AllocVec((long)BALL_FRAMES * 2 * BOXH * BOXL * 4, MEMF_ANY | MEMF_CLEAR))) return;
    for (f = 0; f < BALL_FRAMES; f++) {
        ULONG *p0 = ballimg + (long)f * 2 * BOXH * BOXL, *p1 = p0 + BOXH * BOXL;
        for (y = 0; y < BOXH; y++)
            for (x = 0; x < 128; x++) {
                int v = ball_bit(f, 0, x, y) | ball_bit(f, 1, x, y) << 1;
                if (!v && (ball_bit(0, 0, x - 14, y - 9) | ball_bit(0, 1, x - 14, y - 9))) v = 3;     /* its shadow */
                if (v & 1) p0[y * BOXL + x / 32] |= 1UL << (31 - (x & 31));
                if (v & 2) p1[y * BOXL + x / 32] |= 1UL << (31 - (x & 31));
            }
    }
}

static void stars_init(void)
{
    int i;
    for (i = 0; i < NSTARS; i++) {
        stars[i].x = rnd() % W; stars[i].y = TOPROW + rnd() % SCROLLH;
        stars[i].v = i % 3;
    }
}

static void draw_background(int b)
{
    UBYTE *p1 = plane[b][1], *p3 = plane[b][3];
    int i, y;
    for (i = 0; i < NSTARS; i++)
        if (oldstar[b][i].on) { p1[oldstar[b][i].at] &= ~oldstar[b][i].bit; p3[oldstar[b][i].at] &= ~oldstar[b][i].bit;
                                oldstar[b][i].on = 0; }
    if (drawn_boing[b]) {                                    /* the old ball, rows the new one may not cover */
        for (y = 0; y < BOXH; y++) {
            long at = (long)(boing_old_y[b] + y) * rowbytes + boing_old_x[b];
            memset(p1 + at, 0, BOXL * 4); memset(p3 + at, 0, BOXL * 4);
        }
        drawn_boing[b] = 0;
    }
    for (i = 0; i < NSTARS; i++) {
        int x = stars[i].x - stars[i].v - 1, v = stars[i].v;
        if (x < 0) { x += W; stars[i].y = TOPROW + rnd() % SCROLLH; }
        stars[i].x = x;
        if (boing) continue;
        oldstar[b][i].at = (UWORD)((long)stars[i].y * rowbytes + (x >> 3));
        oldstar[b][i].bit = 0x80 >> (x & 7);
        if (v == 2 && x < W - 1 && (x & 7) != 7) oldstar[b][i].bit |= 0x40 >> (x & 7);      /* near ones are wider */
        oldstar[b][i].on = 1;
        if (v != 1) p1[oldstar[b][i].at] |= (v == 0) ? oldstar[b][i].bit : 0;
        if (v == 1) { p1[oldstar[b][i].at] |= oldstar[b][i].bit; p3[oldstar[b][i].at] |= oldstar[b][i].bit; }
        if (v == 2) p3[oldstar[b][i].at] |= oldstar[b][i].bit;
    }
    bx += bdx;
    if (bx > (W - 132) << 4) { bx = (W - 132) << 4; bdx = -bdx; }
    if (bx < 4 << 4) { bx = 4 << 4; bdx = -bdx; }
    bt += 2;
    if (boing && ballimg) {
        int x = bx >> 4, h = abs(isin(bt)), by = FLOOR - BOXH - 2 - ((h * (SCROLLH - BOXH - 8)) >> 8);
        int s = x & 31, byte = (x >> 5) << 2, k, p;
        static int spin;
        if (++spin & 1) bframe = (bframe + (bdx > 0 ? 1 : BALL_FRAMES - 1)) % BALL_FRAMES;
        if (byte > ROWB - BOXL * 4) byte = ROWB - BOXL * 4;
        for (p = 0; p < 2; p++) {
            const ULONG *src = ballimg + ((long)bframe * 2 + p) * BOXH * BOXL;
            UBYTE *dst = (p ? p3 : p1) + (long)by * rowbytes + byte;
            for (y = 0; y < BOXH; y++, src += BOXL, dst += rowbytes) {
                ULONG *d = (ULONG *)dst, carry = 0;
                for (k = 0; k < BOXL; k++) {
                    ULONG v = src[k];
                    d[k] = s ? (v >> s) | carry : v;
                    carry = s ? v << (32 - s) : 0;
                }
            }
        }
        drawn_boing[b] = 1; boing_old_y[b] = by; boing_old_x[b] = byte;
    }
}

static void draw_labels(int b)
{
    char line[41];
    const UBYTE *bits;
    int stride, y, n, na = strlen(addr);
    UBYTE *p = plane[b][3];
    memset(line, ' ', 40);
    n = strlen(label); if (n > 39 - na - 1 && na) n = 39 - na - 1;
    if (n > 0) memcpy(line + 1, label, n > 38 ? 38 : n);
    if (na && na < 39) memcpy(line + 39 - na, addr, na);
    bits = text_bits(line, 40, &stride);
    for (y = 0; y < 8; y++) {
        memcpy(p + (long)(y * 2) * rowbytes, bits + y * stride, ROWB);
        memcpy(p + (long)(y * 2 + 1) * rowbytes, bits + y * stride, ROWB);
    }
}

/* Eight columns into a run of long words, a line each: four bytes, each the left half from one column and the right
 * half from the next. The C compiler kept the eight pointers in memory and the Wall ran at half speed on a plain
 * 68040, so this is by hand: a0-a5 are six of the columns, the last two are reached from a0 and a1. */
void strip(ULONG *dst, long step, long rows, const UBYTE **src);
asm(".text\n .even\n .globl _strip\n"
    "_strip: movem.l d2-d7/a2-a6,-(sp)\n"             /* 11 registers: the arguments are 48 bytes up */
    " move.l 48(sp),a6\n"                             /* dst */
    " move.l 52(sp),d7\n"                             /* step */
    " move.l 56(sp),d1\n"                             /* rows */
    " move.l 60(sp),a5\n"                             /* src[] */
    " move.l (a5),a0\n move.l 4(a5),a1\n move.l 8(a5),a2\n move.l 12(a5),a3\n move.l 16(a5),a4\n"
    " move.l 24(a5),d5\n sub.l a0,d5\n"
    " move.l 28(a5),d6\n sub.l a1,d6\n"
    " move.l 20(a5),a5\n"
    " subq.l #1,d1\n bmi.s 2f\n"
    "1: move.b (a0),d0\n or.b (a1),d0\n lsl.w #8,d0\n"
    " move.b (a2)+,d0\n or.b (a3)+,d0\n swap d0\n"
    " move.b (a4)+,d0\n or.b (a5)+,d0\n lsl.w #8,d0\n"
    " move.b (a0,d5.l),d0\n or.b (a1,d6.l),d0\n"
    " move.l d0,(a6)\n add.l d7,a6\n addq.l #1,a0\n addq.l #1,a1\n"
    " dbra d1,1b\n"
    "2: movem.l (sp)+,d2-d7/a2-a6\n rts\n");

static UWORD drawn[2][3 * 10];                               /* first line and last + 1 with letters, per long column */

static void forget_drawn(int b) { memset(drawn[b], 0, sizeof drawn[b]); }

static void clear_rows(int b, int g, int from, int to)
{
    int p, y;
    for (p = 0; p < 3; p++) {
        ULONG *d = (ULONG *)(plane[b][p * 2] + (long)(TOPROW + from) * rowbytes + g * 4);
        for (y = from; y < to; y++, d += rowbytes / 4) *d = 0;
    }
}

static void draw_letters(int b, ULONG frame)
{
    int g, i, p, amp = 14 + ((isin(frame / 2) * 3) >> 8);
    const UBYTE *col[8];
    for (g = 0; g < ROWB / 4; g++) {
        const UBYTE *raw[8];
        int off[8], r0 = SCROLLH, r1 = 0, was0 = drawn[b][g * 2], was1 = drawn[b][g * 2 + 1];
        for (i = 0; i < 8; i++) {
            long c = pos + g * 8 + i;
            raw[i] = c < filled ? ring[c & (RING - 1)] : blank_col;
            off[i] = (isin((g * 8 + i) * 3 + frame * 5) * amp) >> 8;
            if (raw[i] != blank_col) {
                int top = raw[i][6 * COLH] - 28 + off[i], bottom = raw[i][6 * COLH + 1] - 28 + off[i];
                if (top < r0) r0 = top;
                if (bottom > r1) r1 = bottom;
            }
        }
        if (r0 < 0) r0 = 0;
        if (r1 > SCROLLH) r1 = SCROLLH;
        if (r0 >= r1) r0 = r1 = 0;
        if (was0 < was1) {                                   /* what the new letters do not cover */
            if (r0 >= r1) clear_rows(b, g, was0, was1);
            else {
                if (was0 < r0) clear_rows(b, g, was0, r0 < was1 ? r0 : was1);
                if (was1 > r1) clear_rows(b, g, r1 > was0 ? r1 : was0, was1);
            }
        }
        drawn[b][g * 2] = r0; drawn[b][g * 2 + 1] = r1;
        if (r0 >= r1) continue;
        for (p = 0; p < 3; p++) {
            for (i = 0; i < 8; i++) col[i] = raw[i] + ((i & 1) * 3 + p) * COLH + 28 - off[i] + r0;
            strip((ULONG *)(plane[b][p * 2] + (long)(TOPROW + r0) * rowbytes + g * 4), rowbytes, r1 - r0, col);
        }
    }
}

/* ------------------------------------------------------------------ the console (TYPE) and the Guru */
static UBYTE canvas[2][HT][ROWB] __attribute__((aligned(4)));   /* 0: text, 1: cursor */
static int canvas_version = 1, buffer_version[2];

/* a line of topaz at twice its height, and twice its width if wide */
static void put_line(int layer, int x, int row, const char *s, int wide, int invert)
{
    int stride, y, i, k, n = strlen(s);
    const UBYTE *bits;
    if (n > 40) n = 40;
    bits = text_bits(s, n, &stride);
    for (y = 0; y < 8; y++) {
        const UBYTE *src = bits + y * stride;
        for (i = 0; i < n; i++) {
            UBYTE c = src[i];
            if (!wide) {
                if (x / 8 + i < ROWB) for (k = 0; k < 2; k++) canvas[layer][row + y * 2 + k][x / 8 + i] = invert ? canvas[layer][row + y * 2 + k][x / 8 + i] & ~c : c;
            } else {
                UWORD w = 0; int bit;
                for (bit = 7; bit >= 0; bit--) w = (w << 2) | ((c >> bit & 1) * 3);
                if (x / 8 + i * 2 + 1 < ROWB) for (k = 0; k < 2; k++) {
                    canvas[layer][row + y * 2 + k][x / 8 + i * 2] = w >> 8;
                    canvas[layer][row + y * 2 + k][x / 8 + i * 2 + 1] = w;
                }
            }
        }
    }
}

static void box(int layer, int x0, int y0, int x1, int y1)   /* x in bytes */
{
    int y;
    for (y = y0; y < y1; y++) memset(canvas[layer][y] + x0, 0xff, x1 - x0);
}

static void draw_canvas(int b)
{
    int y;
    if (buffer_version[b] == canvas_version) return;
    for (y = 0; y < HT; y++) {
        const ULONG *t = (const ULONG *)canvas[0][y], *c = (const ULONG *)canvas[1][y];
        ULONG *a = (ULONG *)(plane[b][0] + (long)y * rowbytes), *o = (ULONG *)(plane[b][2] + (long)y * rowbytes);
        int i;
        for (i = 0; i < ROWB / 4; i++) { a[i] = t[i]; o[i] = t[i] | c[i]; }
    }
    buffer_version[b] = canvas_version;
}

static void clear_buffer(int b)
{
    int p;
    for (p = 0; p < 5; p++) memset(plane[b][p], 0, (long)rowbytes * HT);
    memset(oldstar[b], 0, sizeof oldstar[b]);
    drawn_boing[b] = 0;
    forget_drawn(b);
    buffer_version[b] = 0;
}

enum { M_WALL, M_TYPE, M_GURU };
static int mode, mode_fresh[2];
static struct msg typed;
static char tline[12][20];
static int tlines, ttotal, tat, ttick;

static void set_mode(int m)
{
    mode = m; mode_fresh[0] = mode_fresh[1] = 1;
    memset(canvas, 0, sizeof canvas); canvas_version++;
}

/* break the message into lines of at most 18 characters */
static void type_start(const struct msg *m)
{
    char flat[2 * MSGMAX];
    const char *s;
    int n = 0, at = 0, i;
    typed = *m;
    for (s = m->text; *s && n < (int)sizeof flat - 3; s++) {
        switch ((UBYTE)*s) {
        case 0x80: flat[n++] = '<'; flat[n++] = '3'; break;
        case 0x81: flat[n++] = '*'; break;
        case 0x82: flat[n++] = ':'; flat[n++] = ')'; break;
        case 0x83: flat[n++] = '~'; break;
        default: flat[n++] = *s;
        }
    }
    flat[n] = 0;
    memset(tline, 0, sizeof tline);
    for (tlines = 0, ttotal = 0; at < n && tlines < 10; tlines++) {
        int len = n - at;
        while (flat[at] == ' ') { at++; len--; }
        if (len > 18) {
            for (i = 18; i > 0 && flat[at + i] != ' '; i--) ;
            len = i > 0 ? i : 18;
        }
        if (len <= 0) break;
        memcpy(tline[tlines], flat + at, len);
        at += len; ttotal += len;
    }
    tat = -12; ttick = 0;
    set_mode(M_TYPE);
    flash = 0;
}

static void type_frame(ULONG frame)
{
    int i, done = 0, y, cx = 16, cy = 88, changed = 0;
    char part[24], head[40];
    static int last_cursor = -1;
    int cursor = (frame / 16) & 1;
    ttick++;
    if (ttick % 3 == 0 && tat < ttotal) { tat++; changed = 1; }
    if (ttick == 1 || cursor != last_cursor) changed = 1;
    if (!changed) return;
    last_cursor = cursor;
    memset(canvas, 0, sizeof canvas);
    box(0, 0, 0, ROWB, 20);                                  /* the title bar of 1985 */
    put_line(0, 8, 2, "AmigaShell", 0, 1);
    box(1, 14, 4, 37, 7); box(1, 14, 13, 37, 16);
    put_line(0, 8, 30, "1.> listen", 1, 0);
    if (typed.name[0]) sprintf(head, "%.11s SAYS:", typed.name); else strcpy(head, "SOMEBODY SAYS:");
    put_line(0, 8, 56, head, 1, 0);
    for (i = 0, y = cy; i < tlines && y < HT - 32; i++, y += 18) {
        int len = strlen(tline[i]), show = tat - done;
        if (show <= 0) break;
        if (show > len) show = len;
        memcpy(part, tline[i], show); part[show] = 0;
        put_line(0, 16, y, part, 1, 0);
        cx = 16 + show * 16; cy = y;
        done += len;
    }
    if (cursor || tat < ttotal) box(1, cx / 8, cy, cx / 8 + 2 > ROWB ? ROWB : cx / 8 + 2, cy + 16);
    canvas_version++;
}

static void colours_console(void)
{
    int y;
    for (y = 0; y < HT; y++) {
        linecol[y][0] = y < 20 ? 0x05a : 0x05a;
        linecol[y][1] = 0xf80; linecol[y][2] = 0xfff; linecol[y][3] = 0xfff;
        linecol[y][4] = linecol[y][5] = linecol[y][6] = 0xfff;
    }
}

static int guru_tick;

static void guru_start(void) { guru_tick = 0; set_mode(M_GURU); }

static void guru_frame(void)
{
    int y, changed = 0;
    UWORD blink = (guru_tick / 25) & 1 ? 0x000 : 0xf00;
    if (guru_tick == 1) {                                    /* the frame on its own pen: only it blinks */
        box(1, 0, 24, ROWB, 28); box(1, 0, 92, ROWB, 96);
        for (y = 24; y < 96; y++) { canvas[1][y][0] |= 0xf0; canvas[1][y][ROWB - 1] |= 0x0f; }
        put_line(0, 88, 38, "Software Failure.", 0, 0);
        put_line(0, 16, 64, "Guru Meditation  #00000004.00C0FFEE", 0, 0);
        changed = 1;
    }
    if (guru_tick == 200) { put_line(0, 56, 140, "Just kidding.", 1, 0); changed = 1; }
    if (guru_tick == 260) { put_line(0, 40, 196, "I have not crashed since 1992.", 0, 0); changed = 1; }
    if (changed) canvas_version++;
    for (y = 0; y < HT; y++) {
        linecol[y][0] = 0;
        linecol[y][1] = blink;
        linecol[y][2] = linecol[y][3] = y < 100 ? 0xf00 : 0xfff;
        linecol[y][4] = linecol[y][5] = linecol[y][6] = 0;
    }
    guru_tick++;
}

/* ------------------------------------------------------------------ what comes next */
static int typed_turn;

static ULONG started;

/* a new message does not wait for the end of one of our own lines (or of a repeat): that one stops at its next word */
static void hurry(void)
{
    struct item *it;
    long c, n;
    if (!nitems) return;
    it = &items[nitems - 1];
    if (it->fresh || it->end - pos <= NCOL + 40) return;
    if (it->start >= pos + NCOL) { cut(it->start); return; }
    for (c = pos + NCOL, n = 0; c < it->end; c++) {
        n = ring[c & (RING - 1)] == blank_col ? n + 1 : 0;
        if (n == 8) { cut(c + 1); push_space(6); it->end = filled; return; }
    }
}

/* the stream is nearly used up: add a new message, or an old one, or one of our own lines */
static void feed(void)
{
    struct msg m;
    char line[80];
    if (npending) {
        int as_type = style == 1 || (style == 2 && (typed_turn & 1));
        hurry();
        if (as_type && filled > pos) return;                 /* let the letters leave first */
        if (filled - pos > NCOL + 16) return;                /* the present one has not gone yet */
        m = pending[0];
        memmove(pending, pending + 1, sizeof pending[0] * (PENDING - 1)); npending--;
        typed_turn++;
        remember(&m);
        msgs_shown++;
        if (as_type) { type_start(&m); shown_seq = m.seq; }
        else add_item(m.text, m.name, m.seq, 1);
        return;
    }
    if (filled - pos > NCOL) return;
    if (SocketBase && !boot[0] && vblanks - started < 100) return;     /* give the server 2 s to say hello */
    idle_turn ^= 1;
    if (!idle_turn && nhistory) {
        const struct msg *h = &history[hist_at++ % nhistory];
        add_item(h->text, h->name, h->seq, 0);
        return;
    }
    if (!idle_lines[idle_at % NIDLE]) {                      /* the address, if the server gave one */
        const char *a = !strncmp(addr, "http://", 7) ? addr + 7 : addr;
        idle_at++;
        if (a[0]) { sprintf(line, "ENTRA EN %.40s", a); add_item(line, 0, 0, 0); return; }
    }
    if (idle_lines[idle_at % NIDLE]) add_item(idle_lines[idle_at % NIDLE], 0, 0, 0);
    idle_at++;
}

/* the item in the middle of the screen gives its colours and its label */
static void follow(void)
{
    static long last_start = -1;
    int i;
    for (i = nitems - 1; i >= 0; i--)
        if (items[i].start <= pos + NCOL * 3 / 4 && items[i].end > pos) break;
    if (i < 0) return;
    if (items[i].seq) shown_seq = items[i].seq;
    if (items[i].start != last_start) {
        last_start = items[i].start;
        old_theme = cur_theme; theme_fade = 0;
        cur_theme = (cur_theme + 1) % NTHEMES;
        if (items[i].seq && items[i].fresh) { flash = 24; }
        if (items[i].seq) boing = !boing;
        else if ((idle_at & 3) == 0) boing = !boing;
        strcpy(label, items[i].label);
        label_dirty = 3;
    }
}

int main(void)
{
    LONG arg[7] = {0};
    struct RDArgs *rd;
    ULONG frame = 0, start, last, late = 0, limit = 0, v;
    struct IntuiMessage *msg;
    int rc = 20, running = 1, b, oldpri = 0;
    const char *logname = "RAM:Wall.log";

    if (!(rd = ReadArgs((STRPTR)"HOST,PORT/N,SECONDS/K/N,TYPE/S,GURU/S,OFFLINE/S,LOG/K", arg, 0))) {
        PrintFault(IoErr(), (STRPTR)"Wall"); return 10;
    }
    if (arg[2]) limit = *(LONG *)arg[2] * 50;
    if (arg[6]) logname = (const char *)arg[6];
    IntuitionBase = (struct IntuitionBase *)OpenLibrary((STRPTR)"intuition.library", 39);
    GfxBase = (struct GfxBase *)OpenLibrary((STRPTR)"graphics.library", 39);
    if (!IntuitionBase || !GfxBase) goto out;
    net_init(arg[5] || !arg[0] ? "" : (const char *)arg[0], arg[1] ? *(LONG *)arg[1] : 8091);
    {
        struct DateStamp d;
        DateStamp(&d);
        me = ((ULONG)d.ds_Tick * 7919 + (ULONG)d.ds_Minute * 104729 + (ULONG)FindTask(0)) | 1;
        rnd_state ^= me;
    }
    make_themes();
    stars_init();
    make_ball();
    if (!open_screen()) { puts("Wall: no screen"); goto out; }

    vbl_irq.is_Node.ln_Type = NT_INTERRUPT; vbl_irq.is_Node.ln_Pri = -10; vbl_irq.is_Node.ln_Name = "Wall";
    vbl_irq.is_Code = (void (*)())vbl_code; vbl_irq.is_Data = (APTR)&vblanks;
    AddIntServer(INTB_VERTB, &vbl_irq);
    oldpri = SetTaskPri(FindTask(0), 1);

    {                                                        /* the usual letters now, not while they move */
        const char *c;
        int cols;
        for (c = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.,!?':-\xa1\xbf\xc1\xc9\xcd\xd3\xda\xd1\x80\x81\x82"; *c; c++)
            glyph((UBYTE)*c, &cols);
    }
    push_space(24);
    set_mode(M_WALL);
    if (arg[4]) guru_start();
    if (arg[3]) style = 1;
    start = last = started = vblanks;

    while (running) {
        v = vblanks;
        if (v - last > 1 && frame > 2) late += v - last - 1;
        last = v;
        poll_server(v);
        if (arg[3]) style = 1;                               /* the option wins over the server */
        if (want_guru && mode != M_GURU) { want_guru = 0; guru_start(); }
        if (now_drop) { now_drop = 0; cut(pos); if (mode == M_TYPE) set_mode(M_WALL); }

        b = back;
        if (mode_fresh[b]) { clear_buffer(b); mode_fresh[b] = 0; label_dirty |= 1 << b; }
        if (mode == M_WALL) {
            feed();
            if (mode == M_WALL) {
                follow();
                draw_background(b);
                draw_letters(b, frame);
                if (label_dirty & (1 << b)) { draw_labels(b); label_dirty &= ~(1 << b); }
                colours_wall(frame);
                floormode = 1;
                pos++;
                if (theme_fade < 32) theme_fade++;
                if (flash > 0) flash--;
            }
        }
        if (mode == M_TYPE) {
            type_frame(frame);
            draw_canvas(b);
            colours_console();
            floormode = 0;
            /* a second per 12 letters after the last one, longer when nothing is waiting */
            if (tat >= ttotal && ttick > ttotal * 3 + (npending ? 150 : 300)) { set_mode(M_WALL); push_space(8); }
        } else if (mode == M_GURU) {
            guru_frame();
            draw_canvas(b);
            floormode = 0;
            if (guru_tick > 420) set_mode(M_WALL);
        }
        flip();
        frame++;

        while ((msg = (struct IntuiMessage *)GetMsg(win->UserPort))) {
            if (msg->Class == IDCMP_MOUSEBUTTONS && msg->Code == SELECTDOWN) running = 0;
            ReplyMsg((struct Message *)msg);
        }
        if (SetSignal(0, SIGBREAKF_CTRL_C) & SIGBREAKF_CTRL_C) running = 0;
        if (want_quit) running = 0;
        if (limit && vblanks - start >= limit) running = 0;
    }
    v = vblanks - start;
    rc = 0;
    RemIntServer(INTB_VERTB, &vbl_irq);
    SetTaskPri(FindTask(0), oldpri);
    {
        char line[160];
        BPTR f = Open((STRPTR)logname, MODE_READWRITE);
        sprintf(line, "Wall: %lu frames in %lu vblanks, %lu late, %ld messages, %lu fps x10\n", (unsigned long)frame,
                (unsigned long)v, (unsigned long)late, msgs_shown, (unsigned long)(v ? frame * 500 / v : 0));
        printf("%s", line);
        if (f) { Seek(f, 0, OFFSET_END); Write(f, line, strlen(line)); Close(f); }
    }
out:
    net_end();
    close_screen();
    glyphs_free();
    if (ballimg) FreeVec(ballimg);
    if (GfxBase) CloseLibrary((struct Library *)GfxBase);
    if (IntuitionBase) CloseLibrary((struct Library *)IntuitionBase);
    FreeArgs(rd);
    return rc;
}
