// Título: Interaction of colors
// Autor: rrrzzz
// Copied from https://www.shadertoy.com/view/3slyW4
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k



void drawRectangle(float startX, float startY, float h, float w, vec2 uv, vec3 bcol, out vec3 col)
{
	if(distance(uv.x, startX) < w && distance(uv.y, startY) < h/2.){
        	col = bcol;
        }
}

float getSmooth(float threshold, float deviation, float fragCoord){
	return smoothstep(threshold - deviation, threshold + deviation, fragCoord);
}

void GetShape(int shape, vec2 uv, out vec3 col)
{
    vec3 l;
    vec3 r;
    vec3 brickCol;
    float s;

    
    float aspect = iResolution.x / iResolution.y;

    float w;
    float h;
    
   
    	if (shape == 0){
       brickCol = vec3(0.8,0.8,0.7);
        w = .04;
    	h = .45;

    		    
    	l = vec3(.6, 0.8, 0.9);
        r = vec3(.9, .5, .0);
        
        float s = getSmooth(0.5, 0.0005, uv.x);
        col = mix(l,r,s);
        drawRectangle(.25, .5, h, w, uv, brickCol, col);
        drawRectangle(.75, .5, h, w, uv, brickCol, col);    
        }
        
        if (shape == 1){
        brickCol = vec3(147./255.,112./255.,178./255.);
        w = .04;
    	h = .45;

    		    
    	l = vec3(81./255., 43./255., 93./255.);
        r = vec3(160./255., 134./255., 198./255.);
        
         s = getSmooth(0.5, 0.0005, uv.x);
        col = mix(l,r,s);
        drawRectangle(.25, .5, h, w, uv, brickCol, col);
        drawRectangle(.75, .5, h, w, uv, brickCol, col);
        }
        
        if (shape == 2){
        brickCol = vec3(107./255., 187./255., 199./255.);
        w = 1.0;
    	h = 0.5;
        drawRectangle(0.0, 0.75, h, w, uv, brickCol, col);
        
        brickCol = vec3(250./255., 154./255., 22./255.);
		drawRectangle(0.0, 0.25, h, w, uv, brickCol, col);
        
        w = 0.04;
        h = .66;
        brickCol = vec3(190./255., 177./255., 136./255.);
        drawRectangle(.5, .5, h, w, uv, brickCol, col);
        
        brickCol = vec3(17./255., 17./255., 74./255.);
        w = 1.0;
    	h = 0.16666;
        drawRectangle(0.0, 0.57, h, w, uv, brickCol, col);       
        
        brickCol = vec3(221./255., 215./255., 41./255.);
        w = 1.0;
    	h = 0.16666;
        drawRectangle(0.0, 0.41, h, w, uv, brickCol, col);
        }
        
        if (shape == 3){
        vec3 lower = vec3(79./255., 79./255., 79./255.);
        vec3 higher = vec3(237./255., 248./255., 253./255.);
        col = mix(lower, higher, uv.y); 
        
        
        brickCol = vec3(140./255., 144./255., 138./255.);
        w = 0.04;
    	h = 0.66;
        drawRectangle(0.5, 0.5, h, w, uv, brickCol, col);
        }
    	    
    	vec3 lower;	
    	vec3 higher; 
        if (shape == 4){
        lower = vec3(14./255., 14./255., 14./255.);
        higher = vec3(237./255., 248./255., 253./255.);
        col = mix(lower, higher, uv.y); 
        
        
        brickCol = vec3(140./255., 144./255., 138./255.);
        w = 0.04;
    	h = 0.66;
        drawRectangle(0.25, 0.5, h, w, uv, brickCol, col);
        
        brickCol = vec3(140./255., 144./255., 138./255.);
     
        drawRectangle(0.5, 0.5, h, w, uv, brickCol, col);
        
        brickCol = vec3(140./255., 144./255., 138./255.);
    
        drawRectangle(0.75, 0.5, h, w, uv, brickCol, col);
        }
        
        if (shape == 5){
        higher = vec3(127./255., 45./255., 168./255.);
        lower = vec3(83./255., 71./255., 53./255.);          
        
        w = 1.0;
    	h = 0.5;
        drawRectangle(0.0, 0.75, h, w, uv, higher, col);
        drawRectangle(0.0, 0.25, h, w, uv, lower, col);
        
        brickCol == vec3(131./255., 111./255., 106./255.);
        
        w = 0.03;
        h = w * aspect * 2.;
        
     	drawRectangle(0.5, 0.75, h, w, uv, brickCol, col);
        drawRectangle(0.5, 0.25, h, w, uv, brickCol, col);
        }
        
        if (shape == 6){
        higher = vec3(250./255., 248./255., 228./255.);
        lower = vec3(9./255., 184./255., 201./255.);          
        
        w = 1.0;
    	h = 0.5;
        drawRectangle(0.0, 0.75, h, w, uv, higher, col);
        drawRectangle(0.0, 0.25, h, w, uv, lower, col);
        
        brickCol = vec3(224./255., 202./255., 148./255.);
        
        w = 0.03;
        h = w * aspect * 2.;
        w = 0.03 * 1.75;
        
     	drawRectangle(0.5, 0.75, h, w, uv, brickCol, col);
        
        brickCol = vec3(167./255., 194./255., 147./255.);
        
        drawRectangle(0.5, 0.25, h, w, uv, brickCol, col);
        }     
}



void mainImage( out vec4 fragColor, in vec2 fragCoord )
{

    vec2 uv = fragCoord/iResolution.xy;    
	int shape = int(floor(mod(iTime/2.0, 7.0)));
    vec3 col;
    vec3 col1;
    vec3 col2;
    
    GetShape(shape, uv, col1);
    
    shape++;
    shape = shape > 6 ? 0 : shape;
	GetShape(shape, uv, col2);
    
    col = mix(col1, col2, smoothstep(0.0, 1.0,mod(iTime/2.0, 1.0)));
    
    fragColor = vec4(col,1.0);
}
