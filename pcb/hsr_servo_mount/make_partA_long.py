"""連結A の四角い軸を長くした版（現物合わせで切って長さを合わせる）。cad_hsr_mount.py を読み込んで使う。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cad_hsr_mount as c

for ext in (6, 7, 13):
    c.X_NECK_END = 83.0 + ext
    m = c.make_part_a()
    end = c.X_NECK_END
    keep = c.cyl_x(c.X_A0 - 1, end - 1.2, 20.0) + c.cone_x(end - 1.2, end + 0.01, 5.0, 3.8)   # 先の面取り
    m = m ^ keep
    p = c.for_print(m, "minusX_down")
    v, t = c.to_arrays(p)
    out = c.OUT / f"print_partA_plus{ext}mm.stl"
    c.write_stl(out, v, t)
    bb = p.bounding_box()
    print(f"+{ext}mm: status={m.status()} vol={m.volume()/1000:.2f}cm3 size=({bb[3]-bb[0]:.1f}, {bb[4]-bb[1]:.1f}, {bb[5]-bb[2]:.1f}) neck_end_X={end} -> {out.name}")
