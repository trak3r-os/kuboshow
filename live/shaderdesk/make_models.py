import os
import math
from typing import List, Tuple, Callable

def write_obj(path: str, verts: List[Tuple[float, float, float]],
              normals: List[Tuple[float, float, float]],
              uvs: List[Tuple[float, float]],
              faces: List[Tuple[int, int, int, int, int, int, int, int, int]]) -> None:
    """Write OBJ file with vertices, normals, UVs and faces (indices base 1)"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        for v in verts:
            f.write(f"v {v[0]} {v[1]} {v[2]}\n")
        for vn in normals:
            f.write(f"vn {vn[0]} {vn[1]} {vn[2]}\n")
        for vt in uvs:
            f.write(f"vt {vt[0]} {vt[1]}\n")
        for face in faces:
            f.write(f"f {face[0]}/{face[1]}/{face[2]} {face[3]}/{face[4]}/{face[5]} {face[6]}/{face[7]}/{face[8]}\n")

def surface(fn: Callable[[float, float], Tuple[float, float, float]],
            nu: int, nv: int) -> Tuple[List, List, List, List]:
    """Generate parametric surface with normals by finite differences"""
    verts = []
    normals = []
    uvs = []
    faces = []

    # Generate vertices and UVs
    for i in range(nu):
        u = i / (nu - 1)
        for j in range(nv):
            v = j / (nv - 1)
            verts.append(fn(u, v))
            uvs.append((u, v))

    # Generate normals by finite differences
    for i in range(nu):
        for j in range(nv):
            # Get neighboring points
            x0 = verts[i * nv + j]
            x1 = verts[((i+1)%nu) * nv + j]
            x2 = verts[i * nv + ((j+1)%nv)]

            # Compute tangent vectors
            du = (x1[0]-x0[0], x1[1]-x0[1], x1[2]-x0[2])
            dv = (x2[0]-x0[0], x2[1]-x0[1], x2[2]-x0[2])

            # Cross product for normal
            nx = du[1]*dv[2] - du[2]*dv[1]
            ny = du[2]*dv[0] - du[0]*dv[2]
            nz = du[0]*dv[1] - du[1]*dv[0]

            # Normalize
            length = math.sqrt(nx*nx + ny*ny + nz*nz)
            if length > 0:
                nx, ny, nz = nx/length, ny/length, nz/length
            normals.append((nx, ny, nz))

    # Generate faces
    for i in range(nu - 1):
        for j in range(nv - 1):
            # Vertex indices (base 1)
            v0 = i * nv + j + 1
            v1 = (i + 1) * nv + j + 1
            v2 = (i + 1) * nv + (j + 1) + 1
            v3 = i * nv + (j + 1) + 1

            # Face with v/vt/vn indices
            faces.append((v0, v0, v0, v1, v1, v1, v2, v2, v2))
            faces.append((v0, v0, v0, v2, v2, v2, v3, v3, v3))

    return verts, normals, uvs, faces

def torus(u: float, v: float) -> Tuple[float, float, float]:
    """Torus parametric equation"""
    R = 1.0
    r = 0.3
    theta = 2 * math.pi * u
    phi = 2 * math.pi * v
    x = (R + r * math.cos(phi)) * math.cos(theta)
    y = (R + r * math.cos(phi)) * math.sin(theta)
    z = r * math.sin(phi)
    return (x, y, z)

def icosphere(u: float, v: float) -> Tuple[float, float, float]:
    """Icosphere with 2 subdivisions"""
    # Base icosahedron vertices
    phi = (1 + math.sqrt(5)) / 2
    vertices = [
        (-1, phi, 0), (1, phi, 0), (-1, -phi, 0), (1, -phi, 0),
        (0, -1, phi), (0, 1, phi), (0, -1, -phi), (0, 1, -phi),
        (phi, 0, -1), (phi, 0, 1), (-phi, 0, -1), (-phi, 0, 1)
    ]

    # Subdivide once
    new_verts = []
    for i in range(len(vertices)):
        for j in range(i+1, len(vertices)):
            v1 = vertices[i]
            v2 = vertices[j]
            # Add midpoint
            mid = ((v1[0]+v2[0])/2, (v1[1]+v2[1])/2, (v1[2]+v2[2])/2)
            # Normalize
            length = math.sqrt(mid[0]**2 + mid[1]**2 + mid[2]**2)
            if length > 0:  # Avoid division by zero
                new_verts.append((mid[0]/length, mid[1]/length, mid[2]/length))

    # Combine and select based on u,v
    all_verts = vertices + new_verts
    idx = int(u * (len(all_verts) - 1))
    return all_verts[idx]

def supershape(u: float, v: float) -> Tuple[float, float, float]:
    """Superellipsoid parametric equation"""
    a = 1.0
    b = 1.0
    m = 0.2
    n1 = 0.2
    n2 = 0.2
    n3 = 0.2

    theta = 2 * math.pi * u
    phi = math.pi * v - math.pi/2

    t1 = math.pow(math.fabs(math.cos(m * theta / 4) / a), n2)
    t2 = math.pow(math.fabs(math.sin(m * theta / 4) / b), n3)
    r = math.pow(t1 + t2, -1/n1)

    x = r * math.cos(theta) * math.cos(phi)
    y = r * math.sin(theta) * math.cos(phi)
    z = r * math.sin(phi)

    return (x, y, z)

def trefoil_knot(u: float, v: float) -> Tuple[float, float, float]:
    """Trefoil knot parametric equation"""
    t = 2 * math.pi * u
    x = math.sin(t) + 2 * math.sin(2*t)
    y = math.cos(t) - 2 * math.cos(2*t)
    z = -math.sin(3*t)
    return (x, y, z)

def beveled_cube(u: float, v: float) -> Tuple[float, float, float]:
    """Beveled cube parametric equation"""
    # Cube with rounded edges
    x = math.sin(math.pi * u) * math.cos(math.pi * v)
    y = math.sin(math.pi * u) * math.sin(math.pi * v)
    z = math.cos(math.pi * u)

    # Apply beveling
    bevel = 0.2
    if abs(x) > 1 - bevel and abs(y) > 1 - bevel:
        # Corner bevel
        nx = math.copysign(1, x)
        ny = math.copysign(1, y)
        nz = math.copysign(1, z)
        dx = abs(x) - (1 - bevel)
        dy = abs(y) - (1 - bevel)
        dz = abs(z) - (1 - bevel)
        if dx + dy + dz > 0:
            x = nx * (1 - bevel) + nx * dx / (dx + dy + dz) * bevel
            y = ny * (1 - bevel) + ny * dy / (dx + dy + dz) * bevel
            z = nz * (1 - bevel) + nz * dz / (dx + dy + dz) * bevel

    return (x, y, z)

def terrain(u: float, v: float) -> Tuple[float, float, float]:
    """Wavy terrain parametric equation"""
    x = 10 * (u - 0.5)
    y = 10 * (v - 0.5)
    z = 0.5 * math.sin(x * 0.5) * math.cos(y * 0.5)
    return (x, y, z)

def generate_models():
    models = [
        ("torus.obj", torus, 40, 40),
        ("icosphere.obj", icosphere, 40, 40),
        ("supershape.obj", supershape, 40, 40),
        ("trefoil_knot.obj", trefoil_knot, 40, 40),
        ("beveled_cube.obj", beveled_cube, 40, 40),
        ("terrain.obj", terrain, 40, 40)
    ]

    for name, fn, nu, nv in models:
        path = os.path.join("assets", name)
        verts, normals, uvs, faces = surface(fn, nu, nv)

        # Validate indices
        max_v = len(verts)
        max_vn = len(normals)
        max_vt = len(uvs)
        for face in faces:
            for idx in face:
                assert idx <= max_v, f"Vertex index {idx} exceeds {max_v}"
                assert idx <= max_vn, f"Normal index {idx} exceeds {max_vn}"
                assert idx <= max_vt, f"UV index {idx} exceeds {max_vt}"

        write_obj(path, verts, normals, uvs, faces)
        print(f"Generated {name} with {len(verts)} vertices and {len(faces)} faces")

if __name__ == "__main__":
    generate_models()
