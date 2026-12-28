// Copos de nieve de cristal que caen girando
array fx[9]; array fy[9]; array fr[9]; array fv[9];
fn init() { grad(1, 40,90,190, 9, 230,245,255); for (var i = 0; i < 9; i++) { fr[i] = 16 + i*6; fx[i] = (i*137 % 300 + 10)*16; fy[i] = (i*83 % 300)*16; fv[i] = 3 + i; } }
fn copo(x, y, r, g, c) {
  for (var i = 0; i < 6; i++) { var p = g + i*1024/6, s = sin(p), k = cos(p);
    for (var o = -1; o <= 1; o++) line(x + (k*o >> 8), y - (s*o >> 8), x + (s*r >> 8), y + (k*r >> 8), c);
    for (var j = 1; j < 4; j++) { var d = r*j*27/100, l = r*(5-j)*9/100, bx = x + (s*d >> 8), by = y + (k*d >> 8);
      line(bx, by, bx + (sin(p+150)*l >> 8), by + (cos(p+150)*l >> 8), c); line(bx, by, bx + (sin(p-150)*l >> 8), by + (cos(p-150)*l >> 8), c);
      line(bx+1, by, bx+1 + (sin(p+150)*l >> 8), by + (cos(p+150)*l >> 8), c); line(bx+1, by, bx+1 + (sin(p-150)*l >> 8), by + (cos(p-150)*l >> 8), c); } }
}
fn frame() {
  cls(0); for (var y = 0; y < H; y++) copper(y, 8 + y/10, 20 + y/4, 80 + y/3);
  for (var i = 0; i < 9; i++) { fy[i] += dt*fv[i]/9; if (fy[i] > (256 + fr[i])*16) { fy[i] = -fr[i]*16; fx[i] = (rnd(300) + 10)*16; }
    copo((fx[i]>>4) + (sin(t/4 + i*200)*12 >> 8), fy[i]>>4, fr[i], (i&1 ? t : -t)/(6 + i) + i*70, 1 + i); }
}
