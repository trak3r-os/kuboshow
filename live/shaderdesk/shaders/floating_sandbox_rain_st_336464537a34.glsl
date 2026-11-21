// Título: Floating Sandbox Rain
// Autor: GabrieleGiuseppini
// Copied from https://www.shadertoy.com/view/3ddSz4
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // Normalized pixel coordinates (from 0 to 1)
    vec2 uv = fragCoord/iResolution.xy;
    uv.y /= (iResolution.x / iResolution.y); // obey aspect ratio
    
    float paramRainDensity = 1.; //.3;    
    float paramTime = float(iFrame) / 10.;
    
    
    //
    // ---------------------------------------------
    //
    
    #define RainSpatialDensityX 45.
    #define RainSpatialDensityY 30.
    #define RainMaxDensity .4
    #define RainSpeed 7.
    #define DropletLength .9
    #define DropletWidth .08
    
    vec2 scaledUV = uv * vec2(RainSpatialDensityX, RainSpatialDensityY);
        
    // Calculate tile X coordinate
    float tileX = floor(scaledUV.x);
    
	// Offset Y based off time, and in two different ways to provide 
    // a sense of depth
    scaledUV.y += 
        paramTime 
        * RainSpeed 
        * (.8 + mod(tileX, 3.) * .1);
                
    // Offset Y randomly based off its tile X coordinate
    scaledUV.y += 407.567 * fract(351.5776456 * tileX);
    
    // Calculate tile Y coordinate
    float tileY = floor(scaledUV.y);
    
    // Decide whether tile is turned off
    float randOnOff = fract(sin(tileX * 71. + tileY * 7.));
    float onOffThickness = 1. - step(paramRainDensity * RainMaxDensity, randOnOff);
    
    //if (onOffThickness == 0.)
    //    discard;
    
    // Calculate coords within the tile
    vec2 inTile = fract(scaledUV);
    
    // Shuffle tile center X based on its tile coordinates
    float rand = fract(sin(77.7 * tileY + 7.7 * tileX));
    float tileCenterX = .5 + (abs(rand) - .5) * (1. - DropletWidth);
        
    // Distance from center of tile
    float xDistance = abs(tileCenterX - inTile.x);
    float yDistance = abs(.5 - inTile.y);
    	    
    // Thickness of droplet:
    //    > 0.0 only within Width
    //    ...with some tile-specific randomization
    float clampedXDistance = smoothstep(.0, DropletWidth, xDistance);
    float dropletThickness = (1. - clampedXDistance) * smoothstep(1. - DropletLength + rand/2.4, 1., 1. - yDistance);
    
    // TODOTEST
    vec2 dropletHead = vec2(tileCenterX, .2);
    dropletThickness = 1.0 * mix(
        dropletThickness, 
        1. - min(1., distance(inTile, dropletHead)),
        0.);
    //dropletThickness = 1. - min(1., distance(inTile, dropletHead));
    
    
    //
    // ---------------------------------------------
    //

    // Turning off tiles
    dropletThickness *= onOffThickness;
    
    //vec3 c = mix(vec3(.5, .7, .95), vec3(dropletThickness), smoothstep(.4, 1., dropletThickness));
    vec3 c = mix(vec3(.5, .7, .95), vec3(1.), smoothstep(.4, 1., dropletThickness));

    // Output to screen
    fragColor = vec4(c, 1.);
}
