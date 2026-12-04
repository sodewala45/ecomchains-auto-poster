import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "poster"))
import run  # noqa: E402
from render import render  # noqa: E402

TZ = ZoneInfo("Asia/Karachi")
NOW = datetime(2026, 11, 8, 15, 0, tzinfo=TZ)
BRAND = json.loads((Path(run.PROFILES) / "ecomchains" / "profile.json").read_text())


def test_pick_next_wraps_and_skips_unapproved():
    posts = [{"id": "a"}, {"id": "b", "approved": False}, {"id": "c"}]
    assert run.pick_next(posts, None)["id"] == "a"
    assert run.pick_next(posts, "a")["id"] == "c"
    assert run.pick_next(posts, "c")["id"] == "a"
    assert run.pick_next([{"id": "x", "approved": False}], None) is None


def test_decide_cap_gap_and_new_day():
    prof = {"posts_per_day": 3, "min_gap_minutes": 60}
    today = NOW.date().isoformat()
    assert run.decide({}, prof, NOW)[0]
    assert not run.decide({"last_date": today, "posted_today": 3}, prof, NOW)[0]
    recent = (NOW - timedelta(minutes=20)).isoformat()
    assert not run.decide({"last_date": today, "posted_today": 1, "last_time": recent}, prof, NOW)[0]
    assert run.decide({"last_date": "2026-11-07", "posted_today": 3}, prof, NOW)[0]
    assert run.decide({"last_date": today, "posted_today": 3}, prof, NOW, force=True)[0]


def test_render_size_and_long_text(tmp_path):
    p = render("A very long hook " * 8, "A very long lesson sentence " * 12, BRAND, tmp_path / "x.jpg")
    assert Image.open(p).size == (1080, 1350)


@pytest.fixture
def profile_dir(tmp_path, monkeypatch):
    pdir = tmp_path / "ecomchains"
    pdir.mkdir()
    for f in ("profile.json", "posts.json"):
        (pdir / f).write_text((Path(run.PROFILES) / "ecomchains" / f).read_text())
    (pdir / "posts.json").write_text(json.dumps([{
        "id": "airbnb-cereal", "hook": "Test hook", "lesson": "Test lesson",
        "caption": "Test caption", "approved": True,
    }]), encoding="utf-8")
    monkeypatch.setattr(run, "OUT", tmp_path / "out")
    return pdir


CREDS = {"ecomchains": {"page_id": "1", "page_token": "t", "ig_user_id": "9"}}


def _state(pdir):
    return json.loads((pdir / "state.json").read_text())


def test_success_advances_state(profile_dir, monkeypatch):
    monkeypatch.setattr(run.graph, "upload_photo", lambda *a: {"id": "p1", "post_id": "1_p1"})
    monkeypatch.setattr(run.graph, "photo_public_url", lambda *a: "https://img")
    monkeypatch.setattr(run.graph, "publish_instagram", lambda *a: "ig1")
    assert run.process_profile(profile_dir, CREDS, NOW)
    assert _state(profile_dir)["last_id"] == "airbnb-cereal"
    assert _state(profile_dir)["posted_today"] == 1


def test_facebook_failure_does_not_advance(profile_dir, monkeypatch):
    def boom(*a):
        raise run.graph.GraphError("nope")
    monkeypatch.setattr(run.graph, "upload_photo", boom)
    assert not run.process_profile(profile_dir, CREDS, NOW)
    assert not (profile_dir / "state.json").exists()


def test_instagram_failure_still_advances_but_reports_failure(profile_dir, monkeypatch):
    monkeypatch.setattr(run.graph, "upload_photo", lambda *a: {"id": "p1"})
    monkeypatch.setattr(run.graph, "photo_public_url", lambda *a: "https://img")

    def boom(*a):
        raise run.graph.GraphError("ig down")
    monkeypatch.setattr(run.graph, "publish_instagram", boom)
    assert not run.process_profile(profile_dir, CREDS, NOW)
    assert _state(profile_dir)["last_id"] == "airbnb-cereal"


def test_dry_run_writes_no_state_and_needs_no_credentials(profile_dir):
    assert run.process_profile(profile_dir, {}, NOW, dry_run=True)
    assert not (profile_dir / "state.json").exists()


def test_explicit_image_path_is_used_and_copied_to_artifact(profile_dir, monkeypatch, tmp_path):
    root = tmp_path / "repo"
    source = root / "profiles" / "ecomchains" / "assets" / "preview.png"
    source.parent.mkdir(parents=True)
    source.write_bytes(b"preview-png")
    monkeypatch.setattr(run, "ROOT", root)
    monkeypatch.setattr(run, "OUT", root / "out")
    post = {
        "id": "explicit-image",
        "hook": "A hook",
        "lesson": "A lesson",
        "caption": "A caption",
        "approved": True,
        "image_path": "profiles/ecomchains/assets/preview.png",
    }
    (profile_dir / "posts.json").write_text(json.dumps([post]), encoding="utf-8")
    uploaded = []
    monkeypatch.setattr(
        run.graph,
        "upload_photo",
        lambda page_id, token, image, caption: uploaded.append((image.read_bytes(), image.suffix)) or {"id": "p1"},
    )
    creds = {"ecomchains": {"page_id": "1", "page_token": "t"}}

    assert run.process_profile(profile_dir, creds, NOW)
    assert uploaded == [(b"preview-png", ".png")]
    artifact = root / "out" / "ecomchains_2026-11-08_explicit-image.png"
    assert artifact.read_bytes() == b"preview-png"


def test_missing_credentials_fails_cleanly(profile_dir):
    assert not run.process_profile(profile_dir, {}, NOW)
