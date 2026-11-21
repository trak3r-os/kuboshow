// Título: SprialMove_BabyVersion
// Autor: PaperColor
// Copied from https://www.shadertoy.com/view/XtsBWl
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

//I make this in unity3d first,then implement it here
//Twitter:@LowpolySun

#define float2 vec2
#define float3 vec4
#define float4 vec4
#define frac fract

//This macro is always the same
#define SetUVAndMoveToCenter vec2 uv = fragCoord.xy/iResolution.xy;uv.x*=iResolution.x/iResolution.y;uv.x -= 0.35;uv.y+=0.1;

#define pi 3.141592654
#define tao 2.0*pi
#define width 0.03

#define moveSpeed 0.05
#define angleSpeed pi
#define dotNumber  1.0	

//every timeCycle animation will reset
#define timeCycle 50.0

float lerp(float a,float b,float v)
{
	//clamp to 0 and 1
	if(v>1.0) v=1.0;
	else if(v<0.0) v=0.0;
	return a*(1.0-v)+b*v;
}

vec4 lerp(vec4 a,vec4 b,float v)
{
	float red = lerp(a.r,b.r,v);
	float green = lerp(a.g,b.g,v);
	float blue = lerp(a.b,b.b,v);
	float alpha = lerp(a.a,b.a,v);
	return vec4(red,green,blue,alpha);
}

bool IsInRange(float2 p1,float2 p2,float range)
{
	return length(p1-p2)<range;
}

float totalLength = 0.0;
float time = 0.0;
float lastTime =0.0;

float SprialPattern(float2 uv)
{
	uv = uv*2.0 - 1.0;
    uv*=2.0;
    //float time =log(iTime); //sin(iTime);
	
    time =frac(iTime/timeCycle)*timeCycle;
    
	float moveLength = moveSpeed*time;
	float currentAngle = angleSpeed*time;
	float2 currentPosition = float2(moveLength*cos(currentAngle),moveLength*sin(currentAngle));

	bool b = IsInRange(currentPosition,uv,width);
	if(b) return 1.0;
	return 0.0;
}

float SprialMove(float2 uv,float2 centerPosition,float speedDirection)
{
	uv = uv*2.0 - 1.0;
    uv*=2.0;
    //float time =log(iTime); //sin(iTime);
	
    time =frac(iTime/50.0)*50.0;
    
    if(speedDirection<=0.0)
        speedDirection = -1.0;
    else
        speedDirection =1.0;
    
    
	float moveLength = moveSpeed*time*speedDirection;
	float currentAngle = angleSpeed*time*speedDirection;
	float2 currentPosition =centerPosition + float2(moveLength*cos(currentAngle),moveLength*sin(currentAngle));

	bool b = IsInRange(currentPosition,uv,width);
	
    if(b) return 1.0;
	return 0.0;
}


void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
	SetUVAndMoveToCenter

    
	float finalValue =0.0;
    float dx = iResolution.x/100.0;
    //Change dotNumber here,but trust me,single dot looks better,
    for(float index=-dotNumber;index<dotNumber;index+=1.0)
    {
        finalValue += SprialMove( uv ,float2( index/100.0 , 0.0 ),sin(index));
    }
	
	//float finalValue = moveValue1+moveValue2+moveValue3+moveValue4;

	fragColor = vec4(finalValue,finalValue,finalValue,1.0);
}
