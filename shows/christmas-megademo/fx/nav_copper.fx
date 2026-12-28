// Barras de copper navidenas con nieve
var a;
array nx[90]; array ny[90];
fn nieve_init() { for (var i = 0; i < 90; i++) { nx[i] = rnd(320)*16; ny[i] = rnd(256)*16; } }
fn nieve(c, n) { for (var i = 0; i < n; i++) { ny[i] += dt*(3 + i%4)/6; nx[i] += sin(t/3 + i*90)*dt/900; if (ny[i] > 4095) { ny[i] = 0; nx[i] = rnd(320)*16; } var x = nx[i]>>4, y = ny[i]>>4; plot(x, y, c); if (i%4 == 3) { plot(x+1, y, c); plot(x, y+1, c); plot(x+1, y+1, c); } } }
fn barra(cy, k) { for (var i = -15; i <= 15; i++) { var l = 255 - abs(i)*17, w = max(l - 180, 0)*3;
  var r = k == 0 ? 255 : k == 1 ? 20 : 255, g = k == 0 ? 20 : k == 1 ? 200 : 180, b = k == 0 ? 40 : k == 1 ? 60 : 30;
  copper(cy + i, (r*l >> 8) + w, (g*l >> 8) + w, (b*l >> 8) + w); } }
fn init() { rgb(250, 255,255,255); rgb(251, 170,180,220); nieve_init(); }
fn frame() {
  cls(0); a += dt/2;
  for (var y = 0; y < H; y++) copper(y, 0, y/20, 14 + y/6);
  for (var pasada = 0; pasada < 2; pasada++) for (var i = 0; i < 9; i++) { var f = a + i*62; if ((cos(f) > 0) == pasada) barra(128 + (sin(f)*(80 + (sin(t/7)*30 >> 8)) >> 8), i%3); }
  nieve(250, 90);
}
