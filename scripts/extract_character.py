"""يقص الشخصية من الصور المرجعية إلى ملفات PNG شفافة. لا يعيد رسم أي شيء."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

ROOT = Path(__file__).resolve().parent.parent
REF, OUT = ROOT / "assets/reference", ROOT / "frontend/public/character"

# (المفتاح، يسار، يمين) لكل صف؛ الأسماء تطابق التعابير الـ18 المطلوبة
ROWS = [
    (0, 281, [("happy", 0, 292), ("laughing", 292, 548), ("calm", 548, 794), ("thinking", 794, 1056), ("sad", 1038, 1262), ("worried", 1262, 1536)]),
    (334, 615, [("pointing", 0, 250), ("ready", 250, 528), ("phone", 528, 784), ("explaining", 784, 1060), ("excited", 1056, 1300), ("surprised", 1300, 1536)]),
    (668, 961, [("angry", 0, 276), ("apologizing", 276, 532), ("welcoming", 532, 797), ("encouraging", 797, 1033), ("working", 1014, 1306), ("goodbye", 1284, 1536)]),
]
ANGLES = [("closeup", 22, 600, 919), ("front", 541, 806, 908), ("right", 818, 1040, 908), ("back", 1062, 1302, 908), ("left", 1318, 1512, 908)]

# تصحيحات يدوية بإحداثيات الصورة الأصلية: شخصيات متجاورة تتلامس فيها
ERASE = {
    "encouraging": [(998, 668), (1033, 668), (1033, 961), (1031, 961), (1023, 925), (1018, 905), (1012, 885), (998, 864)],
    "excited": [(1056, 430), (1066, 430), (1066, 615), (1056, 615)],
    "thinking": [(955, 0), (1056, 0), (1056, 150), (955, 150)],
    "closeup": [(519, 26), (600, 26), (600, 520), (540, 520), (519, 440)],
    "working": [(1014, 668), (1019, 668), (1019, 893), (1024, 918), (1034, 942), (1050, 961), (1014, 961)],
    "front": [(541, 525), (562, 525), (564, 600), (596, 700), (599, 800), (590, 850), (584, 908), (541, 908)],
}
KEEP = {"working": [(1019, 893), (1050, 880), (1062, 961), (1050, 961), (1034, 942), (1024, 918)]}


def poly(table, name, shape, x0, y0):
    im = Image.new("1", (shape[1], shape[0]))
    if name in table:
        ImageDraw.Draw(im).polygon([(x - x0, y - y0) for x, y in table[name]], fill=1)
    return np.array(im)


def edge_connected(mask, bottom=False):
    lab, _ = nd.label(mask)
    ids = np.unique(np.concatenate([lab[0], lab[:, 0], lab[:, -1]] + ([lab[-1]] if bottom else [])))
    return np.isin(lab, ids[ids > 0])


def save(rgb, fg, path, min_part, keep_largest=False):
    lab, n = nd.label(fg)
    sizes = nd.sum(fg, lab, range(1, n + 1))
    big = int(np.argmax(sizes)) + 1
    keep = lab == big
    if not keep_largest:
        for i, s in enumerate(sizes, 1):
            xs = np.where((lab == i).any(0))[0]
            if s >= min_part and xs[0] > 1 and xs[-1] < fg.shape[1] - 2:
                keep |= lab == i
    alpha = nd.gaussian_filter(nd.binary_erosion(keep, border_value=1).astype(float), 0.7) * keep
    im = Image.fromarray(np.dstack([rgb, (alpha * 255).astype("uint8")]).astype("uint8"), "RGBA")
    im = im.crop(im.getchannel("A").getbbox())
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, optimize=True)
    print(path.name, im.size)


def main():
    a = np.array(Image.open(REF / "expressions.webp").convert("RGB"))
    for y0, y1, cells in ROWS:
        for name, x0, x1 in cells:
            c = a[y0:y1, x0:x1]
            i = c.astype(int)
            lo, spread = i.min(2), i.max(2) - i.min(2)
            bg = edge_connected((lo >= 249) | ((spread <= 9) & (lo >= 140)))
            if name == "worried":  # الفراغ بين الذراع والرأس
                lab, n = nd.label(lo >= 251)
                for k in range(1, n + 1):
                    if (lab == k).sum() > 60:
                        bg |= nd.binary_dilation(lab == k, iterations=2)
            bg |= poly(ERASE, name, bg.shape, x0, y0)
            bg &= ~poly(KEEP, name, bg.shape, x0, y0)
            save(c, nd.binary_opening(~bg), OUT / "expressions" / f"{name}.png", 60)

    a = np.array(Image.open(REF / "angles.webp").convert("RGB"))
    for name, x0, x1, y1 in ANGLES:
        c = a[26:y1, x0:x1]
        i = c.astype(int)
        lo, spread = i.min(2), i.max(2) - i.min(2)
        floor = np.arange(c.shape[0])[:, None] > 790  # ظل الأرض أغمق من الخلفية
        light = lo > np.where(floor & (name != "closeup"), 150, 205)
        bg = light & (i[..., 1] - i[..., 0] >= 5)
        bg |= (lo >= 251) | ((spread <= 7) & (lo >= 225) & ~floor)
        bg = edge_connected(bg) | poly(ERASE, name, bg.shape, x0, 26)
        fg = nd.binary_opening(~bg, iterations=2)
        save(c, nd.binary_fill_holes(fg) if name != "closeup" else fg, OUT / "angles" / f"{name}.png", 0, True)


if __name__ == "__main__":
    main()
