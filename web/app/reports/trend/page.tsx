"use client";

import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { API_BASE_URL } from "@/lib/api";

type TrendResponse = {
  series: { date: string; pass: number; fail: number }[];
  top_failures: { test_case_id: string; title: string; fail_count: number }[];
};

export default function TrendReportPage() {
  const [data, setData] = useState<TrendResponse | null>(null);
  const [days, setDays] = useState(30);

  useEffect(() => {
    const to = new Date();
    const from = new Date();
    from.setDate(from.getDate() - days);
    const fmt = (d: Date) => d.toISOString().slice(0, 10);

    fetch(`${API_BASE_URL}/reports/run-trend?from=${fmt(from)}&to=${fmt(to)}`, { cache: "no-store" })
      .then((r) => r.json())
      .then(setData);
  }, [days]);

  const totalPass = data?.series.reduce((s, d) => s + d.pass, 0) ?? 0;
  const totalFail = data?.series.reduce((s, d) => s + d.fail, 0) ?? 0;
  const successRate = totalPass + totalFail > 0 ? ((totalPass / (totalPass + totalFail)) * 100).toFixed(1) : "-";

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <h1 className="text-2xl font-semibold">성공/실패 추이</h1>
        <select
          className="rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1 text-sm"
          value={days}
          onChange={(e) => setDays(Number(e.target.value))}
        >
          <option value={7}>최근 7일</option>
          <option value={30}>최근 30일</option>
          <option value={90}>최근 90일</option>
        </select>
      </div>

      <div className="mb-4 grid grid-cols-3 gap-3">
        <div className="rounded-lg border border-[var(--border)] p-3">
          <div className="text-xs text-[var(--muted)]">정기 실행 성공</div>
          <div className="text-xl font-semibold text-green-600 dark:text-green-400">{totalPass}</div>
        </div>
        <div className="rounded-lg border border-[var(--border)] p-3">
          <div className="text-xs text-[var(--muted)]">정기 실행 실패</div>
          <div className="text-xl font-semibold text-red-600 dark:text-red-400">{totalFail}</div>
        </div>
        <div className="rounded-lg border border-[var(--border)] p-3">
          <div className="text-xs text-[var(--muted)]">성공률</div>
          <div className="text-xl font-semibold">{successRate}{successRate !== "-" && "%"}</div>
        </div>
      </div>

      {!data || data.series.length === 0 ? (
        <p className="text-[var(--muted)]">해당 기간에 정기 실행 데이터가 없습니다. 스케줄을 등록하면 여기에 표시됩니다.</p>
      ) : (
        <div className="h-72 rounded-lg border border-[var(--border)] p-4">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.series}>
              <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
              <XAxis dataKey="date" fontSize={12} />
              <YAxis fontSize={12} allowDecimals={false} />
              <Tooltip />
              <Legend />
              <Bar dataKey="pass" name="성공" stackId="a" fill="#22c55e" />
              <Bar dataKey="fail" name="실패" stackId="a" fill="#ef4444" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {data && data.top_failures.length > 0 && (
        <div className="mt-6">
          <h2 className="mb-2 font-medium">최근 실패 상위 TC</h2>
          <div className="overflow-hidden rounded-lg border border-[var(--border)]">
            <table className="w-full text-sm">
              <thead className="bg-[var(--surface)] text-left text-[var(--muted)]">
                <tr>
                  <th className="px-3 py-2 font-medium">테스트케이스</th>
                  <th className="px-3 py-2 font-medium">실패 횟수</th>
                </tr>
              </thead>
              <tbody>
                {data.top_failures.map((f) => (
                  <tr key={f.test_case_id} className="border-t border-[var(--border)]">
                    <td className="px-3 py-2">{f.title}</td>
                    <td className="px-3 py-2 text-red-600 dark:text-red-400">{f.fail_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
