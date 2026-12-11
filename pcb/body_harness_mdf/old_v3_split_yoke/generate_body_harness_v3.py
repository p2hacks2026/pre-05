"""P2HACKS 2026 「！」ハーネス v2（案B：左右対称ヨーク）— レーザー切断データ生成

レインコートの下で肩の線を左右そろえるため、
  ・背板を左右の肩甲骨にまたがる 1 枚の「ヨーク」にし、上辺を肩の傾き（既定 20°）に平行にする
  ・左肩甲骨側に 07 機構の土台を外へ 20° 傾けて付ける（「！」は外へ 20° 傾いて立つ）
  ・右肩甲骨側に電池 BOX×2・ESP32-S3 と、左の出っ張りと同じ厚みを作るフィン 2 枚
  ・肩掛けリブはやめ、リュックと同じ 4 本の帯（両肩・両わき）で胸の中央のリングへ
ダイソー MDF 600x300x6.0mm 1 枚に 1 人分。工房 VLS3.75 用 SVG（赤=切断 / 青=刻印、<text> なし）。

座標:
  体座標 (X, Z): X=左右（背骨 0、本人の左 +）、Z=高さ。左右の肩の線 z_sh(X) を基準にする。
  左ウィング局所座標 (x, z): 3MF「組み立て_ランタンと機構.3mf」の (X, Z) そのもの（07 土台の下端 z=0）。
    体座標へは c=(130.2, 110) まわりに -TILT 度回して DZ 下げる。右ウィングは左の鏡像。
  Y（前後）は 3MF と同じ: ヨークの体側の面 Y=93、外面 Y=99。
"""
import argparse
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent

ap = argparse.ArgumentParser()
ap.add_argument("--speaker-d", type=float, default=40.0, help="スピーカー外径 mm（本人実測 約40mm）")
ap.add_argument("--slot-w", type=float, default=6.0, help="ほぞ穴の幅 mm（テストゲージで決める）")
ap.add_argument("--tab-len", type=float, default=5.8, help="ほぞの長さ mm（板厚より少し短く）")
ap.add_argument("--shoulder-slope", type=float, default=20.0, help="首側→肩先の下がり角 度（＝機構の傾き）")
ap.add_argument("--fin-depth", type=float, default=65.0, help="右側フィンの出っ張り mm（左の機構に合わせる）")
ap.add_argument("--strap-slot-w", type=float, default=4.0)
ap.add_argument("--strap-slot-l", type=float, default=27.0)
args = ap.parse_args()

T = 6.0
SLOT_W, TAB = args.slot_w, args.tab_len
SPK_D = args.speaker_d
TILT = args.shoulder_slope
SSW, SSL = args.strap_slot_w, args.strap_slot_l
TANS = math.tan(math.radians(TILT))

M4_HOLES = [(83.7, 50.0), (83.7, 94.0), (185.7, 11.0), (185.7, 94.0)]   # 3MF 実測（局所）
M4_D = 4.3
BASE_FACE = [(69.7, 41.93), (108.77, 0.0), (184.7, 0.0), ("arc", 184.7, 6.0, 6.0, -90, 0),
             (190.7, 97.0), ("arc", 184.7, 97.0, 6.0, 0, 90), (69.7, 103.0)]
WING = (62.0, 199.0, -88.0, 110.0)   # ウィングの局所範囲 x0, x1, z0, z1
C_ROT = (130.2, 110.0)


def z_sh(x):
    """体の肩の線（服込み）。X=103 で 80、外へ TILT 度で下がる（首の付け根 |X|=60 まで）。"""
    return 80.0 - (abs(x) - 103.0) * TANS


# ---------------------------------------------------------------- geometry helpers
def arc_pts(cx, cy, r, a0, a1, max_step=2.0):
    n = max(2, int(abs(a1 - a0) / max_step) + 1)
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / (n - 1))),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / (n - 1)))) for i in range(n)]


def expand(spec):
    out = []
    for s in spec:
        if isinstance(s[0], str):
            _, cx, cy, r, a0, a1 = s
            out += arc_pts(cx, cy, r, a0, a1)
        else:
            out.append(s)
    return out


def fillet(pts, radii):
    out = []
    n = len(pts)
    for i in range(n):
        P = pts[i]; r = radii[i]
        if r <= 0:
            out.append(P); continue
        A = pts[i - 1]; B = pts[(i + 1) % n]
        u1 = (A[0] - P[0], A[1] - P[1]); l1 = math.hypot(*u1); u1 = (u1[0] / l1, u1[1] / l1)
        u2 = (B[0] - P[0], B[1] - P[1]); l2 = math.hypot(*u2); u2 = (u2[0] / l2, u2[1] / l2)
        th = math.acos(max(-1, min(1, u1[0] * u2[0] + u1[1] * u2[1])))
        t = r / math.tan(th / 2)
        assert t < min(l1, l2) * 0.999, f"fillet too big at {P}"
        T1 = (P[0] + u1[0] * t, P[1] + u1[1] * t)
        T2 = (P[0] + u2[0] * t, P[1] + u2[1] * t)
        bis = (u1[0] + u2[0], u1[1] + u2[1]); lb = math.hypot(*bis); bis = (bis[0] / lb, bis[1] / lb)
        C = (P[0] + bis[0] * r / math.sin(th / 2), P[1] + bis[1] * r / math.sin(th / 2))
        a0 = math.degrees(math.atan2(T1[1] - C[1], T1[0] - C[0]))
        a1 = math.degrees(math.atan2(T2[1] - C[1], T2[0] - C[0]))
        out += arc_pts(C[0], C[1], r, a0, a0 + (a1 - a0 + 540) % 360 - 180)
    return out


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def rrect(x0, y0, x1, y1, r):
    return fillet(rect(x0, y0, x1, y1), [r] * 4)


def slot(cx, cy, length, width, ang_deg):
    a = math.radians(ang_deg)
    ux, uy = math.cos(a), math.sin(a); vx, vy = -uy, ux
    hl, hw = length / 2, width / 2
    return [(cx + sx * hl * ux + sy * hw * vx, cy + sx * hl * uy + sy * hw * vy) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def circle(cx, cy, d):
    return ("circle", cx, cy, d / 2)


def dot_marks(cx, cy, n, ang_deg=0, pitch=3.0):
    a = math.radians(ang_deg)
    return [("circle", cx + (i - (n - 1) / 2) * pitch * math.cos(a), cy + (i - (n - 1) / 2) * pitch * math.sin(a), 0.7) for i in range(n)]


def poly_with_notch(cx, cy, r, notch_ang, notch_w, notch_depth):
    half = math.degrees(math.asin(notch_w / 2 / r))
    pts = arc_pts(cx, cy, r, notch_ang + half, notch_ang + 360 - half)
    a = math.radians(notch_ang); ux, uy = math.cos(a), math.sin(a); vx, vy = -uy, ux
    ro, hw = r + notch_depth, notch_w / 2
    return pts + [(cx + ux * ro - vx * hw, cy + uy * ro - vy * hw), (cx + ux * ro + vx * hw, cy + uy * ro + vy * hw)]


# ---------------------------------------------------------------- 局所 → 体座標
def _rot(x, z):
    a = math.radians(-TILT)
    dx, dz = x - C_ROT[0], z - C_ROT[1]
    return C_ROT[0] + dx * math.cos(a) - dz * math.sin(a), C_ROT[1] + dx * math.sin(a) + dz * math.cos(a)


# 土台の上端が肩の線の 5mm 下に来るように下げる量（帯の長さで合わせる位置の目安）
DZ = min(z_sh(_rot(x, 110.0)[0]) - 5.0 - _rot(x, 110.0)[1] for x in [69.7 + i * 121.0 / 40 for i in range(41)])


def L2B(x, z):
    X, Z = _rot(x, z)
    return X, Z + DZ


def R2B(x, z):
    X, Z = L2B(x, z)
    return -X, Z


def map_shape(s, f):
    if s[0] == "circle":
        X, Z = f(s[1], s[2]); return ("circle", X, Z, s[3])
    if s[0] == "poly":
        return ("poly", [f(*q) for q in s[1]], s[2])
    return [f(*q) for q in s]


# ---------------------------------------------------------------- parts
parts = []


def part(pid, name, outer, holes=(), engrave=(), mirror=False, meta=None):
    parts.append(dict(id=pid, name=name, outer=outer, holes=list(holes), engrave=list(engrave), mirror=mirror, meta=meta or {}))


# --- P0 テストゲージ
g_holes, g_eng = [], []
for i, w in enumerate((SLOT_W - 0.2, SLOT_W, SLOT_W + 0.2)):
    g_holes.append(slot(12 + 20 * i, 26, 16.2, w, 0))
    g_eng += dot_marks(12 + 20 * i, 31.5, i + 1)
for i, d in enumerate((4.1, M4_D, 4.5)):
    g_holes.append(circle(8 + 9 * i, 16, d))
g_holes.append(circle(36, 16, 4.0))
g_holes.append(slot(46, 16, 5.0, 2.6, 90))
g_holes.append(slot(18, 6.5, SSL, SSW, 0))
g_holes.append(slot(48, 6.5, SSL, SSW + 0.5, 0))
part("P0A", "テストゲージ（穴側）", rrect(0, 0, 64, 36, 2), g_holes, g_eng)
part("P0B", "テストゲージ（ほぞ側 16mm）", rect(0, 0, 16, 40), [], dot_marks(8, 35, 1))

# --- P1L / P1R ヨーク（左右 2 枚。背骨の上は 40mm あけて帯 2 本でつなぐ）。体座標で作る
x0, x1, z0, z1 = WING
SPINE_HALF = 20.0                                  # 背骨の中心から内側の縁まで
def solve_x_on_edge(zl, X_target):
    """局所 z=zl の辺の上で、体座標 X が X_target になる局所 x。"""
    a_ = math.radians(-TILT)
    return C_ROT[0] + (X_target - C_ROT[0] + (zl - C_ROT[1]) * math.sin(a_)) / math.cos(a_)
cL = {k: L2B(*p) for k, p in dict(ib=(x0, z0), ob=(x1, z0), ot=(x1, z1), it=(x0, z1)).items()}
top_in = L2B(solve_x_on_edge(z1, 70.0), z1)
bot_in = L2B(solve_x_on_edge(z0, SPINE_HALF), z0)
NECK1, NECK2 = (34.0, 68.0), (SPINE_HALF, 46.0)
wing_body = fillet([bot_in, cL["ob"], cL["ot"], top_in, NECK1, NECK2], [8, 15, 10, 10, 15, 10])

SH_ANG = 30.0                                      # 肩の帯が上がる向き（外へ 30°：首から離す）
sh_dir = (math.sin(math.radians(SH_ANG)), math.cos(math.radians(SH_ANG)))
SH_C = (44.0, 50.0)
BRIDGE_Z = (10.0, -85.0)
def body_holes(side):
    """体座標で置く穴（side=+1 左, -1 右）: 肩の帯・背骨をまたぐ帯・配線の結束穴。"""
    hs, es = [], []
    for d in (0.0, -10.0):
        hs.append(slot(side * (SH_C[0] + sh_dir[0] * d), SH_C[1] + sh_dir[1] * d, SSL, SSW, -side * SH_ANG))
    es += dot_marks(side * (SH_C[0] - sh_dir[0] * 19), SH_C[1] - sh_dir[1] * 19, 1 if side > 0 else 2, -side * SH_ANG)
    for zc in BRIDGE_Z:
        for xc in (27.0, 37.0):
            hs.append(slot(side * xc, zc, SSL, SSW, 90))
    for zc in (-15.0, -40.0):
        hs.append(slot(side * 47.0, zc, 5.0, 2.6, 0))
    return hs, es

left_holes = [rrect(114, 12, 158, 88, 6),          # 07 土台の窓の裏
              rrect(132, -76, 166, -12, 6)]        # 格納した「！」の裏
left_holes += [circle(x, z, M4_D) for x, z in M4_HOLES]
UA_ANG = 90 + TILT
ua_dir = (math.cos(math.radians(TILT)), math.sin(math.radians(TILT)))
ua_c = (182.0, -66.0)
ua_slots = [slot(ua_c[0] + ua_dir[0] * d, ua_c[1] + ua_dir[1] * d, SSL, SSW, UA_ANG) for d in (-5.0, 5.0)]
left_holes += ua_slots
lh = [map_shape(h, L2B) for h in left_holes]
le = [map_shape(("poly", expand(BASE_FACE), True), L2B)]
le += [map_shape(m, L2B) for m in dot_marks(ua_c[0] - 16 * ua_dir[0], ua_c[1] - 16 * ua_dir[1], 3, UA_ANG)]
bh, be = body_holes(+1); lh += bh; le += be
le.append(map_shape(("poly", [(100, -40), (100, -15)], False), L2B))
le.append(map_shape(("poly", [(95, -21), (100, -15), (105, -21)], False), L2B))
part("P1L", "ヨーク左（「！」の機構）", wing_body, lh, le, mirror=True,
     meta=dict(view="背中から離れる面（07 土台を付ける面）から見た図"))

BAYS = [("電池BOX①", 90, 158, 57, 90), ("電池BOX②", 90, 158, 14, 47), ("アンプ", 102, 138, -14, 6), ("ESP32-S3", 93, 162, -55, -25)]
TIE = [(106, 93.5), (144, 93.5), (106, 53.5), (144, 53.5),
       (114, 50.5), (136, 50.5), (114, 10.5), (136, 10.5),
       (105, -21.5), (150, -21.5), (105, -58.5), (150, -58.5)]
TIE_V = [(96, -4), (144, -4)]                      # アンプ用（縦向き）
FIN_X = (80.0, 166.0)
FIN_Z = (-50.0, 100.0)
FIN_TABS = [(-40.0, -20.0), (10.0, 35.0), (65.0, 85.0)]
right_holes = [slot(x, z, 5.0, 2.6, 0) for x, z in TIE] + [slot(x, z, 5.0, 2.6, 90) for x, z in TIE_V]
right_holes += [rect(fx - SLOT_W / 2, a - 0.1, fx + SLOT_W / 2, b + 0.1) for fx in FIN_X for a, b in FIN_TABS]
right_holes += ua_slots
rh = [map_shape(h, R2B) for h in right_holes]
re_ = [map_shape(("poly", rect(a, c, b, d), True), R2B) for _, a, b, c, d in BAYS]
re_ += [map_shape(m, R2B) for m in dot_marks(ua_c[0] - 16 * ua_dir[0], ua_c[1] - 16 * ua_dir[1], 4, UA_ANG)]
bh, be = body_holes(-1); rh += bh; re_ += be
re_.append(map_shape(("poly", [(120, -85), (120, -66)], False), R2B))
re_.append(map_shape(("poly", [(115, -72), (120, -66), (125, -72)], False), R2B))
part("P1R", "ヨーク右（電池・ESP32・アンプ）", [(-x, z) for x, z in wing_body], rh, re_, mirror=True,
     meta=dict(view="背中から離れる面から見た図"))

# --- P3 右側フィン ×2（u=ヨーク外面からの距離, z=右ウィング局所の高さ）
FD = args.fin_depth
def fin_outline():
    pts = [(0, FIN_Z[0])]
    for a, b in FIN_TABS:
        pts += [(0, a), (-TAB, a), (-TAB, b), (0, b)]
    pts += [(0, FIN_Z[1])]
    pts += arc_pts(FD - 25, FIN_Z[1] - 25, 25, 90, 0)[:]
    pts += arc_pts(FD - 25, FIN_Z[0] + 25, 25, 0, -90)
    return pts
for k in range(2):
    part(f"P3{'ab'[k]}", "右側フィン（出っ張りをそろえる）", fin_outline(), [rrect(14, FIN_Z[0] + 14, FD - 14, FIN_Z[1] - 14, 10)])

# --- P5A 胸の中央のリング（帯 4 本の集まる所。スピーカーなし・コートの下に隠れる）
STRAP_ANG = {1: 58.0, 2: 122.0, 3: 5.0, 4: 175.0}    # 前から見た角度 ①左肩 ②右肩 ③左わき ④右わき
R_OUT = 57.0
hub_h, hub_e = [circle(0, 0, 30.0)], []
for n, a in STRAP_ANG.items():
    for r in (40.0, 50.0):
        hub_h.append(slot(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), SSL, SSW, a + 90))
    hub_e += dot_marks(29.0 * math.cos(math.radians(a)), 29.0 * math.sin(math.radians(a)), n, a + 90, 2.4)
part("P5A", "胸の中央のリング（帯 4 本）", arc_pts(0, 0, R_OUT, 0, 360)[:-1], hub_h, hub_e)

# --- P7 左肩のスピーカー台座（鎖骨の下。前から見た図：右＝本人の左）
#   帯①を「ヨーク → 左肩の上 → P7A の上の耳 … 下の耳 → 胸の中央のリング」とつなぐ中継点にする
BOLT_R = SPK_D / 2 + 6.5
BOLT_ANG = (50.0, 170.0, 290.0)
EAR_ANG = (110.0, 233.0)
EAR_W, EAR_L = 35.0, 52.0
r_small = BOLT_R + 5.0
bolt_h = [circle(BOLT_R * math.cos(math.radians(a)), BOLT_R * math.sin(math.radians(a)), 4.0) for a in BOLT_ANG]
def hull(P):
    P = sorted(set((round(x, 4), round(y, 4)) for x, y in P))
    def half(Q):
        H = []
        for q in Q:
            while len(H) >= 2 and (H[-1][0] - H[-2][0]) * (q[1] - H[-2][1]) - (H[-1][1] - H[-2][1]) * (q[0] - H[-2][0]) <= 0:
                H.pop()
            H.append(q)
        return H
    lo, hi = half(P), half(P[::-1])
    return lo[:-1] + hi[:-1]
mount_pts = arc_pts(0, 0, r_small, 0, 360, 3)
for ea in EAR_ANG:
    a_ = math.radians(ea)
    mount_pts += [(x * math.cos(a_) - y * math.sin(a_), x * math.sin(a_) + y * math.cos(a_))
                  for x, y in rrect(0, -EAR_W / 2, EAR_L, EAR_W / 2, 8)]
mount_h, mount_e = [circle(0, 0, SPK_D - 5.0)] + bolt_h, []
for ea in EAR_ANG:
    for r in (34.0, 44.0):
        mount_h.append(slot(r * math.cos(math.radians(ea)), r * math.sin(math.radians(ea)), SSL, SSW, ea + 90))
    mount_e += dot_marks(49.0 * math.cos(math.radians(ea)), 49.0 * math.sin(math.radians(ea)), 1, ea + 90)
part("P7A", "左肩のスピーカー台座（帯①の中継）", hull(mount_pts), mount_h, mount_e)
part("P7B", "スピーカー胴枠リング", arc_pts(0, 0, r_small, 0, 360)[:-1], [poly_with_notch(0, 0, SPK_D / 2 + 0.3, 110.0, 6.0, 3.0)] + bolt_h)
part("P7C", "スピーカー背面押さえ", arc_pts(0, 0, r_small, 0, 360)[:-1], [poly_with_notch(0, 0, (SPK_D - 14.0) / 2, 110.0, 6.0, 3.0)] + bolt_h)
part("P7D", "布押さえリング（レインコートの外側）", arc_pts(0, 0, r_small, 0, 360)[:-1], [circle(0, 0, SPK_D - 5.0)] + bolt_h)

# --- P6 コキカン ×3
for i in range(3):
    part(f"P6{'abc'[i]}", "コキカン", rrect(0, 0, SSL + 12, 26, 3), [slot((SSL + 12) / 2, 8, SSL, SSW, 0), slot((SSL + 12) / 2, 18, SSL, SSW, 0)])


# ---------------------------------------------------------------- layout（左上 x, y, 回転）
LAYOUT = {
    "P1L": (10, 10, TILT), "P1R": (180, 10, -TILT),
    "P3a": (10, 216, 90), "P3b": (166, 216, 90),
    "P5A": (352, 10, 0), "P7A": (472, 10, 0),
    "P7B": (352, 130, 0), "P7C": (421, 130, 0), "P7D": (490, 130, 0),
    "P0A": (352, 200, 0), "P0B": (422, 200, 90),
    "P6a": (422, 222, 0), "P6b": (467, 222, 0), "P6c": (512, 222, 0),
}


def all_pts(p):
    pts = list(p["outer"])
    for h in p["holes"]:
        if h[0] == "circle":
            pts += [(h[1] - h[3], h[2] - h[3]), (h[1] + h[3], h[2] + h[3])]
        else:
            pts += h
    return pts


def make_tf(p, left, top, rot):
    a = math.radians(rot)
    mir = -1 if p["mirror"] else 1
    def raw(x, y):
        x, y = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
        return mir * x, -y
    rp = [raw(*q) for q in all_pts(p)]
    ox = left - min(q[0] for q in rp)
    oy = top - min(q[1] for q in rp)
    return lambda x, y: (ox + raw(x, y)[0], oy + raw(x, y)[1])


def fmt_poly(pts, closed=True):
    return "M " + " L ".join(f"{x:.3f} {y:.3f}" for x, y in pts) + (" Z" if closed else "")


def shape_svg(shape, tf, sid):
    if shape[0] == "circle":
        x, y = tf(shape[1], shape[2])
        return f'<circle id="{sid}" cx="{x:.3f}" cy="{y:.3f}" r="{shape[3]:.3f}" />'
    if shape[0] == "poly":
        return f'<path id="{sid}" d="{fmt_poly([tf(*q) for q in shape[1]], shape[2])}" />'
    return f'<path id="{sid}" d="{fmt_poly([tf(*q) for q in shape])}" />'


ORDER = ["P0A", "P0B", "P5A", "P7A", "P7B", "P7C", "P7D", "P3a", "P3b", "P6a", "P6b", "P6c", "P1L", "P1R"]   # 小物→大物


def build_svg(with_engrave, tfs):
    L = ['<?xml version="1.0" encoding="utf-8"?>',
         '<svg xmlns="http://www.w3.org/2000/svg" width="600mm" height="300mm" viewBox="0 0 600 300" version="1.1">',
         '  <!-- P2HACKS 2026 body harness v3 (split yoke, shoulder speaker) for Daiso MDF 600x300x6.0mm / Universal Laser VLS3.75 -->',
         '  <!-- Import at 100% (mm). #FF0000 = vector cut, #0000FF = vector engrave. No text elements. -->']
    byid = {p["id"]: p for p in parts}
    if with_engrave:
        L.append('  <g id="vector_engrave_first" fill="none" stroke="#0000FF" stroke-width="0.0254">')
        for pid in ORDER:
            for i, e in enumerate(byid[pid]["engrave"]):
                L.append("    " + shape_svg(e, tfs[pid], f"{pid}_eng{i}"))
        L.append("  </g>")
    L.append('  <g id="vector_cuts" fill="none" stroke="#FF0000" stroke-width="0.0254" stroke-linecap="round" stroke-linejoin="round">')
    for pid in ORDER:
        p = byid[pid]
        L.append(f'    <g id="{pid}">')
        for i, h in enumerate(p["holes"]):
            L.append("      " + shape_svg(h, tfs[pid], f"{pid}_in{i}"))
        L.append("      " + shape_svg(p["outer"], tfs[pid], f"{pid}_outer"))
        L.append("    </g>")
    L += ["  </g>", "</svg>"]
    return "\n".join(L) + "\n"


tfs = {p["id"]: make_tf(p, *LAYOUT[p["id"]]) for p in parts}
out_dir = HERE / "svg_for_vls375"
out_dir.mkdir(exist_ok=True)
(out_dir / "p2hacks_harness_v3_daiso600x300_6mm_cut_only.svg").write_text(build_svg(False, tfs), encoding="utf-8")
(out_dir / "p2hacks_harness_v3_daiso600x300_6mm_with_engrave.svg").write_text(build_svg(True, tfs), encoding="utf-8")


# ---------------------------------------------------------------- 1:1 型紙（A3 1 枚目＝ヨーク、A4 2 枚目＝小物）
def template_svg(page_parts, w, h):
    L = ['<?xml version="1.0" encoding="utf-8"?>',
         f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}mm" height="{h}mm" viewBox="0 0 {w} {h}">',
         f'<rect x="0" y="0" width="{w}" height="{h}" fill="white" />']
    for pid, left, top, rot in page_parts:
        p = next(q for q in parts if q["id"] == pid)
        tf = make_tf(p, left, top, rot)
        L.append('<g fill="none" stroke="#000" stroke-width="0.3">')
        L.append(shape_svg(p["outer"], tf, pid))
        for i, hh in enumerate(p["holes"]):
            L.append(shape_svg(hh, tf, f"{pid}h{i}"))
            if hh[0] == "circle" and hh[3] > 1:
                x, y = tf(hh[1], hh[2])
                L.append(f'<path d="M {x-1.5:.2f} {y:.2f} L {x+1.5:.2f} {y:.2f} M {x:.2f} {y-1.5:.2f} L {x:.2f} {y+1.5:.2f}" stroke-width="0.15" />')
        L.append('</g><g fill="none" stroke="#3060ff" stroke-width="0.2">')
        for i, e in enumerate(p["engrave"]):
            L.append(shape_svg(e, tf, f"{pid}e{i}"))
        L.append("</g>")
    L.append(f'<path d="M 10 {h-7} L 60 {h-7} M 10 {h-10} L 10 {h-4} M 60 {h-10} L 60 {h-4}" stroke="#000" stroke-width="0.3" fill="none" />')
    L.append("</svg>")
    return "\n".join(L)


pages = [
    ([("P1L", 15, 10, TILT), ("P1R", 225, 10, -TILT)], 420, 297),
    ([("P5A", 8, 8, 0), ("P7A", 128, 8, 0), ("P7B", 8, 128, 0), ("P7C", 75, 128, 0), ("P7D", 142, 128, 0),
      ("P3a", 8, 200, 90)], 210, 297),
    ([("P3b", 8, 8, 90), ("P0B", 8, 90, 90), ("P6a", 60, 90, 0), ("P6b", 105, 90, 0), ("P6c", 150, 90, 0),
      ("P0A", 8, 125, 0)], 210, 297),
]
import fitz
pdf = fitz.open()
for pg, w, h in pages:
    src = fitz.open(stream=template_svg(pg, w, h).encode("utf-8"), filetype="svg")
    pdf.insert_pdf(fitz.open("pdf", src.convert_to_pdf()))
tdir = HERE / "template_1to1"
tdir.mkdir(exist_ok=True)
pdf.save(tdir / "p2hacks_harness_v3_template_1to1_A3yoke_A4parts.pdf")

# ---------------------------------------------------------------- manifest
slit_top, slit_bot = L2B(139.4, 112.0), L2B(139.4, -143.0)
manifest = dict(
    version=3, params=vars(args), thickness=T, tilt=TILT, c_rot=C_ROT, dz=DZ, wing=WING,
    m4_holes_local=M4_HOLES, m4_holes_body=[L2B(x, z) for x, z in M4_HOLES], m4_d=M4_D,
    bays_right_local=BAYS, fin_x=FIN_X, fin_z=FIN_Z, fin_tabs=FIN_TABS, fin_depth=FD,
    yoke_corners=cL, shoulder_strap_center=SH_C, shoulder_strap_angle=SH_ANG, bridge_z=BRIDGE_Z, spine_half=SPINE_HALF,
    speaker_mount_body=(115.0, 0.0), ear_angles=EAR_ANG, bolt_angles=BOLT_ANG, ua_center_local=ua_c,
    jacket_slit_body=dict(top=slit_top, bottom=slit_bot), base_face_body=[L2B(*q) for q in expand(BASE_FACE)],
    speaker=dict(d=SPK_D, front_hole=SPK_D - 5.0, spacer_id=SPK_D + 0.6, back_hole=SPK_D - 14.0, bolt_r=BOLT_R, ring_od=2 * R_OUT, clamp_od=2 * r_small),
    strap_angles=STRAP_ANG, layout=LAYOUT, order=ORDER,
    parts={p["id"]: dict(name=p["name"], mirror=p["mirror"], meta=p["meta"],
                         outer_sheet=[tfs[p["id"]](*q) for q in p["outer"]],
                         outer_local=p["outer"],
                         holes_local=[list(h) if h[0] == "circle" else ["poly", h] for h in p["holes"]],
                         engrave_local=[list(e) for e in p["engrave"]]) for p in parts},
)
(HERE / "build_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"parts {len(parts)}  DZ={DZ:.1f}  wing X {min(q[0] for q in wing_body):.1f}..{max(q[0] for q in wing_body):.1f}"
      f"  Z {min(q[1] for q in wing_body):.1f}..{max(q[1] for q in wing_body):.1f}")
