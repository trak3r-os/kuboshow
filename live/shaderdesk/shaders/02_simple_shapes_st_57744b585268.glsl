// Título: 02 Simple Shapes
// Autor: waffles
// Copied from https://www.shadertoy.com/view/WtKXRh
// Licencia: CC0-1.0
// Archivo de origen: shaders21k

// Licensed under Creative Commons CC0: https://creativecommons.org/share-your-work/public-domain/cc0/

// More 2D shapes here: https://www.iquilezles.org/www/articles/distfunctions2d/distfunctions2d.htm

mat2 rotateZ(float angleDeg)
{
  // "radians — convert a quantity in degrees to radians"
  float angleRad = radians(angleDeg);
  // http://mathworld.wolfram.com/RotationMatrix.html
  mat2 rot = mat2(vec2(cos(angleRad), sin(angleRad)), vec2(-sin(angleRad), cos(angleRad)));
  return rot;
}

float circle(vec2 coord, float size)
{
  // "length — calculate the length of a vector"
  return length(coord)-size;
}

float rect(vec2 p, vec2 b)
{
    /*
    // "Traditional" CPU way-of-working could look something like this
    for (int y = 0; y < height; y++) {
        for (int x = 0; x < width; x++) {
            plotPixel(positionX + x, positionY + y);
        }
    }

	// GPU way-of-working would then be like
	if (positionX >= x && positionX < x+width
		&& positionY >= y && positionY < y+height) {
		plotPixel(positionX, positionY);
	}
    */

  // "abs — return the absolute value of the parameter"
  vec2 d = abs(p) - b;
  // "min — return the lesser of two values"
  // "max — return the greater of two values"
  return min(max(d.x,d.y),0.0) + length(max(d,0.0));
}

// Note that IQ provides much more efficient way to do this
// however this is to illustrate that more complex shapes
// can be created from simpler shapes
float xcross(vec2 p, vec2 b)
{
  p *= rotateZ(45.0);
  float dist = rect(p, b);

  p *= rotateZ(90.0);
  dist = min(dist, rect(p, b));

  return dist;
}

float triangle(vec2 p, vec2 h)
{
  // https://en.wikipedia.org/wiki/Steiner_tree_problem
  // "sqrt — return the square root of the parameter"
  float steinerRatio = sqrt(3.0)/2.0;
  return max(-h.y,max(abs(p).x*steinerRatio-p.y*0.5,p.y)-h.x*0.5);
}

void mainImage( out vec4 fragColor, in vec2 fragCoord )
{
    // setup coordinates here
    // "uv" refers to UV mapping https://en.wikipedia.org/wiki/UV_mapping
    // just think UV as normalized coordinates in the screen
    // where x is 0.0 - 1.0 and y is 0.0 - 1.0
    vec2 uv = fragCoord.xy / iResolution.xy;
    vec2 aspectRatio = vec2(iResolution.x/iResolution.y, -1.0);
    vec2 coord = aspectRatio * (uv - 0.5);

    // define shapes
    // "d" is for distance.
    // Shape is drawn in later part, when the value is negative :-)
    float d = triangle(coord + vec2(0.4,-0.03), vec2(0.12));
    
    d = min(d,
        // Circle with a hole
        max(circle(coord + vec2(0.12,0.0), 0.1),
        -circle(coord + vec2(0.12,0.0), 0.08))
    );
    d = min(d, xcross(coord + vec2(-0.13,0.0), vec2(0.04,0.1)));
    d = min(d, rect(coord + vec2(-0.4,0.0), vec2(0.09)));
    
    d = min(d, xcross(coord + vec2(-0.13,0.0), vec2(0.04,0.1)));
	
    // Time varying pixel color
    vec3 col = 0.5 + 0.5*cos(iTime+uv.xyx+vec3(0,2,4));

    // Apply shapes
    // " sign returns -1.0 if x is less than 0.0, 0.0 if x is equal to 0.0, and +1.0 if x is greater than 0.0. "
    col = sign(d)*col;
    vec3 shapeColor = vec3(1.0,0.0,0.0);
    if (uv.y > 0.5) {
      //antialiased version
      // "mix — linearly interpolate between two values"
      // "smoothstep performs smooth Hermite interpolation between 0 and 1 when edge0 < x < edge1. This is useful in cases where a threshold function with a smooth transition is desired."
      col = mix(col, shapeColor, 1.0-smoothstep(0.0,0.003,d));
    } else {
      //not antialiased version
      col = mix(col, shapeColor, d > 0.0 ? 0.0 : 1.0);
    }

    fragColor = vec4(col,1.0);
}
