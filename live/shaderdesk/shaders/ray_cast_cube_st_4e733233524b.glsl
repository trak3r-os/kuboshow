// Título: Ray-Cast Cube
// Autor: jt
// Copied from https://www.shadertoy.com/view/Ns23RK
// Licencia: CC0-1.0
// Archivo de origen: shaders21k

// Ray-Cast Cube, written 2021 by JT, license CC0 (public domain)
// https://www.shadertoy.com/view/Ns23RK

#define MAXDIST 1000.0
//#define MAXDIST 1.0 / 0.0

vec3 cubenormal(vec3 v) // position relative to cube center
{
    vec3 s = sign(v);
    vec3 a = abs(v);

    //vec3 n = (a.z > a.y)
    // ?
    // (a.z > a.x) ? vec3(0.0, 0.0, s.z) : vec3(s.x, 0.0, 0.0)
    // :
    // (a.y > a.x) ? vec3(0.0, s.y, 0.0) : vec3(s.x, 0.0, 0.0);

    vec3 n = mix(
        mix(vec3(0.0, 0.0, s.z), vec3(s.x, 0.0, 0.0), step(a.z, a.x)),
        mix(vec3(0.0, s.y, 0.0), vec3(s.x, 0.0, 0.0), step(a.y, a.x)),
        step(a.z, a.y));

    return n;
}

struct intersection
{
    float distance;
    vec3 normal;
};

// source: https://gamedev.stackexchange.com/questions/18436/most-efficient-aabb-vs-ray-collision-algorithms
float rayboxintersect(vec3 raypos, vec3 raydir, vec3 boxmin, vec3 boxmax)
{
    float t1 = (boxmin.x - raypos.x) / raydir.x;
    float t2 = (boxmax.x - raypos.x) / raydir.x;
    float t3 = (boxmin.y - raypos.y) / raydir.y;
    float t4 = (boxmax.y - raypos.y) / raydir.y;
    float t5 = (boxmin.z - raypos.z) / raydir.z;
    float t6 = (boxmax.z - raypos.z) / raydir.z;

    float tmin = max(max(min(t1, t2), min(t3, t4)), min(t5, t6));
    float tmax = min(min(max(t1, t2), max(t3, t4)), max(t5, t6));

    if (tmax < 0.0) // box on ray but behind ray origin
    {
        return MAXDIST;
    }

    if (tmin > tmax) // ray doesn't intersect box
    {
        return MAXDIST;
    }

    return tmin;
}

/*
// source: https://www.scratchapixel.com/lessons/3d-basic-rendering/minimal-ray-tracer-rendering-simple-shapes/ray-box-intersection
float rayboxintersect(vec3 raypos, vec3 raydir, vec3 boxmin, vec3 boxmax)
{
    float tmin = (boxmin.x - raypos.x) / raydir.x;
    float tmax = (boxmax.x - raypos.x) / raydir.x;

    if (tmin > tmax)
    {
        // swap(tmin, tmax);
        float tmp = tmin;
        tmin = tmax;
        tmax = tmp;
    }

    float tymin = (boxmin.y - raypos.y) / raydir.y;
    float tymax = (boxmax.y - raypos.y) / raydir.y;

    if (tymin > tymax)
    {
        // swap(tymin, tymax);
        float tmp = tymin;
        tymin = tymax;
        tymax = tmp;
    }

    if ((tmin > tymax) || (tymin > tmax))
        return MAXDIST; // no intersection

    if (tymin > tmin)
        tmin = tymin;

    if (tymax < tmax)
        tmax = tymax;

    float tzmin = (boxmin.z - raypos.z) / raydir.z;
    float tzmax = (boxmax.z - raypos.z) / raydir.z;

    if (tzmin > tzmax)
    {
        // swap(tzmin, tzmax);
        float tmp = tzmin;
        tzmin = tzmax;
        tzmax = tmp;
    }

    if ((tmin > tzmax) || (tzmin > tmax))
        return MAXDIST; // no intersection

    if (tzmin > tmin)
        tmin = tzmin;

    if (tzmax < tmax)
        tmax = tzmax;

    return tmin;
}
*/
intersection RAYBOXINTERSECT(vec3 raypos, vec3 raydir, vec3 boxmin, vec3 boxmax)
{
    intersection result;
    result.distance = rayboxintersect(raypos, raydir, boxmin, boxmax);
    //result.normal = -raydir; // sky-sphere
    //if(result.distance < MAXDIST) result.normal = cubenormal(raypos + raydir * result.distance - (boxmin + boxmax) / 2.0);

    result.normal = mix(-raydir, cubenormal(raypos + raydir * result.distance - (boxmin + boxmax) / 2.0), step(result.distance, MAXDIST));

    return result;
}


#define PI 3.1415926
#define TAU (2.0 * PI)

void mainImage(out vec4 fragColor, in vec2 fragCoord)
{
    vec2 NDC = 2.0 * fragCoord / iResolution.xy - 1.0;
    NDC.x *= iResolution.x / iResolution.y; // aspect

    float latitude = iTime / 10.0;
    float longitude = iTime;
    //mat2 R = mat2(cos(longitude), sin(longitude),-sin(longitude), cos(longitude));
    mat3 R = mat3(cos(longitude), 0.0, sin(longitude), 0.0, 1.0, 0.0,-sin(longitude), 0.0, cos(longitude));
    mat3 S = mat3(1.0, 0.0, 0.0, 0.0, cos(latitude), sin(latitude), 0.0,-sin(latitude), cos(latitude));

    vec3 raydir = R * S * vec3(NDC, 1.0);
    vec3 raypos = R * S * vec3(0.0, 0.0,-3.5);

    intersection result = RAYBOXINTERSECT(raypos, raydir, vec3(-1.0), vec3(+1.0));

    fragColor = vec4(vec3(0.5 + 0.5 * result.normal), 1.0);
    //fragColor *= 0.5 + 0.5 * sin(5.0 * result.distance * TAU);
    if(result.distance >= MAXDIST)
        fragColor = vec4(0.0, 0.0, 0.5, 1.0);
}
