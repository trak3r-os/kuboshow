//! iChannel0 = textura:circuitos
// The whole capture input. The scene sets ch0 = video:captura0
void mainImage(out vec4 fragColor, in vec2 fragCoord) { fragColor = vec4(texture(iChannel0, fragCoord / iResolution.xy).rgb, 1.0); }
