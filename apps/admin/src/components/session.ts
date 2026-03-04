"use client";

const TOKEN_KEY = "fin_admin_token";

export function saveToken(token: string) {
  localStorage.setItem(TOKEN_KEY, token);
  document.cookie = `fin_admin_token=${token}; path=/; SameSite=Lax`;
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
  document.cookie = "fin_admin_token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT";
}
