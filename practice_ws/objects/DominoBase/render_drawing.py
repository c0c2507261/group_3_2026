"""DominoBase の完成図を描く。寸法は gen_domino_base.py から読む。
使い方: python3 render_drawing.py drawing.png
"""
import os, sys
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_domino_base as G

OBJ = os.path.dirname(HERE)
COL = dict(G.PALETTE)
mm = lambda v: v * 1000

# Lime の概略寸法（TurtleBot3 Waffle 相当の仮定値）[mm]
LIME_L, LIME_W = 281, 306          # 車体 前後・左右
WHEEL_SEP, WHEEL_D, WHEEL_W = 287, 100, 30
WHEEL_BEHIND_FRONT = 76            # 車輪中心が車体前端から何 mm 後ろか


def load(path, color_of, offset=(0, 0, 0)):
    V, T, m = [], [], None
    for l in open(path):
        p = l.split()
        if not p:
            continue
        if p[0] == "v":
            V.append(np.array(list(map(float, p[1:]))) + offset)
        elif p[0] == "usemtl":
            m = p[1]
        elif p[0] == "f":
            ids = [int(x.split('/')[0]) - 1 for x in p[1:]]
            for i in range(1, len(ids) - 1):
                T.append((V[ids[0]], V[ids[i]], V[ids[i + 1]], color_of(m)))
    return T


def scene():
    tris = load(os.path.join(HERE, "meshes", "domino_base.obj"), lambda m: COL[m])
    full = {"R": "Red", "G": "Green", "B": "Blue"}
    for n, c, x in G.SLOTS:
        c = tuple(.15 + .75 * v for v in c)
        tris += load(os.path.join(OBJ, f"Domino{full[n]}", "meshes", "domino.obj"),
                     lambda m, c=c: c, (x, 0, G.SLOT_Z))
    g, gc = .3, (.88, .88, .88)
    q = [np.array(p) for p in ((-g, -g, 0), (g, -g, 0), (g, g, 0), (-g, g, 0))]
    tris += [(q[0], q[1], q[2], gc), (q[0], q[2], q[3], gc)]
    return tris, gc


def render(tris, gc, eye, target, W=1300, H=900, fov=28):
    eye = np.array(eye, float); f = np.array(target) - eye; f /= np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r); u = np.cross(r, f)
    s = 1 / np.tan(np.radians(fov) / 2)
    img = np.ones((H, W, 3)); zb = np.full((H, W), np.inf)
    gnd = np.zeros((H, W), bool)   # 地面の画素
    L = np.array([-.4, -.3, .85]); L /= np.linalg.norm(L)
    for a, b, c, col in tris:
        n = np.cross(b - a, c - a); nn = np.linalg.norm(n)
        if nn == 0:
            continue
        n /= nn
        if np.dot(n, eye - a) < 0:
            if col != gc:
                continue
            n = -n
        shade = .45 + .55 * max(0, np.dot(n, L))
        P = []
        for p in (a, b, c):
            d = p - eye; z = np.dot(d, f)
            P.append((W/2 + np.dot(d, r)/z*s*H/2, H/2 - np.dot(d, u)/z*s*H/2, z))
        P = np.array(P)
        x0, x1 = int(max(0, P[:, 0].min())), int(min(W - 1, P[:, 0].max())) + 1
        y0, y1 = int(max(0, P[:, 1].min())), int(min(H - 1, P[:, 1].max())) + 1
        if x0 >= x1 or y0 >= y1:
            continue
        X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = P
        den = (by - cy)*(ax - cx) + (cx - bx)*(ay - cy)
        if abs(den) < 1e-12:
            continue
        w0 = ((by - cy)*(X - cx) + (cx - bx)*(Y - cy)) / den
        w1 = ((cy - ay)*(X - cx) + (ax - cx)*(Y - cy)) / den
        w2 = 1 - w0 - w1
        m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        z = 1 / (w0/az + w1/bz + w2/cz)
        sub = zb[y0:y1, x0:x1]; m &= z < sub - 1e-7
        sub[m] = z[m]; img[y0:y1, x0:x1][m] = np.array(col) * shade
        gnd[y0:y1, x0:x1][m] = col == gc
    # 輪郭: 物体どうしの深度の段差と、地面と物体の境目。地面だけの段差は無視する
    # （浅い角度で見た地面は隣の画素との深度差が大きく、帯状に誤検出されるため）
    zz = np.where(np.isinf(zb), 1e3, zb)
    def jump(a, axis):
        d = np.abs(np.diff(a, axis=axis, prepend=np.take(a, [0], axis=axis)))
        return d
    g0 = np.concatenate([gnd[:1], gnd[:-1]], axis=0); g1 = np.concatenate([gnd[:, :1], gnd[:, :-1]], axis=1)
    e = ((jump(zz, 0) > .003) & ~(gnd & g0)) | ((jump(zz, 1) > .003) & ~(gnd & g1))
    img[e] *= .35
    return img


def dim_h(ax, x0, x1, y, txt, fs=9, below=False):
    ax.annotate("", (x0, y), (x1, y), arrowprops=dict(arrowstyle="<->", lw=1, shrinkA=0, shrinkB=0))
    ax.text((x0 + x1)/2, y + (-3 if below else 3), txt, ha="center",
            va="top" if below else "bottom", fontsize=fs)


def dim_v(ax, x, y0, y1, txt, fs=9, left=False):
    ax.annotate("", (x, y0), (x, y1), arrowprops=dict(arrowstyle="<->", lw=1, shrinkA=0, shrinkB=0))
    ax.text(x + (-3 if left else 3), (y0 + y1)/2, txt, ha="right" if left else "left",
            va="center", fontsize=fs)


def main(out):
    tris, gc = scene()
    BX, BY = mm(G.BASE_X), mm(G.BASE_Y)
    fig = plt.figure(figsize=(17, 11))

    # ---- 立体図 ----
    ax = fig.add_axes([0.0, 0.42, 0.5, 0.56])
    ax.imshow(render(tris, gc, (-.42, .30, .30), (0.01, 0, .035))); ax.axis("off")
    ax.set_title("Perspective (robot side = front-left)", fontsize=13, loc="left")

    # ---- 上面図（横 = X: 左が手前(ロボット側), 縦 = Y） + Lime ----
    t = fig.add_axes([0.0, 0.02, 0.62, 0.40]); t.set_aspect("equal"); t.axis("off")
    t.set_title("Top view [mm]  with Lime footprint (approx., TB3 Waffle size)",
                fontsize=12, loc="left")
    bx0 = -BX/2
    # Lime（車体前端を台座の手前端に合わせた位置）
    fx = bx0
    t.add_patch(Rectangle((fx - LIME_L, -LIME_W/2), LIME_L, LIME_W, fc=(.93, .95, .85),
                          ec=(.4, .5, .2), ls="--", lw=1.2))
    t.text(fx - LIME_L/2, 0, "Lime\n(approx.)", ha="center", va="center", fontsize=11, color=(.3, .4, .1))
    wx = fx - WHEEL_BEHIND_FRONT
    for sgn in (-1, 1):
        t.add_patch(Rectangle((wx - WHEEL_D/2, sgn*WHEEL_SEP/2 - WHEEL_W/2), WHEEL_D, WHEEL_W,
                              fc=(.2, .2, .2), ec="k"))
    t.text(wx, WHEEL_SEP/2 + WHEEL_W/2 + 6, "wheel", ha="center", fontsize=8)
    # 車輪の進路（台座の横を通る）
    for sgn in (-1, 1):
        y_in = sgn * (WHEEL_SEP/2 - WHEEL_W/2)
        t.plot([wx + WHEEL_D/2, BX/2 + 30], [y_in, y_in], ":", color=(.2, .2, .2), lw=1)
    # 台座
    t.add_patch(Rectangle((bx0, -BY/2), BX, BY, fc=COL["Base"], ec="k"))
    for sgn in (-1, 1):
        t.add_patch(Rectangle((bx0, sgn*mm(G.RAIL_Y) - mm(G.RAIL_T)/2), BX, mm(G.RAIL_T),
                              fc=COL["Rail"], ec="k", lw=.6))
    for n, c, x in G.SLOTS:
        X = mm(x)
        t.add_patch(Rectangle((X - mm(G.PAD_X)/2, -mm(G.PAD_Y)/2), mm(G.PAD_X), mm(G.PAD_Y), fc=c, ec="k"))
        t.add_patch(Rectangle((X - mm(G.DOMINO[0])/2, -mm(G.DOMINO[1])/2), mm(G.DOMINO[0]),
                              mm(G.DOMINO[1]), fc="white", ec="k", ls="--", lw=.8))
        t.text(X, -BY/2 - 12, n, ha="center", va="center", fontsize=12, weight="bold", color=c)
    t.annotate("push", (mm(G.SLOTS[0][2]) - 12, -12), (mm(G.SLOTS[0][2]) - 70, -70), fontsize=9,
               va="center", ha="right", arrowprops=dict(arrowstyle="->", lw=1.5, color="C3"))
    t.annotate("", (BX/2 + 40, 0), (mm(G.SLOTS[-1][2]) + 15, 0),
               arrowprops=dict(arrowstyle="->", lw=1.5, color="C3"))
    t.text(BX/2 + 44, 0, "falls\n(+X)", va="center", fontsize=9, color="C3")
    # 寸法
    dim_h(t, bx0, BX/2, BY/2 + 22, f"{BX:g}")
    dim_v(t, bx0 - 8, -BY/2, BY/2, f"{BY:g}", left=True)
    dim_h(t, mm(G.SLOTS[0][2]), mm(G.SLOTS[1][2]), -BY/2 - 30, f"pitch {mm(G.PITCH):g}", below=True)
    dim_h(t, mm(G.SLOTS[1][2]), mm(G.SLOTS[2][2]), -BY/2 - 30, f"pitch {mm(G.PITCH):g}", below=True)
    clear = WHEEL_SEP/2 - WHEEL_W/2 - BY/2
    dim_v(t, BX/2 - 20, BY/2, WHEEL_SEP/2 - WHEEL_W/2, f"clearance\n~{clear:.0f}", fs=8)
    t.set_xlim(fx - LIME_L - 10, BX/2 + 95); t.set_ylim(-LIME_W/2 - 15, LIME_W/2 + 15)

    # ---- 断面図（Y-Z, 1 スロット） ----
    sd = fig.add_axes([0.53, 0.47, 0.22, 0.48]); sd.set_aspect("equal"); sd.axis("off")
    sd.set_title("Section across a slot (Y-Z) [mm]\n(gripper fingers come from Y sides)",
                 fontsize=11, loc="left")
    bh, ph, rt, rh = mm(G.BASE_H), mm(G.PAD_H), mm(G.RAIL_T), mm(G.RAIL_H)
    ri, dw, dh = mm(G.RAIL_IN), mm(G.DOMINO[1]), mm(G.DOMINO[2])
    sd.add_patch(Rectangle((-BY/2, 0), BY, bh, fc=COL["Base"], ec="k"))
    sd.add_patch(Rectangle((-ri, bh), 2*ri, ph, fc=COL["G"], ec="k"))
    for sgn in (-1, 1):
        x0 = ri if sgn > 0 else -ri - rt
        sd.add_patch(Rectangle((x0, bh), rt, ph + rh, fc=COL["Rail"], ec="k"))
    z0 = bh + ph
    sd.add_patch(Rectangle((-dw/2, z0), dw, dh, fc=(.6, 1, .6), ec="k", ls="--"))
    sd.text(0, z0 + dh/2, "domino", ha="center", va="center", rotation=90, fontsize=9)
    dim_h(sd, -BY/2, BY/2, -8, f"{BY:g}", below=True)
    dim_h(sd, -dw/2, dw/2, z0 + dh + 4, f"{dw:g}")
    dim_v(sd, BY/2 + 4, 0, bh, f"{bh:g}", fs=8)
    dim_v(sd, BY/2 + 4, z0, z0 + rh, f"rail {rh:g}", fs=8)
    sd.annotate("", (dw/2, z0 + rh + 8), (ri, z0 + rh + 8),
                arrowprops=dict(arrowstyle="<->", lw=.8, shrinkA=0, shrinkB=0))
    sd.annotate(f"gap {mm(G.GAP):g}", ((dw/2 + ri)/2, z0 + rh + 8), (BY/2 - 5, z0 + 40), fontsize=8,
                arrowprops=dict(arrowstyle="-", lw=.6))
    sd.set_xlim(-BY/2 - 10, BY/2 + 35); sd.set_ylim(-22, z0 + dh + 18)

    # ---- 仕様 ----
    clear_str = f"~{clear:.0f} mm each side (wheel track {WHEEL_SEP} mm assumed)"
    fig.text(.77, .95, "Spec", fontsize=13, weight="bold", va="top")
    fig.text(.77, .92,
             f"Base   : {BX:g} x {BY:g} x {bh:g} mm\n"
             f"         dark gray, static\n"
             f"Row    : R - G - B along +X\n"
             f"         pitch {mm(G.PITCH):g} mm (0.6 x height)\n"
             f"Pads   : {mm(G.PAD_X):g} x {mm(G.PAD_Y):g} x {ph:g} mm\n"
             f"Rails  : both Y sides, full length\n"
             f"         t={rt:g}, h={rh:g} mm above pad\n"
             f"         gap {mm(G.GAP):g} mm to domino\n"
             f"         X is open -> dominoes can fall\n"
             f"Domino : {mm(G.DOMINO[0]):g} x {dw:g} x {dh:g} mm\n"
             f"Place  : x = {G.SLOTS[0][2]:+.3f} / 0 / {G.SLOTS[2][2]:+.3f} m\n"
             f"         z = {G.SLOT_Z:.3f} m (base frame)\n"
             f"Wheels : pass outside the base\n"
             f"         {clear_str.split(' (')[0]}\n"
             f"         ({clear_str.split(' (')[1]}\n"
             f"Order  : place B -> G -> R,\n"
             f"         then push R toward +X",
             fontsize=10, family="monospace", va="top")
    plt.savefig(out, dpi=100)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "drawing.png"))
