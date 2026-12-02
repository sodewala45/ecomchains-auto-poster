"""Data-card layouts. Temporary minimal version while full polish is applied."""
from pathlib import Path
from render import render as render_classic

def render_post(post, brand, out_path, seed=0, strict=False, log=print):
    """Fall back to classic render for now."""
    return render_classic(post.get("hook", ""), post.get("lesson", post.get("takeaway", "")), brand, out_path, seed=seed)
