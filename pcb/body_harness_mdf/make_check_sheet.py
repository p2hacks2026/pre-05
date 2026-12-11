"""確認用シート preview/body_harness_v4_check_sheet.png（板取り＋組み方の要点）。python -I make_check_sheet.py"""
import json
from pathlib import Path
import numpy as np
import fitz
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
MF = json.loads((HERE / "build_manifest.json").read_text(encoding="utf-8"))
FONT = "C:/Windows/Fonts/meiryo.ttc"
f_big, f_mid, f_sm = (ImageFont.truetype(FONT, s) for s in (32, 25, 20))
SC = 4.0

svg = (HERE / "svg_for_vls375" / "p2hacks_harness_v4_daiso600x300_6mm_with_engrave.svg").read_text(encoding="utf-8")
svg = svg.replace('stroke-width="0.0254"', 'stroke-width="0.45"').replace(
    '<g id="vector_engrave_first"', '<rect width="600" height="300" fill="#ead8b8"/><g id="vector_engrave_first"')
pix = fitz.open(stream=svg.encode(), filetype="svg")[0].get_pixmap(matrix=fitz.Matrix(SC / (72 / 25.4), SC / (72 / 25.4)))
sheet = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
ds = ImageDraw.Draw(sheet)

labels = {
    "P0":  "P0 ゲージ（最初）",
    "P1L": "P1L ヨーク左（機構）",
    "P1R": "P1R ヨーク右（電装＋スタイロ台）",
    "P5A": "P5A 胸中央リング",
    "P7A": "P7A 左肩スピーカー台座（3耳）",
    "P7B": "P7B 胴枠",
    "P7C": "P7C 背面押さえ",
    "P6J": "P6J 左わきY分岐",
}
offsets = {
    "P0":  (0, -82),
    "P1L": (0, 26),
    "P1R": (0, 72),
    "P5A": (0, 0),
    "P7A": (0, 0),
}
for pid, p in MF["parts"].items():
    pts = np.array(p["outer_sheet"])
    cx, cy = pts[:, 0].mean(), pts[:, 1].mean()
    dx, dy = offsets.get(pid, (0, 0))
    lab = labels[pid]
    tw = ds.textlength(lab, font=f_sm)
    x, y = cx * SC - tw / 2 + dx, cy * SC - 13 + dy
    ds.rectangle([x - 5, y - 2, x + tw + 5, y + 28], fill=(255, 255, 255))
    ds.text((x, y), lab, font=f_sm, fill=(20, 20, 20))

# 下側の予備余白の案内
ds.rectangle([10 * SC, 218 * SC, 342 * SC, 290 * SC], outline=(110, 95, 70), width=2)
ds.text((95 * SC, 248 * SC), "予備端材エリア（約 330×75mm 無傷温存：切り直し・小物追加用）", font=f_sm, fill=(95, 78, 52))

notes = [
    ("v4 組み方と改良の要点（切断長 8.90m → 6.58m に短縮・MDF 約 333g）", f_mid),
    ("1. 最初に P0 ゲージを切り、貫通パス数（4〜5パスごとにZ軸を2mm上げると抜けやすい）と M4穴・25mm帯スリットを確認", f_sm),
    ("2. 07 土台（SG90 を付ける前の空の状態！）を P1L の刻印枠に合わせ M4×20 ×4 で固定（※右上穴は壁が近いため平ワッシャー不可・ナットのみ）", f_sm),
    ("3. P1L と P1R を背骨の上で 40mm あけ、上下 2 本の帯で連結。体側の全面（ねじ頭の上を含む）に 3〜5mm スポンジを貼る", f_sm),
    ("4. P1R に電池 BOX×2（縦並び＝上へフタが開く）・ESP32-S3（縦置き＝下へ USB-C 開放）・アンプ（汎用丸穴グリッド）を結束バンド固定", f_sm),
    ("5. 右の厚み合わせ：手持ち 25mm スタイロ端材で「脚 16×40×100mm ×2 ＋ 天板 25×117×100mm（計65mm高）」を作り、P1R 両脇の丸穴で結束", f_sm),
    ("6. 左肩スピーカー：前から P7A｜スピーカー＋P7B｜P7C（体側フラット＋スポンジ）を結束バンド 3 本で固定（ロック頭は前面側・コートと共締めしない）", f_sm),
    ("7. 帯：P7A は①左肩・①b胸リング(P5A)・⑤左わきY分岐(P6J)の 3 方向で鎖骨下に自立固定。その上からレインコートを羽織るだけで着脱完了", f_sm),
]
H = 70 + sheet.height + 26 + len(notes) * 38 + 26
out = Image.new("RGB", (sheet.width + 60, H), (248, 246, 240)); do = ImageDraw.Draw(out)
do.text((30, 18), "P2HACKS 2026 「！」ハーネス v4（3点支持自立スピーカー・スタイロ厚み合わせ・電装開放版）— ダイソー MDF 600×300×6mm", font=f_big, fill="black")
out.paste(sheet, (30, 70))
y = 70 + sheet.height + 24
for t, f in notes:
    do.text((40, y), t, font=f, fill="black"); y += 38
(HERE / "preview").mkdir(exist_ok=True)
out.save(HERE / "preview" / "body_harness_v4_check_sheet.png")
print("saved", out.size)
