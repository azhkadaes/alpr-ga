import "./lib/error-capture";

import { consumeLastCapturedError } from "./lib/error-capture";
import { renderErrorPage } from "./lib/error-page";

type ServerEntry = {
  fetch: (request: Request, env: unknown, ctx: unknown) => Promise<Response> | Response;
};

let serverEntryPromise: Promise<ServerEntry> | undefined;

async function getServerEntry(): Promise<ServerEntry> {
  if (!serverEntryPromise) {
    serverEntryPromise = import("@tanstack/react-start/server-entry").then(
      (m) => (m.default ?? m) as ServerEntry,
    );
  }
  return serverEntryPromise;
}

// h3 swallows in-handler throws into a normal 500 Response with body
// {"unhandled":true,"message":"HTTPError"} — try/catch alone never fires for those.
async function normalizeCatastrophicSsrResponse(response: Response): Promise<Response> {
  if (response.status < 500) return response;
  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.includes("application/json")) return response;

  const body = await response.clone().text();
  if (!isH3SwallowedErrorBody(body)) return response;

  console.error(consumeLastCapturedError() ?? new Error(`h3 swallowed SSR error: ${body}`));
  return new Response(renderErrorPage(), {
    status: 500,
    headers: { "content-type": "text/html; charset=utf-8" },
  });
}

function isH3SwallowedErrorBody(body: string): boolean {
  try {
    const payload = JSON.parse(body) as { unhandled?: unknown; message?: unknown };
    return payload.unhandled === true && payload.message === "HTTPError";
  } catch {
    return false;
  }
}

export default {
  async fetch(request: Request, env: unknown, ctx: unknown) {
    const incoming = new URL(request.url);
    const proxyTarget =
      typeof process !== "undefined" ? process.env["API_PROXY_TARGET"] : undefined;
    if (proxyTarget && incoming.pathname.startsWith("/api/")) {
      const upstream = new URL(proxyTarget);
      upstream.pathname = incoming.pathname;
      upstream.search = incoming.search;
      const headers = new Headers(request.headers);
      for (const header of ["host", "connection", "keep-alive", "transfer-encoding", "upgrade"])
        headers.delete(header);
      try {
        const init: RequestInit & { duplex: "half" } = {
          method: request.method,
          headers,
          redirect: "manual",
          duplex: "half",
          signal: AbortSignal.any([request.signal, AbortSignal.timeout(10_000)]),
        };
        if (request.method !== "GET" && request.method !== "HEAD") init.body = request.body;
        return await fetch(upstream, init);
      } catch {
        return Response.json(
          {
            error: {
              code: "NETWORK_ERROR",
              message: "Server API belum dapat dihubungi",
              field: null,
            },
          },
          { status: 503 },
        );
      }
    }
    try {
      const handler = await getServerEntry();
      const response = await handler.fetch(request, env, ctx);
      return await normalizeCatastrophicSsrResponse(response);
    } catch (error) {
      console.error(error);
      return new Response(renderErrorPage(), {
        status: 500,
        headers: { "content-type": "text/html; charset=utf-8" },
      });
    }
  },
};
