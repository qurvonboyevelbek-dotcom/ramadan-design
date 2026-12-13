"""RAMADAN DESIGN: fon rasm ustiga ism va tabrik matnini yozadi."""
import io
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))
FONT_BOLD = os.path.join(BASE, "Cardo-Bold.ttf")
FONT_REG = os.path.join(BASE, "Cardo-Regular.ttf")
FONT_ITALIC = os.path.join(BASE, "Cardo-Italic.ttf")

GOLD_TOP = (255, 232, 160)
GOLD_BOTTOM = (214, 160, 70)
WHITE = (245, 240, 230)

# Rasm o'lchamlari (kenglik, balandlik)
SIZES = {"story": (1080, 1920)}

# Shablonlar: har birining fon rasmi va matn joylashuvi.
#   y       - matn boshlanadigan joy (rasm balandligiga nisbatan)
#   width   - matn kengligi (rasm kengligiga nisbatan)
#   scale   - shrift o'lchami koeffitsienti
#   dark    - matn orqasini qoraytirish kuchi (0-255)
#   dark_cy - qoraytirish markazi (rasm balandligiga nisbatan)
#   dark_h  - qoraytirish balandligi yarmi (rasm balandligiga nisbatan)
TEMPLATES = {
    "classic": {"occasion": "ramadan", "file": "bg_classic.jpg", "y": 0.27, "width": 0.80, "scale": 1.0,
                "dark": 110, "dark_cy": 0.45, "dark_h": 0.26},
    "arch": {"occasion": "ramadan", "file": "bg_arch.jpg", "y": 0.33, "width": 0.74, "scale": 0.95,
             "dark": 0, "dark_cy": 0.5, "dark_h": 0.25},
    "sunset": {"occasion": "ramadan", "file": "bg_sunset.jpg", "y": 0.35, "width": 0.80, "scale": 0.90,
               "dark": 150, "dark_cy": 0.52, "dark_h": 0.22},
    "quran": {"occasion": "ramadan", "file": "bg_quran.jpg", "y": 0.36, "width": 0.78, "scale": 0.88,
              "dark": 60, "dark_cy": 0.52, "dark_h": 0.22},
    # Yangi yil shablonlari: fon rasmlar "newyear" papkasida turadi
    "ny_tree": {"occasion": "newyear", "folder": "newyear", "file": "ny_tree.png", "y": 0.12, "width": 0.80,
                "scale": 0.85, "dark": 0, "dark_cy": 0.35, "dark_h": 0.25},
    "ny_red": {"occasion": "newyear", "folder": "newyear", "file": "ny_red.png", "y": 0.31, "width": 0.76,
               "scale": 0.85, "dark": 130, "dark_cy": 0.48, "dark_h": 0.24},
    "ny_snow": {"occasion": "newyear", "folder": "newyear", "file": "ny_snow.png", "y": 0.14, "width": 0.80,
                "scale": 0.85, "dark": 185, "dark_cy": 0.31, "dark_h": 0.24},
    "ny_city": {"occasion": "newyear", "folder": "newyear", "file": "ny_city.png", "y": 0.26, "width": 0.80,
                "scale": 0.85, "dark": 140, "dark_cy": 0.42, "dark_h": 0.26},
    "ny_gold": {"occasion": "newyear", "folder": "newyear", "file": "ny_gold.png", "y": 0.27, "width": 0.56,
                "scale": 0.72, "dark": 0, "dark_cy": 0.45, "dark_h": 0.25},
}


def templates_for(occasion):
    """Bayramga tegishli shablon nomlari ro'yxati."""
    _scan_auto()
    return [k for k, v in TEMPLATES.items() if v["occasion"] == occasion]


def _classify_ny(path):
    """Yangi yil fonlarini rangi bo'yicha aniqlaydi (iPhone nomni o'zgartirgani uchun)."""
    try:
        im = Image.open(path).convert("RGB")
    except Exception:
        return None
    if im.height / im.width < 1.5:
        return None
    sm = im.resize((32, 56))
    n = 32 * 56
    r = g = b = 0
    for p in sm.getdata():
        r += p[0]
        g += p[1]
        b += p[2]
    r, g, b = r / n, g / n, b / n
    if (r + g + b) / 3 > 100:
        return "ny_snow"
    if r > 95:
        return "ny_red"
    if r > 1.8 * b:
        return "ny_gold"
    return "ny_tree" if (r + g + b) / 3 < 40 else "ny_city"


def _classify(path):
    """Fon rasmning qaysi shablonga tegishli ekanini rangi bo'yicha aniqlaydi.
    (iPhone rasm nomlarini o'zgartirib yuborgani uchun nomga tayanmaymiz.)"""
    try:
        im = Image.open(path).convert("RGB")
    except Exception:
        return None
    if im.height / im.width < 1.5:  # faqat vertikal (9:16) rasmlar
        return None
    sm = im.resize((32, 56))
    px = sm.load()

    def mean(x0, x1, y0, y1):
        tot, k = [0, 0, 0], 0
        for x in range(x0, x1):
            for y in range(y0, y1):
                p = px[x, y]
                tot[0] += p[0]
                tot[1] += p[1]
                tot[2] += p[2]
                k += 1
        return [v / k for v in tot]

    all_r = mean(0, 32, 0, 56)[0]
    top = mean(0, 32, 0, 14)
    left = mean(0, 2, 20, 38)
    if all_r > 70:
        return "sunset"
    if top[2] > top[0] + 3:
        return "classic"
    return "arch" if left[0] > 40 else "quran"


_FOUND = {}
_FOUND_NY = {}


def background_path(template_id):
    """Shablon uchun fon rasm faylini topadi."""
    tpl = TEMPLATES[template_id]
    if tpl.get("auto"):
        return tpl["path"]
    if tpl.get("folder"):
        folder = os.path.join(BASE, tpl["folder"])
        named = os.path.join(folder, tpl["file"])
        if os.path.exists(named):
            return named
        if not _FOUND_NY and os.path.isdir(folder):
            for fn in sorted(os.listdir(folder)):
                if fn.lower().endswith((".jpg", ".jpeg", ".png")):
                    tid = _classify_ny(os.path.join(folder, fn))
                    if tid and tid not in _FOUND_NY:
                        _FOUND_NY[tid] = os.path.join(folder, fn)
        if template_id not in _FOUND_NY:
            raise FileNotFoundError("Fon rasm topilmadi: " + template_id)
        return _FOUND_NY[template_id]
    named = os.path.join(BASE, tpl["file"])
    if os.path.exists(named):
        return named
    if not _FOUND:
        for fn in sorted(os.listdir(BASE)):
            if fn.lower().endswith((".jpg", ".jpeg", ".png")):
                tid = _classify(os.path.join(BASE, fn))
                if tid and tid not in _FOUND:
                    _FOUND[tid] = os.path.join(BASE, fn)
    if template_id not in _FOUND:
        raise FileNotFoundError("Fon rasm topilmadi: " + template_id)
    return _FOUND[template_id]


def _scan_auto():
    """Papkalardagi ("<bayram>_more") yangi fonlarni avtomatik shablon qiladi."""
    if _AUTO_DONE:
        return
    _AUTO_DONE.append(1)
    for occ in ("ramadan", "newyear"):
        folder = os.path.join(BASE, occ + "_more")
        if not os.path.isdir(folder):
            continue
        n = 0
        for fn in sorted(os.listdir(folder)):
            if fn.lower().endswith((".jpg", ".jpeg", ".png")):
                n += 1
                TEMPLATES[occ + "_more_" + str(n)] = {"occasion": occ, "auto": True,
                                                       "path": os.path.join(folder, fn)}


_AUTO_DONE = []


def find_layout(bg, block_h):
    """Rasmda matn uchun eng bo'sh joyni topadi va mavzuni (och/to'q) aniqlaydi."""
    w, h = bg.size
    gray = bg.convert("L").resize((108, 192))
    edges = gray.filter(ImageFilter.FIND_EDGES)
    ew = edges.load()
    gw = gray.load()
    x0, x1 = int(108 * 0.15), int(108 * 0.85)
    row_busy = []
    row_lum = []
    for y in range(192):
        eb = sum(ew[x, y] for x in range(x0, x1)) / (x1 - x0)
        lm = sum(gw[x, y] for x in range(x0, x1)) / (x1 - x0)
        row_busy.append(eb)
        row_lum.append(lm)
    rows = max(int(block_h / h * 192), 1)
    best, best_cost = None, None
    top_lim, bot_lim = int(192 * 0.10), int(192 * 0.90) - rows
    for y in range(top_lim, max(bot_lim, top_lim + 1)):
        cost = sum(row_busy[y:y + rows]) / rows
        cost += abs((y + rows / 2) / 192 - 0.36) * 8  # markazga yaqinroq bo'lsin
        if best_cost is None or cost < best_cost:
            best, best_cost = y, cost
    lum = sum(row_lum[best:best + rows]) / rows
    return best / 192, lum


def clean(text):
    """Apostrofni o'zbek harfi belgisiga (ʻ) almashtiradi: o'z -> oʻz."""
    for ch in ("'", "`", "’", "‘", "ʼ"):
        text = text.replace(ch, "ʻ")
    return text.strip()


def font(path, size):
    return ImageFont.truetype(path, int(size))


def wrap(draw, text, fnt, max_width):
    """Matnni qatorlarga bo'ladi, har qator max_width ichiga sig'adi."""
    words = text.split()
    lines, line = [], ""
    for w in words:
        test = (line + " " + w).strip()
        if draw.textlength(test, font=fnt) <= max_width:
            line = test
        else:
            if line:
                lines.append(line)
            line = w
    if line:
        lines.append(line)
    return lines


def cover(img, size):
    """Fonni o'lchamga to'ldirib, ortiqchasini kesadi."""
    w, h = size
    scale = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    left = (img.width - w) // 2
    top = (img.height - h) // 2
    return img.crop((left, top, left + w, top + h))


# Och fonlar uchun to'q ranglar
LIGHT = {"gold_top": (178, 122, 28), "gold_bottom": (112, 72, 14), "text": (62, 40, 18),
         "line": (150, 100, 30), "shadow": 0}
DARK = {"gold_top": GOLD_TOP, "gold_bottom": GOLD_BOTTOM, "text": WHITE,
        "line": GOLD_BOTTOM, "shadow": 200}


def gold_gradient(size, top=GOLD_TOP, bottom=GOLD_BOTTOM):
    """Tepadan pastga bir rangdan ikkinchisiga o'tuvchi rasm."""
    w, h = size
    grad = Image.new("RGB", (w, h))
    px = ImageDraw.Draw(grad)
    for y in range(h):
        t = y / max(h - 1, 1)
        c = tuple(round(top[i] * (1 - t) + bottom[i] * t) for i in range(3))
        px.line([(0, y), (w, y)], fill=c)
    return grad


def darken_band(canvas, cy, half, alpha):
    """Matn orqasini yumshoq qoraytiradi (o'qilishi oson bo'lsin)."""
    if alpha <= 0:
        return
    w, h = canvas.size
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    top = int(cy - half)
    span = int(half * 2)
    for i in range(span):
        a = int(alpha * (1 - abs(i - span / 2) / (span / 2)))
        d.line([(0, top + i), (w, top + i)], fill=(0, 0, 8, max(a, 0)))
    canvas.alpha_composite(layer)


def draw_text_block(canvas, lines, fnt, center_x, y, line_gap, gold=False, theme=DARK):
    """Qatorlarni markazda chizadi. Oxirgi qatordan keyingi y ni qaytaradi."""
    for line in lines:
        draw = ImageDraw.Draw(canvas)
        tw = draw.textlength(line, font=fnt)
        x = center_x - tw / 2
        # yumshoq soya (matn fonda yaxshi o'qilishi uchun)
        if theme["shadow"]:
            shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            ImageDraw.Draw(shadow).text((x, y + 4), line, font=fnt, fill=(0, 0, 0, theme["shadow"]))
            shadow = shadow.filter(ImageFilter.GaussianBlur(10))
            canvas.alpha_composite(shadow)
        if gold:
            mask = Image.new("L", canvas.size, 0)
            ImageDraw.Draw(mask).text((x, y), line, font=fnt, fill=255)
            bbox = fnt.getbbox(line)
            top = int(y + bbox[1])
            height = int(bbox[3] - bbox[1]) + 6
            grad = gold_gradient((canvas.width, max(height, 1)), theme["gold_top"], theme["gold_bottom"])
            layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            layer.paste(grad, (0, top))
            layer.putalpha(mask)
            canvas.alpha_composite(layer)
        else:
            ImageDraw.Draw(canvas).text((x, y), line, font=fnt, fill=theme["text"] + (255,))
        y += line_gap
    return y


def divider(canvas, center_x, y, width=360, color=GOLD_BOTTOM):
    """Chiziq va o'rtasida romb shaklidagi bezak."""
    d = ImageDraw.Draw(canvas)
    gold = tuple(color) + (255,)
    gap = 26
    d.line([(center_x - width // 2, y), (center_x - gap, y)], fill=gold, width=2)
    d.line([(center_x + gap, y), (center_x + width // 2, y)], fill=gold, width=2)
    r = 11
    d.polygon([(center_x, y - r), (center_x + r, y), (center_x, y + r), (center_x - r, y)], fill=gold)
    for dx in (-22, 22):
        s = 4
        d.polygon([(center_x + dx, y - s), (center_x + dx + s, y), (center_x + dx, y + s), (center_x + dx - s, y)], fill=gold)


def render_card(template_id, name, main_text, wish_text, closing="Ramazon muborak!", size_key="story"):
    """Tayyor tabrik rasmini JPEG baytlari sifatida qaytaradi."""
    _scan_auto()
    tpl = TEMPLATES[template_id]
    auto = tpl.get("auto", False)
    s = 0.85 if auto else tpl["scale"]
    size = SIZES[size_key]
    w, h = size
    cx = w // 2
    max_w = int(w * (0.68 if auto else tpl["width"]))

    bg_path = background_path(template_id)
    bg = cover(Image.open(bg_path).convert("RGB"), size).convert("RGBA")

    name = clean(name)
    main_text = clean(main_text)
    wish_text = clean(wish_text)
    closing = clean(closing)

    probe = ImageDraw.Draw(bg)

    # Ism: uzun bo'lsa shrift kichrayadi
    size_name = 130 * s
    while size_name > 56 and probe.textlength(name, font=font(FONT_BOLD, size_name)) > max_w:
        size_name -= 4
    f_name = font(FONT_BOLD, size_name)
    name_lines = wrap(probe, name, f_name, max_w)

    f_main = font(FONT_REG, 66 * s)
    main_lines = wrap(probe, main_text, f_main, max_w)

    f_wish = font(FONT_REG, 50 * s)
    wish_lines = wrap(probe, wish_text, f_wish, max_w)

    f_close = font(FONT_ITALIC, 96 * s)

    theme = DARK
    if auto:
        # matn bloki balandligi
        block_h = (len(name_lines) * int(size_name * 1.15) + 20 * s + len(main_lines) * 80 * s
                   + 28 * s + 52 * s + len(wish_lines) * 64 * s + 34 * s + 100 * s)
        ty, lum = find_layout(bg, block_h)
        y = int(h * ty)
        if lum > 165:
            theme = LIGHT
        else:
            alpha = max(0, min(200, int((lum - 45) * 2.2)))
            darken_band(bg, y + block_h / 2, block_h / 2 + 90, alpha)
    else:
        darken_band(bg, h * tpl["dark_cy"], h * tpl["dark_h"], tpl["dark"])
        y = int(h * tpl["y"])

    y = draw_text_block(bg, name_lines, f_name, cx, y, int(size_name * 1.15), gold=True, theme=theme)
    y += 20 * s
    y = draw_text_block(bg, main_lines, f_main, cx, y, 80 * s, theme=theme)
    y += 28 * s
    divider(bg, cx, int(y), width=int(360 * s), color=theme["line"])
    y += 52 * s
    y = draw_text_block(bg, wish_lines, f_wish, cx, y, 64 * s, theme=theme)
    y += 34 * s
    draw_text_block(bg, [closing], f_close, cx, y, 100 * s, gold=True, theme=theme)

    out = io.BytesIO()
    bg.convert("RGB").save(out, "JPEG", quality=92)
    return out.getvalue()
