"""Thin wrapper around the Facebook Graph API (Facebook Page photo + Instagram publish)."""
import json
import mimetypes
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

GRAPH = "https://graph.facebook.com/v21.0"
IG_CAPTION_LIMIT = 2200


class GraphError(RuntimeError):
    pass


def _send(req, timeout):
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        # The body explains the failure; the URL (which may hold a token) is never included.
        raise GraphError(f"Graph API error {e.code}: {e.read().decode(errors='replace')}") from None
    except urllib.error.URLError as e:
        raise GraphError(f"Network error: {e.reason}") from None


def get(path, **params):
    return _send(urllib.request.Request(f"{GRAPH}/{path}?{urllib.parse.urlencode(params)}"), 30)


def post_form(path, **fields):
    data = urllib.parse.urlencode(fields).encode()
    return _send(urllib.request.Request(f"{GRAPH}/{path}", data=data, method="POST"), 60)


def upload_photo(page_id, token, image: Path, caption):
    """Publish a photo to a Facebook Page. Returns {'id': photo_id, 'post_id': ...}."""
    boundary = f"----poster{uuid.uuid4().hex}"
    parts = []
    for name, value in (("message", caption), ("access_token", token), ("published", "true")):
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    ctype = mimetypes.guess_type(str(image))[0] or "image/jpeg"
    parts.append(
        f'--{boundary}\r\nContent-Disposition: form-data; name="source"; filename="{image.name}"\r\n'
        f"Content-Type: {ctype}\r\n\r\n".encode() + image.read_bytes() + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    body = b"".join(parts)
    req = urllib.request.Request(
        f"{GRAPH}/{page_id}/photos",
        data=body,
        method="POST",
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}", "Content-Length": str(len(body))},
    )
    return _send(req, 120)


def photo_public_url(photo_id, token):
    """Public image URL of a photo already on Facebook (Instagram needs a URL, not a file)."""
    info = get(photo_id, fields="images", access_token=token)
    images = info.get("images") or []
    if not images:
        raise GraphError("Facebook returned no image URL for the uploaded photo")
    return images[0]["source"]


def publish_instagram(ig_user_id, token, image_url, caption, poll_seconds=3, max_polls=10):
    """Two-step Instagram publish: create a media container, wait until ready, then publish it."""
    container = post_form(
        f"{ig_user_id}/media", image_url=image_url, caption=caption[:IG_CAPTION_LIMIT], access_token=token
    )["id"]
    for _ in range(max_polls):
        status = get(container, fields="status_code", access_token=token).get("status_code")
        if status == "FINISHED":
            break
        if status in ("ERROR", "EXPIRED"):
            raise GraphError(f"Instagram container failed with status {status}")
        time.sleep(poll_seconds)
    else:
        raise GraphError("Instagram container was not ready in time")
    return post_form(f"{ig_user_id}/media_publish", creation_id=container, access_token=token)["id"]
