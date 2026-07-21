"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { authFetch } from "@/lib/api";
import { createClient } from "@/lib/supabase/client";

export function AuthGate({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [ready, setReady] = useState(pathname === "/login" || pathname === "/unauthorized");
  const [error, setError] = useState("");

  useEffect(() => {
    if (pathname === "/login" || pathname === "/unauthorized" || pathname.startsWith("/auth/")) {
      setReady(true);
      setError("");
      return;
    }
    let active = true;
    setReady(false);
    setError("");
    authFetch("/auth/me")
      .then(async (response) => {
        if (!active) return;
        if (response.ok) {
          setReady(true);
          return;
        }
        if (response.status === 401) {
          await createClient().auth.signOut();
          window.location.replace("/login?error=session");
          return;
        }
        if (response.status === 403) {
          router.replace("/unauthorized");
          return;
        }
        const body = await response.json().catch(() => ({}));
        setError(body.detail ?? `로그인 확인에 실패했습니다. (API ${response.status})`);
      })
      .catch(() => {
        if (active) setError("API 서버에 연결할 수 없습니다. 잠시 후 새로고침해주세요.");
      });
    return () => {
      active = false;
    };
  }, [pathname, router]);

  if (error) return <div className="p-6 text-sm text-red-500">{error}</div>;
  if (!ready) return <div className="p-6 text-sm text-[var(--muted)]">로그인 정보를 확인하고 있습니다…</div>;
  return <>{children}</>;
}
