import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

export function middleware(request: NextRequest) {
  const token = request.cookies.get("fin_admin_token")?.value;
  if (!token) {
    return NextResponse.redirect(new URL("/login", request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/overview/:path*", "/imports/:path*", "/billing/:path*", "/users/:path*", "/support/:path*", "/audit/:path*"],
};
