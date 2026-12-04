#!/usr/bin/env python3
"""Publish the next post for every page in profiles/ (Facebook Page + linked Instagram).

Usage:
  python poster/run.py              publish the next post for each profile
  python poster/run.py --dry-run    render images and print what would be posted, publish nothing
  python poster/run.py --force      ignore the daily cap and minimum gap
  python poster/run.py --only NAME  run just one profile

Modes (profile.json "mode"): "queue" (default) moves each published post from posts.json to
posted.json so nothing repeats; "loop" keeps posts and cycles through them forever.

Credentials come from the PROFILES_SECRETS environment variable (a GitHub secret):
  {"ecomchains": {"page_id": "...", "page_token": "...", "ig_user_id": "..."}}
"""
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import graph  # noqa: E402
from layouts import render_post  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PROFILES = ROOT / "profiles"
OUT = ROOT / "out"
TZ = ZoneInfo("Asia/Karachi")
EMPTY_STATE = {"last_id": None, "last_date": None, "posted_today": 0, "last_time": None,
               "blocked_streak": 0}
# Facebook error codes meaning "this specific post is spam / a duplicate". Retrying the same
# post only makes it worse, so the post is switched off (approved=false) and the queue moves on.
CONTENT_BLOCK_CODES = {368, 506}
# If this many posts in a row are blocked, the Page itself may be restricted: stop posting.
MAX_BLOCKED_IN_ROW = 2
# Warn when this many approved posts (or fewer) are left. Override with "low_queue_warning" in profile.json.
LOW_QUEUE_DEFAULT = 5


def error_code(e):
    """Facebook error code inside a GraphError message, or None."""
    m = re.search(r'"code"\s*:\s*(\d+)', str(e))
    return int(m.group(1)) if m else None


def log(msg):
    print(f"{datetime.now(TZ):%Y-%m-%d %H:%M:%S}  {msg}", flush=True)


def warn(msg):
    """Log a warning and show it as a yellow banner on the GitHub run page. The run stays green."""
    log(msg)
    print(f"::warning::{msg}", flush=True)


def load_json(path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def archive_post(pdir, posts, post, now, fb):
    """Queue mode: move a published post from posts.json to posted.json so it never repeats."""
    write_json(pdir / "posts.json", [p for p in posts if p["id"] != post["id"]])
    posted = load_json(pdir / "posted.json", []) or []
    posted.append({**post, "posted_at": now.isoformat(timespec="seconds"),
                   "facebook_id": fb.get("post_id") or fb.get("id")})
    write_json(pdir / "posted.json", posted)


def pick_next(posts, last_id):
    """Next approved post after last_id, wrapping around. Returns None if nothing is approved."""
    approved = [p for p in posts if p.get("approved", True)]
    if not approved:
        return None
    ids = [p["id"] for p in approved]
    if last_id in ids:
        return approved[(ids.index(last_id) + 1) % len(approved)]
    return approved[0]


def decide(state, profile, now, force=False):
    """Return (ok, reason). Guards against double runs and over-posting."""
    if force:
        return True, "forced"
    today = now.date().isoformat()
    posted_today = state.get("posted_today", 0) if state.get("last_date") == today else 0
    cap = profile.get("posts_per_day", 3)
    if posted_today >= cap:
        return False, f"daily cap reached ({cap})"
    if state.get("last_time"):
        gap = (now - datetime.fromisoformat(state["last_time"])).total_seconds() / 60
        if gap < profile.get("min_gap_minutes", 60):
            return False, f"last post was {gap:.0f} min ago"
    return True, "ok"


def process_profile(pdir, secrets, now, dry_run=False, force=False):
    """Handle one profile. Returns True on success or skip, False on failure."""
    profile = load_json(pdir / "profile.json")
    raw_posts = load_json(pdir / "posts.json", [])
    # designs.json (optional) adds layout fields to posts by id, so posts.json itself never has to change
    designs = load_json(pdir / "designs.json", {}) or {}
    posts = [{**p, **designs.get(p["id"], {})} for p in raw_posts]
    state = {**EMPTY_STATE, **(load_json(pdir / "state.json", {}) or {})}
    name = profile["name"]
    if profile.get("paused"):
        log(f"[{name}] paused in profile.json, skipping")
        return True

    ok, reason = decide(state, profile, now, force or dry_run)
    if not ok:
        log(f"[{name}] skipped: {reason}")
        return True
    if not dry_run and state.get("blocked_streak", 0) >= MAX_BLOCKED_IN_ROW:
        log(f"[{name}] STOPPED: {MAX_BLOCKED_IN_ROW} posts in a row were blocked by Facebook. "
            "The Page may be restricted. Check Page Status in Meta Business Suite, "
            'then set "blocked_streak" to 0 in state.json to resume.')
        return False
    queue_mode = profile.get("mode", "queue") == "queue"
    left = sum(1 for p in posts if p.get("approved", True))
    if 0 < left <= profile.get("low_queue_warning", LOW_QUEUE_DEFAULT):
        warn(f"[{name}] LOW QUEUE: only {left} approved post(s) left. Add more stories soon.")
    post = pick_next(posts, None if queue_mode else state.get("last_id"))
    if post is None:
        warn(f"[{name}] QUEUE EMPTY: no approved posts left in posts.json, nothing posted. Add more stories.")
        return True

    today = now.date().isoformat()
    image_path = post.get("image_path")
    if image_path:
        root = ROOT.resolve()
        candidate = (root / image_path).resolve()
        if not candidate.is_relative_to(root):
            raise ValueError(f"[{name}] image_path must stay inside the repository")
        if candidate.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
            raise ValueError(f"[{name}] image_path must be a JPEG or PNG")
        if not candidate.is_file():
            raise FileNotFoundError(f"[{name}] image_path does not exist: {image_path}")
        OUT.mkdir(parents=True, exist_ok=True)
        image = OUT / f"{name}_{today}_{post['id']}{candidate.suffix.lower()}"
        image.write_bytes(candidate.read_bytes())
    else:
        image = render_post(post, profile, OUT / f"{name}_{today}_{post['id']}.jpg",
                            seed=sum(map(ord, post["id"])), log=lambda m: log(f"[{name}] {m}"))
    if dry_run:
        log(f"[{name}] DRY RUN, would post '{post['id']}' (image: {image.name})\n{post['caption']}\n")
        return True

    creds = (secrets or {}).get(name)
    if not creds or not creds.get("page_id") or not creds.get("page_token"):
        log(f"[{name}] FAILED: no credentials for this profile in PROFILES_SECRETS")
        return False

    try:
        fb = graph.upload_photo(creds["page_id"], creds["page_token"], image, post["caption"])
    except graph.GraphError as e:
        log(f"[{name}] Facebook FAILED for '{post['id']}': {e}")
        if error_code(e) in CONTENT_BLOCK_CODES:
            # A spam/duplicate block is about this post: switch it off so it cannot block the queue.
            for p in raw_posts:
                if p["id"] == post["id"]:
                    p["approved"] = False
                    p["blocked_reason"] = f"Facebook error {error_code(e)} on {now:%Y-%m-%d}"
            write_json(pdir / "posts.json", raw_posts)
            state["blocked_streak"] = state.get("blocked_streak", 0) + 1
            write_json(pdir / "state.json", state)
            log(f"[{name}] '{post['id']}' switched off (approved=false). The next run uses the next post.")
        return False  # other errors (for example an expired token) retry the same post
    photo_id = fb.get("id")
    log(f"[{name}] Facebook posted '{post['id']}' ({fb.get('post_id') or photo_id})")

    success = True
    if creds.get("ig_user_id"):
        try:
            url = graph.photo_public_url(photo_id, creds["page_token"])
            ig_id = graph.publish_instagram(creds["ig_user_id"], creds["page_token"], url, post["caption"])
            log(f"[{name}] Instagram posted '{post['id']}' ({ig_id})")
        except graph.GraphError as e:
            log(f"[{name}] Instagram FAILED for '{post['id']}': {e}")
            success = False
    # Facebook already went out, so advance state regardless; re-posting there would duplicate it.
    state.update(
        last_id=post["id"],
        last_date=today,
        posted_today=(state["posted_today"] if state["last_date"] == today else 0) + 1,
        last_time=now.isoformat(timespec="seconds"),
        blocked_streak=0,
    )
    write_json(pdir / "state.json", state)
    if queue_mode:
        archive_post(pdir, raw_posts, post, now, fb)
    return success


def main(argv):
    # Windows consoles default to a legacy encoding that cannot print emoji captions.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    dry_run, force = "--dry-run" in argv, "--force" in argv
    only = argv[argv.index("--only") + 1] if "--only" in argv else None
    secrets = json.loads(os.environ.get("PROFILES_SECRETS") or "{}")
    now = datetime.now(TZ)
    results = []
    for pdir in sorted(p for p in PROFILES.iterdir() if (p / "profile.json").exists()):
        if only and pdir.name != only:
            continue
        results.append(process_profile(pdir, secrets, now, dry_run, force))
    if not results:
        log("no profiles found")
        return 1
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
