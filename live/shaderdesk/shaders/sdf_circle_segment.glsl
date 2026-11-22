// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that renders a circle and segment SDF with varying colors based on the distance and segment length.
float sdCircle( vec2 p, float r ) {
  return length(p) - r;
}
float udSegment( in vec2 p, in vec2 a, in vec2 b ) {
    vec2 ba = b-a;
    vec2 pa = p-a;
    float h =clamp( dot(pa,ba)/dot(ba,ba), 0.0, 1.0 );
    return length(pa-h*ba);
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ) {
    vec2 p = ( 2.0 * fragCoord - iResolution.xy )/ (iResolution.y);
	float d = sdCircle(p, 0.3);
    vec2 v1 = cos( iTime + vec2(0.25,0.25) + 0.0 );
	vec2 v2 = cos( iTime + vec2(0.25,0.25) + 1.0 );
    float s = udSegment(p, v1, v2) - 0.05;
    vec3 col = vec3(1.0) - (sign(d)+sign(s)) * 0.5 * vec3(0.1, 0.4, 0.7);
	col = mix( col, vec3(1.0), 1.0 - smoothstep(0.0, 0.01, abs(d * s)) );
	fragColor = vec4(col,1.0);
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
