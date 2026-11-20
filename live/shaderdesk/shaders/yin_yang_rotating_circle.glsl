// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that renders a yin-yang symbol with rotating circles and a gradient background.
vec2 currentCoords;
struct circle{
    vec2 m_Center;
    float m_Radius;
};
bool IsInside(circle _circle){
    float _magnitude = length(currentCoords.xy - _circle.m_Center);
    return _magnitude <= _circle.m_Radius;
}
bool IsLeft(vec2 _line){
    return cross(vec3(currentCoords, 0.0), vec3(_line, 0.0)).z >= 0.0;
}
vec2 Rotate(vec2 _vec, float _angle){
    return mat2(cos(_angle), -sin(_angle), sin(_angle), cos(_angle)) * _vec;
}
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord )
{
    currentCoords = fragCoord * 2.0 - iResolution.xy;
    vec2 nResolution = iResolution.xy * 2.0;
    vec2 upVector = vec2(0.0, 1.0);
    float gradient = -1.0 * ((length(currentCoords) / (length(nResolution) / 2.0)) - 1.0);
    circle yinYang = circle(vec2(0.0, 0.0), 0.9 * nResolution.y / 2.0);
    circle bigYin = circle(vec2(0.0, yinYang.m_Radius / 2.0), yinYang.m_Radius / 2.0);
    circle smallYin = circle(bigYin.m_Center, bigYin.m_Radius * 0.3);
    circle bigYang = circle(vec2(0.0, -yinYang.m_Radius / 2.0), yinYang.m_Radius / 2.0);
    circle smallYang = circle(bigYang.m_Center, bigYang.m_Radius * 0.3);
    bigYin.m_Center = Rotate(bigYin.m_Center, -iTime);
    smallYin.m_Center = Rotate(smallYin.m_Center, -iTime);
    bigYang.m_Center = Rotate(bigYang.m_Center, -iTime);
    smallYang.m_Center = Rotate(smallYang.m_Center, -iTime);
    upVector = Rotate(upVector, -iTime);
    if(!IsInside(yinYang)){
        fragColor = vec4(gradient, 0.0, 0.0, 1.0);
    }else{
        if((IsInside(bigYin) && !IsInside(smallYin)) ||
           (!IsInside(bigYin) && !IsInside(bigYang) && IsLeft(upVector)) ||
           IsInside(smallYang)){
            fragColor = vec4(0.0, 0.0, 0.0, 1.0);
        }else{
            fragColor = vec4(1.0, 1.0, 1.0, 1.0);
        }
    }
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
