"""Render one 1080x1350 (4:5) branded image: hook + lesson card.

Branding comes from the profile's profile.json, so every page can look different.
"""
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT_BOLD = str(ROOT / "fonts" / "Poppins-Bold.ttf")
FONT_MED = str(ROOT / "fonts" / "Poppins-Medium.ttf")
FONT_REG = str(ROOT / "fonts" / "Poppins-Regular.ttf")
W, H = 1080, 1350
MARGIN = 90


def _wrap(draw, text, font, max_w):
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if draw.textlength(trial, font=font) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    return lines


def _background(seed, secondary):
    rng = random.Random(seed)
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        f = y / H
        d.line([(0, y), (W, y)], fill=(int(9 + 10 * f), int(16 + 8 * f), int(33 + 22 * (1 - f))))
    img = img.convert("RGBA")
    for _ in range(2):
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        cx, cy, r = rng.randint(100, W - 100), rng.randint(100, 600), rng.randint(220, 380)
        ImageDraw.Draw(layer).ellipse([cx - r, cy - r, cx + r, cy + r], fill=tuple(secondary) + (46,))
        img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(120)))
    return img


def render(hook, lesson, brand, out_path, seed=0):
    accent, secondary = tuple(brand["accent"]), tuple(brand["secondary"])
    img = _background(seed, secondary)
    d = ImageDraw.Draw(img)

    d.text((MARGIN, 80), brand["display_name"], font=ImageFont.truetype(FONT_BOLD, 38), fill=(255, 255, 255, 255))
    d.rounded_rectangle([MARGIN, 138, MARGIN + 90, 144], 3, fill=accent)
    d.text((MARGIN, 270), brand["kicker"].upper(), font=ImageFont.truetype(FONT_MED, 32), fill=secondary)

    # hook: shrink until it fits in 520px of height
    size = 84
    while True:
        font = ImageFont.truetype(FONT_BOLD, size)
        lines = _wrap(d, hook, font, W - 2 * MARGIN)
        if len(lines) * int(size * 1.22) <= 520 or size <= 52:
            break
        size -= 4
    y = 340
    for line in lines:
        d.text((MARGIN, y), line, font=font, fill=(255, 255, 255, 255))
        y += int(size * 1.22)

    # lesson card (translucent, so it is drawn on a separate layer)
    y += 40
    lfont = ImageFont.truetype(FONT_REG, 38)
    llines = _wrap(d, lesson, lfont, W - 2 * MARGIN - 70)
    card_h = len(llines) * 56 + 80
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(overlay).rounded_rectangle(
        [MARGIN, y, W - MARGIN, y + card_h], 28, fill=(255, 255, 255, 22), outline=(255, 255, 255, 50), width=2
    )
    img.alpha_composite(overlay)
    d = ImageDraw.Draw(img)
    d.rectangle([MARGIN, y + 30, MARGIN + 8, y + card_h - 30], fill=accent)
    ty = y + 40
    for line in llines:
        d.text((MARGIN + 44, ty), line, font=lfont, fill=(225, 232, 245, 255))
        ty += 56

    d.text((MARGIN, H - 120), brand["footer"], font=ImageFont.truetype(FONT_MED, 32), fill=(170, 182, 205, 255))

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
    return out_path
