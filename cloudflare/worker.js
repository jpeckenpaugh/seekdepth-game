/**
 * SeekDepth edge bridge.
 *
 * Routes:
 *   seek-depth.net/*
 *   www.seek-depth.net/*
 * Origin: https://sd.livive.net
 *
 * www.seek-depth.net permanently redirects to the apex domain with path and
 * query string preserved.
 *
 * The game continues to deploy from GitHub Pages to sd.livive.net. This Worker
 * makes seek-depth.net the public address while leaving the GitHub setup alone.
 *
 * Do not add a Cloudflare redirect rule on sd.livive.net while this proxy is
 * active. The small client-side redirect in web/index.html is intentional: it
 * runs only in a real browser, not when this Worker fetches the upstream HTML.
 */
export default {
  async fetch(request) {
    const incoming = new URL(request.url);
    if (incoming.hostname === "www.seek-depth.net") {
      incoming.protocol = "https:";
      incoming.hostname = "seek-depth.net";
      incoming.port = "";
      return Response.redirect(incoming.toString(), 301);
    }

    const upstream = new URL(request.url);
    upstream.protocol = "https:";
    upstream.hostname = "sd.livive.net";
    upstream.port = "";

    const init = {
      method: request.method,
      headers: request.headers,
      redirect: "manual",
    };
    if (request.method !== "GET" && request.method !== "HEAD") {
      init.body = request.body;
    }

    let response;
    try {
      response = await fetch(upstream.toString(), init);
    } catch (error) {
      return new Response("SeekDepth upstream unavailable", {
        status: 502,
        headers: { "content-type": "text/plain; charset=utf-8" },
      });
    }

    const headers = new Headers(response.headers);
    const location = headers.get("Location");
    if (location) {
      try {
        const rewritten = new URL(location, "https://seek-depth.net/");
        if (rewritten.hostname === "sd.livive.net") {
          rewritten.protocol = "https:";
          rewritten.hostname = "seek-depth.net";
          rewritten.port = "";
          headers.set("Location", rewritten.toString());
        }
      } catch (error) {
        // Leave malformed upstream Location headers untouched.
      }
    }

    return new Response(response.body, {
      status: response.status,
      statusText: response.statusText,
      headers,
    });
  },
};
