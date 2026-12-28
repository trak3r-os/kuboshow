// Arbol de Navidad de vector balls con luces y estrella
array bx[150]; array by[150]; array bz[150]; array qx[150]; array qy[150]; array qz[150]; array ord[150]; array tipo[150];
var a;
array nx[90]; array ny[90];
fn nieve_init() { for (var i = 0; i < 90; i++) { nx[i] = rnd(320)*16; ny[i] = rnd(256)*16; } }
fn nieve(c, n) { for (var i = 0; i < n; i++) { ny[i] += dt*(3 + i%4)/6; nx[i] += sin(t/3 + i*90)*dt/900; if (ny[i] > 4095) { ny[i] = 0; nx[i] = rnd(320)*16; } var x = nx[i]>>4, y = ny[i]>>4; plot(x, y, c); if (i%4 == 3) { plot(x+1, y, c); plot(x, y+1, c); plot(x+1, y+1, c); } } }
fn init() {
  grad(1, 0,25,5, 45, 20,150,40); grad(46, 40,170,60, 63, 190,255,170);
  grad(64, 60,0,0, 95, 255,60,50); grad(96, 90,50,0, 127, 255,220,80); grad(128, 0,20,90, 159, 100,190,255); grad(160, 80,0,70, 191, 255,130,230);
  grad(192, 50,25,10, 207, 150,90,40); rgb(250, 255,255,255); rgb(251, 120,140,190); grad(208, 110,80,0, 239, 255,255,190);
  nieve_init();
  for (var i = 0; i < 116; i++) {                      // copa: espiral en cono
    var y = i*190/116 - 95, r = 8 + i*82/116; r = r - ((i%29)*r/110);
    bx[i] = cos(i*397)*r >> 8; bz[i] = sin(i*397)*r >> 8; by[i] = y; tipo[i] = 0;
  }
  for (var i = 116; i < 146; i++) {                    // bolas de color, por fuera
    var k = i - 116, y = k*170/30 - 72, r = 20 + k*78/30;
    bx[i] = cos(k*230)*r >> 8; bz[i] = sin(k*230)*r >> 8; by[i] = y; tipo[i] = 1 + k%4;
  }
  for (var i = 146; i < 150; i++) { bx[i] = 0; bz[i] = 0; by[i] = 98 + (i-146)*7; tipo[i] = 6; }
}
fn estrella(x, y, r) {
  for (var i = 0; i < 5; i++) { var p = t/6 + i*1024/5;
    tri(x, y, x + (sin(p)*r >> 8), y - (cos(p)*r >> 8), x + (sin(p+102)*r*2/5 >> 8), y - (cos(p+102)*r*2/5 >> 8), 239);
    tri(x, y, x + (sin(p)*r >> 8), y - (cos(p)*r >> 8), x + (sin(p-102)*r*2/5 >> 8), y - (cos(p-102)*r*2/5 >> 8), 222); }
}
fn frame() {
  cls(0); a += dt/4;
  for (var y = 0; y < H; y++) copper(y, y/12, y/10, 26 + y/3);
  nieve(251, 60);
  for (var y = 222; y < H; y++) rect(0, y, W, 1, y < 224 ? 251 : 250);
  for (var i = 0; i < 150; i++) { var x = bx[i]*cos(a) - bz[i]*sin(a) >> 8, z = bx[i]*sin(a) + bz[i]*cos(a) >> 8; rot(x, by[i], z, 30, 0, 0); qx[i] = px; qy[i] = py - 6; qz[i] = rz; ord[i] = i; }
  for (var i = 1; i < 150; i++) { var o = ord[i], z = qz[o], j = i - 1; while (j >= 0) { if (qz[ord[j]] >= z) break; ord[j+1] = ord[j]; j--; } ord[j+1] = o; }
  for (var i = 0; i < 150; i++) { var o = ord[i], k = tipo[o];
    if (k == 0) ball(qx[o], qy[o], 13*320/(qz[o]+320), 1, 62);
    if (k == 6) ball(qx[o], qy[o], 9, 192, 16);
    if (k >= 1 && k <= 4) { var on = ((t/300 + k) & 3) != 0; ball(qx[o], qy[o], (on ? 8 : 6)*320/(qz[o]+320), 32 + k*32, on ? 32 : 16); }
  }
  estrella(160, 22, 20 + (sin(t)*3 >> 8));
}
