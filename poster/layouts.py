"""Data-card layouts: before_after, big_number, story, steps, checklist, hook.

A post picks one with \"layout\". Posts without a layout, or whose layout fails, use the classic
render() in render.py, so nothing breaks. Brand colours come from profile.json:
  accent    = the \"hot\" colour (highlight card), secondary = the \"cool\" colour (numbers, accents)
  promo_lead / promo_url = the call-to-action card at the bottom

Optional person image: set \"person\": \"female\" or \"male\" (or a filename) on a post.
Looks for photos/people/{name}.jpg or .png. Circular crop + brand ring.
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
CTA_H = 200
CTA_TOP = H - 260
SOURCE_Y = CTA_TOP - 40
CONTENT_LIMIT = CTA_TOP - 52

ROOT = Path(__file__).resolve().parent.parent
PEOPLE_DIR = ROOT / "photos" / "people"


class LayoutOverflow(RuntimeError):
    pass
