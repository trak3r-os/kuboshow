// Título: 3D coordinate frame
// Autor: etale_cohomology
// Copied from https://www.shadertoy.com/view/MsBfWw
// Licencia: MIT
// Archivo de origen: shaders21k

// Fork of iq's https://www.shadertoy.com/view/Xt3SzX

// What iq calls a "capsule", I call a "3D segment" =) And I THINK this function computes the normal.
// Intersection of a ray and a capped cylinder oriented in an arbitrary direction.
// There's only one sphere involved, not two.
// The MIT License. Copyright © 2016 Inigo Quilez. Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions: The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
// cc center, ca orientation axis, cr thickness, ch length
vec4 segment3d_normal(in vec3 ro, in vec3 rd, in vec3 cc, in vec3 ca, float cr, float ch){
    ca = normalize(ca);
    vec3 oc = ro - cc;
    ch *= .5;

    float card = dot(ca, rd);
    float caoc = dot(ca, oc);

    float a = 1. - card * card;
    float b = dot(oc, rd) - caoc * card;
    float c = dot(oc, oc) - caoc * caoc - cr*cr;
    float h = b * b - a * c;
    if(h < .0)
        return vec4(-1.0);
    float t = (-b-sqrt(h))/a;

    float y = caoc + t * card;  // The ray equation!

    // body
    if(abs(y) < ch)
        return vec4(t, normalize(oc + t * rd - ca * y));

    // caps
    float sy = sign(y);
    oc = ro - (cc + sy * ca * ch);
    b = dot(rd, oc);
    c = dot(oc, oc) - cr * cr;
    h = b * b - c;
    if(h > .0){
        t = -b - sqrt(h);
        return vec4(t, normalize(oc + rd * t));
    }

    return vec4(-1.);
}

vec3 draw_segment3d(vec3 ro, vec3 rd, vec4 segment_nor){
    vec3 segment = vec3(.0);
	if(segment_nor.x > .0){
		vec3 nor = segment_nor.yzw;  // Normal?
		float dif = clamp(dot(nor, vec3(0.57703)), .0, 1. );  // Diffuse?
		float amb = .5 + .5 * dot(nor, vec3(1.));  // Ambient?
		segment = vec3(.2, .3, .4) * amb + vec3(.8, .7, .5) * dif;
	}
    return segment;
}

void mainImage( out vec4 fragColor, in vec2 fragCoord ){
	vec2 uv = (2.*fragCoord - iResolution.xy) / iResolution.y;  // Map pixel y-coordinates to [-1;1]

    // Camera
	vec3 ro = vec3(1.);
    vec3 ta = vec3(.0, .0, .0);
    // Camera matrix
    vec3 ww = normalize(ta - ro);
    vec3 uu = normalize(cross(ww, vec3(.0, 1., .0)));
    vec3 vv = normalize(cross(uu, ww));
	// Create view ray
	vec3 rd = normalize(uv.x * uu + uv.y * vv + 1.5 * ww);

    // Raytrace!
    float grow = sin(iTime);  // Just some animated growth, for fun
	vec4 segment0_nor = segment3d_normal(ro, rd, vec3(.0), vec3(.1, .0, .0), .04, 1. + .3*grow);
    vec4 segment1_nor = segment3d_normal(ro, rd, vec3(.0), vec3(0., .1, .0), .04, 1. + .2*grow);
    vec4 segment2_nor = segment3d_normal(ro, rd, vec3(.0), vec3(0., .0, .1), .04, 1. + .1*grow);

    // Shading/lighting.
    // I don't know how to "merge" the line segments naturally, so that line segment that are
    // closer to the camera take precedence over those that are further away!
    // The max() function doesn't do what I want, either! Help!
    vec3 rgb = vec3(.06);  // Background color!
    rgb += draw_segment3d(ro, rd, segment0_nor);
    rgb += draw_segment3d(ro, rd, segment1_nor);
    rgb += draw_segment3d(ro, rd, segment2_nor);

	fragColor.rgb = vec3(rgb);
}
