// Título: shutters (101 chars)
// Autor: FabriceNeyret2
// Copied from https://www.shadertoy.com/view/wdBGWz
// Licencia: CC-BY-NC-SA-3.0
// Archivo de origen: shaders21k

void mainImage(out vec4 O, vec2 U) {
    int i = int(iTime);
    abs( 2.*U/iResolution.xy - 1.) [i%2] < fract(-iTime) ? i += 2 : i;
    O[ i % 3 ] ++; }                                       /*






// --- 103 chars

#define mainImage(O,U)                                     \
    int i = int(iTime);                                    \
    O[ ( i + 2* int( abs( 2.*U/iResolution.xy - 1.) [i%2]  \
                     < fract(-iTime) )                     \
       ) %3 ] ++                                          /*






// --- 107 chars (new version)

#define mainImage(O,U)                                     \
    int i = int(iTime);                                    \
    abs(2.*U/iResolution.xy - 1.)[i%2]                     \
      > fract(-iTime) ?  O[i%3]++ : O[(i+2)%3]++          /*






// --- 97 chars (simpler version)

#define mainImage(O,U)                                     \
    int i = int(iTime);                                    \
    abs(2.*U/iResolution.xy - 1.) [i%2]                    \
                    > fract(-iTime) ?  O[i%3]++ : 0.      /*






// --- 122 chars (simpler version)

void mainImage( out vec4 O, vec2 U )
{
    U = 2.*U/iResolution.xy - 1.;
    int i = int(iTime);
    O-=O;
    O[i%3] = float(abs(U[i%2]) > fract(-iTime) );
}

/**/
