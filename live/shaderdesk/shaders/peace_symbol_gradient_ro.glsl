// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that creates a peace symbol with a gradient background and rotating lines.
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 uv = 2.0 *(fragCoord - 0.5 * iResolution.xy) / iResolution.y;
    vec3 col_back = 0.5 + 0.5*cos(iTime+uv.xyx+vec3(0,2,4));
    vec3 col_b  = vec3(0.0);
    vec3 col_w  = vec3(1.0);
    vec3 col  = col_w;
    vec2 centr = vec2(0.0,0.0);
    float r = (cos(iTime * 1.0) + 1.0) * 0.24 +0.5;
    float d = distance(uv,centr);
    float x0 = step(r,d);
    float x1 = step(r-0.1,d);
    float c1  = distance(uv,centr);
    vec2 uvToCenter = uv - centr;
    float angle = (degrees(atan( uvToCenter.x , uvToCenter.y ) + 3.1415) ) / (360.0);
    float angle315 = 315.0/360.0;
    float angle45  = 45.0/360.0;
    float angle180 = 180.0/360.0;
    float angle270 = 270.0/360.0;
    float col_ring = 1.0 - step(x1,x0);
    float rs = step(uv.x,0.05);
    float ls = step(-0.05,uv.x);
    float us = step(uv.y,r);
    float ds = step(-r ,uv.y);
    float line = (rs * ls * us * ds) ;
    col = vec3(line + col_ring);
    float col_d = step(mod((angle315 + angle),1.0),angle270);
    angle = (degrees(atan( uvToCenter.x , uvToCenter.y - 0.12) + 3.1415) ) / (360.0);
    float col_h = step(angle270,mod((angle315 + angle),1.0) );
    col +=  vec3(col_d * col_h);
    float temp = step(x0,r);
    col *= clamp(temp,0.0,1.0);
    col += col_back;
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
