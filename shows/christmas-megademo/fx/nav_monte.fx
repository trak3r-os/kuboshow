// Montanas nevadas de noche, con luna y estrellas
array alt[65536]; array ex[70]; array ey[70]; var cx; var cy; var a; var suelo = 200;
fn init() {
  for (var y = 0; y < 256; y++) for (var x = 0; x < 256; x++) { var h = noise(x*8, y*8)*5/8 + noise(x*32+99, y*32)/4 + noise(x*64, y*64+77)/8; alt[y*256+x] = max(h, 80); }
  grad(80, 20,40,100, 84, 60,110,190); grad(85, 70,90,150, 130, 150,170,215); grad(131, 155,175,220, 200, 240,245,255); grad(201, 240,245,255, 245, 255,255,255);
  rgb(250, 255,250,215); rgb(251, 225,215,170); rgb(252, 255,255,255); rgb(253, 130,140,190);
  for (var i = 0; i < 70; i++) { ex[i] = rnd(320); ey[i] = rnd(120); }
}
fn frame() {
  cls(0); for (var y = 0; y < H; y++) copper(y, y/5, 4 + y/6, 34 + y/2);
  for (var i = 0; i < 70; i++) plot(ex[i], ey[i], ((t/200 + i*7) % 11) > 2 ? 252 : 253);
  disc(250, 44, 24, 250); disc(242, 38, 5, 251); disc(258, 52, 6, 251); disc(254, 34, 3, 251);
  a = sin(t/12); cx += sin(a)*dt/11; cy += cos(a)*dt/11;
  var meta = 0; for (var k = 0; k < 60; k += 6) meta = max(meta, alt[(((cy + cos(a)*k)>>8)&255)*256 + (((cx + sin(a)*k)>>8)&255)]);
  suelo += (meta + 40 - suelo) / 8;
  for (var s = 0; s < W; s += 2) {
    var k = s - 160, dx = sin(a) + (cos(a)*k >> 8), dy = cos(a) - (sin(a)*k >> 8), tope = H, z = 6, paso = 1;
    while (z < 190 && tope > 0) {
      var h = alt[(((cy + dy*z)>>8)&255)*256 + (((cx + dx*z)>>8)&255)], y = (suelo - h)*140/z + 84;
      if (y < tope) { y = max(y, 0); rect(s, y, 2, tope-y, h); tope = y; }
      z += paso; if (z > 40) paso = 2; if (z > 90) paso = 4;
    }
  }
}
