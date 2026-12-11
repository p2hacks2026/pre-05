"""「！」の軸を伸ばした時の見え方の比較図（正面・横）。python -I tools/stem_options.py"""
import importlib.util
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
C = load("make_concept")
S = load("stem_extension")


def stem(T, ext):
    out = T.copy(); out[..., 2] = (T[..., 2] > 117.0) * ext + T[..., 2]; return out   # ハブ（上端 116.7）より上だけを持ち上げる


EXTS = (0, 30, 40, 50, 80)
fronts, sides = [], []
for ext in EXTS:
    lan = stem(C.LAN_L, ext)
    C.UP = C.to_body(lan)
    C.ST = C.to_body(C.swing(lan, 180))
    e = S.evaluate(ext)
    C.REACH = e["reach"]
    title = "今" if ext == 0 else f"軸 +{ext}mm"
    f = C.front_view(title=title, sub="", labels=()).convert("RGB").crop((150, 0, 750, 640))
    d = ImageDraw.Draw(f)
    lines = [f"丸の下端と肩の線: {e['dot_gap']:.0f}mm", f"「！」の上端: 肩の線から {e['top']:.0f}mm",
             f"サーボの負担: {e['torque']/1000:.2f}kg·cm（{e['torque']/S.evaluate(0)['torque']*100:.0f}%）"]
    d.rectangle([10, 520, 590, 520 + 30 * len(lines) + 10], fill="white", outline=(200, 200, 200))
    for k, t in enumerate(lines):
        d.text((20, 527 + k * 30), t, font=C.f_sm, fill="black")
    fronts.append(f)
    sd = C.side_view().convert("RGB").crop((0, 0, 900, 1100)).resize((600, 733))
    d = ImageDraw.Draw(sd)
    d.rectangle([10, 677, 590, 723], fill="white", outline=(200, 200, 200))
    d.text((20, 687), f"振る半径 {e['reach']/10:.0f}cm ／ 格納時の下端: 肩の線から {-e['stow_bottom'] + C.z_sh(60):.0f}mm 下", font=C.f_sm, fill="black")
    sides.append(sd)
W = 600 * len(EXTS) + 10 * (len(EXTS) + 1)
H = 640 + 733 + 70 + 20
out = Image.new("RGB", (W, H), (245, 243, 238))
ImageDraw.Draw(out).text((20, 18), "「！」の軸（ハブと丸の間）を伸ばした時の見え方 — 上：正面（レインコート着用）／下：横から（うすい赤の弧＝振る範囲）", font=C.f_big, fill="black")
for i, (f, sd) in enumerate(zip(fronts, sides)):
    out.paste(f, (10 + i * 610, 65)); out.paste(sd, (10 + i * 610, 65 + 640 + 10))
out = out.resize((out.width * 2 // 3, out.height * 2 // 3), Image.LANCZOS)
out.save(C.HERE / "preview" / "stem_extension_options.png")
print("saved", out.size)
