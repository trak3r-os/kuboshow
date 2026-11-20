// Mando: 3 = Zoom
// Mando: 4 = Rotacion
// Mando: 1 = Met
// Mando: 2 = Sec
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: This code implements gauge physics for interpreting centripetal force, using a computer to calculate various transformations in three-dimensional space, including coordinate system
struct coord
{
    vec3 o;
    vec3 ux,uy,uz;
    vec3 scale;
};
vec3 mul(coord c, vec3 v)
{
    return c.ux * v.x + c.uy * v.y + c.uz * v.z + c.o;
}
coord mul (coord c1, coord c2)
{
    coord rc;
    rc.ux = c1.ux * c2.ux.x + c1.uy * c2.ux.y + c1.uz * c2.ux.z;
    rc.uy = c1.ux * c1.uy.x + c1.uy * c2.uy.y + c1.uz * c1.uy.z;
    rc.ux = c1.ux * c2.uz.x + c1.uy * c2.uz.y + c1.uz * c2.uz.z;
    rc.o = c1.o + c1.ux * c2.o.x + c1.uy * c2.o.y + c1.uz * c2.o.z;
    return rc;
}
vec3 div(vec3 v, coord c)
{
	vec3 dv = v - c.o;
	return vec3(dot(dv,c.ux), dot(dv,c.uy), dot(dv,c.uz));
}
coord div(coord c1,coord c2)
{
	coord rc;
	rc.ux = vec3(dot(c1.ux,c2.ux), dot(c1.ux,c2.uy), dot(c1.ux,c2.uz));
	rc.uy = vec3(dot(c1.uy,c2.ux), dot(c1.uy,c2.uy), dot(c1.uy,c2.uz));
	rc.uz = vec3(dot(c1.uz,c2.ux), dot(c1.uz,c2.uy), dot(c1.uz,c2.uz));
	rc.o = c1.o - c2.o;
	return rc;
}
void polecoord(out coord c1, float x, float y)
{
	c1.o.x = x;
	c1.o.y = y;
	c1.ux = vec3(cos(c1.o.y), sin(c1.o.y), 0);
	c1.uy = vec3(-c1.o.x * sin(c1.o.y), c1.o.x * cos(c1.o.y), 0);
}
#define PI 3.1415926535
#define met (1.0 * (0.2 + 1.6 * mando1))
#define sec (50.0 * (0.2 + 1.6 * mando2))
#define w    1.0
#define dt   0.001
#define dth  dt * w
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord.xy/iResolution.yy-vec2(0.5);
	float r = length(uv) * met;
	float ang = atan(-uv.y,uv.x) + r*iTime * sec;
    coord c1;
    polecoord(c1, r, ang * PI / 180.);
    coord c2;
    polecoord(c2, r, dth + ang * PI / 180.);
    vec3 v = vec3(0.0, w, 0.0);
    vec3 dv = (mul(c2,v) - mul(c1,v)) ;
    vec3 a = dv / dt;
    fragColor = vec4(a,1.0);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando3 - 0.5) * 2.0);
    p = p / z;
    float a = (mando4 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    mainImage_orig(fragColor, p + c0);
}
