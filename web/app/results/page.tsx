"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { API_BASE_URL } from "@/lib/api";

type Run = {
  id: string;
  config_name: string | null;
  scope: { set_ids: string[]; test_case_ids: string[]; tags: string[] };
  trigger_type: string;
  status: string;
  started_at: string | null;
  finished_at: string | null;
  triggered_by: string | null;
  created_at: string;
};

function StatusBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    passed: "bg-green-500/10 text-green-600 dark:text-green-400",
    failed: "bg-red-500/10 text-red-600 dark:text-red-400",
    error: "bg-red-500/10 text-red-600 dark:text-red-400",
    running: "bg-blue-500/10 text-blue-600 dark:text-blue-400",
    queued: "bg-yellow-500/10 text-yellow-600 dark:text-yellow-400",
  };
  return <span className={`rounded px-2 py-0.5 text-xs ${styles[status] ?? ""}`}>{status}</span>;
}

export default function ResultsPage() {
  const [runs, setRuns] = useState<Run[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`${API_BASE_URL}/runs`, { cache: "no-store" })
      .then((r) => r.json())
      .then((d: Run[]) => setRuns(d))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div>
      <h1 className="mb-4 text-2xl font-semibold">실행 결과</h1>

      {loading ? (
        <p className="text-[var(--muted)]">불러오는 중...</p>
      ) : runs.length === 0 ? (
        <p className="text-[var(--muted)]">아직 실행 이력이 없습니다.</p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-[var(--border)]">
          <table className="w-full text-sm">
            <thead className="bg-[var(--surface)] text-left text-[var(--muted)]">
              <tr>
                <th className="px-3 py-2 font-medium">설정</th>
                <th className="px-3 py-2 font-medium">트리거</th>
                <th className="px-3 py-2 font-medium">상태</th>
                <th className="px-3 py-2 font-medium">요청자</th>
                <th className="px-3 py-2 font-medium">요청 시각</th>
                <th className="px-3 py-2 font-medium">완료 시각</th>
              </tr>
            </thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.id} className="border-t border-[var(--border)] hover:bg-[var(--surface)]">
                  <td className="px-3 py-2">
                    <Link href={`/results/${r.id}`} className="font-medium text-blue-600 hover:underline dark:text-blue-400">
                      {r.config_name ?? "-"}
                    </Link>
                  </td>
                  <td className="px-3 py-2">{r.trigger_type}</td>
                  <td className="px-3 py-2"><StatusBadge status={r.status} /></td>
                  <td className="px-3 py-2 text-[var(--muted)]">{r.triggered_by ?? "-"}</td>
                  <td className="px-3 py-2 text-[var(--muted)]">{new Date(r.created_at).toLocaleString("ko-KR")}</td>
                  <td className="px-3 py-2 text-[var(--muted)]">
                    {r.finished_at ? new Date(r.finished_at).toLocaleString("ko-KR") : "-"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
