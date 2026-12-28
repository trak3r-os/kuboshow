// 2027 en vector balls doradas, con fuegos artificiales
array dig[28] = {14,17,1,2,4,8,31, 14,17,19,21,25,17,14, 14,17,1,2,4,8,31, 31,1,2,4,8,8,8};
array vx[90]; array vy[90]; array qx[90]; array qy[90]; array qz[90]; array ord[90]; var n;
array cx[5]; array cy[5]; array ct[5]; array cc[5];
fn init() {
  grad(1, 90,40,0, 63, 255,225,110); grad(64, 40,0,0, 95, 255,90,90); grad(96, 0,40,10, 127, 110,255,140); grad(128, 0,20,70, 159, 120,190,255); grad(160, 70,50,0, 191, 255,240,150); rgb(250, 255,255,255);
  n = 0; for (var d = 0; d < 4; d++) for (var y = 0; y < 7; y++) for (var x = 0; x < 5; x++) if (dig[d*7+y] & (16 >> x)) { vx[n] = (d*6 + x)*10 - 110; vy[n] = y*13 - 39; n++; }
  for (var i = 0; i < 5; i++) ct[i] = 1024 + i*300;
}
fn frame() {
  cls(0); for (var y = 0; y < H; y++) copper(y, y/14, 0, 18 + y/7);
  for (var i = 0; i < 5; i++) { ct[i] += dt; if (ct[i] > 1500) { ct[i] = 0; cx[i] = 30 + rnd(260); cy[i] = 25 + rnd(130); cc[i] = rnd(4); }
    var e = ct[i], r = 78 - 78*(1500-e)/1500*(1500-e)/1500, l = clamp(31 - e/48, 0, 31);
    for (var k = 0; k < 60; k++) { var p = k*1024/20 + (k/20)*17, q = r*(3 - k/20)/3, x = cx[i] + (sin(p)*q >> 8), y = cy[i] + (cos(p)*q >> 8) + e*e/90000; rect(x, y, 2, 2, 64 + cc[i]*32 + l); } }
  for (var i = 0; i < n; i++) { var z = sin(vx[i]*3 + t)*18 >> 8; rot(vx[i], vy[i] + (sin(vx[i]*2 + t*3/2)*8 >> 8), z, sin(t/3)*60 >> 8, sin(t/4)*70 >> 8, sin(t/5)*24 >> 8); qx[i] = px; qy[i] = py; qz[i] = rz; ord[i] = i; }
  for (var i = 1; i < n; i++) { var o = ord[i], z = qz[o], j = i - 1; while (j >= 0) { if (qz[ord[j]] >= z) break; ord[j+1] = ord[j]; j--; } ord[j+1] = o; }
  for (var i = 0; i < n; i++) { var o = ord[i]; ball(qx[o], qy[o], 7*320/(qz[o]+320), 1, 63); }
}
