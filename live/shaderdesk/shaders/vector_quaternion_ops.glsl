// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: This is a GLSL fragment shader code that performs various operations on 2D or 3D vectors and quaternions, including multiplication, rotation, and coloring.
#define rot2D(a) mat2(cos(a),sin(a),-sin(a),cos(a))
#define PI2 1.5705
#define rot(a) mat2(sin(vec3(a,a+PI2,-a).yxzy))
#define _rotV float _s,_c
#define _rot(a) mat2(_c = cos(a),_s = sin(a),-_s,_c)
mat2 _rot1(float a) {
  float s = sin(a), c = cos(a);
  return mat2(c,s,-s,c);
}
mat2 _rot2(float a) {
  vec2 s = sin(vec2(a,-a));
  float c = cos(a);
  return mat2(c,s,c);
}
vec4 conjQ(vec4 a)
{
    return vec4(-a.x,-a.y,-a.z,a.w);
}
vec4 mulQ_c(vec4 q1,vec4 q2)
{
    vec4 v = vec4(0);
    v.x =  q1.x * q2.w + q1.y * q2.z - q1.z * q2.y + q1.w * q2.x;
    v.y = -q1.x * q2.z + q1.y * q2.w + q1.z * q2.x + q1.w * q2.y;
    v.z =  q1.x * q2.y - q1.y * q2.x + q1.z * q2.w + q1.w * q2.z;
    v.w = -q1.x * q2.x - q1.y * q2.y - q1.z * q2.z + q1.w * q2.w;
    return v;
}
vec4 mulQ2(vec4 a,vec4 b)
{
    return vec4( a.x * b.w + a.y * b.z - a.z * b.y + a.w * b.x,
                -a.x * b.z + a.y * b.w + a.z * b.x + a.w * b.y,
                 a.x * b.y - a.y * b.x + a.z * b.w + a.w * b.z,
                -a.x * b.x - a.y * b.y - a.z * b.z + a.w * b.w);
}
vec4 mulQ3(vec4 a,vec4 b)
{
    return vec4(dot(a.xyzw, b.wzyx * vec4( 1, 1,-1, 1)),
                dot(a.xyzw, b.zwxy * vec4(-1, 1, 1, 1)),
                dot(a.xyzw, b.yxwz * vec4( 1,-1, 1, 1)),
                dot(a.xyzw, b.xyzw * vec4(-1,-1,-1, 1)));
}
#define CONJQ(a) vec4(-(a).x,-(a).y,-(a).z,(a).w)
#define NX(a) vec4(-(a).x,(a).yzw)
#define NY(a) NX((a).yxzw).yxzw
#define NZ(a) NX((a).zyxw).zyxw
vec4 mulQ4(vec4 a,vec4 b)
{
    return vec4(dot(a, NZ(b.wzyx)), dot(a, NX(b.zwxy)),
                dot(a, NY(b.yxwz)), dot(a, CONJQ(b)));
}
vec4 mulQ5(vec4 a,vec4 b)
{
    return a*mat4(NZ(b.wzyx), NX(b.zwxy), NY(b.yxwz), CONJQ(b));
}
#define CROSS(a,b) ((a * b.yzx - b * a.yzx).yzx)
vec4 mulQ(vec4 a, vec4 b)
{
    vec3 u = a.xyz, v = b.xyz;
	return vec4(v * a.w + u * b.w + cross(u,v), a.w * b.w - dot(u,v));
}
#define RED vec4(1,0,0,0)
#define GRN vec4(0,1,0,0)
#define BLU vec4(0,0,1,0)
#define SC(a) vec2(sin(a),cos(a))
#define CS(a) vec2(cos(a),sin(a))
#define CONJQ(a) vec4(-(a).x,-(a).y,-(a).z,(a).w)
#define NX(a) vec4(-(a).x,(a).yzw)
#define NY(a) NX((a).yxzw).yxzw
#define NZ(a) NX((a).zyxw).zyxw
#define MULQ(a,b) ((a)*mat4(NZ((b).wzyx), NX((b).zwxy), NY((b).yxwz), CONJQ(b)))
#define QROT2D(v,a) (MULQ(vec4(v,0,0),vec4(SC(a).xxxy)).xy)
#define _QROTV vec2 _sc
#define QROTV2D(v,a) (_sc=sin(vec2(a,a+PI2)),MULQ(vec4(v,0,0),_sc.xxxy).xy)
void mainImage_orig( out vec4 k, in vec2 p )
{
    float t = iTime;
    vec2 ir = iResolution.xy,
          c = p-ir.xy/2.; c /= ir.y;
    vec2 v = c;
    v *= 9.+t;
    float rt = length(c)*t;
    _QROTV; v = QROTV2D(v,rt);
    vec2 d = v*v;
    float e = d.x-d.y-1.;
    k  = RED *  vec4(e < t-3.);
    k += GRN * float(e > t+3.);
    k += mulQ(v.xyyy,k);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando1 - 0.5) * 2.0);
    p = p / z;
    float a = (mando2 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    p.x += (mando3 - 0.5) * iResolution.x;
    mainImage_orig(fragColor, p + c0);
    float kc = exp2((mando4 - 0.5) * 2.0);
    fragColor.rgb = (fragColor.rgb - 0.5) * kc + 0.5;
}
