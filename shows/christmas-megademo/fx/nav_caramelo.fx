// Twister de baston de caramelo
var a;
array nx[90]; array ny[90];
fn nieve_init() { for (var i = 0; i < 90; i++) { nx[i] = rnd(320)*16; ny[i] = rnd(256)*16; } }
fn nieve(c, n) { for (var i = 0; i < n; i++) { ny[i] += dt*(3 + i%4)/6; nx[i] += sin(t/3 + i*90)*dt/900; if (ny[i] > 4095) { ny[i] = 0; nx[i] = rnd(320)*16; } var x = nx[i]>>4, y = ny[i]>>4; plot(x, y, c); if (i%4 == 3) { plot(x+1, y, c); plot(x, y+1, c); plot(x+1, y+1, c); } } }
fn init() { grad(1, 70,0,10, 60, 255,30,45); grad(61, 110,110,130, 120, 255,255,255); rgb(251, 120,190,140); nieve_init(); }
fn frame() {
  cls(0); a += dt/3;
  for (var y = 0; y < H; y++) copper(y, 4, 30 + y/5, 22 + y/9);
  nieve(251, 80);
  for (var y = 0; y < H; y++) {
    var g = a + y*3 + (sin(y*2 + t/3)*300 >> 8), cx = 160 + (sin(y*3 + a)*44 >> 8), r = 58 + (sin(y*2 - t/2)*14 >> 8);
    for (var i = 0; i < 8; i++) {
      var x0 = cx + (sin(g + i*128)*r >> 8), x1 = cx + (sin(g + i*128 + 128)*r >> 8);
      if (x1 > x0) rect(x0, y, x1-x0, 1, 1 + (i&1)*60 + clamp((x1-x0)*59/(r*3/4), 0, 59));
    }
  }
}
