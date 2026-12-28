/* cap effect.fx seconds out.idx "text": runs DemoConfig's own engine at 50 steps/s and saves 25 frames/s (indices + palette + copper). */
#include "fx.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "font57.h"
int main(int argc, char **argv) {
  struct FxErr e; struct FxProg *p; FILE *f; char *src; int i, n; LONG used, t = 0;
  fx_stacklow = (ULONG)&e - 56000;
  if (argc < 5 || !gfx_open()) return 20;
  font57(); strncpy(gfx_msg, argv[4], sizeof gfx_msg - 1);
  if (!(f = fopen(argv[1], "rb"))) return 20;
  src = calloc(1, 200000); fread(src, 1, 199999, f); fclose(f);
  if (!(p = fx_compile(src, &e)) || !fx_start(p, &e)) { printf("%s:%d: %s\n", argv[1], e.line, e.msg); return 10; }
  if (!(f = fopen(argv[3], "wb"))) return 20;
  n = atoi(argv[2]) * 50;
  for (i = 0; i < n; i++) {
    LONG nt = (i + 1) * 1024L / 50, dt = nt - t; t = nt;
    p->globals[G_DT] = dt; p->globals[G_T] = t; p->globals[G_FRAME] = i + 1; gfx_copused = 0; memset(gfx_cop, 0, sizeof gfx_cop);
    if (!fx_step(p, &e)) { printf("%s:%d: %s\n", argv[1], e.line, e.msg); return 10; }
    if (i & 1) { used = gfx_copused; fwrite(gfx_fb, FXW * FXH, 1, f); fwrite(gfx_pal, sizeof gfx_pal, 1, f); fwrite(gfx_cop, sizeof gfx_cop, 1, f); fwrite(&used, 4, 1, f); }
  }
  fclose(f); printf("%s ok %d\n", argv[1], n / 2); return 0;
}
