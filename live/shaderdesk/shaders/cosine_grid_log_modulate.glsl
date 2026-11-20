// Mando: 1 = Zoom
// Mando: 2 = Rotacion
// Mando: 3 = Desplazar X
// Mando: 4 = Contraste
// Origen: Shadertoy via dataset seanmemery/shader_dataset (Hugging Face)
// Autor: Shadertoy (autor no incluido en el dataset)
// Licencia: CC-BY-NC-SA 3.0 (por defecto de Shadertoy; solo investigación privada)
// Descripcion: A shader that generates a complex cosine-of-sines grid pattern and applies it to the image using logarithmic calculations, color modulation based on time, and a final hue adjustmen
void mainImage_orig( out vec4 fragColor, in vec2 fragCoord ) {
     vec2 position = (fragCoord.xy/iResolution.xy);
     float cX = position.x - 0.5;
     float cY = position.y - 0.5;
     float newX = log(sqrt(cX*cX + cY*cY));
     float newY = atan(cX, cY);
     float color = 0.0;
     color += cos( newX * cos(iTime / 10.0 ) * 40.0 ) + cos( newX * cos(iTime / 25.0 ) * 10.0 );
     color += cos( newY * cos(iTime / 10.0 ) * 40.0 ) + cos( newY * sin(iTime / 25.0 ) * 10.0 );
     color += tan( newX * sin(iTime / 10.0 ) * 40.0 ) + cos( newY * sin( iTime / 25.0 ) * 10.0 );
     color *= cos(iTime / 10.0 ) * 0.5;
     fragColor = vec4( vec3( color, color * 0.5, sin( color + iTime / 3.0 ) * 0.75 ), 1.0 );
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
