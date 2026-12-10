import { NextRequest } from "next/server";

import { forwardRequest } from "@/lib/proxy";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

const AGENT_UPSTREAM =
  process.env.AGENT_API_URL ||
  process.env.NEXT_PUBLIC_AGENT_API_URL ||
  "http://127.0.0.1:8000";

type RouteContext = { params: Promise<{ path: string[] }> };

async function handler(req: NextRequest, context: RouteContext) {
  const { path } = await context.params;
  return forwardRequest(req, AGENT_UPSTREAM, path);
}

export const GET = handler;
export const POST = handler;
export const PUT = handler;
export const DELETE = handler;
