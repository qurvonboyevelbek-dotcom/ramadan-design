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


def clean(text):
    """Apostrofni o'zbek harfi belgisiga (ʻ) almashtiradi: o'z -> oʻz."""
    for ch in ("'", "`", "’", "‘", "ʼ"):
        text = text.replace(ch, "ʻ")
    return text.strip()


def font(path, size):
    return ImageFont.truetype(path, size)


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


def gold_gradient(size):
    """Tepadan pastga och oltindan to'q oltinga o'tuvchi rasm."""
    w, h = size
    grad = Image.new("RGB", (w, h))
    px = ImageDraw.Draw(grad)
    for y in range(h):
        t = y / max(h - 1, 1)
        c = tuple(round(GOLD_TOP[i] * (1 - t) + GOLD_BOTTOM[i] * t) for i in range(3))
        px.line([(0, y), (w, y)], fill=c)
    return grad


def draw_text_block(canvas, lines, fnt, center_x, y, line_gap, gold=False, color=WHITE):
    """Qatorlarni markazda chizadi. Oxirgi qatordan keyingi y ni qaytaradi."""
    for line in lines:
        draw = ImageDraw.Draw(canvas)
        tw = draw.textlength(line, font=fnt)
        x = center_x - tw / 2
        # yumshoq soya (matn fonda yaxshi o'qilishi uchun)
        shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(shadow).text((x, y + 4), line, font=fnt, fill=(0, 0, 0, 200))
        shadow = shadow.filter(ImageFilter.GaussianBlur(10))
        canvas.alpha_composite(shadow)
        if gold:
            mask = Image.new("L", canvas.size, 0)
            ImageDraw.Draw(mask).text((x, y), line, font=fnt, fill=255)
            bbox = fnt.getbbox(line)
            top = int(y + bbox[1])
            height = int(bbox[3] - bbox[1]) + 6
            grad = gold_gradient((canvas.width, max(height, 1)))
            layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            layer.paste(grad, (0, top))
            layer.putalpha(mask)
            canvas.alpha_composite(layer)
        else:
            ImageDraw.Draw(canvas).text((x, y), line, font=fnt, fill=color + (255,))
        y += line_gap
    return y


def divider(canvas, center_x, y, width=360):
    """Oltin chiziq va o'rtasida romb shaklidagi bezak."""
    d = ImageDraw.Draw(canvas)
    gold = GOLD_BOTTOM + (255,)
    gap = 26
    d.line([(center_x - width // 2, y), (center_x - gap, y)], fill=gold, width=2)
    d.line([(center_x + gap, y), (center_x + width // 2, y)], fill=gold, width=2)
    r = 11
    d.polygon([(center_x, y - r), (center_x + r, y), (center_x, y + r), (center_x - r, y)], fill=gold)
    for dx in (-22, 22):
        s = 4
        d.polygon([(center_x + dx, y - s), (center_x + dx + s, y), (center_x + dx, y + s), (center_x + dx - s, y)], fill=gold)


def render_card(bg_path, name, main_text, wish_text, closing="Ramazon muborak!", size_key="story"):
    """Tayyor tabrik rasmini JPEG baytlari sifatida qaytaradi."""
    size = SIZES[size_key]
    w, h = size
    cx = w // 2
    max_w = int(w * 0.80)

    bg = cover(Image.open(bg_path).convert("RGB"), size).convert("RGBA")

    # o'rtadagi matn joyi uchun yengil qoraytirish (o'qilishi oson bo'lsin)
    dark = Image.new("RGBA", size, (0, 0, 0, 0))
    dd = ImageDraw.Draw(dark)
    for i in range(0, 1000):
        a = int(110 * (1 - abs(i - 500) / 500))
        dd.line([(0, int(h * 0.20) + i), (w, int(h * 0.20) + i)], fill=(0, 0, 8, max(a, 0)))
    bg.alpha_composite(dark)

    name = clean(name)
    main_text = clean(main_text)
    wish_text = clean(wish_text)
    closing = clean(closing)

    probe = ImageDraw.Draw(bg)

    # Ism: uzun bo'lsa shrift kichrayadi
    size_name = 130
    while size_name > 60 and probe.textlength(name, font=font(FONT_BOLD, size_name)) > max_w:
        size_name -= 4
    f_name = font(FONT_BOLD, size_name)
    name_lines = wrap(probe, name, f_name, max_w)

    f_main = font(FONT_REG, 66)
    main_lines = wrap(probe, main_text, f_main, max_w)

    f_wish = font(FONT_REG, 50)
    wish_lines = wrap(probe, wish_text, f_wish, max_w)

    f_close = font(FONT_ITALIC, 96)

    y = int(h * 0.27)
    y = draw_text_block(bg, name_lines, f_name, cx, y, int(size_name * 1.15), gold=True)
    y += 20
    y = draw_text_block(bg, main_lines, f_main, cx, y, 80)
    y += 28
    divider(bg, cx, y)
    y += 52
    y = draw_text_block(bg, wish_lines, f_wish, cx, y, 64)
    y += 34
    draw_text_block(bg, [closing], f_close, cx, y, 100, gold=True)

    out = io.BytesIO()
    bg.convert("RGB").save(out, "JPEG", quality=92)
    return out.getvalue()
