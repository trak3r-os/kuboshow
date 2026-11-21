// Título: Warp Factor
// Autor: jameswilddev
// Copied from https://www.shadertoy.com/view/4tcGRn
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k


void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 ndc = (fragCoord - iResolution.xy / 2.0) / min(iResolution.x, iResolution.y);
    vec3 lens = normalize(vec3(ndc, 0.05));
	vec3 location = lens * 15.0 + vec3(0.0, 0.0, iTime);
	vec3 cellId = floor(location);
	vec3 relativeToCell = fract(location);
    vec3 locationOfStarInCell = fract(cross(cellId, vec3(2.154, -6.21, 0.42))) * 0.5 + 0.25;
	float star = max(0.0, 10.0 * (0.1 - distance(relativeToCell, locationOfStarInCell)));
	fragColor = vec4(star, star, star, 1.0);
}
