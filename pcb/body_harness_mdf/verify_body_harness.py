"""v4（3点支持自立スピーカー・スタイロ厚み合わせ・電装開放版）の SVG・PDF・3MF・張力釣合を検証する。
python -I verify_body_harness.py
"""
import json, math, re, sys, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
import fitz
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt
from scipy.spatial import cKDTree

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
SVG = HERE / "svg_for_vls375" / "p2hacks_harness_v4_daiso600x300_6mm_with_engrave.svg"
SVG_CUT = HERE / "svg_for_vls375" / "p2hacks_harness_v4_daiso600x300_6mm_cut_only.svg"
PDF_TPL = HERE / "template_1to1" / "p2hacks_harness_v4_template_1to1_A3yoke_A4parts.pdf"
MF = json.loads((HERE / "build_manifest.json").read_text(encoding="utf-8"))
ok_all = True


def check(name, ok, detail=""):
    global ok_all
    ok_all &= bool(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))


NS = "{http://www.w3.org/2000/svg}"


def shapes(elem):
    out = []
    for e in elem.iter():
        if e.tag == NS + "circle":
            out.append(("c", float(e.get("cx")), float(e.get("cy")), float(e.get("r")), e.get("id")))
        elif e.tag == NS + "path":
            nums = [float(v) for v in re.findall(r"-?\d+\.?\d*", e.get("d"))]
            out.append(("p", list(zip(nums[0::2], nums[1::2])), e.get("d").strip().endswith("Z"), e.get("id")))
    return out


root, root_cut = ET.parse(SVG).getroot(), ET.parse(SVG_CUT).getroot()
for r_, nm in ((root, "with_engrave"), (root_cut, "cut_only")):
    check(f"{nm}: <text> 要素 0 個", not list(r_.iter(NS + "text")))
    strokes = {g.get("stroke") for g in r_.iter(NS + "g") if g.get("stroke")}
    check(f"{nm}: 線色は赤/青のみ", strokes <= {"#FF0000", "#0000FF"}, str(sorted(strokes)))
    check(f"{nm}: 線幅 0.0254mm", {g.get("stroke-width") for g in r_.iter(NS + "g") if g.get("stroke-width")} == {"0.0254"})
    check(f"{nm}: 寸法 600x300mm", r_.get("width") == "600mm" and r_.get("height") == "300mm")
check("cut_only に青線なし", not [g for g in root_cut.iter(NS + "g") if g.get("stroke") == "#0000FF"])

cuts = [g for g in root.iter(NS + "g") if g.get("id") == "vector_cuts"][0]
groups = [g for g in cuts if g.tag == NS + "g"]
eng = [g for g in root.iter(NS + "g") if g.get("id") == "vector_engrave_first"][0]
check("切断順（各部品とも穴が先・外周が最後）", all(list(g)[-1].get("id", "").endswith("_outer") for g in groups))
check("テストゲージ P0 が最初・ヨーク P1L/P1R が最後",
      groups[0].get("id") == "P0" and [g.get("id") for g in groups[-2:]] == ["P1L", "P1R"])

xy = []
for g in groups:
    for s in shapes(g):
        xy += [(s[1] - s[3], s[2] - s[3]), (s[1] + s[3], s[2] + s[3])] if s[0] == "c" else s[1]
a = np.array(xy)
check("板の端から 5mm 以上内側", a[:, 0].min() >= 5 and a[:, 1].min() >= 5 and a[:, 0].max() <= 595 and a[:, 1].max() <= 295,
      f"x {a[:,0].min():.1f}..{a[:,0].max():.1f}, y {a[:,1].min():.1f}..{a[:,1].max():.1f}")

S = 5
def mask(pts=None, circ=None):
    im = Image.new("L", (600 * S, 300 * S), 0); d = ImageDraw.Draw(im)
    if circ:
        cx, cy, r = circ; d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=255)
    else:
        d.polygon([(x * S, y * S) for x, y in pts], fill=255)
    return im

outers = {g.get("id"): np.array(mask([s for s in shapes(g) if s[-1].endswith("_outer")][0][1])) > 0 for g in groups}
ids = list(outers)
dil = {k: distance_transform_edt(~v) <= 2.0 * S for k, v in outers.items()}
bad = [(ids[i], ids[j]) for i in range(len(ids)) for j in range(i + 1, len(ids)) if (dil[ids[i]] & dil[ids[j]]).any()]
check("部品どうしの間隔 4mm 以上", not bad, str(bad))

ero = {k: distance_transform_edt(v) >= 2.0 * S for k, v in outers.items()}
hole_bad, hole_masks = [], {}
for g in groups:
    pid = g.get("id"); ms = []
    for s in shapes(g):
        if s[-1].endswith("_outer"):
            continue
        m = np.array(mask(circ=s[1:4]) if s[0] == "c" else mask(s[1])) > 0
        ms.append((s[-1], m))
        if (m & ~ero[pid]).any():
            hole_bad.append(s[-1])
    hole_masks[pid] = ms
check("穴・スリットが各部品の外周から 2mm 以上内側", not hole_bad, str(hole_bad))

thin = []
for pid, ms in hole_masks.items():
    if len(ms) < 2:
        continue
    om = outers[pid]
    ys, xs = np.where(om)
    y0, y1 = max(0, ys.min() - 20), min(om.shape[0], ys.max() + 20)
    x0, x1 = max(0, xs.min() - 20), min(om.shape[1], xs.max() + 20)
    sub_ms = [(n, m[y0:y1, x0:x1]) for n, m in ms]
    dl = [(n, distance_transform_edt(~sm) <= 1.25 * S) for n, sm in sub_ms]
    for i in range(len(dl)):
        for j in range(i + 1, len(dl)):
            if (dl[i][1] & dl[j][1]).any():
                thin.append((dl[i][0], dl[j][0]))
check("穴どうしの間の MDF 肉厚が 2.5mm 以上", not thin, str(thin[:6]))

eng_bad = []
for s in shapes(eng):
    pid = s[-1].split("_eng")[0]
    E = outers[pid]
    for x, y in ([(s[1], s[2])] if s[0] == "c" else s[1]):
        if not E[min(int(y * S), 300 * S - 1), min(int(x * S), 600 * S - 1)]:
            eng_bad.append(s[-1]); break
check("刻印が各部品の内側", not eng_bad, str(eng_bad))

# ---- 型紙 PDF のページ寸法検証
doc = fitz.open(PDF_TPL)
p0_mm = (doc[0].rect.width * 25.4 / 72, doc[0].rect.height * 25.4 / 72)
p1_mm = (doc[1].rect.width * 25.4 / 72, doc[1].rect.height * 25.4 / 72)
check("実寸型紙 PDF（1枚目 A3=420x297mm / 2枚目 A4=210x297mm）",
      len(doc) == 2 and abs(p0_mm[0] - 420) < 0.5 and abs(p0_mm[1] - 297) < 0.5 and abs(p1_mm[0] - 210) < 0.5 and abs(p1_mm[1] - 297) < 0.5,
      f"P1={p0_mm[0]:.1f}x{p0_mm[1]:.1f}, P2={p1_mm[0]:.1f}x{p1_mm[1]:.1f}")

# ---- 座標変換と 3MF 照合
P1 = MF["parts"]["P1L"]
A_ = np.column_stack([np.array(P1["outer_local"]), np.ones(len(P1["outer_local"]))])
Msol, *_ = np.linalg.lstsq(A_, np.array(P1["outer_sheet"]), rcond=None)
def sheet_to_body(x, y):
    Lm = Msol[:2, :].T; t = Msol[2, :]
    return tuple(np.linalg.solve(Lm, np.array([x, y]) - t))
TILT, (CX, CZ), DZ = MF["tilt"], MF["c_rot"], MF["dz"]
def body_to_local(X, Z):
    a = math.radians(TILT); dx, dz = X - CX, Z - DZ - CZ
    return CX + dx * math.cos(a) - dz * math.sin(a), CZ + dx * math.sin(a) + dz * math.cos(a)
def local_to_body(x, z):
    a = math.radians(-TILT); dx, dz = x - CX, z - CZ
    return CX + dx * math.cos(a) - dz * math.sin(a), CZ + dx * math.sin(a) + dz * math.cos(a) + DZ
TANS = math.tan(math.radians(TILT))
z_sh = lambda x: 80.0 - (abs(x) - 103.0) * TANS

r3 = ET.fromstring(zipfile.ZipFile(HERE / "input" / "assembly.3mf").read("3D/3dmodel.model"))
ns3 = {"m": r3.tag[1:].split("}")[0]}
def obj(oid):
    o = [o for o in r3.findall(".//m:object", ns3) if o.get("id") == str(oid)][0]
    return np.array([[float(q.get(k)) for k in "xyz"] for q in o.find("m:mesh", ns3).find("m:vertices", ns3)])

vb = obj(14)
face = vb[np.abs(vb[:, 1] - vb[:, 1].min()) < 0.02]
holes3 = []
for cx, cz in MF["m4_holes_local"]:
    near = face[np.hypot(face[:, 0] - cx, face[:, 2] - cz) < 3.0]
    holes3.append((near[:, 0].mean(), near[:, 2].mean()))
p1g = [g for g in groups if g.get("id") == "P1L"][0]
m4 = [s for s in shapes(p1g) if s[0] == "c" and abs(s[3] - MF["m4_d"] / 2) < 1e-3]
check("ヨーク左 P1L の M4 穴が 4 個", len(m4) == 4)
loc = [body_to_local(*sheet_to_body(s[1], s[2])) for s in m4]
err = max(min(math.dist(l, h) for l in loc) for h in holes3)
check("M4 穴（傾けた後）が 3MF 実測の穴配置と一致（誤差 < 0.05mm）", err < 0.05, f"最大誤差 {err:.4f}mm")

# ---- シルエットと穴の干渉
top_bad = [(pid, round(x, 1), round(z, 1)) for pid in ("P1L", "P1R") for x, z in MF["parts"][pid]["outer_local"]
           if abs(x) >= 60 and z > z_sh(x) - 3 + 1e-6]
check("ヨーク左右とも外形が肩の線より 3mm 以上下", not top_bad, str(top_bad[:4]))
base_top = [local_to_body(x, 110.0) for x in np.linspace(69.7, 190.7, 30)]
m = min(z_sh(x) - z for x, z in base_top)
check("07 土台の上端が肩の線より 4mm 以上下（左右の肩の線がそろう）", m >= 4 - 1e-6, f"最小すき間 {m:.1f}mm")
L_ = np.array(MF["parts"]["P1L"]["outer_local"]); R_ = np.array(MF["parts"]["P1R"]["outer_local"])
check("ヨーク右は左の鏡像", np.allclose(R_, L_ * np.array([-1, 1])))
gap = 2 * min(abs(x) for x, z in MF["parts"]["P1L"]["outer_local"])
check("背骨の上のすき間 40mm 確保", gap >= 39.5, f"{gap:.1f}mm")
bridge_span = abs(MF["bridge_z"][0] - MF["bridge_z"][1])
check("背骨ブリッジの上下スパン拡大（v3=95mm → 105mm以上）", bridge_span >= 105, f"{bridge_span:.1f}mm")

def inside(poly, x, y):
    c = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c

face_b = MF["base_face_body"]
under = []
for hh in MF["parts"]["P1L"]["holes_local"]:
    if hh[0] == "circle":
        # M4 holes are diameter 4.3 (r=2.15), zip holes are diameter 4.0 (r=2.0)
        if abs(hh[3] - MF["m4_d"] / 2) < 1e-3:
            continue
        if inside(face_b, hh[1], hh[2]):
            under.append(("circle", round(hh[1], 1), round(hh[2], 1)))
    else:
        pts = hh[1]
        # 2つの大きな角丸軽量化窓（頂点数 > 20 かつ面積大）は除外し、スリット類のみ検査
        xs = [p[0] for p in pts]; zs = [p[1] for p in pts]
        if max(xs) - min(xs) > 30 and max(zs) - min(zs) > 30:
            continue
        if any(inside(face_b, x, z) for x, z in pts):
            under.append([round(v) for v in np.mean(pts, axis=0)])
check("07 土台の取付面の下に帯・結束穴が入っていない", not under, str(under))

# ---- P1R 電装枠（電池・ESP32）とスタイロ脚の非干渉・USB-C/電池フタ開放確認
P1R_ = MF["parts"]["P1R"]
Ar = np.column_stack([np.array(P1R_["outer_local"]), np.ones(len(P1R_["outer_local"]))])
Mr, *_ = np.linalg.lstsq(Ar, np.array(P1R_["outer_sheet"]), rcond=None)
def r_local_to_sheet(x, z):
    X, Z = local_to_body(x, z); X = -X
    return tuple(np.array([X, Z, 1.0]) @ Mr)

bay_bad = []
# アンプ汎用枠は内部にマルチピッチ結束穴を持つ仕様のため、電池BOX①②・ESP32-S3・スタイロ脚を検査
for name, x0_, x1_, z0_, z1_ in list(MF["bays_right_local"]) + list(MF["styro_feet_local"]):
    if "アンプ" in name:
        continue
    bm = np.array(mask([r_local_to_sheet(x, z) for x, z in ((x0_ + 1, z0_ + 1), (x1_ - 1, z0_ + 1), (x1_ - 1, z1_ - 1), (x0_ + 1, z1_ - 1))])) > 0
    for hn, hm in hole_masks["P1R"]:
        if (bm & hm).any():
            bay_bad.append((name, hn))
check("右ヨークの電池・ESP32・スタイロ脚の枠が穴にかからない", not bay_bad, str(bay_bad))

esp_bay = [b for b in MF["bays_right_local"] if "ESP32" in b[0]][0]
bat_bays = [b for b in MF["bays_right_local"] if "電池" in b[0]]
styro_in, styro_out = MF["styro_feet_local"]
canyon_w = styro_out[1] - styro_in[2]
check("スタイロ脚間の電装トンネル幅 75mm 以上、かつ上下開放（USB-C下抜き・電池上スライド可）",
      canyon_w >= 75 and esp_bay[1] >= styro_in[2] + 3 and all(b[1] >= styro_in[2] + 3 and b[2] <= styro_out[1] - 3 for b in bat_bays),
      f"トンネル幅 {canyon_w:.0f}mm (x={styro_in[2]}..{styro_out[1]})")

# ---- 前面 3 ノード（P7A・P5A・P6J）の張力ベクトル釣合検証（全隣接角 < 180°）
def max_gap_deg(angles):
    s = sorted(a % 360.0 for a in angles)
    return max((s[(i + 1) % len(s)] - s[i]) % 360.0 for i in range(len(s)))

g_p7a = max_gap_deg([a for a, _ in MF["ear_specs"]])
g_p5a = max_gap_deg(list(MF["strap_angles"].values()))
g_p6j = max_gap_deg([a for a, _ in MF["y_specs"]])
check("前面 3 ノードすべてで張力ベクトル釣合成立（最大開き角 < 180°）",
      g_p7a < 175 and g_p5a < 175 and g_p6j < 175,
      f"P7A={g_p7a:.1f}°, P5A={g_p5a:.1f}°, P6J={g_p6j:.1f}°（v3 の P7A は 237° で不成立）")

# ---- 「！」の 180° 振り（ヨーク外面および 07 土台実メッシュとの非干渉）
shaft = obj(10)
ay, az = (shaft[:, 1].min() + shaft[:, 1].max()) / 2, (shaft[:, 2].min() + shaft[:, 2].max()) / 2
moving = np.vstack([obj(i) for i in (2, 3, 4, 5, 6, 7, 8, 9, 11, 12)])
lantern_only = np.vstack([obj(i) for i in (2, 3, 4, 5, 6, 7)])
def rot(P, deg):
    t = math.radians(deg); dy, dz = P[:, 1] - ay, P[:, 2] - az
    return np.column_stack([P[:, 0], ay + dy * math.cos(t) + dz * math.sin(t), az - dy * math.sin(t) + dz * math.cos(t)])
miny = min(rot(moving, d)[:, 1].min() for d in range(0, 181, 2))
check("振っている間ずっとヨーク外面 (Y=99) より 6mm 外", miny >= 104.95, f"最小 Y={miny:.2f}")
sub14 = vb[(vb[:, 0] >= lantern_only[:, 0].min() - 2) & (vb[:, 0] <= lantern_only[:, 0].max() + 2)]
tree14 = cKDTree(sub14)
lan_s = lantern_only[::max(1, len(lantern_only) // 500)]
min_d_base = min(float(tree14.query(rot(lan_s, d))[0].min()) for d in range(0, 181, 3))
check("「！」本体（L01〜L04）が 07 土台実メッシュに当たらない（隙間 10mm 以上）", min_d_base >= 10.0, f"最小距離 {min_d_base:.1f}mm")

st = rot(moving, 180)
stb = np.array([local_to_body(x, z) for x, z in st[:, [0, 2]]])
check("格納した「！」が背骨より左だけにある", stb[:, 0].min() > 5,
      f"格納「！」体座標 X {stb[:,0].min():.0f}..{stb[:,0].max():.0f}, Z 最下 {stb[:,1].min():.0f}")

def plen(p, closed):
    q = p + [p[0]] if closed else p
    return sum(math.dist(q[i], q[i + 1]) for i in range(len(q) - 1))
cut_len = sum(2 * math.pi * s[3] if s[0] == "c" else plen(s[1], s[2]) for g in groups for s in shapes(g))
net = {pid: (outers[pid].sum() - sum(m.sum() for _, m in hole_masks[pid])) / S / S for pid in ids}
total_g = sum(net.values()) * 0.6 * 0.75 / 100
print(f"       切断線の総延長: {cut_len/1000:.2f} m（v3 の 8.90 m から {(1 - cut_len/8895.2)*100:.1f}% 短縮！）")
print("       MDF 重さ（0.75g/cm3）: " + ", ".join(f"{k} {net[k]*0.6*0.75/100:.0f}g" for k in ids) +
      f" / 合計 {total_g:.0f}g（v3 の 366g から -{366-total_g:.0f}g 軽量化！）")
print("\nALL PASS" if ok_all else "\nSOME CHECKS FAILED")
sys.exit(0 if ok_all else 1)
