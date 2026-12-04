# Ecomchains auto-poster (Facebook + Instagram, runs free on GitHub)

Posts the next entry from `profiles/<page>/posts.json` to a Facebook Page and its linked
Instagram account 3 times a day (09:00, 15:00, 21:00 Pakistan time). It renders a branded image
(hook + lesson card), uses the full `caption` as the post text, and remembers where it is in
`state.json`. With 5 posts it loops, so add more posts as you can.

## One-time setup

1. **Facebook app.** developers.facebook.com/apps, Create App, use case "Other", type "Business".
   In App settings, Basic, note the App ID and App Secret.
2. **Short-lived token.** developers.facebook.com/tools/explorer, pick your app, choose User Token,
   add permissions `pages_show_list`, `pages_manage_posts`, `pages_read_engagement`,
   `instagram_basic`, `instagram_content_publish` (add `business_management` if your Page does not
   show up later), click Generate Access Token, and tick your Page and its Instagram account.
3. **Get Page credentials (on your own PC, Python 3.10+).**
   `python tools/get_token.py` and paste the App ID, App Secret and token when asked (hidden).
   Type `ecomchains` as the profile name for the Ecomchains page. It writes `secrets.json`.
4. **GitHub.** Create a private repository, upload this folder to it. Go to Settings, Secrets and
   variables, Actions, New repository secret. Name it `PROFILES_SECRETS` and paste the whole
   contents of `secrets.json`. Then delete `secrets.json` from your PC.
5. **Test.** Actions tab, "post" workflow, Run workflow, leave "Render images only" ticked. Open the
   run and download the `rendered-images` artifact to check the picture.
6. **Go live.** Run the workflow once more with "Render images only" unticked. Check Facebook and
   Instagram. After that the schedule runs by itself.

## Adding posts

Add entries to `profiles/ecomchains/posts.json` (keep `id` unique). Set `"approved": false` to
pause one without deleting it. Check every fact before you add it: the poster does not.
An optional `image_path` can point to a JPEG or PNG inside the repository; when present, that exact
image is published instead of a generated text card. Keep the file path within the repository.

## Adding another page

1. Copy `profiles/ecomchains` to `profiles/<new-name>` and edit its `profile.json` (name, colours,
   footer) and `posts.json`. Reset `state.json` to the empty version.
2. Run `python tools/get_token.py` again, give the new page the same `<new-name>`, and merge its entry
   into the `PROFILES_SECRETS` secret (it is one JSON object with one key per page).
Urdu pages need a different renderer (right-to-left Nastaliq text); that comes in the next step.

## Notes

- Instagram needs a public image URL, so the poster uploads to Facebook first and reuses that URL.
- If Facebook succeeds but Instagram fails, the run is marked failed, but the post is not repeated
  on Facebook. If Facebook fails, the next run retries the same post.
- Page tokens do not expire unless you change your Facebook password or remove the app.
- Fonts: Poppins (SIL Open Font License).
- Tests: `pip install pytest` then `python -m pytest`.
