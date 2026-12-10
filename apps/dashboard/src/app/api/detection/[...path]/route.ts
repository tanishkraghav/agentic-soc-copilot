import { NextRequest } from "next/server";

import { forwardRequest } from "@/lib/proxy";

export const dynamic = "force-dynamic";
export const maxDuration = 60;

const DETECTION_UPSTREAM =
  process.env.DETECTION_API_URL ||
  process.env.NEXT_PUBLIC_DETECTION_API_URL ||
  "http://127.0.0.1:8001";

type RouteContext = { params: Promise<{ path: string[] }> };

async function handler(req: NextRequest, context: RouteContext) {
  const { path } = await context.params;
  return forwardRequest(req, DETECTION_UPSTREAM, path);
}

export const GET = handler;
export const POST = handler;
export const PUT = handler;
export const DELETE = handler;
