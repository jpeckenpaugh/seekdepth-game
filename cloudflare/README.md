# Cloudflare edge bridge

`worker.js` makes `https://seek-depth.net/` the public address for the game while
GitHub Pages remains the origin at `https://sd.livive.net/`.

## Setup

1. Create a Worker in Cloudflare and paste `worker.js`.
2. Add routes for:
   - `seek-depth.net/*`
   - `www.seek-depth.net/*`
3. Make sure both `seek-depth.net` and `www.seek-depth.net` DNS records are proxied
   through Cloudflare (orange cloud).
4. Do **not** add a Cloudflare redirect rule from `sd.livive.net` to `seek-depth.net`.
   The Worker fetches from `sd.livive.net`; a server-side redirect there would loop.

## Deploy order

1. Attach the Worker and verify `https://seek-depth.net/` serves the game through the proxy.
2. Then push the game changes that add the INDEX avatar and the small client-side
   `sd.livive.net` → `seek-depth.net` redirect.
3. Verify:
   - `https://seek-depth.net/` serves the game and INDEX.
   - `https://www.seek-depth.net/path?query=1` permanently redirects to
     `https://seek-depth.net/path?query=1`.
   - `https://sd.livive.net/` redirects to `seek-depth.net`.
   - `https://seek-depth.net/assets/...` loads through the Worker.

The client-side redirect is intentionally JavaScript-only. The Worker fetches the
HTML but does not execute it, so only real browsers on `sd.livive.net` redirect.
