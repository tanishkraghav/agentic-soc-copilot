import { NextRequest, NextResponse } from "next/server";

export async function forwardRequest(
  req: NextRequest,
  upstreamBase: string,
  pathSegments: string[],
): Promise<NextResponse> {
  const joinedPath = pathSegments.join("/");
  const targetUrl = new URL(`${upstreamBase.replace(/\/$/, "")}/${joinedPath}`);
  targetUrl.search = req.nextUrl.search;

  const headers = new Headers();
  const contentType = req.headers.get("content-type");
  if (contentType) {
    headers.set("content-type", contentType);
  }

  const init: RequestInit = {
    method: req.method,
    headers,
    cache: "no-store",
  };

  if (req.method !== "GET" && req.method !== "HEAD") {
    const body = await req.text();
    if (body) {
      init.body = body;
    }
  }

  try {
    const upstreamRes = await fetch(targetUrl.toString(), init);
    if (upstreamRes.status === 204) {
      return new NextResponse(null, { status: 204 });
    }
    const text = await upstreamRes.text();
    return new NextResponse(text, {
      status: upstreamRes.status,
      headers: {
        "content-type": upstreamRes.headers.get("content-type") || "application/json",
      },
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : "Upstream service unreachable";
    return NextResponse.json({ detail: message }, { status: 502 });
  }
}
