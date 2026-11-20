// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Size
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that slices through a 4-dimensional cubic lattice with the ability to adjust the slice angle and scale using the mouse.
const float PI = 3.1415927;
mat4 qmat_left(vec4 q) {
  float x = q.x, y = q.y, z = q.z, t = q.w;
  return mat4( t, z,-y,-x,
              -z, t, x,-y,
               y,-x, t,-z,
               x, y, z, t );
}
mat4 qmat_right(vec4 q) {
  float x = q.x, y = q.y, z = q.z, t = q.w;
  return mat4( t,-z, y,-x,
               z, t,-x,-y,
              -y, x, t,-z,
               x, y, z, t );
}
vec4 qmul(vec4 p, vec4 q) {
  vec3 P = p.xyz, Q = q.xyz;
  return vec4(p.w*Q+q.w*P+cross(P,Q),p.w*q.w-dot(P,Q));
}
vec4 qrot(vec4 p, vec4 q, vec4 r) {
  p = qmul(q,p);
  p = qmul(p,r);
  return p;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ) {
  vec2 uv = (2.0*fragCoord-iResolution.xy)/iResolution.y;
  float size = 5.0 * (0.2 + 1.6 * mando1);
  float time = 0.1*iTime+0.1;
  float theta = 0.618*time;
  if (iMouse.x > 0.0) {
    size *= exp((2.0*iMouse.y -iResolution.y)/iResolution.y);
    theta = PI*(2.0*iMouse.x-iResolution.x)/iResolution.x;
  }
  uv *= size;
  float tq = time;
  float tr = theta;
  vec4 q = vec4(sin(tq)*vec3(1,0,0),cos(tq));
  vec4 r = vec4(sin(tr)*vec3(0,1,0),cos(tr));
  vec4 p = vec4(uv,0,0);
  mat4 qm = qmat_left(q)*qmat_right(r);
  float ds = fwidth(p.x);
  p = qm*p;
  p = mod(p,2.0);
  vec4 dp = fract(p);
  dp = min(dp,1.0-dp);
  p = floor(p);
  int parity = int(dot(p,vec4(1)))%2;
  mat4x2 dm = transpose(mat2x4(qm));
  dp /= vec4(length(dm[0]),length(dm[1]),length(dm[2]),length(dm[3]));
  float d = min(min(dp.x,dp.y),min(dp.z,dp.w));
  vec3 color = vec3(smoothstep(-ds,+ds,parity==0?d:-d));
  color = mix(vec3(1,0,0),color,smoothstep(0.01,0.02+ds,d));
  color = pow(color,vec3(0.4545));
  fragColor = vec4(color,1);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando2 - 0.5) * 2.0);
    p = p / z;
    float a = (mando3 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    p.x += (mando4 - 0.5) * iResolution.x;
    mainImage_orig(fragColor, p + c0);
}
