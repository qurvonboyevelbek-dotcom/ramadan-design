"""RAMADAN DESIGN: fon rasm ustiga ism va tabrik matnini yozadi."""
import io
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

BASE = os.path.dirname(os.path.abspath(__file__))
FONT_BOLD = os.path.join(BASE, "Cardo-Bold.ttf")
FONT_REG = os.path.join(BASE, "Cardo-Regular.ttf")
FONT_ITALIC = os.path.join(BASE, "Cardo-Italic.ttf")
EMOJI_FONT = os.path.join(BASE, "NotoColorEmoji.ttf")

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
    for dirname in sorted(os.listdir(BASE)):
        if not dirname.endswith("_more"):
            continue
        folder = os.path.join(BASE, dirname)
        if not os.path.isdir(folder):
            continue
        occ = dirname[:-5]
        n = 0
        for fn in sorted(os.listdir(folder)):
            if fn.lower().endswith((".jpg", ".jpeg", ".png")):
                n += 1
                TEMPLATES[occ + "_more_" + str(n)] = {"occasion": occ, "auto": True,
                                                       "path": os.path.join(folder, fn)}


_AUTO_DONE = []


def find_layout(bg, block_h, min_frac=0.10):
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
    top_lim, bot_lim = int(192 * max(0.10, min_frac)), int(192 * 0.90) - rows
    for y in range(top_lim, max(bot_lim, top_lim + 1)):
        cost = sum(row_busy[y:y + rows]) / rows
        cost += abs((y + rows / 2) / 192 - 0.36) * 8  # markazga yaqinroq bo'lsin
        if best_cost is None or cost < best_cost:
            best, best_cost = y, cost
    lum = sum(row_lum[best:best + rows]) / rows
    return best / 192, lum


# ---------- Emoji (rangli belgilar) ----------
_EMOJI_RANGES = (
    (0x1F000, 0x1FAFF), (0x2600, 0x27BF), (0x2300, 0x23FF), (0x2B00, 0x2BFF),
    (0x25A0, 0x25FF), (0x2190, 0x21FF), (0x2900, 0x297F), (0xE0020, 0xE007F),
)
_EMOJI_SINGLE = {0x200D, 0xFE0F, 0x20E3, 0x00A9, 0x00AE, 0x203C, 0x2049, 0x2122, 0x2139,
                 0x3030, 0x303D, 0x3297, 0x3299}
_emoji_font_obj = []
_emoji_cache = {}


def is_emoji_char(ch):
    cp = ord(ch)
    if cp in _EMOJI_SINGLE:
        return True
    return any(a <= cp <= b for a, b in _EMOJI_RANGES)


def has_emoji_font():
    return os.path.exists(EMOJI_FONT)


def split_runs(text):
    """Matnni [(emoji_mi, bo'lak), ...] ko'rinishida bo'ladi."""
    if not has_emoji_font():
        return [(False, "".join(c for c in text if not is_emoji_char(c)))]
    runs = []
    for ch in text:
        e = is_emoji_char(ch)
        if runs and runs[-1][0] == e:
            runs[-1] = (e, runs[-1][1] + ch)
        else:
            runs.append((e, ch))
    return runs


def emoji_image(cluster, size):
    """Emoji bo'lagini matn shrifti o'lchamiga moslab rasm qilib beradi."""
    key = (cluster, int(size))
    if key in _emoji_cache:
        return _emoji_cache[key]
    if not _emoji_font_obj:
        _emoji_font_obj.append(ImageFont.truetype(EMOJI_FONT, 109))
    ef = _emoji_font_obj[0]
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    w = tmp.textlength(cluster, font=ef, embedded_color=True)
    im = Image.new("RGBA", (int(w) + 4, 140), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((0, 4), cluster, font=ef, embedded_color=True)
    k = size * 0.85 / 120
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    if len(_emoji_cache) > 200:
        _emoji_cache.clear()
    _emoji_cache[key] = im
    return im


def text_width(text, fnt):
    """Matn kengligi (emoji bilan birga)."""
    probe = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    total = 0
    for is_e, seg in split_runs(text):
        if is_e:
            total += emoji_image(seg, fnt.size).width
        else:
            total += probe.textlength(seg, font=fnt)
    return total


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
        if text_width(test, fnt) <= max_width:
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
    top = max(int(cy - half), 0)
    bottom = min(int(cy - half) + int(half * 2), h)
    if bottom <= top:
        return
    layer = Image.new("RGBA", (w, bottom - top), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    span = int(half * 2)
    start = int(cy - half)
    for i in range(span):
        yy = start + i - top
        if 0 <= yy < layer.height:
            a = int(alpha * (1 - abs(i - span / 2) / (span / 2)))
            d.line([(0, yy), (w, yy)], fill=(0, 0, 8, max(a, 0)))
    canvas.alpha_composite(layer, dest=(0, top))


def _draw_segment(canvas, seg, fnt, x, y, gold, theme):
    """Bitta oddiy matn bo'lagini chizadi (soya va oltin gradient bilan).
    Faqat matn atrofidagi kichik joy bilan ishlaydi, shuning uchun tez."""
    if not seg.strip():
        return
    if not (gold or theme["shadow"]):
        ImageDraw.Draw(canvas).text((x, y), seg, font=fnt, fill=theme["text"] + (255,))
        return
    bbox = fnt.getbbox(seg)
    pad = 44
    lx = int(x + bbox[0]) - pad
    ly = int(y + bbox[1]) - pad
    lw = int(bbox[2] - bbox[0]) + 2 * pad + 8
    lh = int(bbox[3] - bbox[1]) + 2 * pad + 12
    lx0, ly0 = max(lx, 0), max(ly, 0)
    lx1, ly1 = min(lx + lw, canvas.width), min(ly + lh, canvas.height)
    if lx1 <= lx0 or ly1 <= ly0:
        return
    ox, oy = x - lx0, y - ly0  # matn boshi kichik rasm ichida
    size = (lx1 - lx0, ly1 - ly0)
    if theme["shadow"]:
        shadow = Image.new("RGBA", size, (0, 0, 0, 0))
        ImageDraw.Draw(shadow).text((ox, oy + 4), seg, font=fnt, fill=(0, 0, 0, theme["shadow"]))
        shadow = shadow.filter(ImageFilter.GaussianBlur(10))
        canvas.alpha_composite(shadow, dest=(lx0, ly0))
    if gold:
        mask = Image.new("L", size, 0)
        ImageDraw.Draw(mask).text((ox, oy), seg, font=fnt, fill=255)
        top = int(y + bbox[1]) - ly0
        height = int(bbox[3] - bbox[1]) + 6
        grad = gold_gradient((size[0], max(height, 1)), theme["gold_top"], theme["gold_bottom"])
        layer = Image.new("RGBA", size, (0, 0, 0, 0))
        layer.paste(grad, (0, top))
        layer.putalpha(mask)
        canvas.alpha_composite(layer, dest=(lx0, ly0))
    else:
        ImageDraw.Draw(canvas).text((x, y), seg, font=fnt, fill=theme["text"] + (255,))


def _draw_emoji(canvas, cluster, fnt, x, y, theme):
    im = emoji_image(cluster, fnt.size)
    cap = fnt.getbbox("H")
    cy = y + (cap[1] + cap[3]) / 2
    dest = (int(x), int(cy - im.height / 2))
    if theme["shadow"]:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.putalpha(im.getchannel("A").point(lambda v: int(v * 0.5)))
        canvas.alpha_composite(sh, dest=(dest[0], dest[1] + 4))
    canvas.alpha_composite(im, dest=dest)


def draw_text_block(canvas, lines, fnt, center_x, y, line_gap, gold=False, theme=DARK):
    """Qatorlarni markazda chizadi. Oxirgi qatordan keyingi y ni qaytaradi."""
    probe = ImageDraw.Draw(canvas)
    for line in lines:
        x = center_x - text_width(line, fnt) / 2
        for is_e, seg in split_runs(line):
            if is_e:
                _draw_emoji(canvas, seg, fnt, x, y, theme)
                x += emoji_image(seg, fnt.size).width
            else:
                _draw_segment(canvas, seg, fnt, x, y, gold, theme)
                x += probe.textlength(seg, font=fnt)
        y += line_gap
    return y


def divider(canvas, center_x, y, width=360, color=GOLD_BOTTOM):
    """Oltin chiziq va o'rtasida romb shaklidagi bezak."""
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


PHOTO_D = 440        # doira diametri
PHOTO_CY = 390       # doira markazi (balandlik bo'yicha)
PHOTO_TEXT_Y = 0.35  # rasm bor bo'lsa matn shu joydan pastda boshlanadi


def paste_photo(canvas, photo_bytes, cx, cy, d=PHOTO_D):
    """Foydalanuvchi rasmini oltin ramkali doira qilib joylaydi."""
    ph = Image.open(io.BytesIO(photo_bytes))
    ph = ImageOps.exif_transpose(ph).convert("RGB")
    side = min(ph.size)
    left = (ph.width - side) // 2
    top = max(0, min(ph.height - side, (ph.height - side) // 3))  # yuz odatda yuqoriroqda
    ph = ph.crop((left, top, left + side, top + side)).resize((d, d), Image.LANCZOS)
    ring = 12
    big = d + 2 * ring
    k = 3  # silliq chekka uchun
    # yumshoq soya
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse((cx - big // 2 - 6, cy - big // 2 + 6, cx + big // 2 + 6, cy + big // 2 + 18),
                                   fill=(0, 0, 0, 150))
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    canvas.alpha_composite(shadow)
    # oltin halqa
    gold = gold_gradient((big, big)).convert("RGBA")
    mask = Image.new("L", (big * k, big * k), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, big * k - 1, big * k - 1), fill=255)
    gold.putalpha(mask.resize((big, big), Image.LANCZOS))
    canvas.alpha_composite(gold, (cx - big // 2, cy - big // 2))
    # rasm
    m2 = Image.new("L", (d * k, d * k), 0)
    ImageDraw.Draw(m2).ellipse((0, 0, d * k - 1, d * k - 1), fill=255)
    ph = ph.convert("RGBA")
    ph.putalpha(m2.resize((d, d), Image.LANCZOS))
    canvas.alpha_composite(ph, (cx - d // 2, cy - d // 2))


def render_card(template_id, name, main_text, wish_text, closing="Ramazon muborak!", size_key="story", photo=None):
    """Tayyor tabrik rasmini JPEG baytlari sifatida qaytaradi."""
    img = render_image(template_id, name, main_text, wish_text, closing, size_key, photo)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=92)
    return out.getvalue()


def render_image(template_id, name, main_text, wish_text, closing="Ramazon muborak!", size_key="story", photo=None):
    """Tayyor tabrik rasmini Pillow rasmi (RGB) sifatida qaytaradi."""
    _scan_auto()
    tpl = TEMPLATES[template_id]
    auto = tpl.get("auto", False) or photo is not None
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
    while size_name > 56 and text_width(name, font(FONT_BOLD, size_name)) > max_w:
        size_name -= 4
    f_name = font(FONT_BOLD, size_name)
    name_lines = wrap(probe, name, f_name, max_w)

    f_main = font(FONT_REG, 66 * s)
    main_lines = wrap(probe, main_text, f_main, max_w)

    f_wish = font(FONT_REG, 50 * s)
    wish_lines = wrap(probe, wish_text, f_wish, max_w)

    size_close = 96 * s
    while size_close > 40 and text_width(closing, font(FONT_ITALIC, size_close)) > max_w:
        size_close -= 4
    f_close = font(FONT_ITALIC, size_close)

    theme = DARK
    if auto:
        # matn bloki balandligi
        block_h = (len(name_lines) * int(size_name * 1.15) + 20 * s + len(main_lines) * 80 * s
                   + 28 * s + 52 * s + len(wish_lines) * 64 * s + 34 * s + 100 * s)
        ty, lum = find_layout(bg, block_h, PHOTO_TEXT_Y if photo is not None else 0.10)
        y = int(h * ty)
        if lum > 165:
            theme = LIGHT
        else:
            alpha = max(0, min(200, int((lum - 45) * 2.2)))
            darken_band(bg, y + block_h / 2, block_h / 2 + 90, alpha)
    else:
        darken_band(bg, h * tpl["dark_cy"], h * tpl["dark_h"], tpl["dark"])
        y = int(h * tpl["y"])

    if photo is not None:
        paste_photo(bg, photo, cx, PHOTO_CY)
    y = draw_text_block(bg, name_lines, f_name, cx, y, int(size_name * 1.15), gold=True, theme=theme)
    y += 20 * s
    y = draw_text_block(bg, main_lines, f_main, cx, y, 80 * s, theme=theme)
    y += 28 * s
    divider(bg, cx, int(y), width=int(360 * s), color=theme["line"])
    y += 52 * s
    y = draw_text_block(bg, wish_lines, f_wish, cx, y, 64 * s, theme=theme)
    y += 34 * s
    draw_text_block(bg, [closing], f_close, cx, y, 100 * s, gold=True, theme=theme)

    return bg.convert("RGB")
