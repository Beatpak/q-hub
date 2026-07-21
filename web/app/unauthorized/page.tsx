"use client";

import { createClient } from "@/lib/supabase/client";

export default function UnauthorizedPage() {
  async function signOut() {
    await createClient().auth.signOut();
    window.location.href = "/login";
  }

  return (
    <div className="flex min-h-[80vh] items-center justify-center">
      <div className="max-w-md rounded-xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center">
        <h1 className="text-xl font-semibold">접근 권한이 없습니다</h1>
        <p className="mt-3 text-sm text-[var(--muted)]">인프라 담당자에게 이 Google 이메일을 Q-hub 허용 목록에 추가해달라고 요청해주세요.</p>
        <button onClick={signOut} className="mt-6 rounded-md bg-blue-600 px-4 py-2 text-sm text-white">다른 계정으로 로그인</button>
      </div>
    </div>
  );
}
