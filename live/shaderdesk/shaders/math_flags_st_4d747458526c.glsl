// Título: Math_Flags
// Autor: PlauM
// Copied from https://www.shadertoy.com/view/MttXRl
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 color, in vec2 pixCoords )
{
    /*// DRAPEAU FRANCE
    float tier = float(iResolution.x)/3.0;
    
    if (pixCoords.x < tier)
    {
        color = vec4(0.0, 0.0, 1.0, 1.0);
    }
    else if (pixCoords.x < tier*2.0)
    {
        color = vec4(1.0, 1.0, 1.0, 1.0);
    }
    else
    {
        color = vec4(1.0, 0.0, 0.0, 1.0);
    }*/
    
    
    /*// DRAPEAU JAPON
    float centerX = float(iResolution.x)/2.0;
    float centerY = float(iResolution.y)/2.0;
    float rayon = 120.0;
    float distance = sqrt(pow(pixCoords.x-centerX,2.0)+pow(pixCoords.y-centerY,2.0));
    
    color = vec4(1.0, 1.0, 1.0, 1.0);
    if (distance < rayon)
    {
        color = vec4(1.0, 0.0, 0.0, 1.0);
    }*/
    
    
    /*// DRAPEAU JAPON QUI BOUGE
    
    float centerX = float(iResolution.x)/4.0;
    float centerY = float(iResolution.y)/4.0;
    
    float amplitude = 20.0;
    float frequence = 5.0;
    float sinusoide = sin(iTime*frequence)*amplitude; // de base sinusoide varie entre -1 et 1
    float rayon = 100.0 + sinusoide;
    
    float distancePix = sqrt(pow(pixCoords.x-centerX,2.0) + pow(pixCoords.y-centerY,2.0));
    
    color = vec4(1.0, 1.0, 1.0, 1.0);
    if (distancePix < rayon)
    {
        color = vec4(1.0, 0.0, 0.0, 1.0);
    }*/
    
    
    // DRAPEAU JAPON QUI BOUGE ET QUI TOURNE
    vec2 coords = pixCoords/iResolution.xy; // permet d'avoir un repère de notre choix (ici entre 0 et 1)
    // mais ici perte du ratio, et donc choisir que x ou que y
    
    float centerRotatX = float(iResolution.x)/2.0;
    float centerRotatY = float(iResolution.y)/2.0;
    float rayonRotat = 200.0;
    
    float centerX = centerRotatX + rayonRotat*cos(iTime);
    float centerY = centerRotatY + rayonRotat*sin(iTime);
    
    float amplitude = 20.0;
    float frequence = 5.0;
    float sinusoide = sin(iTime*frequence)*amplitude; // de base sinusoide varie entre -1 et 1
    float rayon = 100.0 + sinusoide;
    
    float distanceCenterPix = sqrt(pow(pixCoords.x-centerX,2.0) + pow(pixCoords.y-centerY,2.0));
    //float distanceCenterPix = length(pixCoords-center); //pour center : point (xy)
    
    color = vec4(1.0, 1.0, 1.0, 1.0);
    if (distanceCenterPix < rayon)
    {
        color = vec4(1.0, 0.0, 0.0, 1.0);
    }
}
