"""HSR-5498SG を 07 の土台の壁の外側に付けるための部品（Pi の manifold3d で作る）。

座標は assembly.3mf と同じ（mm）。「！」の回転軸は X 方向、Y=137・Z=88。
07 のサーボ用の壁は X 69.7〜76.7、窓は Y 120.1〜143.2 × Z 81.75〜94.25。
今の 05（直径 40 の円盤＋軸の固定部）はそのまま使い、-X 側の面（X=87.4）に「連結B」をネジで留める。

部品:
  bracket  … サーボの受け。壁の -X 側の面にあて、M4 ボルト 3 本で留める
  partA    … 連結A。HSR のアルミホーンに M2×8 で 4 本留め、四角い軸（7.5 角）を壁の窓に通す
  partB    … 連結B。今の 05 の円盤に留め、連結A の四角い軸を受ける
  fittest  … 受けの枠だけ（高さ 4mm）。サーボが入るかの試し刷り

実物の寸法（ノギスで測った値、2026-12-12）:
  本体 39.99 × 19.93 × 37.08、本体の軸に近い端→軸の中心 10.5、ホーン外径 19.9、
  ホーンの穴 M2（ネジ切り）・向かい合う穴の中心どうし 14.8、本体の上の面→ホーンの上の面 5.5、
  ホーンの厚さ 2.0、ホーンの上の面→ネジの頭 約3.7、
  線の出口: 底から 3.0・軸に近い端から 12.0・出っ張り 2.0（長い側面）
使い方（Pi）: ~/work/p2hacks_cad/.venv/bin/python cad_hsr_mount.py  → out/*.stl
"""
import math
import struct
from pathlib import Path

import numpy as np
from manifold3d import Manifold

OUT = Path(__file__).resolve().parent / "out"
SEG = 96
AY, AZ = 137.0, 88.0                     # 回転軸

# ---- サーボ（実測） ----------------------------------------------------------
SL, SW, SH = 39.99, 19.93, 37.08         # 長さ（Z 方向に置く）・幅（Y）・高さ（X）
S_END_TO_AXIS = 10.5
HORN_TOP_ABOVE = 5.5
CLR = 0.35                               # 受けのすき間（片側）。ABS は穴が小さく仕上がるので多め

# ---- 置き方 -------------------------------------------------------------------
X_HORN_TOP = 54.4                        # ホーンの上の面の X
X_SERVO_TOP = X_HORN_TOP - HORN_TOP_ABOVE            # 48.9
X_SERVO_BOT = X_SERVO_TOP - SH                       # 11.82
Z_SERVO_HI = AZ + S_END_TO_AXIS                      # 軸に近い端（上）= 98.5
Z_SERVO_LO = Z_SERVO_HI - SL                         # 58.51
Y_SERVO_LO, Y_SERVO_HI = AY - SW / 2, AY + SW / 2    # 127.04 〜 146.97

WALL_X0, WALL_X1 = 69.7, 76.7
WALL = 2.5


def box(x0, x1, y0, y1, z0, z1):
    return Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))


def cyl_x(x0, x1, r, y=AY, z=AZ, seg=SEG):
    return Manifold.cylinder(x1 - x0, r, r, seg).rotate((0, 90, 0)).translate((x0, y, z))


def cone_x(x0, x1, r0, r1, y=AY, z=AZ, seg=SEG):
    return Manifold.cylinder(x1 - x0, r0, r1, seg).rotate((0, 90, 0)).translate((x0, y, z))


# ============================================================================ 受け
def make_bracket():
    iy0, iy1 = Y_SERVO_LO - CLR, Y_SERVO_HI + CLR
    iz0, iz1 = Z_SERVO_LO - CLR, Z_SERVO_HI + CLR
    oy0, oy1, oz0, oz1 = iy0 - WALL, iy1 + WALL, iz0 - WALL, iz1 + WALL
    x_plate0, x_plate1 = WALL_X0 - 6.0, WALL_X0          # 板 63.7〜69.7
    x_ledge0, x_ledge1 = X_SERVO_TOP, X_SERVO_TOP + 2.5  # 段 48.9〜51.4（サーボの上の面が当たる）
    x_end = X_SERVO_BOT - 4.0                            # 枠はサーボの底より 4mm 先まで

    plate = box(x_plate0, x_plate1, 100.0, oy1, oz0 - 0.15, 103.0)
    block = box(x_ledge1, x_plate0, oy0, oy1, oz0, oz1) + cyl_x(x_ledge1, x_plate0, 13.5)
    ledge = box(x_ledge0, x_ledge1, oy0, oy1, oz0, oz1)
    sleeve = box(x_end, x_ledge0, oy0, oy1, oz0, oz1)
    body = plate + block + ledge + sleeve

    cut = box(x_end - 1, x_ledge0 + 0.01, iy0, iy1, iz0, iz1)                 # サーボが入る所
    cut += cyl_x(x_ledge0 - 0.01, x_ledge1 + 0.01, 10.6)                       # 段の穴（ホーンと連結Aが通る）
    cut += cyl_x(x_ledge1, x_plate0 + 0.01, 11.6)                              # ホーンと連結Aが回る所
    cut += cyl_x(x_plate0 - 0.01, x_plate1 + 0.01, 6.5)                        # 四角い軸が通る穴
    for (y, z) in BOLTS:                                                       # M4 の穴
        cut += cyl_x(x_plate0 - 0.1, x_plate1 + 0.1, 2.25, y, z, 48)
    # 線の出口の逃げ（-Y 側の長い面。底から 3・軸に近い端から 12 のあたりを大きめに）
    cut += box(x_end - 1, X_SERVO_BOT + 10.0, oy0 - 1, iy0 + 0.01, Z_SERVO_HI - 22.0, Z_SERVO_HI - 6.0)
    # 結束バンドの穴（短い面 2 か所。サーボの底の外側を横切る）
    tx0, tx1 = X_SERVO_BOT - 1.6, X_SERVO_BOT - 0.2
    cut += box(tx0, tx1, AY - 4.0, AY + 4.0, oz0 - 1, iz0 + 0.01)
    cut += box(tx0, tx1, AY - 4.0, AY + 4.0, iz1 - 0.01, oz1 + 1)
    return body - cut


# M4 ボルトの位置（壁の -X 側の面上。(Y, Z)）
#   B1 は SG90 用の φ2 の穴（Y117.75, Z88）を φ4.3 に広げて使う。B2・B3 は受けを当てて穴をあける
BOLTS = [(117.75, 88.0), (112.0, 98.0), (112.0, 72.0)]


# ============================================================================ 連結A
NECK = 7.5                              # 四角い軸の一辺
X_A0 = X_HORN_TOP                       # 54.4（ホーンの上の面に当たる）
X_A1 = X_A0 + 8.5                       # 62.9（つばの +X 面）
X_NECK_END = 83.0                       # 連結Bの受け口の底は 83.2（05 側のくぼみと 1mm あける）


def make_part_a():
    flange = cyl_x(X_A0, X_A1, 10.0)
    h = NECK / 2
    neck = box(X_A1 - 0.01, X_NECK_END, AY - h, AY + h, AZ - h, AZ + h) ^ cyl_x(X_A1 - 0.01, X_NECK_END, 5.0)
    part = flange + neck
    # ホーンの真ん中の盛り上がりとネジの頭の逃げ（深さ 4.5、天井は 45°で刷れるように）
    part -= cyl_x(X_A0 - 0.01, X_A0 + 4.5, 5.8)
    part -= cone_x(X_A0 + 4.5 - 0.001, X_A0 + 4.5 + 5.8, 5.8, 0.0)
    # M2 の穴（ホーンの 8 個の穴のうち 1 つおきの 4 個。φ2.4、+X 側に頭の座ぐり φ5.8 深さ 2.4）
    for k in range(4):
        a = math.radians(90 * k)
        y, z = AY + 7.4 * math.cos(a), AZ + 7.4 * math.sin(a)
        part -= cyl_x(X_A0 - 0.1, X_A1 + 0.1, 1.2, y, z, 32)
        part -= cyl_x(X_A1 - 2.4, X_A1 + 0.1, 2.9, y, z, 32)   # 頭の座ぐり φ5.8・深さ 2.4（工房のなべ頭 φ5.3 も入る）
    return part


# ============================================================================ 連結B
X_B0, X_B_DISC, X_B1 = 77.5, 84.4, 87.4  # 今の 05 の -X 面は X=87.4


def make_part_b():
    part = cyl_x(X_B0, X_B_DISC + 0.01, 8.0) + cyl_x(X_B_DISC, X_B1, 18.0)
    s = (NECK + 0.4) / 2                                     # 受け口 7.9 角
    part -= box(X_B0 - 0.1, X_NECK_END + 0.2, AY - s, AY + s, AZ - s, AZ + s)
    for k in range(4):                                       # 今の 05 に留めるネジ（SG92R を外した時の取付ネジ等、φ2.3）
        a = math.radians(45 + 90 * k)
        y, z = AY + 14.0 * math.cos(a), AZ + 14.0 * math.sin(a)
        part -= cyl_x(X_B_DISC - 0.1, X_B1 + 0.1, 1.15, y, z, 32)
    # 05 側の面の真ん中のくぼみ（SG92R のホーンの軸の出っ張りが 05 に残っていても当たらないように φ9・深さ 3.2）
    part -= cyl_x(X_B1 - 3.2, X_B1 + 0.1, 4.5)
    return part


# ============================================================================ 試し刷り（受けの枠だけ）
def make_fittest():
    iy0, iy1 = Y_SERVO_LO - CLR, Y_SERVO_HI + CLR
    iz0, iz1 = Z_SERVO_LO - CLR, Z_SERVO_HI + CLR
    ring = box(0, 4, iy0 - WALL, iy1 + WALL, iz0 - WALL, iz1 + WALL) - box(-1, 5, iy0, iy1, iz0, iz1)
    return ring


# ============================================================================ 出力
def to_arrays(m):
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3].astype(np.float64)
    t = np.asarray(mesh.tri_verts).astype(np.int64)
    return v, t


def write_stl(path, v, t):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"p2hacks hsr5498sg mount".ljust(80, b" "))
        f.write(struct.pack("<I", len(t)))
        for a, b, c in t:
            p0, p1, p2 = v[a], v[b], v[c]
            n = np.cross(p1 - p0, p2 - p0)
            n = n / (np.linalg.norm(n) or 1)
            f.write(struct.pack("<12fH", *n, *p0, *p1, *p2, 0))


def for_print(m, how):
    """刷る向きにして、底を Z=0、XY の中心を原点に置く。
    rotate((0, 90, 0)) は z' = -x（元の +X の面が下）、rotate((0, -90, 0)) は z' = x（元の -X の面が下）。"""
    if how == "plusX_down":
        m = m.rotate((0, 90, 0))
    elif how == "minusX_down":
        m = m.rotate((0, -90, 0))
    bb = m.bounding_box()
    return m.translate((-(bb[0] + bb[3]) / 2, -(bb[1] + bb[4]) / 2, -bb[2]))


if __name__ == "__main__":
    parts = {"bracket": (make_bracket(), "plusX_down"),     # 壁に当てる面を下
             "partA": (make_part_a(), "minusX_down"),       # ホーンに当てる面を下（四角い軸が上）
             "partB": (make_part_b(), "plusX_down"),        # 05 に当てる面を下（受け口が上）
             "fittest": (make_fittest(), "minusX_down")}
    for name, (m, how) in parts.items():
        v, t = to_arrays(m)
        write_stl(OUT / f"asm_{name}.stl", v, t)                   # 組み立ての位置（確認用）
        pm = for_print(m, how)
        pv, pt = to_arrays(pm)
        write_stl(OUT / f"print_{name}.stl", pv, pt)
        bb = pm.bounding_box()
        bottom = pm.slice(0.3).area()                                # 一番下の層の面積（向きの確認）
        print(f"{name:8s} status={m.status()} genus={m.genus()} vol={m.volume()/1000:.1f}cm3 tris={len(t)} "
              f"print={bb[3]-bb[0]:.1f}x{bb[4]-bb[1]:.1f}x{bb[5]-bb[2]:.1f}mm bottom_area={bottom:.0f}mm2")
