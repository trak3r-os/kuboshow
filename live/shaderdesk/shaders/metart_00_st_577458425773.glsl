// Título: metart_00
// Autor: mebemory
// Copied from https://www.shadertoy.com/view/WtXBWs
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void drawGrid(out vec3 color, vec2 uv, float stepCount, vec3 colorLine, vec3 colorAxis, float widthLine)
{    
    if (fract(uv.x*stepCount)< widthLine) 
        color = colorLine;
    if (fract(uv.y*stepCount)< widthLine) 
        color = colorLine;
    
    if (abs(uv.x) < widthLine)
        color = colorAxis;
    if (abs(uv.y) < widthLine)
        color = colorAxis;
}

void drawCircle(out vec3 color, vec2 uv, vec2 centr, float radius, vec3 circleColor)
{
    uv -= centr;
    color = mix(color, circleColor, clamp(mix(50.0, 2.0, (uv.x * uv.x + uv.y * uv.y)*1.0/(radius*radius)), 0.0, 1.0));
}

void drawCircleAdd(out vec3 color, vec2 uv, vec2 centr, float radius, vec3 circleColor)
{
    uv -= centr;
    color = mix(color, color+circleColor*0.5, clamp(mix(2.0,1.0, (uv.x * uv.x + uv.y * uv.y)*1.0/(radius*radius)), 0.0, 1.0));
}


void rotMat2(out vec2 uv, float angle)
{
    float s = sin(angle);
    float c = cos(angle);
	mat2 rotMat = mat2(c , -s,
                       s, c);
    uv = rotMat*uv;
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    float ar = iResolution.y/iResolution.x;
    vec2 uv = fragCoord/iResolution.xy;

    uv -= vec2(0.5+cos(iTime+0.5)*0.05, 0.4+sin(iTime)*0.05);
    uv *=5.0;
    uv.y *=ar;
  	uv.x = fract(uv.x*0.314)*10.0-5.0;
    uv.y = uv.y*10.0*ar;
      
/// background param
	vec3 colorBack = vec3(115.0/255.0,86.0/255.0,81.0/255.0);
/// grid param
    vec3 _colorLine = vec3(191.0/255.0,135.0/255.0,126.0/255.0);   
    vec3 _colorAxis = vec3(117.0/255.0,184.0/255.0,191.0/255.0);  
    
    float _lineWidth = 0.05*ar;
    float _stepCount = 1.0;
    
    float waveMask = 1.0-step(uv.y, abs(sin(sin(sin(iTime*0.5+uv.x*3.14)*2.5+iTime*5.5)*0.5)*0.3));
    float wavePos = sin(iTime*2.25+1.23);
/// circle 1 param
    vec2 _centr = vec2(sin(iTime),cos(iTime)+wavePos);
    float _radius = 1.0+((sin(uv.x*5.0+(iTime*2.0))*0.05+sin(uv.y*5.0+(iTime*2.0))*0.05))*(1.0-waveMask);
    vec3 _circleColor = vec3(185.0/255.0,110.0/255.0,50.0/255.0)+vec3(50.0/255.0, 95.0/255.0, 21.0/255.0)*waveMask;
// circle 2 param
    vec2 _centr2 = vec2(0.0,wavePos);
    float _radius2 = 2.0+(sin(uv.x*5.0+(iTime*2.0))*0.05+sin(uv.y*5.0+(iTime*2.0))*0.05)*(1.0-waveMask);
    vec3 _circleColor2 = vec3(121.0/255.0,107.0/255.0,151.0/255.0)+vec3(35.0/255.0, 45.0/255.0, 61.0/255.0)*waveMask;
// circle 3 param
    vec2 _centr3 = _centr+vec2(sin(iTime*3.14),cos(iTime*3.14))*0.5;
    float _radius3 = 0.5+(sin(uv.x*5.0+(iTime*2.0))*0.05+sin(uv.y*5.0+(iTime*2.0))*0.05)*(1.0-waveMask);
    vec3 _circleColor3 = vec3(0.2, 0.2, 0.2);  
    _circleColor += smoothstep(0.0, 0.5, uv.y*uv.y*0.1+uv.x*uv.x*0.1)*0.5;
    _circleColor2 += vec3(0.0, 0.3, 0.5)*_circleColor2*smoothstep(0.0, 0.5, uv.y*uv.y*0.05+uv.x*uv.x*0.05)*3.0*(waveMask);
    _circleColor2 += vec3(0.5, 0.3, 0.5)*_circleColor2*smoothstep(0.0, 0.5, uv.y*uv.y*0.05+uv.x*uv.x*0.05)*1.5*(1.0-waveMask);
// circle 4 param
    vec2 _centr4 = vec2(-1.0, 1.0+wavePos);
    float _radius4 = 0.45+(sin(uv.x*5.0+(iTime*2.0))*0.05+sin(uv.y*5.0+(iTime*2.0))*0.05)*(1.0-waveMask);
    vec3 _circleColor4 = vec3(0.5, 0.9, 0.9);  

        
    vec3 color = colorBack;
    vec2 offsetWater = 0.5+(sin(2.0*uv+iTime)*0.2);
    vec2 uvWater = uv + offsetWater*(1.0-waveMask);
	drawGrid(color, uvWater, _stepCount, _colorLine, _colorAxis, _lineWidth);
    color = color+mix(vec3(0.1, 0.2, 0.8)*0.5, vec3(0.0, 0.0, 0.0), waveMask);
    color +=vec3(0.4,0.2,0.3)*(1.0-smoothstep(1.1, 0.9, uv.y)*(1.0-waveMask));
    color +=vec3(0.2,0.2,0.2)*(smoothstep(1.1, 0.9, uv.y)*(1.0-waveMask));
    drawCircle(color, uv, _centr2, _radius2, _circleColor2);
    drawCircle(color, uv, _centr, _radius, _circleColor);
    drawCircle(color, uv, _centr3, _radius3, _circleColor3);
    drawCircleAdd(color, uv, _centr4, _radius4, _circleColor4);
    
    
	
    color = mix(color, color*vec3(0.2, 0.2, 0.2), abs(uv.y)*0.1);

    fragColor = vec4(color,1.0);
}
