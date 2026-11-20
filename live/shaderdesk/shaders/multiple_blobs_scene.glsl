// Mando: 3 = Zoom
// Mando: 4 = Rotacion
// Mando: 1 = Size
// Mando: 2 = Border Size
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: This is a fragment shader that implements a simple 3D scene with multiple blobs, where each blob is represented by a sphere with a different position and size. The shader calculate
#define time iTime
float shade;
float dist(vec2 x, vec3 y) {
    float a = abs(sqrt(pow((x.x - y.x),2.0) + pow((x.y - y.y),2.0)));
    return a;
}
vec3 position(vec3 deft, vec2 alternative, float speed){
    float move = abs(sin(time * speed));
    vec2 difference = deft.xy - alternative.xy;
    vec2 factor = difference * vec2(move);
    vec2 position = deft.xy - factor;
    return vec3(position,deft.z);
}
float shader(vec3 point, vec2 uv, vec3 post) {
    vec2 lightDist;
	lightDist.x = clamp(abs(point.x - post.x), 0.0, point.z);
    lightDist.y = clamp(abs(point.y - post.y), 0.0, point.z) * -1.0;
	vec2 lightCentre = vec2(point.x,point.y)- vec2(lightDist.x, lightDist.y);
    float diss = dist(lightCentre, vec3(uv, 1.0));
    float percent = diss/ point.z;
    float square = pow(percent,2.0);
    float sha = ((sqrt(square))*-1.0)+1.0;
	return sha;
}
vec4 layer1(vec2 uv, out float shade, vec3 post){
    #define NUM 4
    vec3 point[NUM];
    point[0] = position(vec3(0.1,0.5,0.03),vec2(0.1, 0.1),0.5);
    point[1] = position(vec3(0.3,0.5,0.05),vec2(0.3, 0.1),0.9);
    point[2] = position(vec3(0.5,0.1,0.03),vec2(0.5, 0.5),3.14159);
    point[3] = position(vec3(0.8,0.4,0.09),vec2(0.8, 0.1),0.5);
    shade = 0.0;
    vec4 color = vec4(uv,0.5+0.5*sin(iTime),1.0);
        for(int i = 0; i < NUM; i++){
            float borderSize = 1.02 * (0.2 + 1.6 * mando2);
            float fixedBorder = 0.002;
            float totalRadius = point[i].z * borderSize;
            float totalRadiusFixedBorder = point[i].z + fixedBorder;
            float different = sqrt(pow((uv.x - point[i].x),2.0) + pow((uv.y - point[i].y),2.0));
            vec4 main = vec4(1.0,1.0,1.0,1.0);
            if(different < point[i].z){
            	color = main;
                shade = shader(point[i], uv, post);
            } else if(different < totalRadiusFixedBorder) {
                shade = shader(point[i], uv, post);
            	float radius = point[i].z;
            	vec4 diff = abs(vec4(uv,0.5+0.5*sin(iTime),1.0) -  main);
                float a = dist(uv, point[i]) - point[i].z;
            	float b = a / (totalRadiusFixedBorder - point[i].z);
            	color = main - (diff *vec4(b));
            }
        }
    return color;
}
vec4 layer2(vec4 x, vec2 y, vec3 post) {
    float size = 0.3 * (0.2 + 1.6 * mando1);
    float total = size + 0.3;
    vec4 bright = x + vec4(vec3(0.4), 1.0)  + vec4(vec3(shade),1.0);
    vec4 dark = x - vec4(vec3(1.0), 1.0);
    if (dist(y, post) <= size){
		return bright;
    } else if (dist(y, post) <= total) {
    	float percent = (dist(y, post) - size) / (total - size);
    	vec3 difference = bright.xyz - dark.xyz;
        vec3 color = bright.xyz - (difference * pow(percent, 1.4));
        return vec4( color ,1.0);
    } else {
    	return dark;
    }
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
	vec3 post = vec3(0.2,0.5,1.0);
    vec2 uv = fragCoord.xy / iResolution.x;
    fragColor = layer2(layer1(uv, shade, post), uv, post);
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
