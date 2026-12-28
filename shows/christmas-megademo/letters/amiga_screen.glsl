// The picture of the Amiga (DemoConfig, 320x256) cut out of the capture and stretched to the whole screen.
// Each scene must set channel 0 (ch0) to video:captura0.
//! iChannel0 = textura:circuitos
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    fragColor = vec4(texture(iChannel0, mix(vec2(0.213, 0.043), vec2(0.853, 0.931), uv)).rgb, 1.0);
}
