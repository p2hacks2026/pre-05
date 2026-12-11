"""電装を基板（pcb-pre05 の r0.4）にまとめた場合の、装着具 v4 への取り付けイメージ（2026-12-11）。
python -I tools/make_electronics_pcb_concept.py  →  preview/v4_電装取り付けイメージ_基板r4.png

前の版（ブレッドボード 2 枚）は tools/make_electronics_concept.py → preview/v4_電装取り付けイメージ.png（残してある）。

置き方（AI 案・本人の採否はまだ）:
  ・基板はスタイロ橋の天板に載せる。部品面を外（背中から離れる側）へ向け、実装図 PDF の向きから時計回りに 90°。
      ESP32 の USB-C が下（腰側）、アンテナが上（首側）、MB102 の DC ジャックが背骨側。
  ・橋の下は、電池 BOX×2（今のまま）と、空いた ESP32 の枠に 9V 電池 BOX。アンプの丸穴グリッドは使わない。
  ・J1〜J4（電池・サーボ・ボタン）の線は、ESP32 と MB102 の間のすき間を通って上の辺から出る。
寸法: 基板 86×75mm と部品の位置は r0.4 のデータどおり。MB102 の外形（47×36mm）・DC プラグ・9V 電池 BOX（32×60mm）は見積もり。
"""
import importlib.util
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("econcept", HERE / "make_electronics_concept.py")
E = importlib.util.module_from_spec(spec); spec.loader.exec_module(E)
C, MF, R2B = E.C, E.MF, E.R2B
wire, label_at, rect_local = E.wire, E.label_at, E.rect_local
f_big, f_mid, f_sm, f_xs, f_pinb, f_num = E.f_big, E.f_mid, E.f_sm, E.f_xs, E.f_pinb, E.f_num
RED, BLK, ORG, GRY, PUR, BRN, BLU = E.RED, E.BLK, E.ORG, E.GRY, E.PUR, E.BRN, E.BLU
ESP_C, MP3_C, MOD_C, BAT_C = E.ESP_C, E.MP3_C, E.MOD_C, E.BAT_C
PCB_C, PCB_O = (214, 196, 128), (150, 120, 50)
NINE_C = (35, 35, 35)

# ---------------------------------------------------------------- 基板の座標（KiCad, mm）→ 右ヨークのローカル座標
XR, ZT = 189.0, 70.0          # 基板の上の辺（PCB y=40）を x=189 に、左の辺（PCB x=35）を z=70 に置く


def T(px, py):
    """部品面から見た基板の (x 右, y 下) を、時計回りに 90° 回して右ヨークのローカル (x 外向き, z 上) へ"""
    return XR - (py - 40.0), ZT - (px - 35.0)


def pcb_rect(d, P, x0, x1, y0, y1, fill, outline=None, width=1):
    pts = [T(x0, y0), T(x1, y0), T(x1, y1), T(x0, y1)]
    d.polygon([P(*R2B(*q)) for q in pts], fill=fill, outline=outline, width=width)


def pcb_pt(P, px, py):
    return P(*R2B(*T(px, py)))


def loc(P, x, z):
    return P(*R2B(x, z))


# r0.4 のデータから（部品面から見た位置）
BOARD = (35, 121, 40, 115)
ESP = (38.73, 101.34, 40.78, 68.72)
ANT = (38.73, 45.5, 46.5, 63.0)
USB = [(95.0, 102.6, 44.8, 52.6), (95.0, 102.6, 56.9, 64.7)]
MP3 = (98.68, 119.0, 78.23, 98.55)
MB = (40.0, 87.0, 90.0, 126.0)            # MB102 の外形（見積もり）。DC ジャック側が基板の下の辺から張り出す
JACK = (77.0, 87.0, 111.0, 129.0)
SWITCH = (65.0, 74.0, 117.0, 125.0)
USBA = (42.0, 56.0, 110.0, 126.0)
JUMP_JACK = (80.5, 87.5, 99.5, 103.5)     # ジャック側のジャンパ（5V にする）
PLUG = (79.5, 84.5, 129.0, 150.0)
CONN = {  # 名前: (ピンの x のリスト, y, 色, 行き先)
    "J2": ([47.42, 49.96], 78.5, BLK, "電池B"), "J1": ([57.5, 60.04], 78.5, RED, "電池A"),
    "J3": ([68.0, 70.54, 73.08], 78.5, ORG, "サーボ"), "J4": ([80.41, 82.95], 78.5, GRY, "ボタン"),
    "J5": ([104.8, 107.34], 109.0, PUR, "スピーカー"),
}
HOLES = [(38.5, 76.0), (117.5, 44.0), (117.5, 110.5), (38.5, 112.0)]
NINE = (106.0, 138.0, -72.0, -12.0)       # 9V 電池 BOX（橋の下・もとの ESP32 の枠）
CH_X = T(0, 78.5)[0]                      # J1〜J4 の列（ESP32 と MB102 の間のすき間）の x


def draw_lower(d, P, alpha=False):
    for _, x0, x1, z0, z1 in MF["bays_right_local"][:2]:      # サーボ用の電池 BOX×2（v4 の枠）
        rect_local(d, P, x0, x1, z0, z1, BAT_C)
        rect_local(d, P, x0 + 4, x1 - 4, z0 + 5, z1 - 5, (45, 130, 65))
    rect_local(d, P, *NINE, NINE_C)                            # 9V 電池 BOX
    rect_local(d, P, NINE[0] + 6, NINE[1] - 6, NINE[2] + 6, NINE[2] + 16, (200, 160, 40))  # スイッチの目印


def draw_pcb(d, P, detail=False):
    fin_in, fin_out = MF["styro_feet_local"]
    rect_local(d, P, fin_in[1], fin_out[2], fin_in[3], fin_in[4], (150, 210, 235), C.STYRO_O, 3)  # スタイロ橋の天板
    pcb_rect(d, P, *BOARD, PCB_C, PCB_O, 2)
    for hx, hy in HOLES:
        X, Y = pcb_pt(P, hx, hy); r = max(2, 1.6 * P.s)
        d.ellipse([X - r, Y - r, X + r, Y + r], fill=(255, 255, 255), outline=(90, 90, 90))
    pcb_rect(d, P, 52.0, 58.5, 82.0, 89.0, (20, 20, 80))       # C1
    pcb_rect(d, P, 104.0, 110.0, 72.2, 73.9, (150, 100, 40))   # R1
    for name, (xs, y, col, _) in CONN.items():
        pcb_rect(d, P, min(xs) - 1.4, max(xs) + 1.4, y - 1.4, y + 1.4, (25, 25, 25))
        if detail:
            for x in xs:
                X, Y = pcb_pt(P, x, y); d.ellipse([X - 3, Y - 3, X + 3, Y + 3], fill=(230, 200, 80))
    pcb_rect(d, P, *MP3, MP3_C)
    pcb_rect(d, P, *MB, MOD_C)
    pcb_rect(d, P, *JACK, (20, 20, 20)); pcb_rect(d, P, *SWITCH, (235, 235, 235)); pcb_rect(d, P, *USBA, (190, 190, 195))
    pcb_rect(d, P, *JUMP_JACK, (250, 210, 0))
    pcb_rect(d, P, *PLUG, (90, 90, 90))
    pcb_rect(d, P, *ESP, ESP_C)
    pcb_rect(d, P, *ANT, (70, 70, 75))
    for u in USB:
        pcb_rect(d, P, *u, (200, 200, 205))


def route(P, pts_local):
    return [loc(P, *q) for q in pts_local]


def cables_local():
    """基板から出る線（ローカル座標の点列）"""
    jy = lambda name: T(CONN[name][0][0], 0)[1]   # コネクタの z
    out = {}
    # 電池：J2（B）は左の BOX①、J1（A）は右の BOX② へ（交差しない）。直列なのでどちらが A でもよい
    out["BAT"] = [
        (RED, [(CH_X - 8, jy("J2")), (CH_X - 8, 80), (118, 80), (118, 88)]),
        (BLK, [(CH_X - 6, jy("J2") - 2), (CH_X - 6, 82), (124, 82), (124, 88)]),
        (RED, [(CH_X - 4, jy("J1")), (CH_X - 4, 84), (150, 84), (150, 88)]),
        (BLK, [(CH_X - 2, jy("J1") - 2), (CH_X - 2, 86), (156, 86), (156, 88)]),
    ]
    out["SERVO"] = [(BRN, [(CH_X + 3, jy("J3") - 2), (CH_X + 3, 92)]), (RED, [(CH_X + 5, jy("J3")), (CH_X + 5, 92)]),
                    (ORG, [(CH_X + 7, jy("J3") + 2), (CH_X + 7, 92)])]
    out["BTN"] = [(GRY, [(CH_X + 9, jy("J4")), (CH_X + 9, 92)])]
    j5x, j5z = T(106.0, 109.0)
    out["SPK"] = [(PUR, [(j5x, j5z), (j5x, -8), (74, -8), (74, 92)])]   # 天板の内側の縁に沿って上へ
    px, pz = T(82.0, 150.0)
    out["DC"] = [(NINE_C, [(px, pz), (70, pz), (70, -32), (NINE[0], -32)])]
    out["USB"] = [((150, 150, 150), [T(98.8, 60.8), (T(98.8, 60.8)[0], -34)])]
    return out


# ---------------------------------------------------------------- ① 橋の下
def panel_lower():
    im, d, P, tops = E.back_base("① 背中・スタイロ橋の下（MDF に直接）",
                                 "右ヨーク P1R：サーボ用の電池 BOX×2 と、空いた ESP32 の枠に 9V 電池 BOX")
    draw_lower(d, P)
    for _, x0, x1, z0, z1 in MF["styro_feet_local"]:
        rect_local(d, P, x0, x1, z0, z1, None, C.STYRO_O, 2)
    _, a0, a1, b0, b1 = MF["bays_right_local"][3]
    rect_local(d, P, a0, a1, b0, b1, None, (150, 150, 150), 1)
    for x, col in ((118, RED), (124, BLK), (150, RED), (156, BLK)):          # 電池 BOX の線：上の端から天板の上へ
        wire(d, [loc(P, x, 86), loc(P, x, 96)], col, 3)
    wire(d, route(P, [(NINE[0], -32), (70, -32), (70, 20)]), NINE_C, 3)     # 9V の線：脚の下の端を回って天板の内側の縁へ
    x, y = loc(P, 133, 96); label_at(d, (x - 90, y - 70), "単3×2 電池 BOX×2（サーボ用・今のまま）\n線は上の端から、天板の上の J1・J2 へ")
    x, y = loc(P, 122, -80); label_at(d, (x - 100, y + 6), "9V 電池 BOX（もとの ESP32 の枠）\n結束穴 4 つでそのまま留められる")
    x, y = loc(P, 66, -10); label_at(d, (x - 175, y + 10), "9V の線は脚の下を回って\n天板の内側の縁から\nMB102 の DC ジャックへ")
    x, y = loc(P, 157, -30); label_at(d, (x + 12, y + 10), "アンプの丸穴グリッドは\n使わない（空き）", fill=(110, 110, 110))
    notes = [("電池 BOX×2（サーボ用・約4.8V）", (45, 130, 65)), ("9V 電池 BOX（約32×60mm・見積もり）", NINE_C),
             ("スタイロ橋の脚（この上の天板に基板）", (65, 165, 210)),
             ("※ ブレッドボード①（ESP32）は無くなった。ESP32 は基板の上", (150, 150, 150))]
    for i, (t_, c) in enumerate(notes):
        d.rectangle([18, 905 + i * 30, 38, 925 + i * 30], fill=c); d.text((46, 902 + i * 30), t_, font=f_sm, fill="black")
    return im.convert("RGB")


# ---------------------------------------------------------------- ② 橋の上
def panel_upper():
    im, d, P, tops = E.back_base("② 背中・スタイロ橋の上（外側の層）",
                                 "天板に基板（r0.4・86×75mm）。USB-C は下、MB102 の DC ジャックは背骨側")
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lay)
    draw_lower(dl, P)
    lay.putalpha(lay.getchannel("A").point(lambda v: v * 45 // 100))
    im.alpha_composite(lay); d = ImageDraw.Draw(im)
    draw_pcb(d, P)
    cab = cables_local()
    for kind in ("BAT", "DC", "USB"):
        for col, pts in cab[kind]:
            wire(d, route(P, pts), col, 2 if kind != "USB" else 3)
    zt = MF["bridge_z"][0]
    srv = E.centroid(C.SERVO)
    for (col, pts), off in zip(cab["SERVO"], (-4, 0, 4)):           # サーボ：上の辺 → 上のつなぎ帯 → 左ヨーク
        a = loc(P, *pts[-1]); y = P(0, zt + 2)[1] + off
        wire(d, route(P, pts) + [(a[0], y), (P(srv[0], 0)[0], y), (P(*srv)[0] + off, P(*srv)[1])], col, 3)
    col, pts = cab["SPK"][0]                                          # スピーカー：背骨側を上へ → 上の帯 → 左肩
    a = loc(P, *pts[-1]); y = P(0, zt + 10)[1]
    wire(d, route(P, pts) + [(a[0], y), P(MF["shoulder_strap_center"][0], zt + 10), P(*tops[1])], PUR, 4)
    col, pts = cab["BTN"][0]                                          # ボタン：上の辺 → 右肩の帯②
    tp = P(*tops[-1])
    wire(d, route(P, pts) + [(tp[0] + 8, tp[1])], GRY, 4)
    x, y = P(*tops[1]); label_at(d, (x - 230, y - 70), "スピーカー線（J5）→ 左肩を越えて\n前の P7A へ（約 80cm）", fill=PUR)
    x, y = P(*tops[-1]); label_at(d, (x + 20, y - 70), "ボタン線（J4）→ 右肩を越えて\n胸の P5A へ（約 70cm）", fill=(80, 80, 80))
    x, y = P(srv[0], zt); label_at(d, (x - 40, y + 26), "サーボの線（J3・茶・赤・橙）は\n上の帯に沿わせて左へ", fill=(180, 90, 0))
    notes = [("基板 r0.4（86×75mm・部品面が外）", PCB_C), ("ESP32-S3（ソケット・USB-C は下）", ESP_C),
             ("MP3-TF-16P", MP3_C), ("MB102（ジャック側のジャンパ＝5V）", MOD_C),
             ("9V 電池 BOX（橋の下）→ DC ジャック", NINE_C), ("拡大は ④", (255, 255, 255))]
    for i, (t_, c) in enumerate(notes):
        d.rectangle([18, 885 + i * 30, 38, 905 + i * 30], fill=c, outline=(150, 150, 150)); d.text((46, 882 + i * 30), t_, font=f_sm, fill="black")
    return im.convert("RGB")


# ---------------------------------------------------------------- ③ 正面（コートの下）
def panel_front():
    im = C.front_harness_view(); d = ImageDraw.Draw(im)
    W, s = 820, 1.25
    def P(X, Z): return (W / 2 + X * s, 470 - Z * s)
    d.rectangle([0, 0, W, 75], fill="white"); d.rectangle([0, 960, W, 1100], fill="white")
    sh_L, sh_R, off = (72.0, 82.0), (-72.0, 82.0), 9
    a, b = P(*sh_L), P(*C.SPK); wire(d, [(a[0] + off, a[1]), (b[0] + off, b[1] - 20)], PUR, 5)
    a, b = P(*sh_R), P(*C.HUB); wire(d, [(a[0] - off, a[1]), (b[0] - 30, b[1] - 30)], GRY, 5)
    hx, hy = b
    d.ellipse([hx - 13, hy - 13, hx + 13, hy + 13], fill=(60, 60, 60)); d.ellipse([hx - 8, hy - 8, hx + 8, hy + 8], fill=(220, 40, 40))
    label_at(d, (hx - 330, hy - 150), "胸のボタン：P5A の中央の穴（φ52）\n体側に基板を貼り、頭を 2〜4mm 出す", fill="black")
    sx, sy = P(*C.SPK); label_at(d, (sx - 150, sy - 150), "スピーカー（基板の J5）", fill=PUR)
    d.text((16, 12), "③ 正面（コートの下）", font=f_mid, fill="black")
    d.text((16, 46), "背中から来た線は肩の帯に沿わせる（前の版と同じ）", font=f_sm, fill=(60, 60, 60))
    d.text((16, 975), "・紫＝スピーカー線（基板の J5。左肩の帯①に沿う）", font=f_sm, fill=PUR)
    d.text((16, 1005), "・灰＝ボタン線（基板の J4。右肩の帯②に沿う・2 本ねじる）", font=f_sm, fill=(80, 80, 80))
    d.text((16, 1035), "・帯には数か所を結束バンドで留める", font=f_sm, fill="black")
    return im


# ---------------------------------------------------------------- ④ 天板の拡大（装着具に付けた向きのまま）
def panel_zoom():
    W, H_, s = 820, 1100, 4.6
    im = Image.new("RGB", (W, H_), (255, 255, 255)); d = ImageDraw.Draw(im)
    X0, Z0 = R2B(130, 30)
    def P(X, Z): return (W / 2 - (X - X0) * s, 520 - (Z - Z0) * s)
    P.s = s
    draw_pcb(d, P, detail=True)
    cab = cables_local()
    for kind, w in (("BAT", 3), ("SERVO", 3), ("BTN", 4), ("SPK", 4), ("DC", 4), ("USB", 5)):
        for col, pts in cab[kind]:
            wire(d, route(P, pts), col, w)
    # 結束バンド（取り付け穴から天板の縁へ回す）
    for (hx, hy), (ex, ez) in zip(HOLES, ((0, 9), (8, 0), (0, -14), (0, 12))):
        x, z = T(hx, hy)
        d.line([loc(P, x, z), loc(P, x + ex, z + ez)], fill=(0, 150, 150), width=4)
    # 部品の名前
    def name(px, py, text, col="white"):
        X, Y = pcb_pt(P, px, py)
        d.multiline_text((X, Y), text, font=f_pinb, fill=col, anchor="mm", align="center")
    name(70, 55, "ESP32-S3"); name(109, 88, "MP3"); name(58, 104, "MB102")
    for nm, (xs, y, col, dest) in CONN.items():
        X, Y = pcb_pt(P, sum(xs) / len(xs), y)
        d.text((X + 12, Y - 8), f"{nm} {dest}", font=f_num, fill=col if nm != "J4" else (70, 70, 70))
    # 説明
    def note(xy_local, text, dx, dy, col="black"):
        X, Y = loc(P, *xy_local); label_at(d, (X + dx, Y + dy), text, f_xs, col)
    note(T(99, 60.8), "USB-C は下から挿す\n（組んだまま書き込める）", -60, 150, (90, 90, 90))
    note(T(42, 55), "アンテナは上\n（上に物を載せない）", -40, -95)
    note(T(84, 101.5), "ジャック側のジャンパ＝5V\n（USB 側は OFF のまま）", -260, -10, (150, 110, 0))
    note(T(82, 150), "DC プラグ → 天板の内側の縁から\n下の 9V 電池 BOX へ", -250, 40, NINE_C)
    note((CH_X, 92), "J1〜J4 の線は ESP32 と MB102 の\nすき間を通って上の辺から出す", -120, -100)
    note((96, 60), "スピーカー線（J5）は\n背骨側を上へ", -230, -60, PUR)
    note(T(117.5, 44), "結束バンド×4\n（穴→天板の縁）", 30, 20, (0, 120, 120))
    d.rectangle([0, 0, W, 80], fill="white")
    d.text((16, 12), "④ 天板の拡大（装着具に付けた向きのまま）", font=f_mid, fill="black")
    d.text((16, 46), "基板は実装図 PDF の向きから時計回りに 90°。部品面が外", font=f_sm, fill=(60, 60, 60))
    d.text((16, 955), "・電池（J1・J2）の線は天板の上の端から下へ回り、橋の下の電池 BOX へ", font=f_sm, fill="black")
    d.text((16, 985), "・サーボ（J3）は上の帯 → 左ヨーク。ボタン（J4）は右肩へ", font=f_sm, fill="black")
    d.text((16, 1015), "・MB102・DC プラグ・9V 電池 BOX の大きさは見積もり。基板の位置はデータどおり", font=f_sm, fill="black")
    d.text((16, 1045), "・基板は天板の右（外側）と上の端に寄せる。背骨側の約 30mm はプラグと線の通り道", font=f_sm, fill="black")
    return im


if __name__ == "__main__":
    ims = [panel_lower(), panel_upper(), panel_zoom(), panel_front()]
    W = 2 * 820 + 30
    out = Image.new("RGB", (W, 2 * 1100 + 140), (245, 243, 238))
    dd = ImageDraw.Draw(out)
    dd.text((20, 16), "P2HACKS 2026 「！」電装を基板（r0.4）にまとめて装着具 v4 に付けたイメージ", font=f_big, fill="black")
    dd.text((22, 62), "AI 案・本人の採否はまだ。前の版（ブレッドボード 2 枚）は v4_電装取り付けイメージ.png に残してある",
            font=f_sm, fill=(70, 70, 70))
    for i, im in enumerate(ims):
        out.paste(im, (10 + (i % 2) * 830, 110 + (i // 2) * 1110))
    p = C.HERE / "preview" / "v4_電装取り付けイメージ_基板r4.png"
    out.save(p)
    print("saved", p, out.size)
