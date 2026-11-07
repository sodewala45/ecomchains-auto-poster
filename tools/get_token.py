#!/usr/bin/env python3
"""One-time helper: turn a short-lived Facebook user token into never-expiring Page tokens.

Run it on your own computer:   python tools/get_token.py
It asks for your App ID, App Secret and a short-lived User token (typed hidden), lists your
Pages with their linked Instagram accounts, and writes secrets.json in this folder.
Copy the contents of secrets.json into the GitHub secret PROFILES_SECRETS, then delete the file.
Nothing is sent anywhere except graph.facebook.com.
"""
import json
import urllib.error
import urllib.parse
import urllib.request
from getpass import getpass
from pathlib import Path

GRAPH = "https://graph.facebook.com/v21.0"
OUT = Path(__file__).resolve().parent.parent / "secrets.json"


def get(path, **params):
    url = f"{GRAPH}/{path}?{urllib.parse.urlencode(params)}"
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Graph API error {e.code}: {e.read().decode(errors='replace')}")


def main():
    app_id = input("App ID: ").strip()
    app_secret = getpass("App Secret (hidden): ").strip()
    short_token = getpass("Short-lived User token from Graph API Explorer (hidden): ").strip()

    print("Exchanging for a long-lived user token...")
    long_user = get("oauth/access_token", grant_type="fb_exchange_token", client_id=app_id,
                    client_secret=app_secret, fb_exchange_token=short_token)["access_token"]

    print("Fetching your Pages...")
    pages = get("me/accounts", access_token=long_user, limit=100,
                fields="id,name,access_token,instagram_business_account{id,username}").get("data", [])
    if not pages:
        raise SystemExit("No Pages found. Check the token permissions listed in README.md.")

    result = {}
    for i, p in enumerate(pages, 1):
        ig = p.get("instagram_business_account") or {}
        print(f"\n{i}. {p['name']} (Page id {p['id']}) | Instagram: {ig.get('username', 'none linked')}")
        key = input("   Profile name for this page (must match a folder in profiles/; blank to skip): ").strip()
        if key:
            result[key] = {"page_id": p["id"], "page_token": p["access_token"], "ig_user_id": ig.get("id", "")}
            if not ig:
                print("   Warning: no Instagram account linked, so only Facebook will be posted.")

    if not result:
        raise SystemExit("Nothing selected.")
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"\nSaved {OUT.name} with {len(result)} page(s). Paste its contents into the GitHub secret "
          "PROFILES_SECRETS, then delete the file. Never commit it or share it.")


if __name__ == "__main__":
    main()
