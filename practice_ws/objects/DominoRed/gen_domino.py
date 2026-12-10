"""ドミノ（赤・緑・青）を Coke と同じ構成で生成する。
使い方: python3 gen_domino.py <objects ディレクトリ>
出力: <objects>/Domino{Red,Green,Blue}/{DominoX.proto, meshes/domino.obj, meshes/domino.mtl, materials/domino.png}
"""
import math, sys, os, itertools
from PIL import Image

# 厚さ(X), 幅(Y, グリッパーで挟む方向), 高さ(Z), 面取り  [m]
T, W, H, C = 0.020, 0.050, 0.100, 0.0025
MASS = 0.050
COLORS = {"Red": (1, 0, 0), "Green": (0, 1, 0), "Blue": (0, 0, 1)}

a, b, h = T/2, W/2, H/2
signs = [-1, 1]
P = {}
for sx, sy, sz in itertools.product(signs, repeat=3):
    P[(sx,sy,sz,'x')] = (sx*a, sy*(b-C), sz*(h-C))
    P[(sx,sy,sz,'y')] = (sx*(a-C), sy*b, sz*(h-C))
    P[(sx,sy,sz,'z')] = (sx*(a-C), sy*(b-C), sz*h)
faces = []
for ax, i in (('x',0),('y',1),('z',2)):
    for s in signs:
        faces.append([k for k in P if k[3]==ax and k[i]==s])
axes = ['x','y','z']
for i, j in ((0,1),(0,2),(1,2)):
    for si in signs:
        for sj in signs:
            faces.append([k for k in P if k[i]==si and k[j]==sj and k[3] in (axes[i],axes[j])])
for s in itertools.product(signs, repeat=3):
    faces.append([s+(ax,) for ax in axes])

sub = lambda u,v: [u[0]-v[0],u[1]-v[1],u[2]-v[2]]
cross = lambda u,v: [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]
dot = lambda u,v: sum(x*y for x,y in zip(u,v))
norm = lambda u: [x/math.sqrt(dot(u,u)) for x in u]
keys = list(P); idx = {k:n+1 for n,k in enumerate(keys)}
out_f, normals = [], []
for f in faces:
    pts = [P[k] for k in f]
    c = [sum(p[i] for p in pts)/len(pts) for i in range(3)]
    n = norm(cross(sub(pts[1],pts[0]), sub(pts[2],pts[0])))
    if dot(n, c) < 0: n = [-x for x in n]
    u = norm(sub(pts[0], c)); v = cross(n, u)
    f = sorted(f, key=lambda k: math.atan2(dot(sub(P[k],c),v), dot(sub(P[k],c),u)))
    normals.append(n); out_f.append(f)

def write_obj(path):
    vts, lines = [], []
    for n, f in enumerate(out_f):
        d = max(range(3), key=lambda i: abs(normals[n][i]))   # 箱投影で UV
        ua, va = [i for i in range(3) if i != d]
        ext = (a, b, h)
        refs = []
        for k in f:
            p = P[k]
            vts.append(((p[ua]/ext[ua]+1)/2, (p[va]/ext[va]+1)/2))
            refs.append(f"{idx[k]}/{len(vts)}/{n+1}")
        lines.append("f " + " ".join(refs))
    with open(path, "w") as o:
        o.write(f"# Domino {T*1000:g}x{W*1000:g}x{H*1000:g} mm, chamfer {C*1000:g} mm, origin = bottom center, Z up\n")
        o.write("mtllib domino.mtl\no Domino\n")
        for k in keys:
            x, y, z = P[k]; o.write(f"v {x:.6f} {y:.6f} {z+h:.6f}\n")
        for uv in vts: o.write("vt %.6f %.6f\n" % uv)
        for nn in normals: o.write("vn %.6f %.6f %.6f\n" % tuple(nn))
        o.write("usemtl Domino\ns off\n" + "\n".join(lines) + "\n")

MTL = """newmtl Domino
Ns 96.078431
Ka 1.000000 1.000000 1.000000
Kd {r:.6f} {g:.6f} {b:.6f}
Ks 0.200000 0.200000 0.200000
Ke 0.000000 0.000000 0.000000
Ni 1.000000
d 1.000000
illum 2
map_Kd ../materials/domino.png
"""

PROTO = """#VRML_SIM R2025a utf8
# {jp}のドミノ（厚さ {t:g} mm × 幅 {w:g} mm × 高さ {hh:g} mm、稜を {c:g} mm 面取り）。
# 立てた状態で、幅 {w:g} mm の短辺方向（Y 軸方向）を TurtleBot3 Lime のグリッパー
# （指先内面間隔 約 22〜80 mm）で挟む想定。原点 = 底面中央、Z 軸上向き。
# 色は Coke と同じく materials/domino.png のテクスチャ（と .mtl の Kd / map_Kd）で付ける。
# このファイルは gen_domino.py で生成。

PROTO Domino{name} [
  field SFVec3f    translation 0 0 0
  field SFRotation rotation    0 0 1 0
  field SFString   name        "domino_{low}"
]
{{
  Solid {{
    translation IS translation
    rotation IS rotation
    name IS name
    children [
      Shape {{
        appearance PBRAppearance {{
          baseColorMap ImageTexture {{
            url [ "./materials/domino.png" ]
          }}
          roughness 0.5
          metalness 0
        }}
        geometry Mesh {{
          url [ "./meshes/domino.obj" ]
        }}
      }}
    ]
    boundingObject Pose {{
      translation 0 0 {half:.3f}
      children [
        Box {{
          size {T:.3f} {W:.3f} {H:.3f}
        }}
      ]
    }}
    physics Physics {{
      density -1
      mass {mass:.3f}
    }}
  }}
}}
"""
JP = {"Red": "赤", "Green": "緑", "Blue": "青"}

root = sys.argv[1]
for name, rgb in COLORS.items():
    d = os.path.join(root, f"Domino{name}")
    os.makedirs(os.path.join(d, "meshes"), exist_ok=True)
    os.makedirs(os.path.join(d, "materials"), exist_ok=True)
    write_obj(os.path.join(d, "meshes", "domino.obj"))
    with open(os.path.join(d, "meshes", "domino.mtl"), "w") as o:
        o.write(MTL.format(r=rgb[0], g=rgb[1], b=rgb[2]))
    Image.new("RGB", (64, 64), tuple(int(x*255) for x in rgb)).save(os.path.join(d, "materials", "domino.png"))
    with open(os.path.join(d, f"Domino{name}.proto"), "w") as o:
        o.write(PROTO.format(jp=JP[name], name=name, low=name.lower(), t=T*1000, w=W*1000, hh=H*1000,
                             c=C*1000, half=H/2, T=T, W=W, H=H, mass=MASS))
    print("wrote", d)
