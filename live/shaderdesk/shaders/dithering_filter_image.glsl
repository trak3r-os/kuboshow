// Mando: 2 = Zoom
// Mando: 3 = Rotacion
// Mando: 4 = Desplazar X
// Mando: 1 = Pixsize
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that applies a dithering filter to an image, converting the pixels into different shades of gray based on their brightness and location in the image.
float ditheringFilter(vec2 uv, float gray){
    float pixsize = 2. * (0.2 + 1.6 * mando1);
    float x = floor(uv.x/pixsize);
    float y = floor(uv.y/pixsize);
    const float value = 1.0/7.;
    if(gray < value*1.){
        return 0.0;
    }
    if(gray < value*2.){
        return  mod(x,3.) < 0.99 && mod(y,3.) < 0.99 ? 1.0 : 0.0;
    }
    if(gray < value*3.){
        return mod(x,2.) < 0.99 && mod(y,2.) < 0.99 ? 1.0 : 0.0;
    }
    if(gray < value*4.){
        return mod( x + y, 2.) < 1.0 ? 1.0 : 0.0;
    }
    if(gray < value*5.){
        return mod(x,2.) < 0.99 && mod(y,2.) < 0.99 ? 0.0 : 1.0;
    }
    if(gray < value*6.){
        return mod(x,3.) < 0.99 && mod(y,3.) < 0.99 ? 0.0 : 1.0;
    }
    return 1.0;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = fragCoord / iResolution.y - .5 ; uv.x -= .4 ;
    float l = mod(length(vec2(uv.x -sin(iTime/2.)/2., uv.y)) + cos(iTime)/2. -0.2 , 1.0);
    float dith = ditheringFilter(fragCoord, l);
    fragColor = vec4(dith, dith, dith, 1.0)*0.8;
    fragColor += vec4(0.2, 0.11, 0, 1.0)*1.0;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 c0 = 0.5 * iResolution.xy;
    vec2 p = fragCoord - c0;
    float z = exp2((mando2 - 0.5) * 2.0);
    p = p / z;
    float a = (mando3 - 0.5) * 6.2831853;
    p = mat2(cos(a), -sin(a), sin(a), cos(a)) * p;
    p.x += (mando4 - 0.5) * iResolution.x;
    mainImage_orig(fragColor, p + c0);
}
