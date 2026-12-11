"""スピーカーの位置の候補をレインコート着用の正面図で比べる（検討用）。python -I tools/speaker_options.py"""
import importlib.util, sys
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("concept", HERE / "make_concept.py")
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)


def waves(c, n=3, col=(255, 230, 120)):
    def f(d, P):
        x, y = P(*c)
        for k in range(n):
            r = 45 + k * 22
            d.arc([x - r, y - r, x + r, y + r], 200, 340, fill=col, width=3)
    return f


def hidden_speaker(c):
    def f(d, P):
        x, y = P(*c)
        for a in range(0, 360, 30):
            d.arc([x - 22, y - 22, x + 22, y + 22], a, a + 15, fill=(255, 230, 120), width=3)
        waves((c[0], c[1] + 25))(d, P)
    return f


OPTS = [
    dict(title="1. 胸の中央（今の v2）", ring_c=(0, -150), extra=waves((0, -150)),
         notes=["帯 4 本の集まる所にそのまま付く", "正面に丸が 1 つ、目立つ"]),
    dict(title="2. 心臓の位置（左胸）", ring_c=(68, -118), extra=waves((68, -118)),
         notes=["胸リングごと左胸へ（ホワイトボードの最初の案）", "帯は左右で長さが変わるが、コートの下で見えない", "「心の声」の位置づけにできる"]),
    dict(title="3. 左肩の前（鎖骨の下・「！」の真下）", ring_c=(122, 0), extra=waves((122, 0)),
         notes=["音が「！」と同じ所から出る。顔にも近い", "胸リング（帯の中心）は胸の中央のまま、穴なしで隠す", "スピーカー用に小さな台座を左肩の帯に足す"]),
    dict(title="4. 「！」の根元（コートの切れ目から音）", show_ring=False, extra=hidden_speaker((140, 45)),
         notes=["コートに新しい穴がいらない（切れ目から音が出る）", "スピーカーはヨークの左上（土台のそば）", "音が上と後ろへ逃げ、相手には少しこもる"]),
]
ims = []
for o in OPTS:
    im = C.front_view(ring_c=o.get("ring_c", (0, -150)), show_ring=o.get("show_ring", True), title=o["title"], sub="",
                      labels=(), extra=o["extra"]).convert("RGB")
    d = ImageDraw.Draw(im)
    y = 960
    d.rectangle([12, 948, 888, 960 + 32 * len(o["notes"]) + 8], fill=(255, 255, 255), outline=(200, 200, 200))
    for t in o["notes"]:
        d.text((24, y), "・" + t, font=C.f_sm, fill="black"); y += 32
    ims.append(im.crop((0, 0, 900, 1080)))
W = 900 * len(ims) + 10 * (len(ims) + 1)
out = Image.new("RGB", (W, 1080 + 70), (245, 243, 238))
ImageDraw.Draw(out).text((20, 18), "スピーカーの位置の候補 — レインコートを着た正面（相手から見た図・画面の右＝本人の左）。黄色の弧＝音の出る所", font=C.f_big, fill="black")
for i, im in enumerate(ims):
    out.paste(im, (10 + i * 910, 65))
out = out.resize((out.width * 3 // 4, out.height * 3 // 4), Image.LANCZOS)
out.save(C.HERE / "preview" / "speaker_position_options.png")
print("saved", out.size)
