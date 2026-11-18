"""Data-card layouts: before_after, big_number, story, steps, checklist, hook.

A post picks one with "layout". Posts without a layout, or whose layout fails, use the classic
render() in render.py, so nothing breaks. Brand colours come from profile.json:
  accent    = the "hot" colour (highlight card), secondary = the "cool" colour (numbers, accents)
  promo_lead / promo_url = the call-to-action card at the bottom
"""
import random
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from render import FONT_BOLD, FONT_MED, FONT_REG, H, MARGIN, W
from render import render as render_classic

WHITE = (255, 255, 255, 255)
SOFT = (200, 210, 230, 255)
MUTED = (140, 152, 180, 255)
INK = (10, 16, 34, 255)
GAP = 26
CTA_H = 190
CTA_TOP = H - 250
SOURCE_Y = CTA_TOP - 38
CONTENT_LIMIT = CTA_TOP - 50


class LayoutOverflow(RuntimeError):
    pass


def font(path, size):
    return ImageFont.truetype(path, size)


def fit(draw, text, path, max_w, start, minimum=28):
    size = start
    while size > minimum and draw.textlength(text, font=font(path, size)) > max_w:
        size -= 2
    return size


def wrap(draw, text, f, max_w):
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if draw.textlength(trial, font=f) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    lines.append(cur)
    return lines


def luminance(rgb):
    def ch(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb[:3]
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def on_hot(hot):
    """(label, value, sub) colours for text drawn on the highlight colour."""
    if luminance(hot) > 0.3:
        return (10, 16, 34, 235), INK, (24, 30, 52, 235)
    return (255, 255, 255, 235), WHITE, (255, 255, 255, 230)


def lerp(a, b, t):
    return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))


def background(seed, cool, hot):
    rng = random.Random(seed)
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        d.line([(0, y), (W, y)], fill=lerp((9, 11, 22), (15, 15, 30), y / H))
    img = img.convert("RGBA")
    for color, cx, cy, r in (
        (cool, rng.randint(W - 350, W - 60), rng.randint(60, 300), 360),
        (hot, rng.randint(40, 300), rng.randint(520, 820), 330),
    ):
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(layer).ellipse([cx - r, cy - r, cx + r, cy + r], fill=tuple(color) + (44,))
        img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(130)))
    return img


def glass(img, box, radius=30, fill=(255, 255, 255, 22), outline=(255, 255, 255, 55)):
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(ov).rounded_rectangle(box, radius, fill=fill, outline=outline, width=2)
    img.alpha_composite(ov)


def gradient_box(img, box, c0, c1, radius=30, horizontal=False):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    grad = Image.new("RGBA", (w, h))
    gd = ImageDraw.Draw(grad)
    if horizontal:
        for x in range(w):
            gd.line([(x, 0), (x, h)], fill=lerp(c0, c1, x / max(w - 1, 1)) + (255,))
    else:
        for y in range(h):
            gd.line([(0, y), (w, y)], fill=lerp(c0, c1, y / max(h - 1, 1)) + (255,))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius, fill=255)
    img.paste(grad, (x0, y0), mask)


def header(img, brand, headline, max_lines=2, top_size=80):
    """Wordmark + kicker pill on one row, then the headline. Returns the y below the headline."""
    d = ImageDraw.Draw(img)
    cool, hot = tuple(brand["secondary"]), tuple(brand["accent"])
    d.text((MARGIN, 70), brand["display_name"], font=font(FONT_BOLD, 36), fill=WHITE)
    gradient_box(img, [MARGIN, 124, MARGIN + 96, 130], cool, hot, radius=3, horizontal=True)
    d = ImageDraw.Draw(img)
    kf = font(FONT_MED, 23)
    kicker = brand["kicker"].upper()
    kw = d.textlength(kicker, font=kf)
    px0, py0 = W - MARGIN - kw - 40, 70
    d.rounded_rectangle([px0, py0, W - MARGIN, py0 + 48], 24, outline=cool + (255,), width=2)
    d.text((px0 + 20, py0 + 9), kicker, font=kf, fill=cool + (255,))
    size = top_size
    while True:
        f = font(FONT_BOLD, size)
        lines = wrap(d, headline, f, W - 2 * MARGIN)
        if len(lines) <= max_lines or size <= 52:
            break
        size -= 4
    y = 178
    for ln in lines:
        d.text((MARGIN, y), ln, font=f, fill=WHITE)
        y += int(size * 1.2)
    return y + 26


def takeaway(img, text, accent_word, color, y):
    d = ImageDraw.Draw(img)
    size = fit(d, text, FONT_BOLD, W - 2 * MARGIN, 44, 30)
    f = font(FONT_BOLD, size)
    parts = text.split(accent_word, 1) if accent_word and accent_word in text else [text]
    x = MARGIN
    for i, part in enumerate(parts):
        if i == 1:
            d.text((x, y), accent_word, font=f, fill=color + (255,))
            x += d.textlength(accent_word, font=f)
        d.text((x, y), part, font=f, fill=(196, 206, 228, 255))
        x += d.textlength(part, font=f)
    return y + int(size * 1.35)


def stat_card(img, box, stat, brand, highlighted, value_size, tall=False):
    x0, y0, x1, y1 = box
    hot = tuple(brand["accent"])
    if highlighted:
        dark = luminance(hot) > 0.3
        gradient_box(img, box, hot, tuple(int(c * (0.86 if dark else 0.72)) for c in hot))
        label_c, value_c, sub_c = on_hot(hot)
    else:
        glass(img, box)
        label_c, value_c, sub_c = SOFT, WHITE, SOFT
    d = ImageDraw.Draw(img)
    pad = 32
    d.text((x0 + pad, y0 + 26), stat["label"], font=font(FONT_MED, 25), fill=label_c)
    d.text((x0 + pad, y0 + 62), stat["value"], font=font(FONT_BOLD, value_size), fill=value_c)
    sf = font(FONT_REG, 26)
    sub_y = y0 + (186 if tall else 148)
    for k, ln in enumerate(wrap(d, stat["sub"], sf, x1 - x0 - 2 * pad)[:2]):
        d.text((x0 + pad, sub_y + k * 33), ln, font=sf, fill=sub_c)


def callout(img, y, lead, text, lead_size=34, text_size=32, pad_x=36, line_h=48):
    d = ImageDraw.Draw(img)
    f_lead, f_txt = font(FONT_BOLD, lead_size), font(FONT_REG, text_size)
    inner = W - 2 * MARGIN - 2 * pad_x
    lead_n = len(lead.split())
    placed, line, line_w = [], 0, 0
    for i, w in enumerate((lead + " " + text).split()):
        f = f_lead if i < lead_n else f_txt
        ww = d.textlength(w + " ", font=f)
        if line_w + ww > inner and line_w > 0:
            line += 1
            line_w = 0
        placed.append((w, f, line_w, line, i < lead_n))
        line_w += ww
    h = (line + 1) * line_h + 2 * (pad_x - 8)
    glass(img, [MARGIN, y, W - MARGIN, y + h], 28)
    d = ImageDraw.Draw(img)
    for w, f, x, ln, is_lead in placed:
        d.text((MARGIN + pad_x + x, y + pad_x - 8 + ln * line_h), w, font=f, fill=WHITE if is_lead else SOFT)
    return y + h


def cta(img, brand):
    """Promo card at the bottom: one line about the app and a full-width button."""
    cool, hot = tuple(brand["secondary"]), tuple(brand["accent"])
    box = [MARGIN, CTA_TOP, W - MARGIN, CTA_TOP + CTA_H]
    gradient_box(img, box, cool, hot, radius=32, horizontal=True)
    inner = [box[0] + 3, box[1] + 3, box[2] - 3, box[3] - 3]
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(ov).rounded_rectangle(inner, 29, fill=(10, 12, 26, 246))
    img.alpha_composite(ov)
    d = ImageDraw.Draw(img)
    lead = brand["promo_lead"]
    size = fit(d, lead, FONT_BOLD, W - 2 * MARGIN - 72, 38, 26)
    d.text((MARGIN + 36, CTA_TOP + 24), lead, font=font(FONT_BOLD, size), fill=WHITE)
    bx0, by0, bx1, by1 = MARGIN + 36, CTA_TOP + 92, W - MARGIN - 36, CTA_TOP + 160
    gradient_box(img, [bx0, by0, bx1, by1], cool, lerp(cool, hot, 0.35), radius=34, horizontal=True)
    d = ImageDraw.Draw(img)
    label = brand["promo_url"]
    bf = font(FONT_BOLD, fit(d, label, FONT_BOLD, bx1 - bx0 - 140, 32, 22))
    tw = d.textlength(label, font=bf)
    cx = (bx0 + bx1) / 2 - 22
    ty = by0 + (by1 - by0) / 2 - 22
    d.text((cx - tw / 2, ty), label, font=bf, fill=INK)
    ax, ay = cx + tw / 2 + 22, (by0 + by1) / 2     # arrow
    d.line([(ax, ay), (ax + 30, ay)], fill=INK, width=5)
    d.line([(ax + 30, ay), (ax + 19, ay - 11)], fill=INK, width=5)
    d.line([(ax + 30, ay), (ax + 19, ay + 11)], fill=INK, width=5)


def finish(img, post, brand, y_end, out_path):
    if y_end > CONTENT_LIMIT:
        raise LayoutOverflow(f"content ends at y={y_end}, limit {CONTENT_LIMIT}")
    cta(img, brand)
    if post.get("source_line"):
        ImageDraw.Draw(img).text((MARGIN, SOURCE_Y), post["source_line"], font=font(FONT_REG, 22), fill=MUTED)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
    return out_path


def small_cards(img, y, stats, brand):
    """0-2 supporting stats under a hero. Returns the new y."""
    if not stats:
        return y
    d = ImageDraw.Draw(img)
    ch = 240
    if len(stats) == 1:
        size = fit(d, stats[0]["value"], FONT_BOLD, W - 2 * MARGIN - 64, 80)
        stat_card(img, [MARGIN, y, W - MARGIN, y + ch], stats[0], brand, False, size, tall=True)
        return y + ch
    cw = (W - 2 * MARGIN - GAP) // 2
    size = min(fit(d, s["value"], FONT_BOLD, cw - 64, 76) for s in stats[:2])
    for k, s in enumerate(stats[:2]):
        x0 = MARGIN + k * (cw + GAP)
        stat_card(img, [x0, y, x0 + cw, y + ch], s, brand, False, size)
    return y + ch


def layout_big_number(post, brand, out, seed):
    cool = tuple(brand["secondary"])
    img = background(seed, cool, tuple(brand["accent"]))
    y = header(img, brand, post["hook"])
    hero, rest = post["stats"][0], post["stats"][1:3]
    hh = 270
    glass(img, [MARGIN, y, W - MARGIN, y + hh], 34)
    d = ImageDraw.Draw(img)
    d.text((MARGIN + 40, y + 28), hero["label"], font=font(FONT_MED, 27), fill=SOFT)
    vs = fit(d, hero["value"], FONT_BOLD, W - 2 * MARGIN - 80, 118)
    d.text((MARGIN + 40, y + 66), hero["value"], font=font(FONT_BOLD, vs), fill=cool + (255,))
    sf = font(FONT_REG, 28)
    sub_lines = wrap(d, hero["sub"], sf, W - 2 * MARGIN - 80)[:2]
    sub_y = y + hh - 30 - len(sub_lines) * 34
    for k, ln in enumerate(sub_lines):
        d.text((MARGIN + 40, sub_y + k * 34), ln, font=sf, fill=SOFT)
    y = small_cards(img, y + hh + GAP, rest, brand) + 30
    y = takeaway(img, post["takeaway"], post.get("accent_word"), cool, y)
    return finish(img, post, brand, y, out)


def layout_before_after(post, brand, out, seed):
    cool = tuple(brand["secondary"])
    img = background(seed, cool, tuple(brand["accent"]))
    y = header(img, brand, post["hook"])
    d = ImageDraw.Draw(img)
    cw, ch = (W - 2 * MARGIN - GAP) // 2, 302
    s1, s2 = post["stats"][:2]
    size = min(fit(d, s["value"], FONT_BOLD, cw - 64, 104) for s in (s1, s2))
    stat_card(img, [MARGIN, y, MARGIN + cw, y + ch], s1, brand, False, size, tall=True)
    stat_card(img, [MARGIN + cw + GAP, y, W - MARGIN, y + ch], s2, brand, True, size, tall=True)
    y += ch + GAP
    c = post["callout"]
    y = callout(img, y, c["lead"], c["text"]) + 30
    y = takeaway(img, post["takeaway"], post.get("accent_word"), cool, y)
    return finish(img, post, brand, y, out)


def _story(post, brand, seed, extra):
    cool = tuple(brand["secondary"])
    img = background(seed, cool, tuple(brand["accent"]))
    y = header(img, brand, post["hook"], max_lines=3, top_size=84) + 8 + extra
    c = post["callout"]
    y = callout(img, y, c["lead"], c["text"], lead_size=46, text_size=40, pad_x=50, line_h=62) + 44
    y = takeaway(img, post["takeaway"], post.get("accent_word"), cool, y)
    return img, y


def layout_story(post, brand, out, seed):
    img, y = _story(post, brand, seed, 0)
    free = CONTENT_LIMIT - y
    if free > 80:                      # short text: centre the block in the spare space
        img, y = _story(post, brand, seed, min(70, free // 2))
    return finish(img, post, brand, y, out)


def badge(img, cx, cy, r, text, fill, ink):
    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(ov).ellipse([cx - r, cy - r, cx + r, cy + r], fill=tuple(fill) + (255,))
    img.alpha_composite(ov)
    d = ImageDraw.Draw(img)
    f = font(FONT_BOLD, int(r * 1.0))
    tw = d.textlength(text, font=f)
    d.text((cx - tw / 2, cy - r * 0.78), text, font=f, fill=ink)


def layout_steps(post, brand, out, seed):
    cool, hot = tuple(brand["secondary"]), tuple(brand["accent"])
    img = background(seed, cool, hot)
    y = header(img, brand, post["hook"])
    steps = post["steps"][:4]
    row_h, gap = (164, 18) if len(steps) <= 3 else (126, 14)
    numbered = post.get("numbered", True)
    for i, st in enumerate(steps):
        last = i == len(steps) - 1 and post.get("highlight_last", True)
        box = [MARGIN, y, W - MARGIN, y + row_h]
        if last:
            dark = luminance(hot) > 0.3
            gradient_box(img, box, hot, tuple(int(c * (0.86 if dark else 0.72)) for c in hot), radius=28)
            title_c, text_c = on_hot(hot)[1], on_hot(hot)[2]
            badge_fill, badge_ink = ((10, 16, 34), WHITE) if dark else ((255, 255, 255), hot + (255,))
        else:
            glass(img, box, 28)
            title_c, text_c, badge_fill, badge_ink = WHITE, SOFT, cool, INK
        mid = y + row_h / 2
        badge(img, MARGIN + 62, mid, 36, str(i + 1) if numbered else ">", badge_fill, badge_ink)
        d = ImageDraw.Draw(img)
        tx, tw_max = MARGIN + 126, W - 2 * MARGIN - 160
        ts = fit(d, st["title"], FONT_BOLD, tw_max, 38, 28)
        lines = wrap(d, st["text"], font(FONT_REG, 27), tw_max)[:2]
        block = int(ts * 1.25) + len(lines) * 34
        ty = mid - block / 2
        d.text((tx, ty), st["title"], font=font(FONT_BOLD, ts), fill=title_c)
        for k, ln in enumerate(lines):
            d.text((tx, ty + int(ts * 1.25) + k * 34), ln, font=font(FONT_REG, 27), fill=text_c)
        y += row_h + gap
    y = takeaway(img, post["takeaway"], post.get("accent_word"), cool, y + 12)
    return finish(img, post, brand, y, out)


def layout_checklist(post, brand, out, seed):
    cool = tuple(brand["secondary"])
    img = background(seed, cool, tuple(brand["accent"]))
    y = header(img, brand, post["hook"])
    items = post["items"][:6]
    two_col = len(items) > 4
    cw = (W - 2 * MARGIN - GAP) // 2 if two_col else W - 2 * MARGIN
    ch = 132 if two_col else 140
    f = font(FONT_MED, 28)
    d = ImageDraw.Draw(img)
    rows = (len(items) + 1) // 2 if two_col else len(items)
    for i, text in enumerate(items):
        col, row = (i % 2, i // 2) if two_col else (0, i)
        x0, y0 = MARGIN + col * (cw + GAP), y + row * (ch + 16)
        glass(img, [x0, y0, x0 + cw, y0 + ch], 26)
        badge(img, x0 + 52, y0 + ch / 2, 30, str(i + 1), cool, INK)
        d = ImageDraw.Draw(img)
        lines = wrap(d, text, f, cw - 120)[:3]
        ty = y0 + ch / 2 - len(lines) * 18
        for k, ln in enumerate(lines):
            d.text((x0 + 100, ty + k * 36), ln, font=f, fill=WHITE)
    y += rows * (ch + 16) + 14
    y = takeaway(img, post["takeaway"], post.get("accent_word"), cool, y)
    return finish(img, post, brand, y, out)


# ---------------------------------------------------------------------------------------------
# "hook" layout: dark photo-style card. Small label, big headline with highlighted words, one short
# line underneath, optional list rows, source line at the bottom. Needs no promo_lead / promo_url.
#   post fields: label, headline ("plain {{highlighted}} plain"), sub, items, marks, numbered,
#                source_line, photo (optional file name inside the repo's photos/ folder)
#   brand fields: display_name, kicker, handle (optional), secondary = highlight colour,
#                 accent = second glow colour
# ---------------------------------------------------------------------------------------------
HK_M = 84
HK_TOP = 250          # the text block never starts above this line
HK_SOFT = (195, 201, 219)


def _hk_runs(text):
    out, hl = [], False
    for tok in re.split(r"(\{\{|\}\})", text):
        if tok == "{{":
            hl = True
        elif tok == "}}":
            hl = False
        else:
            out += [(w, hl) for w in tok.split()]
    return out


def _hk_wrap(d, runs, f, max_w):
    sp = d.textlength(" ", font=f)
    lines, cur, w = [], [], 0.0
    for word, hl in runs:
        ww = d.textlength(word, font=f)
        add = ww + (sp if cur else 0)
        if cur and w + add > max_w:
            lines.append(cur)
            cur, w, add = [], 0.0, ww
        cur.append((word, hl))
        w += add
    if cur:
        lines.append(cur)
    return lines


def _hk_spaced(d, xy, text, f, fill, spacing):
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=f, fill=fill)
        x += d.textlength(ch, font=f) + spacing


def _hk_background(seed, cool, hot, photo):
    if photo:
        im = ImageOps.fit(Image.open(photo).convert("RGB"), (W, H), centering=(0.5, 0.35))
        return Image.blend(im, Image.new("RGB", (W, H), (0, 0, 0)), 0.22).convert("RGBA")
    rng = random.Random(seed)
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        d.line([(0, y), (W, y)], fill=lerp((15, 20, 38), (6, 8, 15), y / (H - 1)))
    img = img.convert("RGBA")
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    g = ImageDraw.Draw(glow)
    for col in (cool, hot, cool):
        cx, cy, r = rng.randint(80, W - 80), rng.randint(120, 620), rng.randint(190, 330)
        g.ellipse((cx - r, cy - r, cx + r, cy + r), fill=tuple(col) + (120,))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(95)))
    lines = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lines)
    for k in range(-H, W, 96):
        ld.line([(k, 0), (k + H, H)], fill=(255, 255, 255, 9), width=2)
    cx, cy, r = rng.randint(620, 980), rng.randint(200, 520), rng.randint(230, 340)
    ld.ellipse((cx - r, cy - r, cx + r, cy + r), outline=tuple(cool) + (70,), width=3)
    ld.ellipse((cx - r + 46, cy - r + 46, cx + r - 46, cy + r - 46), outline=(255, 255, 255, 28), width=2)
    img.alpha_composite(lines)
    return img


def _hk_shade(img):
    """Light at the top (for the handle), heavy from the middle down (for the text)."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for y in range(H):
        t = y / (H - 1)
        if t < 0.14:
            a = 110 * (1 - t / 0.14)
        elif t < 0.30:
            a = 0
        else:
            a = 238 * min(1.0, ((t - 0.30) / 0.42) ** 1.2)
        d.line([(0, y), (W, y)], fill=(4, 6, 12, int(a)))
    return Image.alpha_composite(img, ov)


def layout_hook(post, brand, out, seed):
    cool, hot = tuple(brand["secondary"]), tuple(brand["accent"])
    photo = None
    if post.get("photo"):
        photo = Path(__file__).resolve().parent.parent / "photos" / post["photo"]
        if not photo.exists():
            raise FileNotFoundError(f"photo not found: {photo}")
    img = _hk_shade(_hk_background(seed, cool, hot, photo))
    d = ImageDraw.Draw(img)

    # top bar: handle left, kicker right
    d.text((HK_M, 84), brand.get("handle") or brand["display_name"], font=font(FONT_BOLD, 34), fill=WHITE)
    ftag, tag = font(FONT_BOLD, 22), brand.get("kicker", "").upper()
    tagw = sum(d.textlength(c, font=ftag) + 3 for c in tag)
    _hk_spaced(d, (W - HK_M - tagw, 92), tag, ftag, HK_SOFT + (255,), 3)

    # measure the text block from the bottom up
    f_sub, f_lab, f_foot, f_item0 = font(FONT_MED, 40), font(FONT_BOLD, 31), font(FONT_MED, 27), 44
    foot_y = H - 104
    sub = post.get("sub") or ""
    sub_lines = []
    if sub:
        sub_lines = [" ".join(w for w, _ in ln)
                     for ln in _hk_wrap(d, [(w, False) for w in sub.split()], f_sub, W - 2 * HK_M)]
    sub_h = len(sub_lines) * 56
    items = post.get("items") or []
    row_h = 92
    items_h = len(items) * row_h + (14 if items else 0)
    headline = post.get("headline") or post["hook"]
    size = None
    for s in (92, 84, 76, 70, 64, 58):
        fh = font(FONT_BOLD, s)
        lines = _hk_wrap(d, _hk_runs(headline), fh, W - 2 * HK_M)
        hh = len(lines) * int(s * 1.13)
        total = 44 + 26 + hh + (30 + items_h if items else 0) + (30 + sub_h if sub_lines else 0)
        top_y = foot_y - 56 - total
        if top_y >= HK_TOP and len(lines) <= 6:
            size = s
            break
    if size is None:
        raise LayoutOverflow(f"hook text does not fit: {headline[:50]}")
    y = top_y

    _hk_spaced(d, (HK_M, y), (post.get("label") or "").upper(), f_lab, cool + (255,), 4)
    y += 44 + 26
    sp = d.textlength(" ", font=fh)
    for ln in lines:
        x = HK_M
        for word, hl in ln:
            d.text((x, y), word, font=fh, fill=cool + (255,) if hl else WHITE)
            x += d.textlength(word, font=fh) + sp
        y += int(size * 1.13)

    if items:
        y += 30
        marks = post.get("marks")
        fm = font(FONT_BOLD, 36)
        for i, t in enumerate(items):
            cy = y + row_h // 2
            m = marks[i] if marks else str(i + 1)
            solid = (not marks) or m in "+="
            d.ellipse((HK_M, cy - 29, HK_M + 58, cy + 29), fill=cool + (255,) if solid else None,
                      outline=cool + (255,), width=3)
            d.text((HK_M + 29 - d.textlength(m, font=fm) / 2, cy - 25), m, font=fm,
                   fill=INK if solid else cool + (255,))
            room = W - HK_M - (HK_M + 86)
            for fs in (44, 41, 38, 35, 32):
                fi = font(FONT_BOLD, fs)
                if d.textlength(t, font=fi) <= room:
                    break
            else:
                raise LayoutOverflow(f"hook list item too long: {t[:40]}")
            d.text((HK_M + 86, cy - fi.size * 0.64), t, font=fi,
                   fill=cool + (255,) if (marks and m == "=") else WHITE)
            y += row_h
        y += 14
    if sub_lines:
        y += 30
        for line in sub_lines:
            d.text((HK_M, y), line, font=f_sub, fill=HK_SOFT + (255,))
            y += 56

    if post.get("source_line"):
        d.text((HK_M, foot_y), post["source_line"], font=f_foot, fill=HK_SOFT + (255,))
    fb, mark = font(FONT_BOLD, 30), brand["display_name"].upper()
    bw = sum(d.textlength(c, font=fb) + 2 for c in mark)
    _hk_spaced(d, (W - HK_M - bw, foot_y - 2), mark, fb, WHITE, 2)

    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out_path, "JPEG", quality=92, optimize=True)
    return out_path


LAYOUTS = {"big_number": layout_big_number, "before_after": layout_before_after, "story": layout_story,
           "steps": layout_steps, "checklist": layout_checklist, "hook": layout_hook}
NO_PROMO = {"hook"}   # layouts that draw their own footer and need no promo_lead / promo_url


def render_post(post, brand, out_path, seed=0, strict=False, log=print):
    """Render with the post's layout; fall back to the classic image if anything goes wrong."""
    layout = post.get("layout")
    if layout in LAYOUTS and (layout in NO_PROMO or ("promo_lead" in brand and "promo_url" in brand)):
        try:
            return LAYOUTS[layout](post, brand, out_path, seed)
        except Exception as e:  # noqa: BLE001 - any failure must still produce an image
            if strict:
                raise
            log(f"layout '{layout}' failed for '{post.get('id')}' ({e}); using classic style")
    return render_classic(post["hook"], post["lesson"], brand, out_path, seed=seed)
