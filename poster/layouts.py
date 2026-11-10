"""Data-card layouts: before_after, big_number, story, steps, checklist.

A post picks one with "layout". Posts without a layout, or whose layout fails, use the classic
render() in render.py, so nothing breaks. Brand colours come from profile.json:
  accent    = the "hot" colour (highlight card), secondary = the "cool" colour (numbers, accents)
  promo_lead / promo_url = the call-to-action card at the bottom
"""
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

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


LAYOUTS = {"big_number": layout_big_number, "before_after": layout_before_after, "story": layout_story,
           "steps": layout_steps, "checklist": layout_checklist}


def render_post(post, brand, out_path, seed=0, strict=False, log=print):
    """Render with the post's layout; fall back to the classic image if anything goes wrong."""
    layout = post.get("layout")
    if layout in LAYOUTS and "promo_lead" in brand and "promo_url" in brand:
        try:
            return LAYOUTS[layout](post, brand, out_path, seed)
        except Exception as e:  # noqa: BLE001 - any failure must still produce an image
            if strict:
                raise
            log(f"layout '{layout}' failed for '{post.get('id')}' ({e}); using classic style")
    return render_classic(post["hook"], post["lesson"], brand, out_path, seed=seed)
