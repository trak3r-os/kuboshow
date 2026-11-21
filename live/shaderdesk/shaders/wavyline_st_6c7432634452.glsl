// Título: WavyLine
// Autor: nhoughto
// Copied from https://www.shadertoy.com/view/lt2cDR
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k


float frequency = 10.0, epsilon = 0.01, amplitude = 0.4, translation = 0.5, waveSpeed = 2.0;

bool within(float y, float sinX){
    if(abs(y - sinX) < epsilon){
        return true;
    }else{
        return false;
    }
}

vec4 drawLine(vec2 fragCoord){
    vec4 backGround = vec4(1.0, 1.0, 1.0, 1.0);
	vec2 uv = fragCoord.xy / iResolution.xy;
    if(within(uv.y, amplitude * sin(waveSpeed * iTime + frequency * uv.x) + translation)){
        return vec4(0.0, 0.0, 0.0, 1.0);
    }else{
      	return backGround;   
    }
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
	fragColor = drawLine(fragCoord);
}
