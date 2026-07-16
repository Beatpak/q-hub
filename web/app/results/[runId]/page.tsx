"use client";

import Link from "next/link";
import { Fragment, useEffect, useState } from "react";
import { API_BASE_URL } from "@/lib/api";

type Run = {
  id: string;
  config_name: string | null;
  status: string;
  trigger_type: string;
  started_at: string | null;
  finished_at: string | null;
  triggered_by: string | null;
};

type RunResult = {
  id: string;
  test_case_id: string;
  test_case_no: number | null;
  test_case_title: string | null;
  status: string;
  duration_ms: number | null;
  error_log: string | null;
  screenshot_url: string | null;
};

function ResultBadge({ status }: { status: string }) {
  const styles: Record<string, string> = {
    pass: "bg-green-500/10 text-green-600 dark:text-green-400",
    fail: "bg-red-500/10 text-red-600 dark:text-red-400",
    skip: "bg-gray-500/10 text-gray-500 dark:text-gray-400",
  };
  return <span className={`rounded px-2 py-0.5 text-xs ${styles[status] ?? ""}`}>{status}</span>;
}

export default function RunDetailPage({ params }: { params: { runId: string } }) {
  const [run, setRun] = useState<Run | null>(null);
  const [results, setResults] = useState<RunResult[]>([]);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [lightbox, setLightbox] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      fetch(`${API_BASE_URL}/runs/${params.runId}`, { cache: "no-store" }).then((r) => r.json()),
      fetch(`${API_BASE_URL}/runs/${params.runId}/results`, { cache: "no-store" }).then((r) => r.json()),
    ])
      .then(([runData, resultsData]) => {
        setRun(runData);
        setResults(resultsData);
      })
      .finally(() => setLoading(false));
  }, [params.runId]);

  const failCount = results.filter((r) => r.status === "fail").length;
  const passCount = results.filter((r) => r.status === "pass").length;

  if (loading) return <p className="text-[var(--muted)]">불러오는 중...</p>;
  if (!run) return <p className="text-red-600">실행을 찾을 수 없습니다.</p>;

  return (
    <div>
      <Link href="/results" className="text-sm text-blue-600 hover:underline dark:text-blue-400">
        ← 실행 결과 목록
      </Link>
      <h1 className="mt-1 text-2xl font-semibold">{run.config_name}</h1>
      <p className="mt-1 text-sm text-[var(--muted)]">
        상태: <span className="font-medium">{run.status}</span> · 성공 {passCount} / 실패 {failCount} / 전체 {results.length}
        {run.triggered_by && <> · 요청자: {run.triggered_by}</>}
      </p>

      <div className="mt-4 overflow-hidden rounded-lg border border-[var(--border)]">
        <table className="w-full text-sm">
          <thead className="bg-[var(--surface)] text-left text-[var(--muted)]">
            <tr>
              <th className="w-14 px-3 py-2 font-medium">No.</th>
              <th className="px-3 py-2 font-medium">테스트케이스</th>
              <th className="w-20 px-3 py-2 font-medium">결과</th>
              <th className="w-24 px-3 py-2 font-medium">소요시간</th>
              <th className="w-24 px-3 py-2 font-medium">상세</th>
            </tr>
          </thead>
          <tbody>
            {results.map((r) => {
              const isExpanded = expanded === r.id;
              return (
                <Fragment key={r.id}>
                  <tr className="border-t border-[var(--border)] hover:bg-[var(--surface)]">
                    <td className="px-3 py-2">{r.test_case_no}</td>
                    <td className="px-3 py-2">{r.test_case_title}</td>
                    <td className="px-3 py-2"><ResultBadge status={r.status} /></td>
                    <td className="px-3 py-2 text-[var(--muted)]">
                      {r.duration_ms != null ? `${(r.duration_ms / 1000).toFixed(2)}s` : "-"}
                    </td>
                    <td className="px-3 py-2">
                      {r.status === "fail" ? (
                        <button
                          className="text-blue-600 hover:underline dark:text-blue-400"
                          onClick={() => setExpanded(isExpanded ? null : r.id)}
                        >
                          {isExpanded ? "닫기" : "로그 보기"}
                        </button>
                      ) : (
                        <span className="text-[var(--muted)]">-</span>
                      )}
                    </td>
                  </tr>
                  {isExpanded && (
                    <tr>
                      <td colSpan={5} className="border-t border-[var(--border)] bg-[var(--surface)] p-4">
                        <div className="flex flex-col gap-3 md:flex-row">
                          <div className="flex-1">
                            <div className="mb-1 text-xs font-medium text-[var(--muted)]">에러 로그</div>
                            <pre className="max-h-64 overflow-auto rounded-md bg-black/80 p-3 text-xs text-red-300">
                              {r.error_log ?? "로그 없음"}
                            </pre>
                          </div>
                          {r.screenshot_url && (
                            <div className="w-full shrink-0 md:w-48">
                              <div className="mb-1 text-xs font-medium text-[var(--muted)]">스크린샷</div>
                              {/* eslint-disable-next-line @next/next/no-img-element */}
                              <img
                                src={`${API_BASE_URL}${r.screenshot_url}`}
                                alt={`${r.test_case_title} 실패 스크린샷`}
                                className="cursor-zoom-in rounded-md border border-[var(--border)]"
                                onClick={() => setLightbox(`${API_BASE_URL}${r.screenshot_url}`)}
                              />
                            </div>
                          )}
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>

      {lightbox && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-8"
          onClick={() => setLightbox(null)}
        >
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={lightbox} alt="확대 스크린샷" className="max-h-full max-w-full rounded-md shadow-2xl" />
        </div>
      )}
    </div>
  );
}
