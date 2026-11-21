// Título: Box - interaction
// Autor: Bushra
// Copied from https://www.shadertoy.com/view/Ndf3WH
// Licencia: MIT
// Archivo de origen: shaders21k

// The MIT License
// Copyright © 2014 Inigo Quilez
// Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions: The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.



// Ray-Box intersection, by convertig the ray to the local space of the box.
//
// Form http://iquilezles.org/www/articles/intersectors/intersectors.htm
//
// If this was used to raytace many equally oriented boxes (say you are traversing
// a BVH), then the transformations in line 34 and 35 could be skipped, as well as
// the normal computation in line 50. One over the ray direction is usually accessible
// as well in raytracers, so the division would go away in real world applications.


// Other intersectors: http://iquilezles.org/www/articles/intersectors/intersectors.htm
//
// Box:             https://www.shadertoy.com/view/ld23DV

// Other Box functions (http://iquilezles.org/www/articles/boxfunctions/boxfunctions.htm)
//
// Intersection:     https://www.shadertoy.com/view/ld23DV

// http://iquilezles.org/www/articles/boxfunctions/boxfunctions.htm
vec2 iBox( in vec3 ro, in vec3 rd, in mat4 txx, in mat4 txi, in vec3 rad ) 
{
    // convert from ray to box space
	vec3 rdd = (txx*vec4(rd,0.0)).xyz;
	vec3 roo = (txx*vec4(ro,1.0)).xyz;

	// ray-box intersection in box space
    vec3 m = 1.0/rdd;
    vec3 n = m*roo;
    vec3 k = abs(m)*rad;
	
    vec3 t1 = -n - k;
    vec3 t2 = -n + k;

	float tN = max( max( t1.x, t1.y ), t1.z );
	float tF = min( min( t2.x, t2.y ), t2.z );
	
	if( tN > tF || tF < 0.0) return vec2(-1.0);

	vec3 nor = -sign(rdd)*step(t1.yzx,t1.xyz)*step(t1.zxy,t1.xyz);

    // convert to ray space
	
	nor = (txi * vec4(nor,0.0)).xyz;

	return vec2( tN, tF );
}


/*
// http://iquilezles.org/www/articles/boxfunctions/boxfunctions.htm
float sBox( in vec3 ro, in vec3 rd, in mat4 txx, in vec3 rad ) 
{
	vec3 rdd = (txx*vec4(rd,0.0)).xyz;
	vec3 roo = (txx*vec4(ro,1.0)).xyz;

    vec3 m = 1.0/rdd;
    vec3 n = m*roo;
    vec3 k = abs(m)*rad;
	
    vec3 t1 = -n - k;
    vec3 t2 = -n + k;

	float tN = max( max( t1.x, t1.y ), t1.z );
	float tF = min( min( t2.x, t2.y ), t2.z );
	if( tN > tF || tF < 0.0) return -1.0;
	
	return tN;
}
*/

//-----------------------------------------------------------------------------------------

mat4 rotationAxisAngle( vec3 v, float angle )
{
    float s = sin( angle );
    float c = cos( angle );
    float ic = 1.0 - c;

    return mat4( v.x*v.x*ic + c,     v.y*v.x*ic - s*v.z, v.z*v.x*ic + s*v.y, 0.0,
                 v.x*v.y*ic + s*v.z, v.y*v.y*ic + c,     v.z*v.y*ic - s*v.x, 0.0,
                 v.x*v.z*ic - s*v.y, v.y*v.z*ic + s*v.x, v.z*v.z*ic + c,     0.0,
			     0.0,                0.0,                0.0,                1.0 );
}

mat4 translate( float x, float y, float z )
{
    return mat4( 1.0, 0.0, 0.0, 0.0,
				 0.0, 1.0, 0.0, 0.0,
				 0.0, 0.0, 1.0, 0.0,
				 x,   y,   z,   1.0 );
}


void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    vec2 p = (-iResolution.xy + 2.0*gl_FragCoord.xy) / iResolution.y; // iResolution, viewport resolution (in pixels)

    // camera movement	
	float an = iTime;      
	vec3 ro = vec3( 2.5*cos(an), 1.0, 2.5*sin(an) );
    vec3 ta = vec3( 0.0, 0.80, 0.0 );                    //LookAt position

    // camera matrix
    vec3 ww = normalize(ta - ro );                       //calculate forward
    vec3 uu = normalize( cross(ww,vec3(0.0,1.0,0.0) ) ); //calculate right; right = forward cross y
    vec3 vv = normalize( cross(uu,ww));                  //calculate up; up = forward cross right 

    float zoom = 1.80;      //zoom the camera
	// create view ray
	vec3 rd = normalize( p.x*uu + p.y*vv + zoom*ww );

    // rotate and translate box	1: proxy geometry
    float angle = 0.0;
	mat4 rot = rotationAxisAngle( normalize(vec3(1.0,1.0,0.0)), angle );
	mat4 tra = translate( 0.0, 1.0 , 0.0 );
	mat4 txi = tra * rot; 
	mat4 txx = inverse( txi );
    

    // rotate and translate box 2: clip geometry
    float trans = 0.80 * iTime;
    float angle_clip = 0.0;
	mat4 rot_clip = rotationAxisAngle( normalize(vec3(1.0,1.0,0.0)), angle_clip );
	mat4 tra_clip = translate( 1. * cos(trans), 1.0 , 0.0 );
    //mat4 tra_clip = translate( 0.50, 1.0 , 0.0 );
	mat4 txi_clip = tra_clip * rot_clip; 
	mat4 txx_clip = inverse( txi_clip );
    
    // raytrace
	float tmin = 10000.0;
	vec3  nor = vec3(0.0);
	vec3  pos = vec3(0.0);
	
	
	// raytrace box
	vec3 box_proxy = vec3(0.35,0.35,0.35) ;
    vec3 box_clip = vec3(0.2,0.2,0.2) ;
    
    float occ = 1.0;
    vec3  mate;

	vec2 res_proxy = iBox( ro, rd, txx, txi, box_proxy);          //function return near and far distance 
    vec2 res_clip = iBox( ro, rd, txx_clip, txi_clip, box_clip);  //function return near and far distance 
    
    //claculating the intersection position of two boxes (clip and proxy geometry)
    float t_start = max(res_proxy.x, res_clip.x);
    float t_end = min(res_proxy.x, res_clip.x);        
    
    vec3 col;
    
    
    if( res_proxy.x>0.0 && res_proxy.x<tmin && res_clip.x>0.0 && res_clip.x<tmin)
    {
        
        //here ray is starting from the proxy near point and exit in clip far point
        // if  proxy near distance is less than clip far distance
        if(res_proxy.x < res_clip.y)
        {           
            tmin = res_proxy.x; 
            mate = vec3(1.0,1.0,0.0); //yellow, intersection position            
         }  
             
        
        /*
        else if (res_clip.x < res_clip.y)
        {
            tmin = res_clip.x; 
            mate = vec3(1.0,1.0,0.0); //yellow, intersection position
        } */
    } 
    
    //clip
    if( res_clip.x>0.0 && res_clip.x<tmin  )
    {
        tmin = res_clip.x; 
        //nor = res_2.yzw;
		
        // material
        mate = vec3(0.0,1.0,0.0); //green, clip geometry
     }
        
     //proxy
     if( res_proxy.x>0.0 && res_proxy.x<tmin)
     {
        tmin = res_proxy.x; 
        //nor = res.yzw;

        // material
        mate = vec3(1.0,0.0,0.0); //red, proxy geometry  
     }
     
       
    col = vec3(1.0); //background color    	
       
   
    if( tmin<100.0 )
    {      
       col = mate;
    }
    
    //discard non-interaction part of two boxes(clip and proxy geometry)
    /*
    if (t_end <t_start)
    {
      //discard;
      
    }    
    */
        
    
	//col = sqrt( col ); 

	fragColor = vec4( col, 1.0 );
}
