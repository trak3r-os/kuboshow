// Twister Bar
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = Twist amount
// Mando: 2 = Rotation speed
// Mando: 3 = Bar width
// Mando: 4 = Palette shift
// Descripcion: A vertical multi-faced bar that twists around its axis with a sine-modulated angle, drawn analytically per scanline.

const float PI = 3.141592653589793;

vec3 hsv2rgb(vec3 c) {
    vec4 K = vec4(1.0, 2.0 / 3.0, 1.0 / 3.0, 3.0);
    vec3 p = abs(fract(c.xxx + K.xyz) * 6.0 - K.www);
    return c.z * mix(K.xxx, clamp(p - K.xxx, 0.0, 1.0), c.y);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = (fragCoord - 0.5 * iResolution.xy) / iResolution.y;
    
    // Background: dark vertical gradient
    float bgGrad = smoothstep(-0.5, 0.5, uv.y);
    vec3 bgCol = mix(vec3(0.02, 0.02, 0.05), vec3(0.1, 0.1, 0.15), bgGrad);
    
    // Knob mappings
    float twistAmt = mix(0.5, 3.0, mando1);       // Twist amount (radians)
    float rotSpeed = mix(0.2, 2.0, mando2);       // Rotation speed
    float barWidth = mix(0.1, 0.4, mando3);       // Bar half-width
    float palShift = mando4;                       // Palette shift (0..1)
    
    float time = iTime * rotSpeed;
    
    // Bar parameters
    float barTop = 0.45;
    float barBottom = -0.45;
    
    // Only process pixels within the bar's vertical range and horizontal vicinity
    if (uv.y > barTop || uv.y < barBottom) {
        fragColor = vec4(bgCol, 1.0);
        return;
    }
    
    // Normalized height (0 at bottom, 1 at top)
    float hNorm = (uv.y - barBottom) / (barTop - barBottom);
    
    // Twist angle: base rotation + sine modulation along height
    float twistAngle = time + twistAmt * sin(hNorm * PI * 2.0 + time * 0.5);
    
    // Bar cross-section: square with half-width w
    float w = barWidth;
    
    // The 4 faces of the square bar. Each face has a normal in the local frame.
    // Face 0: right (+x), Face 1: top (+y), Face 2: left (-x), Face 3: bottom (-y)
    // In local coords, face normals are (1,0), (0,1), (-1,0), (0,-1)
    // After rotation by twistAngle, the face edges in the x-z plane are:
    // For a square centered at origin with half-width w:
    // The 4 corners are at (w,w), (-w,w), (-w,-w), (w,-w) in local x-z
    // After rotation by angle a, corner (x,z) -> (x*cos(a)-z*sin(a), x*sin(a)+z*cos(a))
    
    float ca = cos(twistAngle);
    float sa = sin(twistAngle);
    
    // Project the 4 corners onto the x-axis (screen x) after rotation
    // Corner 0: (w, w) -> x = w*ca - w*sa = w*(ca - sa)
    // Corner 1: (-w, w) -> x = -w*ca - w*sa = -w*(ca + sa)
    // Corner 2: (-w, -w) -> x = -w*ca + w*sa = w*(sa - ca)
    // Corner 3: (w, -w) -> x = w*ca + w*sa = w*(ca + sa)
    
    float c0x = w * (ca - sa);
    float c1x = -w * (ca + sa);
    float c2x = w * (sa - ca);
    float c3x = w * (ca + sa);
    
    // The 4 faces project to intervals on the x-axis. We need to find which face is visible at uv.x.
    // A face is visible if its normal has a positive z-component after rotation (facing the viewer).
    // Face normals after rotation:
    // Face 0 (right, local normal (1,0)): rotated normal = (ca, sa). z-component = sa. Visible if sa > 0.
    // Face 1 (top, local normal (0,1)): rotated normal = (-sa, ca). z-component = ca. Visible if ca > 0.
    // Face 2 (left, local normal (-1,0)): rotated normal = (-ca, -sa). z-component = -sa. Visible if sa < 0.
    // Face 3 (bottom, local normal (0,-1)): rotated normal = (sa, -ca). z-component = -ca. Visible if ca < 0.
    
    // Each visible face spans between two adjacent corners in the x-projection.
    // Face 0 (right): between corner 0 and corner 3. x-range: [min(c0x,c3x), max(c0x,c3x)]
    // Face 1 (top): between corner 1 and corner 0. x-range: [min(c1x,c0x), max(c1x,c0x)]
    // Face 2 (left): between corner 2 and corner 1. x-range: [min(c2x,c1x), max(c2x,c1x)]
    // Face 3 (bottom): between corner 3 and corner 2. x-range: [min(c3x,c2x), max(c3x,c2x)]
    
    // Determine which face is at uv.x
    float faceId = -1.0;
    float faceShade = 0.0;
    
    // Check each visible face
    // Face 0: visible if sa > 0, spans c0x to c3x
    if (sa > 0.0) {
        float lo = min(c0x, c3x);
        float hi = max(c0x, c3x);
        if (uv.x >= lo && uv.x <= hi) {
            faceId = 0.0;
            // Shading: dot product of face normal with light direction
            // Light from upper-left: normalize(vec3(-0.5, 0.5, 1.0))
            // Face 0 rotated normal: (ca, sa) in x-z, y-component is 0
            // Light z-component is 1.0, x is -0.5
            // dot = ca*(-0.5) + sa*1.0 = sa - 0.5*ca
            faceShade = clamp(sa - 0.5 * ca, 0.2, 1.0);
        }
    }
    
    // Face 1: visible if ca > 0, spans c1x to c0x
    if (ca > 0.0) {
        float lo = min(c1x, c0x);
        float hi = max(c1x, c0x);
        if (uv.x >= lo && uv.x <= hi) {
            faceId = 1.0;
            // Face 1 rotated normal: (-sa, ca) in x-z
            // dot = (-sa)*(-0.5) + ca*1.0 = 0.5*sa + ca
            faceShade = clamp(0.5 * sa + ca, 0.2, 1.0);
        }
    }
    
    // Face 2: visible if sa < 0, spans c2x to c1x
    if (sa < 0.0) {
        float lo = min(c2x, c1x);
        float hi = max(c2x, c1x);
        if (uv.x >= lo && uv.x <= hi) {
            faceId = 2.0;
            // Face 2 rotated normal: (-ca, -sa) in x-z
            // dot = (-ca)*(-0.5) + (-sa)*1.0 = 0.5*ca - sa
            faceShade = clamp(0.5 * ca - sa, 0.2, 1.0);
        }
    }
    
    // Face 3: visible if ca < 0, spans c3x to c2x
    if (ca < 0.0) {
        float lo = min(c3x, c2x);
        float hi = max(c3x, c2x);
        if (uv.x >= lo && uv.x <= hi) {
            faceId = 3.0;
            // Face 3 rotated normal: (sa, -ca) in x-z
            // dot = sa*(-0.5) + (-ca)*1.0 = -0.5*sa - ca
            faceShade = clamp(-0.5 * sa - ca, 0.2, 1.0);
        }
    }
    
    if (faceId >= 0.0) {
        // Color per face: 4 distinct hues, shifted by palShift and modulated by height
        float hueBase = faceId * 0.25 + palShift + hNorm * 0.1;
        vec3 faceCol = hsv2rgb(vec3(fract(hueBase), 0.8, 1.0));
        
        // Apply shading
        vec3 finalCol = faceCol * faceShade;
        
        // Add a subtle edge highlight
        float edgeDist = 0.0;
        if (faceId == 0.0) {
            float lo = min(c0x, c3x);
            float hi = max(c0x, c3x);
            edgeDist = min(uv.x - lo, hi - uv.x) / (hi - lo + 0.001);
        } else if (faceId == 1.0) {
            float lo = min(c1x, c0x);
            float hi = max(c1x, c0x);
            edgeDist = min(uv.x - lo, hi - uv.x) / (hi - lo + 0.001);
        } else if (faceId == 2.0) {
            float lo = min(c2x, c1x);
            float hi = max(c2x, c1x);
            edgeDist = min(uv.x - lo, hi - uv.x) / (hi - lo + 0.001);
        } else {
            float lo = min(c3x, c2x);
            float hi = max(c3x, c2x);
            edgeDist = min(uv.x - lo, hi - uv.x) / (hi - lo + 0.001);
        }
        
        float edgeGlow = smoothstep(0.0, 0.15, edgeDist);
        finalCol = mix(finalCol * 1.3, finalCol, edgeGlow);
        
        fragColor = vec4(finalCol, 1.0);
    } else {
        fragColor = vec4(bgCol, 1.0);
    }
}
