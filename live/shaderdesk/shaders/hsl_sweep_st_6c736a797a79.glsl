// Título: HSL Sweep
// Autor: ccorcos
// Copied from https://www.shadertoy.com/view/lsjyzy
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

// HCL colorspace:
// https://www.shadertoy.com/view/Xt3SDs
const float X = 0.950470;
const float Y = 1.0;
const float Z = 1.088830;

const float t0 = 4.0 / 29.0;
const float t1 = 6.0 / 29.0;
const float t2 = 3.0 * t1 * t1;
const float t3 = t1 * t1 * t1;

float lab_xyz(float t) {
    return t > t1 ? t * t * t : t2 * (t - t0);
}

float xyz_rgb(float x) {
    return x <= 0.0031308 ? 12.92 * x : 1.055 * pow(x, 1.0 / 2.4) - 0.055;
}

vec3 lab2rgb(vec3 lab) {
    float l = lab.x;
    float a = lab.y;
    float b = lab.z;
    float y = (l + 16.0) / 116.0;
    float x = y + a / 500.0;
    float z = y - b / 200.0;
    x = lab_xyz(x) * X;
    y = lab_xyz(y) * Y;
    z = lab_xyz(z) * Z;
    return vec3(
        xyz_rgb( 3.2404542 * x - 1.5371385 * y - 0.4985314 * z),
		xyz_rgb(-0.9692660 * x + 1.8760108 * y + 0.0415560 * z),
        xyz_rgb( 0.0556434 * x - 0.2040259 * y + 1.0572252 * z)
    );
}

vec3 hcl2lab(vec3 hcl) {
    float h = hcl.x;
    float c = hcl.y;
    float l = hcl.z;
    h = radians(h);
    return vec3(l, cos(h) * c, sin(h) * c);
}

vec3 hcl2rgb(vec3 hcl) {
    return lab2rgb(hcl2lab(hcl));
}

vec3 hcl(float h, float c, float l)
{
	return hcl2rgb(vec3(h * 360.0, c * 128.0, l * 100.0));
}

// GLSL Tutorial for reference:
// https://www.shadertoy.com/view/Md23DV
void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
 
    // Compute swirl:
    float hue = iTime * 0.3;

    // Compute rgb:
    vec3 rgb = hcl(hue, 0.66, 0.36);
    fragColor = vec4(rgb, 1.0);
    
    
}
