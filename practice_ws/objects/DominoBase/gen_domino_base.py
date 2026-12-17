"""ドミノ倒し用の台座（R・G・B の置き場所 3 つ）を生成する。
使い方: python3 gen_domino_base.py   （このファイルのあるフォルダに出力）
出力: DominoBase.proto, meshes/domino_base.obj, meshes/domino_base.mtl, materials/domino_base.png

座標: 原点 = 台座底面中央、Z 上向き。ロボット（Lime）は -X 側から +X 向きに近づく。
ドミノは X 方向に一列（手前から R・G・B）。手前の R を +X へ押すと R→G→B と倒れる。
台座の幅（Y）は Lime の左右の車輪の内側間隔より狭いので、車輪は台座の外を通る。
"""
import os
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))

# ---- ドミノ [m] ----
DOMINO = (0.020, 0.050, 0.100)     # 厚さ(X) 幅(Y) 高さ(Z)

# ---- 台座の寸法 [m] ----
PITCH = 0.060                      # ドミノの中心間隔（X）。高さの 6 割
GAP = 0.005                        # ドミノとレールのすき間（Y、片側）
RAIL_T, RAIL_H = 0.005, 0.010      # レールの厚さ(Y)・高さ(色板上面から)
MARGIN_X = 0.020                   # 色板の前後の余白（X）
MARGIN_Y = 0.010                   # レールの外側の余白（Y）
BASE_H = 0.005                     # 台座の厚さ
PAD_X, PAD_H = 0.050, 0.001        # 色板の奥行(X)・厚さ。幅(Y)はレールの内側いっぱい

GRAY = (0.25, 0.25, 0.25)
RAIL_GRAY = (0.45, 0.45, 0.45)
SLOTS = [("R", (1, 0, 0), -PITCH), ("G", (0, 1, 0), 0.0), ("B", (0, 0, 1), +PITCH)]
PALETTE = [("Base", GRAY), ("Rail", RAIL_GRAY)] + [(n, c) for n, c, _ in SLOTS]

# ---- 導出値 ----
RAIL_IN = DOMINO[1] / 2 + GAP                 # レール内側の Y
PAD_Y = 2 * RAIL_IN
BASE_X = 2 * PITCH + PAD_X + 2 * MARGIN_X
BASE_Y = 2 * (RAIL_IN + RAIL_T + MARGIN_Y)
BASE = (BASE_X, BASE_Y, BASE_H)
RAIL_Y = RAIL_IN + RAIL_T / 2                 # レール中心の Y
SLOT_Z = BASE_H + PAD_H                       # ドミノを置く面の高さ


def box(cx, cy, z0, sx, sy, sz):
    """中心(cx,cy)・底面 z0 の直方体 → (頂点8, 面6[(頂点idx4, 法線)])"""
    x0, x1, y0, y1, z1 = cx - sx/2, cx + sx/2, cy - sy/2, cy + sy/2, z0 + sz
    v = [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
    f = [((0,3,2,1),(0,0,-1)), ((4,5,6,7),(0,0,1)), ((0,1,5,4),(0,-1,0)),
         ((2,3,7,6),(0,1,0)), ((1,2,6,5),(1,0,0)), ((3,0,4,7),(-1,0,0))]
    return v, f


# (材質名, 中心x, 中心y, 底面z, サイズ)
PARTS = [("Base", 0, 0, 0, BASE)]
for name, _, x in SLOTS:
    PARTS.append((name, x, 0, BASE_H, (PAD_X, PAD_Y, PAD_H)))
for s in (-1, 1):
    PARTS.append(("Rail", 0, s * RAIL_Y, BASE_H, (BASE_X, RAIL_T, PAD_H + RAIL_H)))


def main():
    os.makedirs(os.path.join(HERE, "meshes"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "materials"), exist_ok=True)
    names = [n for n, _ in PALETTE]

    # ---- OBJ ----
    nidx = {(0,0,-1):1,(0,0,1):2,(0,-1,0):3,(0,1,0):4,(1,0,0):5,(-1,0,0):6}
    with open(os.path.join(HERE, "meshes", "domino_base.obj"), "w") as o:
        o.write("# DominoBase: R/G/B domino row along X, origin = bottom center, Z up\n")
        o.write("mtllib domino_base.mtl\no DominoBase\n")
        for i in range(len(PALETTE)):
            o.write("vt %.6f 0.500000\n" % ((i + 0.5) / len(PALETTE)))
        for nrm in nidx:
            o.write("vn %d %d %d\n" % nrm)
        vbase = 0
        for mat, cx, cy, z0, size in PARTS:
            verts, faces = box(cx, cy, z0, *size)
            for p in verts:
                o.write("v %.6f %.6f %.6f\n" % p)
            t = names.index(mat) + 1
            o.write(f"usemtl {mat}\n")
            for q, nrm in faces:
                o.write("f " + " ".join(f"{vbase+i+1}/{t}/{nidx[nrm]}" for i in q) + "\n")
            vbase += len(verts)

    # ---- テクスチャ（列ごとに色） ----
    img = Image.new("RGB", (64 * len(PALETTE), 64))
    for i, (_, c) in enumerate(PALETTE):
        img.paste(tuple(int(x * 255) for x in c), (64*i, 0, 64*(i+1), 64))
    img.save(os.path.join(HERE, "materials", "domino_base.png"))

    # ---- MTL（Kd × テクスチャ で色が決まるローダー向けに、灰色系は Kd=1） ----
    with open(os.path.join(HERE, "meshes", "domino_base.mtl"), "w") as o:
        for n, c in PALETTE:
            kd = (1, 1, 1) if n in ("Base", "Rail") else c
            o.write(f"newmtl {n}\nKa 1 1 1\nKd {kd[0]:.6f} {kd[1]:.6f} {kd[2]:.6f}\nKs 0.1 0.1 0.1\n"
                    "Ni 1\nd 1\nillum 2\nmap_Kd ../materials/domino_base.png\n\n")

    # ---- PROTO ----
    bo = []
    for _, cx, cy, z0, (sx, sy, sz) in PARTS:
        bo.append(f"        Pose {{\n          translation {cx:.4f} {cy:.4f} {z0 + sz/2:.4f}\n"
                  f"          children [ Box {{ size {sx:.4f} {sy:.4f} {sz:.4f} }} ]\n        }}")
    mm = lambda v: f"{v*1000:g}"
    with open(os.path.join(HERE, "DominoBase.proto"), "w") as o:
        o.write(f"""#VRML_SIM R2025a utf8
# ドミノ倒し用の台座（{mm(BASE_X)} x {mm(BASE_Y)} x {mm(BASE_H)} mm、ダークグレー）。
# ドミノ（{mm(DOMINO[0])} x {mm(DOMINO[1])} x {mm(DOMINO[2])} mm）を X 方向に {mm(PITCH)} mm 間隔で一列に置く。
# 手前（-X）から R・G・B。R を +X へ押すと R→G→B と倒れる。
# 色板: {mm(PAD_X)} x {mm(PAD_Y)} mm。両側（Y）にレール（厚さ {mm(RAIL_T)} mm、色板上面から高さ {mm(RAIL_H)} mm）、
# ドミノとのすき間は片側 {mm(GAP)} mm。レールは倒れる方向（X）をふさがない。
# 幅 {mm(BASE_Y)} mm は Lime の左右の車輪の内側間隔より狭く、車輪は台座の外を通る。
# 原点 = 底面中央、Z 上向き。ロボットは -X 側から +X 向きに近づく。
# ドミノを置く位置（底面中央、台座座標 [m]）:
#   R ({-PITCH:.3f}, 0, {SLOT_Z:.3f})  G (0, 0, {SLOT_Z:.3f})  B ({PITCH:.3f}, 0, {SLOT_Z:.3f})
# 物理なし（静的な Solid）。このファイルは gen_domino_base.py で生成。

PROTO DominoBase [
  field SFVec3f    translation 0 0 0
  field SFRotation rotation    0 0 1 0
  field SFString   name        "domino_base"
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
            url [ "./materials/domino_base.png" ]
            filtering 0
          }}
          roughness 0.7
          metalness 0
        }}
        geometry Mesh {{
          url [ "./meshes/domino_base.obj" ]
        }}
      }}
    ]
    boundingObject Group {{
      children [
{chr(10).join(bo)}
      ]
    }}
  }}
}}
""")
    print(f"base {mm(BASE_X)} x {mm(BASE_Y)} x {mm(BASE_H)} mm, {len(PARTS)} boxes")


if __name__ == "__main__":
    main()
