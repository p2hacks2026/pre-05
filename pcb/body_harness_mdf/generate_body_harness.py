"""P2HACKS 2026 「！」ハーネス v4（3点支持自立スピーカー・スタイロ厚み合わせ・電装開放版）— レーザー切断データ生成

レインコート（バッグインレインジャケット、着丈 約75cm・胸囲 約120cm）の下に着る前提の v4。
ダイソー MDF 600×300×6.0mm 1枚で1人分（右側に大きな予備端材を温存）。工房 VLS3.75 用 SVG（赤=切断 / 青=刻印、<text> なし）。

v3 → v4 の主な改良:
  1. 左肩スピーカー台座 P7A（方式A）:
     ・コートへのボルト共締め・裏面蝶ナットを廃止。ハーネス側でスピーカーを完結固定（結束バンド3本で任意のスピーカー奥行に対応・体側はフラット＋スポンジ）。
     ・P7A に第3の耳（外下 306° → 左わき前 Y バックル P6J）を追加し、3方向張力で鎖骨下 (X=112, Z=0) にコート無しで自立固定。コートは上から羽織るだけ。
  2. 右ヨーク P1R（方式B）:
     ・MDFフィン P3×2 とほぞ穴を廃止し、手持ち 25mm スタイロフォーム端材（「コの字」ブリッジ 65mm高）の刻印ガイド＋結束丸穴へ変更（約85g軽量化・切断長大幅短縮）。
     ・電池 BOX×2 を縦並び（スライド蓋が上へ自由に開く）、ESP32-S3 を縦置き（USB-C が下側開放部へ出て組んだまま挿抜可能）、アンプ枠を未定基板対応の汎用 φ4 丸穴グリッド化。
  3. 背骨ブリッジと将来 LED 拡張・多パス炭化対策:
     ・背骨ブリッジ帯の上側を Z=+22mm、下側を Z=-90mm に広げて左右ヨークのねじれを抑制（背骨上 40mm 隙間は維持）。
     ・P1L の 07 土台内側脇に、将来の「！」内部 LED 配線用の予備結束丸穴を追加。
     ・多パス切断で角が炭化しやすい四角結束穴をすべて φ4.0〜4.2mm 丸穴へ変更し、P7B/C 外周リム幅を 3.0→4.5mm、P7A 耳幅を 35→39mm に強化。
"""
import argparse
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent

ap = argparse.ArgumentParser()
ap.add_argument("--speaker-d", type=float, default=40.0, help="スピーカー外径 mm（本人実測 約40mm）")
ap.add_argument("--shoulder-slope", type=float, default=20.0, help="首側→肩先の下がり角 度（＝機構の傾き）")
ap.add_argument("--styro-depth", type=float, default=65.0, help="右側スタイロフォームスペーサーの高さ目安 mm")
ap.add_argument("--strap-slot-w", type=float, default=4.0, help="25mm PPテープ用スリット幅 mm")
ap.add_argument("--strap-slot-l", type=float, default=27.0, help="25mm PPテープ用スリット長 mm")
args = ap.parse_args()

T = 6.0
SPK_D = args.speaker_d
TILT = args.shoulder_slope
STYRO_D = args.styro_depth
SSW, SSL = args.strap_slot_w, args.strap_slot_l
TANS = math.tan(math.radians(TILT))

M4_HOLES = [(83.7, 50.0), (83.7, 94.0), (185.7, 11.0), (185.7, 94.0)]   # 3MF 実測（局所）
M4_D = 4.3
ZIP_D = 4.0      # 結束バンド用丸穴（幅 2.5〜3.6mm バンド対応、多パス切断で角焼けしない）
ZIP_WIDE_D = 4.5 # スタイロ固定用の太め結束バンド対応丸穴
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
    return rrect_rot(cx, cy, hl, hw, ux, uy, vx, vy, min(1.2, hw * 0.45))


def rrect_rot(cx, cy, hl, hw, ux, uy, vx, vy, r):
    pts = [(cx + sx * hl * ux + sy * hw * vx, cy + sx * hl * uy + sy * hw * vy)
           for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return fillet(pts, [r] * 4) if r > 0 else pts


def circle(cx, cy, d):
    return ("circle", cx, cy, d / 2)


def dot_marks(cx, cy, n, ang_deg=0, pitch=3.0):
    a = math.radians(ang_deg)
    return [("circle", cx + (i - (n - 1) / 2) * pitch * math.cos(a),
             cy + (i - (n - 1) / 2) * pitch * math.sin(a), 0.75) for i in range(n)]


def poly_with_notch(cx, cy, r, notch_ang, notch_w, notch_depth):
    half = math.degrees(math.asin(notch_w / 2 / r))
    pts = arc_pts(cx, cy, r, notch_ang + half, notch_ang + 360 - half)
    a = math.radians(notch_ang); ux, uy = math.cos(a), math.sin(a); vx, vy = -uy, ux
    ro, hw = r + notch_depth, notch_w / 2
    return pts + [(cx + ux * ro - vx * hw, cy + uy * ro - vy * hw), (cx + ux * ro + vx * hw, cy + uy * ro + vy * hw)]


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


# ---------------------------------------------------------------- 局所 → 体座標
def _rot(x, z):
    a = math.radians(-TILT)
    dx, dz = x - C_ROT[0], z - C_ROT[1]
    return C_ROT[0] + dx * math.cos(a) - dz * math.sin(a), C_ROT[1] + dx * math.sin(a) + dz * math.cos(a)


# 土台の上端が肩の線の 5mm 下に来るように下げる量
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


# --- P0 テストゲージ（最初に切って貫通パス数・M4穴・丸結束穴・25mm帯スリットを確認）
g_holes, g_eng = [], []
for i, d in enumerate((4.1, M4_D, 4.5)):
    g_holes.append(circle(9 + 10 * i, 20, d))
    g_eng += dot_marks(9 + 10 * i, 25.0, i + 1, 0, 2.2)
g_holes.append(circle(41, 20, ZIP_D))
g_holes.append(circle(51, 20, ZIP_WIDE_D))
g_holes.append(slot(17, 8.0, SSL, SSW, 0))
g_holes.append(slot(47, 8.0, SSL, SSW + 0.5, 0))
g_eng += dot_marks(17, 13.0, 1)
g_eng += dot_marks(47, 13.0, 2)
part("P0", "テストゲージ（最初に切断）", rrect(0, 0, 64, 30, 3), g_holes, g_eng)

# --- P1L / P1R ヨーク（左右 2 枚。背骨の上は 40mm あけ、上下スパンを広げた帯 2 本でつなぐ）
x0, x1, z0, z1 = WING
SPINE_HALF = 20.0
def solve_x_on_edge(zl, X_target):
    a_ = math.radians(-TILT)
    return C_ROT[0] + (X_target - C_ROT[0] + (zl - C_ROT[1]) * math.sin(a_)) / math.cos(a_)

cL = {k: L2B(*p) for k, p in dict(ib=(x0, z0), ob=(x1, z0), ot=(x1, z1), it=(x0, z1)).items()}
top_in = L2B(solve_x_on_edge(z1, 70.0), z1)
bot_in = L2B(solve_x_on_edge(z0, SPINE_HALF), z0)
NECK1, NECK2 = (34.0, 68.0), (SPINE_HALF, 46.0)
wing_body = fillet([bot_in, cL["ob"], cL["ot"], top_in, NECK1, NECK2], [8, 15, 10, 10, 15, 10])

SH_ANG = 30.0
sh_dir = (math.sin(math.radians(SH_ANG)), math.cos(math.radians(SH_ANG)))
SH_C = (46.0, 52.0)           # 肩帯出口（上ブリッジ Z=+20 と干渉せず十分な橋幅を確保）
BRIDGE_Z = (20.0, -88.0)      # v3 (10, -85) → スパン 108mm に拡大し上側の開きモーメントを抑制

def body_holes(side):
    """体座標で置く共通穴（side=+1 左, -1 右）: 肩の帯・背骨をまたぐ帯・中央寄り配線結束丸穴。"""
    hs, es = [], []
    for d in (0.0, -10.0):
        hs.append(slot(side * (SH_C[0] + sh_dir[0] * d), SH_C[1] + sh_dir[1] * d, SSL, SSW, -side * SH_ANG))
    es += dot_marks(side * (SH_C[0] - sh_dir[0] * 18.5), SH_C[1] - sh_dir[1] * 18.5, 1 if side > 0 else 2, -side * SH_ANG)
    for zc in BRIDGE_Z:
        for xc in (27.0, 37.0):
            hs.append(slot(side * xc, zc, SSL, SSW, 90))
    # 背骨ブリッジに沿わせる横断配線（サーボ・スピーカー・将来LED）の結束丸穴（X=31mm：内縁X=20から11mm内側、かつ右スタイロ脚 x>=74 の外）
    for zc in (-18.0, -48.0):
        hs.append(circle(side * 31.0, zc, ZIP_D))
    return hs, es

# 左ヨーク P1L: 07 土台取付穴 + 軽量化窓（角R10でレーザー減速焼け緩和） + 将来LED線用の予備丸穴
left_holes = [rrect(114, 14, 158, 86, 10),         # 07 土台の窓の裏
              rrect(132, -74, 166, -14, 10)]       # 格納した「！」の裏
left_holes += [circle(x, z, M4_D) for x, z in M4_HOLES]
# 将来の「！」内部 LED 配線用の予備結束丸穴（07 土台の左下斜辺の外側に沿って上ブリッジへ導く）
LED_RESERVE_LOCAL = [(78.0, 18.0), (96.0, -4.0)]
left_holes += [circle(x, z, ZIP_D) for x, z in LED_RESERVE_LOCAL]

UA_ANG = 90 + TILT
ua_dir = (math.cos(math.radians(TILT)), math.sin(math.radians(TILT)))
ua_c = (182.0, -66.0)
ua_slots = [slot(ua_c[0] + ua_dir[0] * d, ua_c[1] + ua_dir[1] * d, SSL, SSW, UA_ANG) for d in (-5.0, 5.0)]
left_holes += ua_slots
lh = [map_shape(h, L2B) for h in left_holes]
le = [map_shape(("poly", expand(BASE_FACE), True), L2B)]
le += [map_shape(m, L2B) for m in dot_marks(ua_c[0] - 16 * ua_dir[0], ua_c[1] - 16 * ua_dir[1], 3, UA_ANG)]
bh, be = body_holes(+1); lh += bh; le += be
# 上向き矢印（刻印）
le.append(map_shape(("poly", [(100, -42), (100, -18)], False), L2B))
le.append(map_shape(("poly", [(95, -24), (100, -18), (105, -24)], False), L2B))
part("P1L", "ヨーク左（「！」の機構＋将来LED予備穴）", wing_body, lh, le, mirror=True,
     meta=dict(view="背中から離れる面（07 土台を付ける面）から見た図"))

# 右ヨーク P1R:
#   ・電池BOX①②を縦並び（z=+20..+88、上端開放でスライド蓋がそのまま開く）
#   ・ESP32-S3を縦置き（z=-73..-4, x=99..129、下端開放でUSB-Cケーブルを組んだまま挿抜可）
#   ・アンプ枠を未定基板対応の汎用グリッド（z=-60..-12, x=135..168、縦横両対応の φ4 丸穴配置）
#   ・両脇（x=72..95, x=171..194, z=-36..+94）に手持ち 25mm スタイロフォーム脚の刻印枠＋結束丸穴
BAYS = [
    ("電池BOX①", 97, 130, 18, 86),
    ("電池BOX②", 137, 170, 18, 86),
    ("ESP32-S3", 107, 137, -73, -4),
    ("アンプ汎用", 143, 171, -52, -6),
]
# 電池BOX・ESP32・汎用アンプ固定丸穴（刻印枠・下ブリッジスリット・わき帯スリットと干渉ゼロ）
TIE_ROUNDS = [
    # 電池BOX①② 上段・下段の横結束
    (93.8, 68.0), (133.5, 68.0), (173.2, 68.0),
    (93.8, 34.0), (133.5, 34.0), (173.2, 34.0),
    # ESP32-S3 横結束（USB-C とアンテナを避けた中腹2か所）
    (103.5, -22.0), (140.0, -22.0),
    (103.5, -48.0), (140.0, -48.0),
    # アンプ汎用マルチピッチ丸穴グリッド（小型18x19〜中型28x45まで縦・横どちらでも結束可）
    (147.0, -11.0), (156.5, -11.0), (166.0, -11.0),
    (147.0, -29.0), (166.0, -29.0),
    (147.0, -47.0), (156.5, -47.0), (166.0, -47.0),
]
# スタイロフォーム「コの字」ブリッジ脚（z=-24..+76 = 長さ100mm に収め、内側の配線穴 z=-30.5 と干渉ゼロ）
STYRO_FEET = [
    ("スタイロ脚(内)", 74, 90, -24, 76),
    ("スタイロ脚(外)", 176, 191, -24, 76),
]
STYRO_TIES = [
    (69.0, 44.0), (69.0, 10.0),
    (194.2, 44.0), (194.2, 10.0),
]

right_holes = [circle(x, z, ZIP_D) for x, z in TIE_ROUNDS]
right_holes += [circle(x, z, ZIP_WIDE_D) for x, z in STYRO_TIES]
right_holes += ua_slots
rh = [map_shape(h, R2B) for h in right_holes]
re_ = [map_shape(("poly", rect(a, c, b, d), True), R2B) for _, a, b, c, d in BAYS]
# スタイロ脚ガイドは四隅L字マークまたは枠線で刻印（電装枠と見分けやすいよう二重角ノッチ付き枠）
for _, a, b, c, d in STYRO_FEET:
    re_.append(map_shape(("poly", rect(a, c, b, d), True), R2B))
    re_.append(map_shape(("poly", [(a, c), (b, d)], False), R2B))
re_ += [map_shape(m, R2B) for m in dot_marks(ua_c[0] - 16 * ua_dir[0], ua_c[1] - 16 * ua_dir[1], 4, UA_ANG)]
bh, be = body_holes(-1); rh += bh; re_ += be
# USB-C 引き出し向き（下向き矢印）と上向き矢印の刻印
re_.append(map_shape(("poly", [(114, -76), (114, -84)], False), R2B))
re_.append(map_shape(("poly", [(110, -80), (114, -84), (118, -80)], False), R2B))
re_.append(map_shape(("poly", [(151, -83), (151, -67)], False), R2B))
re_.append(map_shape(("poly", [(147, -72), (151, -67), (155, -72)], False), R2B))
part("P1R", "ヨーク右（縦電池・開放ESP32・汎用アンプ・スタイロ台）", [(-x, z) for x, z in wing_body], rh, re_, mirror=True,
     meta=dict(view="背中から離れる面から見た図"))

# --- P5A 胸の中央のリング（帯 4 本の集まるハブ。コートの下に隠れる）
#   平衡位置 (0, -62): ①b 左肩スピーカーから 29° / ② 右肩から 117° / ④ 右わきから 193° / ③a 左わきYバックルから 356°
#   スリット同士の周方向間隔に余裕を持たせるため ①b=38°, ②=118°, ④=193°, ③a=352°（全隣接ギャップ < 160° で完全安定）
STRAP_ANG = {1: 38.0, 2: 118.0, 4: 193.0, 3: 352.0}
R_OUT = 54.0
hub_h, hub_e = [circle(0, 0, 26.0)], []
for n, a in STRAP_ANG.items():
    for r in (37.0, 47.0):
        hub_h.append(slot(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), SSL, SSW, a + 90))
    hub_e += dot_marks(26.0 * math.cos(math.radians(a)), 26.0 * math.sin(math.radians(a)), n, a + 90, 2.3)
part("P5A", "胸の中央のリング（帯 4 本）", arc_pts(0, 0, R_OUT, 0, 360)[:-1], hub_h, hub_e)

# --- P7A / P7B / P7C 左肩のスピーカー 3 点支持ユニット（方式A：ハーネス側完結・コート非干渉・裏面蝶ナットなし）
#   前から見た図（+x＝本人の左肩外側、+y＝上）:
#     耳 1 (点1, 116°): 左肩の上から来る帯①
#     耳 2 (点1, 209°): 胸の中央リング P5A へ行く帯①b
#     耳 3 (点5, 306°): 左わき前 Y バックル P6J へ引いて鎖骨下 (X=112, Z=0) に自立させる支え帯⑤
BOLT_R = SPK_D / 2 + 7.5            # 27.5mm（スピーカー外周から余裕を確保）
BOLT_ANG = (55.0, 165.0, 258.0)     # 3つの耳 (116°, 209°, 306°) の中間に配置
EAR_SPECS = [(116.0, 1), (209.0, 1), (306.0, 5)]
EAR_W, EAR_L = 39.0, 53.0           # 耳幅 35→39mm に拡大（27mmスリット両脇 6.0mm 肉厚）
r_small = BOLT_R + 6.5              # 34.0mm（φ68mm：穴外側のリム肉厚 3.0→4.5mm に強化）
bolt_h = [circle(BOLT_R * math.cos(math.radians(a)), BOLT_R * math.sin(math.radians(a)), ZIP_D) for a in BOLT_ANG]

mount_pts = arc_pts(0, 0, r_small, 0, 360, 4)
for ea, _ in EAR_SPECS:
    a_ = math.radians(ea)
    mount_pts += [(x * math.cos(a_) - y * math.sin(a_), x * math.sin(a_) + y * math.cos(a_))
                  for x, y in rrect(0, -EAR_W / 2, EAR_L, EAR_W / 2, 8)]
mount_h, mount_e = [circle(0, 0, SPK_D - 5.0)] + bolt_h, []
for ea, ndots in EAR_SPECS:
    for r in (35.0, 45.0):
        mount_h.append(slot(r * math.cos(math.radians(ea)), r * math.sin(math.radians(ea)), SSL, SSW, ea + 90))
    mount_e += dot_marks(50.0 * math.cos(math.radians(ea)), 50.0 * math.sin(math.radians(ea)), ndots, ea + 90, 2.2)
part("P7A", "左肩スピーカー台座（3点支持・前面）", hull(mount_pts), mount_h, mount_e)
part("P7B", "スピーカー胴枠リング", arc_pts(0, 0, r_small, 0, 360)[:-1],
     [poly_with_notch(0, 0, SPK_D / 2 + 0.3, 15.0, 6.0, 3.2)] + bolt_h)
part("P7C", "スピーカー背面押さえ（体側フラット）", arc_pts(0, 0, r_small, 0, 360)[:-1],
     [poly_with_notch(0, 0, (SPK_D - 14.0) / 2, 15.0, 6.0, 3.2)] + bolt_h)

# --- P6J 左わき前 Y字ジョイントバックル（左わき帯③・胸リング行き③a・肩スピーカー支え⑤の3方向合流）
#   前から見た角度: 118° (P7A 耳3へ = 点5), 182° (P5A 点3へ = 点3), 318° (左わき経由 P1L 点3へ = 点3)
#   角度間隔 64°・半径 29/39mm により隣り合うスリット間の MDF 肉厚を 5.5mm 以上確保
Y_SPECS = [(118.0, 5), (182.0, 3), (318.0, 3)]
Y_EAR_W, Y_EAR_L = 39.0, 47.0
y_pts = arc_pts(0, 0, 24.0, 0, 360, 6)
y_h, y_e = [circle(0, 0, 14.0)], []
for ya, ndots in Y_SPECS:
    a_ = math.radians(ya)
    y_pts += [(x * math.cos(a_) - y * math.sin(a_), x * math.sin(a_) + y * math.cos(a_))
              for x, y in rrect(0, -Y_EAR_W / 2, Y_EAR_L, Y_EAR_W / 2, 7)]
    for r in (29.0, 39.0):
        y_h.append(slot(r * math.cos(math.radians(ya)), r * math.sin(math.radians(ya)), SSL, SSW, ya + 90))
    y_e += dot_marks(43.8 * math.cos(math.radians(ya)), 43.8 * math.sin(math.radians(ya)), ndots, ya + 90, 2.2)
part("P6J", "左わき前 Y字分岐バックル", hull(y_pts), y_h, y_e)


# ---------------------------------------------------------------- layout（左上 x, y, 回転）
# P3a/P3b 等を廃止したことで左〜中央に全パーツが余裕で収まり、下部に大きな無傷の予備端材が残る！
LAYOUT = {
    "P0":  (354, 248, 0),
    "P1L": (8,   8,   TILT),
    "P1R": (179, 8,   -TILT),
    "P5A": (349, 8,   0),
    "P7A": (463, 8,   0),
    "P7B": (349, 123, 0),
    "P7C": (422, 123, 0),
    "P6J": (495, 132, 0),
}

ORDER = ["P0", "P5A", "P7A", "P7B", "P7C", "P6J", "P1L", "P1R"]   # テストゲージ先頭 → 小物 → ヨーク最後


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


def build_svg(with_engrave, tfs):
    L = ['<?xml version="1.0" encoding="utf-8"?>',
         '<svg xmlns="http://www.w3.org/2000/svg" width="600mm" height="300mm" viewBox="0 0 600 300" version="1.1">',
         '  <!-- P2HACKS 2026 body harness v4 (3-strap self-stabilized shoulder speaker, styrofoam spacer, open electronics) -->',
         '  <!-- Sheet: Daiso MDF 600x300x6.0mm / Universal Laser VLS3.75. Import at 100% (mm). #FF0000 = cut, #0000FF = engrave. No text. -->']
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
# 旧 v3 名の SVG が同フォルダに混在して誤カットしないよう整理（退避済みは old_v3_split_yoke/ に保持）
for old_svg in out_dir.glob("p2hacks_harness_v3_*.svg"):
    old_svg.unlink()
(out_dir / "p2hacks_harness_v4_daiso600x300_6mm_cut_only.svg").write_text(build_svg(False, tfs), encoding="utf-8")
(out_dir / "p2hacks_harness_v4_daiso600x300_6mm_with_engrave.svg").write_text(build_svg(True, tfs), encoding="utf-8")


# ---------------------------------------------------------------- 1:1 実寸型紙 PDF（A3 1枚目＝ヨーク左右、A4 2枚目＝全小物1枚に集約！）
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
    ([("P5A", 8, 8, 0), ("P7A", 118, 8, 0),
      ("P7B", 8, 128, 0), ("P7C", 82, 128, 0),
      ("P6J", 8, 204, 0), ("P0", 118, 220, 0)], 210, 297),
]
import fitz
pdf = fitz.open()
for pg, w, h in pages:
    src = fitz.open(stream=template_svg(pg, w, h).encode("utf-8"), filetype="svg")
    pdf.insert_pdf(fitz.open("pdf", src.convert_to_pdf()))
tdir = HERE / "template_1to1"
tdir.mkdir(exist_ok=True)
for old_pdf in tdir.glob("p2hacks_harness_v3_*.pdf"):
    old_pdf.unlink()
pdf.save(tdir / "p2hacks_harness_v4_template_1to1_A3yoke_A4parts.pdf")

# ---------------------------------------------------------------- manifest
slit_top, slit_bot = L2B(139.4, 112.0), L2B(139.4, -143.0)
manifest = dict(
    version=4, params=vars(args), thickness=T, tilt=TILT, c_rot=C_ROT, dz=DZ, wing=WING,
    m4_holes_local=M4_HOLES, m4_holes_body=[L2B(x, z) for x, z in M4_HOLES], m4_d=M4_D,
    zip_d=ZIP_D, zip_wide_d=ZIP_WIDE_D, led_reserve_local=LED_RESERVE_LOCAL,
    bays_right_local=BAYS, styro_feet_local=STYRO_FEET, styro_ties_local=STYRO_TIES, styro_depth=STYRO_D,
    yoke_corners=cL, shoulder_strap_center=SH_C, shoulder_strap_angle=SH_ANG, bridge_z=BRIDGE_Z, spine_half=SPINE_HALF,
    speaker_mount_body=(112.0, 0.0), chest_hub_body=(0.0, -62.0), armpit_y_body=(165.0, -72.0),
    ear_specs=EAR_SPECS, y_specs=Y_SPECS, bolt_angles=BOLT_ANG, ua_center_local=ua_c,
    jacket_slit_body=dict(top=slit_top, bottom=slit_bot), base_face_body=[L2B(*q) for q in expand(BASE_FACE)],
    speaker=dict(d=SPK_D, front_hole=SPK_D - 5.0, spacer_id=SPK_D + 0.6, back_hole=SPK_D - 14.0,
                 bolt_r=BOLT_R, ring_od=2 * R_OUT, clamp_od=2 * r_small),
    strap_angles=STRAP_ANG, layout=LAYOUT, order=ORDER,
    parts={p["id"]: dict(name=p["name"], mirror=p["mirror"], meta=p["meta"],
                         outer_sheet=[tfs[p["id"]](*q) for q in p["outer"]],
                         outer_local=p["outer"],
                         holes_local=[list(h) if h[0] == "circle" else ["poly", h] for h in p["holes"]],
                         engrave_local=[list(e) for e in p["engrave"]]) for p in parts},
)
(HERE / "build_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"v4 generated: parts={len(parts)}  DZ={DZ:.1f}  wing X {min(q[0] for q in wing_body):.1f}..{max(q[0] for q in wing_body):.1f}"
      f"  Z {min(q[1] for q in wing_body):.1f}..{max(q[1] for q in wing_body):.1f}")
