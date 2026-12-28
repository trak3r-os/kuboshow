// Regalo que gira, con su lazo
array vert[24] = {-1,-1,-1, 1,-1,-1, 1,1,-1, -1,1,-1, -1,-1,1, 1,-1,1, 1,1,1, -1,1,1};
array cara[24] = {0,1,2,3, 5,4,7,6, 4,0,3,7, 1,5,6,2, 4,5,1,0, 3,2,6,7};
array sx[8]; array sy[8]; var ay; var ax; const T = 62;
array nx[90]; array ny[90];
fn nieve_init() { for (var i = 0; i < 90; i++) { nx[i] = rnd(320)*16; ny[i] = rnd(256)*16; } }
fn nieve(c, n) { for (var i = 0; i < n; i++) { ny[i] += dt*(3 + i%4)/6; nx[i] += sin(t/3 + i*90)*dt/900; if (ny[i] > 4095) { ny[i] = 0; nx[i] = rnd(320)*16; } var x = nx[i]>>4, y = ny[i]>>4; plot(x, y, c); if (i%4 == 3) { plot(x+1, y, c); plot(x, y+1, c); plot(x+1, y+1, c); } } }
fn init() { grad(16, 60,0,10, 79, 255,40,50); grad(80, 110,70,0, 143, 255,235,120); rgb(250, 255,255,255); rgb(251, 130,110,190); nieve_init(); }
fn mezcla(p, q, k) { return p + (q-p)*k/100; }
fn quad(x0,y0,x1,y1,x2,y2,c) { tri(x0,y0,x1,y1,x2,y2,c); }
fn cinta(p, q, r, s, c) {                             // banda central de la cara, de lado pq a lado sr
  var x0 = mezcla(sx[p],sx[q],40), y0 = mezcla(sy[p],sy[q],40), x1 = mezcla(sx[p],sx[q],60), y1 = mezcla(sy[p],sy[q],60);
  var x2 = mezcla(sx[s],sx[r],60), y2 = mezcla(sy[s],sy[r],60), x3 = mezcla(sx[s],sx[r],40), y3 = mezcla(sy[s],sy[r],40);
  quad(x0,y0,x1,y1,x2,y2,c); quad(x0,y0,x2,y2,x3,y3,c);
}
fn lazo() {
  for (var k = 0; k < 28; k++) { var u = k*1024/28, r = 34 + (cos(u*2)*0 >> 8);
    var x = sin(u)*r >> 8, y = -T - 14 - (abs(sin(u*2))*16 >> 8), z = sin(u*2)*13 >> 8;
    rot(x, y, z, 0, ay, 0); rot(rx, ry, rz, ax, 0, 0); ball(px, py + 18, 6, 80, 64);
    rot(z, y, x, 0, ay, 0); rot(rx, ry, rz, ax, 0, 0); ball(px, py + 18, 6, 80, 64); }
  rot(0, -T - 8, 0, 0, ay, 0); rot(rx, ry, rz, ax, 0, 0); ball(px, py + 18, 11, 80, 64);
}
fn frame() {
  cls(0); ay += dt/3; ax = -90 + (sin(t/5)*50 >> 8);
  for (var y = 0; y < H; y++) copper(y, 40 - y/8, 6, 46 + y/4);
  nieve(251, 80);
  for (var i = 0; i < 8; i++) { rot(vert[i*3]*T, vert[i*3+1]*T, vert[i*3+2]*T, 0, ay, 0); rot(rx, ry, rz, ax, 0, 0); sx[i] = px; sy[i] = py + 18; }
  for (var c = 0; c < 6; c++) {
    var p = cara[c*4], q = cara[c*4+1], r = cara[c*4+2], s = cara[c*4+3];
    var area = (sx[q]-sx[p])*(sy[r]-sy[p]) - (sy[q]-sy[p])*(sx[r]-sx[p]);
    if (area > 0) { var l = clamp(area*34/(T*T), 0, 63);
      tri(sx[p],sy[p], sx[q],sy[q], sx[r],sy[r], 16+l); tri(sx[p],sy[p], sx[r],sy[r], sx[s],sy[s], 16+l);
      cinta(p, q, r, s, 80+l); cinta(q, r, s, p, 80+l); }
  }
  lazo();
}
