// Neon Raycaster
// Autor: kuboshow
// Licencia: MIT
// Mando: 1 = walk speed
// Mando: 2 = turn amount
// Mando: 3 = field of view
// Mando: 4 = palette shift
// Descripcion: Wolfenstein-style 2D raycaster with procedural neon brick walls, floor/ceiling gradients and a smoothly turning camera.

const int MAPW = 16;
const int MAPH = 16;
const int MAXSTEPS = 24;

float hash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

int cellAt(vec2 c) {
    if (c.x < 0.0 || c.y < 0.0 || c.x >= float(MAPW) || c.y >= float(MAPH)) return 1;
    float h = hash21(floor(c));
    if (h < 0.34) return 1;
    return 0;
}

vec3 palette(float t) {
    return clamp(0.5 + 0.5 * cos(6.28318 * (t + vec3(0.0, 0.33, 0.67))), 0.0, 1.0);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 res = iResolution.xy;
    vec2 uv = (fragCoord - 0.5 * res) / res.y;

    float speed = mix(0.15, 1.6, mando1);
    float turnAmt = mix(0.2, 1.4, mando2);
    float fov = mix(0.55, 1.35, mando3);
    float palShift = mix(0.0, 1.0, mando4);

    float t = iTime * speed;
    float ang = t * turnAmt;

    vec2 dir = vec2(cos(ang), sin(ang));
    vec2 pl = vec2(-dir.y, dir.x);

    // smooth looping camera path inside the map
    vec2 pos = vec2(8.0 + 3.0 * cos(t * 0.31), 8.0 + 3.0 * sin(t * 0.23));

    float aspect = res.x / res.y;
    float x = uv.x * aspect;
    float rayDirX = dir.x + pl.x * x / fov;
    float rayDirY = dir.y + pl.y * x / fov;

    vec2 rdx = vec2(rayDirX, rayDirY);
    vec2 rdy = vec2(pos);

    int stepX = (rdx.x < 0.0) ? -1 : 1;
    int stepY = (rdx.y < 0.0) ? -1 : 1;

    float deltaX = (rdx.x == 0.0) ? 1e30 : abs(1.0 / rdx.x);
    float deltaY = (rdx.y == 0.0) ? 1e30 : abs(1.0 / rdx.y);

    int mapX = int(rdy.x);
    int mapY = int(rdy.y);

    float sideDistX = (rdx.x < 0.0) ? (rdy.x - floor(rdy.x)) * deltaX : (floor(rdy.x) + 1.0 - rdy.x) * deltaX;
    float sideDistY = (rdx.y < 0.0) ? (rdy.y - floor(rdy.y)) * deltaY : (floor(rdy.y) + 1.0 - rdy.y) * deltaY;

    int side = 0;
    int hit = 0;
    for (int i = 0; i < MAXSTEPS; i++) {
        if (sideDistX < sideDistY) {
            sideDistX += deltaX;
            mapX += stepX;
            side = 0;
        } else {
            sideDistY += deltaY;
            mapY += stepY;
            side = 1;
        }
        if (cellAt(vec2(float(mapX), float(mapY))) == 1) { hit = 1; break; }
    }

    float perpDist = (side == 0) ? sideDistX - deltaX : sideDistY - deltaY;
    if (perpDist < 0.001) perpDist = 0.001;

    float wallH = 1.0 / perpDist;
    float halfH = 0.5 * wallH;

    vec3 col;
    if (uv.y > -halfH && uv.y < halfH) {
        float wallX = (side == 0) ? rdy.y + perpDist * rdx.y : rdy.x + perpDist * rdx.x;
        wallX -= floor(wallX);

        float brickY = fract(wallX * 3.0);
        float brickRow = floor(wallX * 3.0);
        float offset = (mod(brickRow, 2.0) < 1.0) ? 0.5 : 0.0;
        float brickX = fract(uv.x * aspect * 4.0 + offset);

        float mortar = step(0.92, brickX) + step(0.92, brickY);
        mortar = clamp(mortar, 0.0, 1.0);

        float hue = palShift + wallX * 0.5 + float(side) * 0.15;
        vec3 neon = palette(hue);
        neon *= (1.0 - mortar * 0.6);

        float shade = (side == 1) ? 0.7 : 1.0;
        float fog = clamp(1.0 - perpDist * 0.12, 0.0, 1.0);
        col = neon * shade * fog;
    } else {
        float g = (uv.y > 0.0) ? (uv.y - halfH) : (halfH + uv.y);
        g = clamp(g, 0.0, 1.0);
        vec3 top = palette(palShift + 0.5) * 0.25;
        vec3 bot = palette(palShift + 0.15) * 0.15;
        col = mix(bot, top, g);
    }

    fragColor = vec4(col, 1.0);
}
