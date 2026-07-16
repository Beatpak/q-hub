"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { API_BASE_URL } from "@/lib/api";

type Summary = {
  sets: { count: number; total_tc: number; automated_tc: number; automation_rate_pct: number | null };
  coverage: { overall_pct: number | null; delta_week_pct: number | null };
  today_runs: { total: number; passed: number; failed: number; error: number; queued: number; running: number };
  recent_failures: { run_id: string; test_case_id: string; test_case_title: string; screenshot_url: string | null; created_at: string }[];
  schedules: { id: string; name: string; cron: string; enabled: boolean; next_run_time: string | null }[];
  trend_series: { date: string; pass: number; fail: number }[];
};

function Card({ title, href, children }: { title: string; href: string; children: React.ReactNode }) {
  return (
    <Link
      href={href}
      className="block rounded-lg border border-[var(--border)] p-4 transition-colors hover:border-blue-500/50 hover:bg-[var(--surface)]"
    >
      <div className="mb-2 text-sm font-medium text-[var(--muted)]">{title}</div>
      {children}
    </Link>
  );
}

export default function DashboardPage() {
  const [data, setData] = useState<Summary | null>(null);

  useEffect(() => {
    fetch(`${API_BASE_URL}/dashboard/summary`, { cache: "no-store" })
      .then((r) => r.json())
      .then(setData);
  }, []);

  if (!data) return <p className="text-[var(--muted)]">불러오는 중...</p>;

  return (
    <div>
      <h1 className="mb-4 text-2xl font-semibold">대시보드</h1>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {/* 1. 최근 실행 추이 미니 차트 */}
        <Card title="최근 실행 추이 (정기 실행, 14일)" href="/reports/trend">
          {data.trend_series.length === 0 ? (
            <p className="text-sm text-[var(--muted)]">정기 실행 데이터가 없습니다.</p>
          ) : (
            <div className="h-28">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.trend_series}>
                  <XAxis dataKey="date" hide />
                  <YAxis hide allowDecimals={false} />
                  <Tooltip />
                  <Bar dataKey="pass" stackId="a" fill="#22c55e" />
                  <Bar dataKey="fail" stackId="a" fill="#ef4444" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>

        {/* 2. 전체 커버리지 + 전주 대비 델타 */}
        <Card title="전체 자동화 커버리지" href="/reports/coverage">
          <div className="flex items-baseline gap-2">
            <span className="text-3xl font-semibold">
              {data.coverage.overall_pct ?? "-"}
              {data.coverage.overall_pct !== null && "%"}
            </span>
            {data.coverage.delta_week_pct !== null && (
              <span
                className={`text-sm font-medium ${
                  data.coverage.delta_week_pct >= 0
                    ? "text-green-600 dark:text-green-400"
                    : "text-red-600 dark:text-red-400"
                }`}
              >
                {data.coverage.delta_week_pct >= 0 ? "▲" : "▼"} {Math.abs(data.coverage.delta_week_pct)}%p (전주)
              </span>
            )}
          </div>
        </Card>

        {/* 3. 최근 실패 TC 목록 */}
        <Card title="최근 실패 TC" href="/results">
          {data.recent_failures.length === 0 ? (
            <p className="text-sm text-[var(--muted)]">최근 실패 이력이 없습니다.</p>
          ) : (
            <ul className="flex flex-col gap-1.5">
              {data.recent_failures.map((f) => (
                <li key={f.run_id + f.test_case_id} className="flex items-center gap-2 text-sm">
                  {f.screenshot_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={`${API_BASE_URL}${f.screenshot_url}`}
                      alt=""
                      className="h-8 w-8 rounded border border-[var(--border)] object-cover"
                    />
                  ) : (
                    <span className="h-8 w-8 shrink-0 rounded border border-[var(--border)] bg-[var(--surface)]" />
                  )}
                  <span className="truncate">{f.test_case_title}</span>
                </li>
              ))}
            </ul>
          )}
        </Card>

        {/* 4. 스케줄 상태 */}
        <Card title="스케줄 상태" href="/schedules">
          {data.schedules.length === 0 ? (
            <p className="text-sm text-[var(--muted)]">등록된 스케줄이 없습니다.</p>
          ) : (
            <ul className="flex flex-col gap-1.5 text-sm">
              {data.schedules.map((s) => (
                <li key={s.id} className="flex items-center justify-between">
                  <span className="truncate">{s.name}</span>
                  <span className="text-xs text-[var(--muted)]">
                    {s.enabled
                      ? s.next_run_time
                        ? `다음: ${new Date(s.next_run_time).toLocaleString("ko-KR", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" })}`
                        : "대기 중"
                      : "OFF"}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Card>

        {/* 5. TC 세트 수 · 자동화율 요약 */}
        <Card title="테스트케이스 요약" href="/testcases">
          <div className="text-3xl font-semibold">{data.sets.count}<span className="text-base font-normal text-[var(--muted)]"> 세트</span></div>
          <div className="mt-1 text-sm text-[var(--muted)]">
            총 {data.sets.total_tc}건 · 자동화 {data.sets.automated_tc}건 ({data.sets.automation_rate_pct ?? 0}%)
          </div>
        </Card>

        {/* 6. 오늘 실행 요약 */}
        <Card title="오늘 실행 요약" href="/results">
          <div className="text-3xl font-semibold">{data.today_runs.total}<span className="text-base font-normal text-[var(--muted)]"> 건</span></div>
          <div className="mt-1 flex gap-3 text-sm">
            <span className="text-green-600 dark:text-green-400">성공 {data.today_runs.passed}</span>
            <span className="text-red-600 dark:text-red-400">실패 {data.today_runs.failed + data.today_runs.error}</span>
            <span className="text-yellow-600 dark:text-yellow-400">진행중 {data.today_runs.queued + data.today_runs.running}</span>
          </div>
        </Card>
      </div>
    </div>
  );
}
