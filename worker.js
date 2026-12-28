const FORMATS = {
  woff2: "font/woff2",
  otf: "font/otf",
  ttf: "font/ttf",
};

const CORS_ORIGIN = "https://sig.devc.in";

function jsonResponse(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      "Access-Control-Allow-Origin": CORS_ORIGIN,
      "X-Content-Type-Options": "nosniff",
    },
  });
}

async function recordDownload(env, format) {
  try {
    await env.DB.prepare(
      "UPDATE downloads SET count = count + 1, updated_at = datetime('now') WHERE format = ?"
    )
      .bind(format)
      .run();
  } catch (err) {
    console.error(
      JSON.stringify({
        event: "download_count_error",
        format,
        message: err instanceof Error ? err.message : String(err),
      })
    );
  }
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    // Public read-only download totals
    if (url.pathname === "/api/downloads") {
      if (request.method === "OPTIONS") {
        return new Response(null, {
          status: 204,
          headers: {
            "Access-Control-Allow-Origin": CORS_ORIGIN,
            "Access-Control-Allow-Methods": "GET, OPTIONS",
          },
        });
      }
      if (request.method !== "GET") {
        return jsonResponse({ error: "Method not allowed" }, 405);
      }
      try {
        const { results } = await env.DB.prepare(
          "SELECT format, count FROM downloads"
        ).all();
        const counts = { total: 0, woff2: 0, otf: 0, ttf: 0 };
        for (const row of results || []) {
          if (row.format in FORMATS) {
            const n = Number(row.count) || 0;
            counts[row.format] = n;
            counts.total += n;
          }
        }
        return jsonResponse(counts);
      } catch (err) {
        console.error(
          JSON.stringify({
            event: "download_stats_error",
            message: err instanceof Error ? err.message : String(err),
          })
        );
        return jsonResponse({ error: "Unable to load download counts" }, 500);
      }
    }

    // Tracked font download route (keeps page-load /fonts/* renders uncounted)
    const match = url.pathname.match(/^\/download\/Sig-Regular\.(woff2|otf|ttf)$/);
    if (match) {
      if (request.method !== "GET" && request.method !== "HEAD") {
        return new Response("Method not allowed", { status: 405 });
      }
      const format = match[1];
      const assetUrl = new URL(`/fonts/Sig-Regular.${format}`, url.origin);
      const assetRes = await env.ASSETS.fetch(new Request(assetUrl, { method: request.method }));
      if (!assetRes.ok) {
        return new Response("Not found", { status: assetRes.status });
      }

      if (request.method === "GET") {
        const purpose = (request.headers.get("Purpose") || request.headers.get("Sec-Purpose") || "").toLowerCase();
        const isPrefetch = purpose.includes("prefetch");
        if (!isPrefetch) {
          ctx.waitUntil(recordDownload(env, format));
        }
      }

      const headers = new Headers(assetRes.headers);
      headers.set("Content-Type", FORMATS[format]);
      headers.set("Content-Disposition", `attachment; filename="Sig-Regular.${format}"`);
      headers.set("Cache-Control", "no-store");
      headers.set("X-Content-Type-Options", "nosniff");
      return new Response(assetRes.body, { status: 200, headers });
    }

    return env.ASSETS.fetch(request);
  },
};
