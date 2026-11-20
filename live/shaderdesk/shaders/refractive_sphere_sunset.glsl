// Mando: 3 = Zoom
// Mando: 4 = Rotacion
// Mando: 1 = Sphere Radius
// Mando: 2 = Floor Speed
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that renders a refractive sphere hovering above a black and white checkered floor with a sunset gradient in the background, using ray marching techniques for refraction.
void mainImage_orig(out vec4 fragColor, in vec2 fragCoord)
{
    vec2 uv = (fragCoord.xy / iResolution.xy) * 2.0 - 1.0;
    uv.x *= iResolution.x / iResolution.y;
    vec3 camPos = vec3(0.0, 1.0, -3.0);
    vec3 rayDir = normalize(vec3(uv, 1.0));
    vec3 bg = mix(vec3(1.0, 0.5, 0.0), vec3(0.1, 0.15, 0.3), uv.y * 0.5 + 0.5);
    float time = iTime * 0.5;
    float floorSpeed = 2.0 * (0.2 + 1.6 * mando2);
    float floorPosZ = mod(floorSpeed * time, 4.0) - 2.0;
    float t = (0.0 - camPos.y) / rayDir.y;
    vec3 hitPos = camPos + t * rayDir;
    hitPos.z -= floorPosZ;
    vec3 floorColor = mod(floor(hitPos.x * 0.5) + floor(hitPos.z * 0.5), 2.0) < 1.0 ? vec3(0.0) : vec3(1.0);
    vec3 sphereCenter = vec3(0.0, 1.0 + sin(iTime) * 0.5, 0.0);
    float sphereRadius = 1.0 * (0.2 + 1.6 * mando1);
    vec3 oc = camPos - sphereCenter;
    float b = dot(oc, rayDir);
    float c = dot(oc, oc) - sphereRadius * sphereRadius;
    float h = b * b - c;
    if (h > 0.0)
    {
        float tSphere = -b - sqrt(h);
        vec3 sphereHitPos = camPos + tSphere * rayDir;
        vec3 normal = normalize(sphereHitPos - sphereCenter);
        vec3 refractedRay = refract(rayDir, normal, 1.0 / 1.05);
        float refractedT = (0.0 - (sphereHitPos.y - 1.0)) / refractedRay.y;
        vec3 refractedHitPos = sphereHitPos + refractedT * refractedRay;
        refractedHitPos.z -= floorPosZ;
        vec3 refractedColor = mod(floor(refractedHitPos.x * 0.5) + floor(refractedHitPos.z * 0.5), 2.0) < 1.0 ? vec3(0.0) : vec3(1.0);
        refractedColor = mix(refractedColor, bg, 0.5);
        bg = mix(bg, refractedColor, 0.9);
    }
    else
    {
        bg = mix(bg, floorColor, smoothstep(0.0, 0.5, t));
    }
    fragColor = vec4(bg, 1.0);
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
