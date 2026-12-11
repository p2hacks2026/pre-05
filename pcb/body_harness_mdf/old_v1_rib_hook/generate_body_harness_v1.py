"""P2HACKS 2026 「！」を肩に載せるMDFハーネス — レーザー切断データ生成

ダイソー MDF 600x300x6.0mm 1枚に1人分。工房 VLS3.75 用 SVG（赤=切断 / 青=ベクター刻印、<text> なし）。

座標の約束（3MF「組み立て_ランタンと機構.3mf」と同じ）:
  X = 左右（背骨中心 0、左肩側が +） / Y = 前後（背板の背中側の面が Y=99、+Y が背中から離れる側）
  Z = 高さ（07 機構の土台の下端 0）
背板は Y=93..99。その背中側 (Y<93) に体、Y>99 に 07 土台と「！」。

部品:
  P0A/P0B テストゲージ（最初に切る）
  P1  背板（07 土台の M4 穴 x4、リブ差し込み穴、電池・ESP32 の結束バンド穴、帯②③の2連スリット）
  P2  肩掛けリブ x2（同形）
  P4  肩の前板（リブ前端を受け、帯①の2連スリット）
  P5A 胸リング前面（スピーカー音孔、帯①②③の2連スリット）
  P5B スピーカー胴枠リング / P5C 背面押さえリング
  P6  25mm 帯用コキカン x3
"""
import argparse
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent

# ---------------------------------------------------------------- params
ap = argparse.ArgumentParser()
ap.add_argument("--speaker-d", type=float, default=40.0, help="スピーカー外径 mm（本人実測 約40mm）")
ap.add_argument("--slot-w", type=float, default=6.0, help="ほぞ穴の幅 mm（テストゲージで決める）")
ap.add_argument("--tab-len", type=float, default=5.8, help="背板に刺さるほぞの長さ mm（板厚より少し短く）")
ap.add_argument("--shoulder-depth", type=float, default=105.0, help="肩の前後の内のり mm（服・スポンジ込み）")
ap.add_argument("--shoulder-slope", type=float, default=20.0, help="首側→肩先の下がり角 度")
ap.add_argument("--strap-slot-w", type=float, default=4.0)
ap.add_argument("--strap-slot-l", type=float, default=27.0)
args = ap.parse_args()

T = 6.0                      # 板厚（公称）
SLOT_W = args.slot_w
TAB = args.tab_len
SPK_D = args.speaker_d
D = args.shoulder_depth      # 肩の前後内のり
W = 22.0                     # リブの幅
RB, RF = 50.0, 30.0          # 肩の後ろ側・前側の丸み
LF = 60.0                    # 前脚の長さ（肩頂から下へ）
SSW, SSL = args.strap_slot_w, args.strap_slot_l

RIB_X = (103.0, 168.0)       # リブの板厚中心 X
ZS1 = 85.0                   # 首側リブの肩頂（内のり上端）Z
ZS = (ZS1, ZS1 - (RIB_X[1] - RIB_X[0]) * math.tan(math.radians(args.shoulder_slope)))

# 3MF から実測した 07 土台の M4 穴（X, Z）と取付面の外形
M4_HOLES = [(83.7, 50.0), (83.7, 94.0), (185.7, 11.0), (185.7, 94.0)]
M4_D = 4.3
BASE_FACE = [(69.7, 41.93), (108.77, 0.0), (184.7, 0.0), ("arc", 184.7, 6.0, 6.0, -90, 0),
             (190.7, 97.0), ("arc", 184.7, 97.0, 6.0, 0, 90), (69.7, 103.0)]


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
    """多角形の各頂点を半径 radii[i] で丸める（0 は角のまま）。"""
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
        dc = r / math.sin(th / 2)
        C = (P[0] + bis[0] * dc, P[1] + bis[1] * dc)
        a0 = math.degrees(math.atan2(T1[1] - C[1], T1[0] - C[0]))
        a1 = math.degrees(math.atan2(T2[1] - C[1], T2[0] - C[0]))
        d = (a1 - a0 + 540) % 360 - 180
        out += arc_pts(C[0], C[1], r, a0, a0 + d)
    return out


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def rrect(x0, y0, x1, y1, r):
    return fillet(rect(x0, y0, x1, y1), [r] * 4)


def slot(cx, cy, length, width, ang_deg):
    """中心 (cx,cy)、長辺方向 ang_deg の長方形。"""
    a = math.radians(ang_deg)
    ux, uy = math.cos(a), math.sin(a)
    vx, vy = -uy, ux
    hl, hw = length / 2, width / 2
    return [(cx + sx * hl * ux + sy * hw * vx, cy + sx * hl * uy + sy * hw * vy)
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def circle(cx, cy, d):
    return ("circle", cx, cy, d / 2)


def dot_marks(cx, cy, n, ang_deg=0, pitch=3.0):
    """刻印用の小さな点 n 個（帯の番号を文字なしで示す）。"""
    a = math.radians(ang_deg)
    return [("circle", cx + (i - (n - 1) / 2) * pitch * math.cos(a),
             cy + (i - (n - 1) / 2) * pitch * math.sin(a), 0.7) for i in range(n)]


def poly_with_notch(cx, cy, r, notch_ang, notch_w, notch_depth):
    """半径 r の円に、外向きの切り欠き（配線逃げ）を足した穴形状。"""
    half = math.degrees(math.asin(notch_w / 2 / r))
    pts = arc_pts(cx, cy, r, notch_ang + half, notch_ang + 360 - half)
    a = math.radians(notch_ang); ux, uy = math.cos(a), math.sin(a); vx, vy = -uy, ux
    ro = r + notch_depth
    hw = notch_w / 2
    pts += [(cx + ux * ro - vx * hw, cy + uy * ro - vy * hw), (cx + ux * ro + vx * hw, cy + uy * ro + vy * hw)]
    return pts


# ---------------------------------------------------------------- parts (local coords, y up)
parts = []


def part(pid, name, outer, holes=(), engrave=(), mirror=False, meta=None):
    p = dict(id=pid, name=name, outer=outer, holes=list(holes), engrave=list(engrave), mirror=mirror, meta=meta or {})
    parts.append(p)
    return p


# --- P0 テストゲージ
g_holes, g_eng = [], []
for i, w in enumerate((SLOT_W - 0.2, SLOT_W, SLOT_W + 0.2)):
    g_holes.append(slot(12 + 20 * i, 26, 16.2, w, 0))
    g_eng += dot_marks(12 + 20 * i, 31.5, i + 1)
for i, d in enumerate((4.1, M4_D, 4.5)):
    g_holes.append(circle(8 + 9 * i, 16, d))
g_holes.append(circle(36, 16, 4.0))                 # M3 / 細い結束バンド
g_holes.append(slot(46, 16, 5.0, 2.6, 90))          # 結束バンド穴
g_holes.append(slot(18, 6.5, SSL, SSW, 0))           # 帯スリット 標準
g_holes.append(slot(48, 6.5, SSL, SSW + 0.5, 0))     # 帯スリット +0.5
part("P0A", "テストゲージ（穴側）", rrect(0, 0, 64, 36, 2), g_holes, g_eng)
part("P0B", "テストゲージ（ほぞ側 16mm）", rect(0, 0, 16, 40), [], dot_marks(8, 35, 1))

# --- P2 肩掛けリブ（u=前方向、z'=肩頂からの高さ）
def rib_outline():
    pts = []
    # 背中側の縁 u=0（下から上へ）。ほぞ 2 本を背板側 (u<0) へ出す
    zb0 = -25.0
    pts += [(0, zb0)]
    for z0, z1 in ((-19.0, -4.0), (4.0, 19.0)):
        pts += [(0, z0), (-TAB, z0), (-TAB, z1), (0, z1)]
    pts += [(0, W)]
    # 上の外周 → 前側の外アーチ
    pts += [(D - RF, W)]
    pts += arc_pts(D - RF, -RF, RF + W, 90, 0)[1:]
    # 前脚の前縁（上から下へ）。肩の前板 P4 へほぞ 1 本
    pts += [(D + W, -38.0), (D + W + T, -38.0), (D + W + T, -54.0), (D + W, -54.0), (D + W, -LF), (D, -LF)]
    # 内側（肩に当たる面）：前 → 頂 → 背中側
    pts += arc_pts(D - RF, -RF, RF, 0, 90)
    # 背中側の内アーチは z'=zb0 まで。そこから水平に u=0 へ戻る（薄い刃先を作らない）
    a_end = 180 - math.degrees(math.asin((RB + zb0) / RB))
    pts += arc_pts(RB, -RB, RB, 90, a_end)[1:]
    return pts

rib_tabs_back = [(-19.0, -4.0), (4.0, 19.0)]
rib_tab_front = (-54.0, -38.0)
for k in range(2):
    part(f"P2{'ab'[k]}", f"肩掛けリブ（{'首側' if k == 0 else '肩先側'}）", rib_outline(), [],
         [("poly", [(D + W - 8, -LF + 6), (D + W - 8, -LF + 14)], False)],
         meta=dict(rib_x=RIB_X[k], z_s=ZS[k]))

# --- P1 背板（X, Z）。刻印は背中から離れる側（07 土台が付く面）＝レーザーで上を向く面
ch_a, ch_b = (55.0, 112.0), (0.0, 72.0)           # 首側上の角の面取り（帯②の出口）
plate_outer = fillet([(0, -88), (200, -88), (200, 112), ch_a, ch_b], [12, 12, 12, 20, 12])
ph, pe = [], []
# 07 土台の取付面の窓（軽量化） ＆ 下側右の窓（「！」が格納される下）
ph.append(rrect(114, 12, 158, 88, 6))
ph.append(rrect(132, -76, 166, -10, 6))
for (x, z) in M4_HOLES:
    ph.append(circle(x, z, M4_D))
# リブの差し込み穴
plate_slots = []
for k in range(2):
    for z0, z1 in rib_tabs_back:
        s = rect(RIB_X[k] - SLOT_W / 2, ZS[k] + z0 - 0.1, RIB_X[k] + SLOT_W / 2, ZS[k] + z1 + 0.1)
        ph.append(s); plate_slots.append(s)
# 帯② たすき（右肩へ）2 連スリット：面取り辺に平行
ex, ez = ch_a[0] - ch_b[0], ch_a[1] - ch_b[1]
el = math.hypot(ex, ez); ex, ez = ex / el, ez / el
nx, nz = ez, -ex                                    # 板の内側向き法線
mx, mz = (ch_a[0] + ch_b[0]) / 2, (ch_a[1] + ch_b[1]) / 2
ang_e = math.degrees(math.atan2(ez, ex))
for d in (13.0, 23.0):
    ph.append(slot(mx + nx * d, mz + nz * d, SSL, SSW, ang_e))
pe += dot_marks(mx + nx * 32, mz + nz * 32, 2, ang_e)
# 帯③ 左わきの下へ 2 連スリット（縦）
for x in (178.0, 188.0):
    ph.append(slot(x, -66.5, SSL, SSW, 90))
pe += dot_marks(183, -46, 3)
# 電装ベイ：電池 BOX x2（各 33x65）＋ ESP32-S3（30x70）。結束バンド穴を列で配置
bays = [("電池BOX①", 12, 45), ("電池BOX②", 50, 83), ("ESP32-S3", 88, 118)]
BAY_Z = (-82.0, -12.0)
for x in (8.5, 47.5, 85.5, 121.5):
    for z in (-30.0, -64.0):
        ph.append(slot(x, z, 5.0, 2.6, 90))
for _, x0, x1 in bays:
    pe.append(("poly", rect(x0, BAY_Z[0], x1, BAY_Z[1]), True))
# 07 土台の外形（位置合わせ用の刻印）
pe.append(("poly", expand(BASE_FACE), True))
# 上向き矢印
pe.append(("poly", [(30, 10), (30, 40)], False))
pe.append(("poly", [(24, 33), (30, 40), (36, 33)], False))
part("P1", "背板（07 土台・電装を載せる）", plate_outer, ph, pe, mirror=True,
     meta=dict(view="背中から離れる側（07 土台の面）から見た図。X は左右反転して描画"))

# --- P4 肩の前板（X, z）。前から見た図
f_x0, f_x1 = RIB_X[0] - 6.0 - SLOT_W / 2, RIB_X[1] + 6.0 + SLOT_W / 2
def zs_at(x):
    return ZS[0] + (ZS[1] - ZS[0]) * (x - RIB_X[0]) / (RIB_X[1] - RIB_X[0])
f_top, f_bot = -26.0, -86.0
front_outer = fillet([(f_x0, zs_at(f_x0) + f_bot), (f_x1, zs_at(f_x1) + f_bot),
                      (f_x1, zs_at(f_x1) + f_top), (f_x0, zs_at(f_x0) + f_top)], [6, 6, 6, 6])
fh, fe = [], []
for k in range(2):
    z0, z1 = rib_tab_front
    fh.append(rect(RIB_X[k] - SLOT_W / 2, ZS[k] + z0 - 0.1, RIB_X[k] + SLOT_W / 2, ZS[k] + z1 + 0.1))
slope = math.degrees(math.atan2(ZS[1] - ZS[0], RIB_X[1] - RIB_X[0]))
xc = (RIB_X[0] + RIB_X[1]) / 2
for d in (10.0, 20.0):
    fh.append(slot(xc, zs_at(xc) + f_bot + d, SSL, SSW, slope))
fe += dot_marks(xc, zs_at(xc) + f_bot + 29, 1)
fe.append(("poly", [(xc, zs_at(xc) + f_top - 14), (xc, zs_at(xc) + f_top - 4)], False))
fe.append(("poly", [(xc - 4, zs_at(xc) + f_top - 8), (xc, zs_at(xc) + f_top - 4), (xc + 4, zs_at(xc) + f_top - 8)], False))
part("P4", "肩の前板（帯①）", front_outer, fh, fe)

# --- P5 胸リング（前から見た図。右＝本人の左）
BOLT_R = SPK_D / 2 + 6.5
BOLT_ANG = (100.0, 220.0, 340.0)
STRAP_ANG = {1: 72.0, 2: 134.0, 3: -20.0}         # ①左肩前板へ ②右肩たすき ③左わき下
R_OUT = 57.0
ring_h, ring_e = [circle(0, 0, SPK_D - 5.0)], []
for a in BOLT_ANG:
    ring_h.append(circle(BOLT_R * math.cos(math.radians(a)), BOLT_R * math.sin(math.radians(a)), 4.0))
for n, a in STRAP_ANG.items():
    for r in (37.0, 47.0):
        ring_h.append(slot(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), SSL, SSW, a + 90))
    ring_e += dot_marks(53.0 * math.cos(math.radians(a)), 53.0 * math.sin(math.radians(a)), n, a + 90, 2.4)
part("P5A", "胸リング前面（音孔）", arc_pts(0, 0, R_OUT, 0, 360)[:-1], ring_h, ring_e,
     meta=dict(strap_angles=STRAP_ANG))
r_small = BOLT_R + 5.0
bolt_h = [circle(BOLT_R * math.cos(math.radians(a)), BOLT_R * math.sin(math.radians(a)), 4.0) for a in BOLT_ANG]
part("P5B", "スピーカー胴枠リング", arc_pts(0, 0, r_small, 0, 360)[:-1],
     [poly_with_notch(0, 0, SPK_D / 2 + 0.3, 160.0, 6.0, 3.0)] + bolt_h)
part("P5C", "スピーカー背面押さえ", arc_pts(0, 0, r_small, 0, 360)[:-1],
     [poly_with_notch(0, 0, (SPK_D - 14.0) / 2, 160.0, 6.0, 3.0)] + bolt_h)

# --- P6 コキカン x3（25mm 帯）
for i in range(3):
    part(f"P6{'abc'[i]}", "コキカン", rrect(0, 0, SSL + 12, 26, 3),
         [slot((SSL + 12) / 2, 8, SSL, SSW, 0), slot((SSL + 12) / 2, 18, SSL, SSW, 0)])


# ---------------------------------------------------------------- layout
LAYOUT = {  # id: (左上 x, 左上 y, 回転度)
    "P0A": (10, 10, 0), "P0B": (80, 10, 90),
    "P1": (10, 56, 0),
    "P2a": (222, 10, 0), "P2b": (222, 100, 0),
    "P4": (222, 192, 0),
    "P5A": (372, 10, 0), "P5B": (372, 136, 0), "P5C": (442, 136, 0),
    "P6a": (126, 10, 0), "P6b": (10, 262, 0), "P6c": (60, 262, 0),
}


def all_pts(p):
    pts = list(p["outer"])
    for h in p["holes"]:
        if h[0] == "circle":
            _, cx, cy, r = h
            pts += [(cx - r, cy - r), (cx + r, cy + r)]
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
    s = "M " + " L ".join(f"{x:.3f} {y:.3f}" for x, y in pts)
    return s + (" Z" if closed else "")


def shape_svg(shape, tf, sid, color):
    if shape[0] == "circle":
        _, cx, cy, r = shape
        x, y = tf(cx, cy)
        return f'<circle id="{sid}" cx="{x:.3f}" cy="{y:.3f}" r="{r:.3f}" />'
    if shape[0] == "poly":
        _, pts, closed = shape
        return f'<path id="{sid}" d="{fmt_poly([tf(*q) for q in pts], closed)}" />'
    return f'<path id="{sid}" d="{fmt_poly([tf(*q) for q in shape])}" />'


def build_svg(with_engrave, tfs):
    L = ['<?xml version="1.0" encoding="utf-8"?>',
         '<svg xmlns="http://www.w3.org/2000/svg" width="600mm" height="300mm" viewBox="0 0 600 300" version="1.1">',
         '  <!-- P2HACKS 2026 body harness for Daiso MDF 600x300x6.0mm / Universal Laser VLS3.75 -->',
         '  <!-- Import at 100% (mm). #FF0000 = vector cut, #0000FF = vector engrave. No text elements. -->']
    if with_engrave:
        L.append('  <g id="vector_engrave_first" fill="none" stroke="#0000FF" stroke-width="0.0254">')
        for p in parts:
            for i, e in enumerate(p["engrave"]):
                L.append("    " + shape_svg(e, tfs[p["id"]], f'{p["id"]}_eng{i}', "#0000FF"))
        L.append("  </g>")
    L.append('  <g id="vector_cuts" fill="none" stroke="#FF0000" stroke-width="0.0254" stroke-linecap="round" stroke-linejoin="round">')
    for p in parts:
        L.append(f'    <g id="{p["id"]}" data-name="{p["name"]}">')
        for i, h in enumerate(p["holes"]):
            L.append("      " + shape_svg(h, tfs[p["id"]], f'{p["id"]}_in{i}', "#FF0000"))
        L.append("      " + shape_svg(p["outer"], tfs[p["id"]], f'{p["id"]}_outer', "#FF0000"))
        L.append("    </g>")
    L.append("  </g>")
    L.append("</svg>")
    return "\n".join(L) + "\n"


tfs = {p["id"]: make_tf(p, *LAYOUT[p["id"]]) for p in parts}
out_dir = HERE / "svg_for_vls375"
out_dir.mkdir(exist_ok=True)
(out_dir / "p2hacks_harness_daiso600x300_6mm_cut_only.svg").write_text(build_svg(False, tfs), encoding="utf-8")
(out_dir / "p2hacks_harness_daiso600x300_6mm_with_engrave.svg").write_text(build_svg(True, tfs), encoding="utf-8")


# ---------------------------------------------------------------- A4 1:1 型紙（厚紙で試着・手切り用）
def template_svg(page_parts, title_marks=True):
    L = ['<?xml version="1.0" encoding="utf-8"?>',
         '<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297">',
         '<rect x="0" y="0" width="210" height="297" fill="white" />']
    for pid, left, top, rot in page_parts:
        p = next(q for q in parts if q["id"] == pid)
        tf = make_tf(p, left, top, rot)
        L.append('<g fill="none" stroke="#000" stroke-width="0.3">')
        L.append(shape_svg(p["outer"], tf, pid, "#000"))
        for i, h in enumerate(p["holes"]):
            L.append(shape_svg(h, tf, f"{pid}h{i}", "#000"))
            if h[0] == "circle" and h[3] > 1:
                x, y = tf(h[1], h[2])
                L.append(f'<path d="M {x-1.5:.2f} {y:.2f} L {x+1.5:.2f} {y:.2f} M {x:.2f} {y-1.5:.2f} L {x:.2f} {y+1.5:.2f}" stroke-width="0.15" />')
        L.append("</g>")
        L.append('<g fill="none" stroke="#3060ff" stroke-width="0.2">')
        for i, e in enumerate(p["engrave"]):
            L.append(shape_svg(e, tf, f"{pid}e{i}", "#3060ff"))
        L.append("</g>")
    # 50mm スケール（印刷倍率の確認用）
    L.append('<path d="M 10 290 L 60 290 M 10 287 L 10 293 M 60 287 L 60 293" stroke="#000" stroke-width="0.3" fill="none" />')
    L.append("</svg>")
    return "\n".join(L)


pages = [
    [("P1", 5, 8, 0)],
    [("P2a", 8, 8, 0), ("P2b", 8, 98, 0), ("P4", 8, 190, 0)],
    [("P5A", 8, 8, 0), ("P5B", 130, 8, 0), ("P5C", 130, 80, 0), ("P0A", 8, 130, 0), ("P0B", 80, 130, 0),
     ("P6a", 8, 180, 0), ("P6b", 60, 180, 0), ("P6c", 112, 180, 0)],
]
try:
    import fitz
    pdf = fitz.open()
    for pg in pages:
        src = fitz.open(stream=template_svg(pg).encode("utf-8"), filetype="svg")
        pdf.insert_pdf(fitz.open("pdf", src.convert_to_pdf()))
    tdir = HERE / "template_a4_1to1"
    tdir.mkdir(exist_ok=True)
    pdf.save(tdir / "p2hacks_harness_template_A4_1to1.pdf")
except ImportError:
    print("PyMuPDF なし: 型紙 PDF は省略")

# ---------------------------------------------------------------- manifest（検証用）
manifest = dict(
    params=vars(args), thickness=T, rib_x=RIB_X, z_s=ZS, rib_tabs_back=rib_tabs_back, rib_tab_front=rib_tab_front,
    m4_holes=M4_HOLES, m4_d=M4_D, bays=[(n, x0, x1, *BAY_Z) for n, x0, x1 in bays],
    speaker=dict(d=SPK_D, front_hole=SPK_D - 5.0, spacer_id=SPK_D + 0.6, back_hole=SPK_D - 14.0, bolt_r=BOLT_R),
    rib=dict(D=D, W=W, RB=RB, RF=RF, LF=LF),
    layout=LAYOUT,
    parts={p["id"]: dict(name=p["name"], mirror=p["mirror"], meta=p["meta"],
                         outer_sheet=[tfs[p["id"]](*q) for q in p["outer"]],
                         m4_sheet=[tfs[p["id"]](x, z) for x, z in M4_HOLES] if p["id"] == "P1" else None,
                         outer_local=p["outer"],
                         holes_local=[list(h) if h[0] == "circle" else ["poly", h] for h in p["holes"]],
                         engrave_local=[list(e) for e in p["engrave"]])
           for p in parts},
)
(HERE / "build_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
print("parts:", len(parts), " z_s:", [round(z, 2) for z in ZS])
