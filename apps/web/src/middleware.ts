import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

const PROTECTED = ["/dashboard", "/imports", "/inbox", "/rules", "/ledger", "/graphs", "/payments", "/pro-mei", "/statements", "/support", "/settings"];

export function middleware(request: NextRequest) {
  const token = request.cookies.get("fin_web_token")?.value;
  const isProtected = PROTECTED.some((route) => request.nextUrl.pathname.startsWith(route));

  if (isProtected && !token) {
    return NextResponse.redirect(new URL("/login", request.url));
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/imports/:path*",
    "/inbox/:path*",
    "/rules/:path*",
    "/ledger/:path*",
    "/graphs/:path*",
    "/payments/:path*",
    "/pro-mei/:path*",
    "/statements/:path*",
    "/support/:path*",
    "/settings/:path*",
  ],
};
