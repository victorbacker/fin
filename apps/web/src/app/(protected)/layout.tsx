"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { api } from "../../components/api";
import { getToken, clearToken } from "../../components/session";
import { ClientShell } from "../../components/client-shell";

export default function ProtectedLayout({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [loadingUser, setLoadingUser] = useState(true);
  const [userName, setUserName] = useState("");
  const [userEmail, setUserEmail] = useState("");

  useEffect(() => {
    const token = getToken();
    if (!token) {
      router.push("/login");
      return;
    }

    api
      .me({ token })
      .then((payload) => {
        setUserName(payload.user.full_name);
        setUserEmail(payload.user.email);
      })
      .catch(() => {
        clearToken();
        router.push("/login");
      })
      .finally(() => {
        setLoadingUser(false);
      });
  }, [router]);

  return (
    <ClientShell userName={userName} userEmail={userEmail} loadingUser={loadingUser}>
      {children}
    </ClientShell>
  );
}
