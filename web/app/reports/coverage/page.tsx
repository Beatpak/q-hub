"use client";

import { useEffect, useState } from "react";
import { API_BASE_URL } from "@/lib/api";

type CoverageItem = {
  depth1: string;
  current_total: number;
  current_automated: number;
  current_coverage_pct: number | null;
  baseline_coverage_pct: number | null;
  delta_pct: number | null;
};
type CompareResponse = { baseline: string; baseline_date: string; items: CoverageItem[] };

const BASELINES = [
  { value: "day", label: "전일 대비" },
  { value: "week", label: "전주 대비" },
  { value: "month", label: "전월 대비" },
  { value: "year", label: "전년 대비" },
] as const;

function DeltaBadge({ delta }: { delta: number | null }) {
  if (delta === null) return <span className="text-xs text-[var(--muted)]">데이터 없음</span>;
  if (delta === 0) return <span className="text-xs text-[var(--muted)]">변동 없음</span>;
  const up = delta > 0;
  return (
    <span className={`text-xs font-medium ${up ? "text-green-600 dark:text-green-400" : "text-red-600 dark:text-red-400"}`}>
      {up ? "▲" : "▼"} {Math.abs(delta)}%p
    </span>
  );
}

export default function CoverageReportPage() {
  const [baseline, setBaseline] = useState<(typeof BASELINES)[number]["value"]>("week");
  const [data, setData] = useState<CompareResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    fetch(`${API_BASE_URL}/reports/coverage/compare?baseline=${baseline}`, { cache: "no-store" })
      .then((r) => r.json())
      .then(setData)
      .finally(() => setLoading(false));
  }, [baseline]);

  const overallTotal = data?.items.reduce((s, i) => s + i.current_total, 0) ?? 0;
  const overallAutomated = data?.items.reduce((s, i) => s + i.current_automated, 0) ?? 0;
  const overallPct = overallTotal > 0 ? ((overallAutomated / overallTotal) * 100).toFixed(1) : "-";

  return (
    <div>
      <div className="mb-4 flex items-center justify-between">
        <h1 className="text-2xl font-semibold">커버리지</h1>
        <div className="flex gap-1 rounded-md border border-[var(--border)] p-1">
          {BASELINES.map((b) => (
            <button
              key={b.value}
              onClick={() => setBaseline(b.value)}
              className={`rounded px-3 py-1 text-xs font-medium ${
                baseline === b.value
                  ? "bg-blue-600 text-white"
                  : "text-[var(--muted)] hover:bg-[var(--surface)]"
              }`}
            >
              {b.label}
            </button>
          ))}
        </div>
      </div>

      <div className="mb-6 rounded-lg border border-[var(--border)] p-4">
        <div className="text-xs text-[var(--muted)]">전체 자동화 커버리지</div>
        <div className="text-3xl font-semibold">{overallPct}{overallPct !== "-" && "%"}</div>
        <div className="text-xs text-[var(--muted)]">{overallAutomated} / {overallTotal} TC 자동화</div>
      </div>

      {loading ? (
        <p className="text-[var(--muted)]">불러오는 중...</p>
      ) : !data || data.items.length === 0 ? (
        <p className="text-[var(--muted)]">테스트케이스가 없습니다.</p>
      ) : (
        <div className="overflow-hidden rounded-lg border border-[var(--border)]">
          <table className="w-full text-sm">
            <thead className="bg-[var(--surface)] text-left text-[var(--muted)]">
              <tr>
                <th className="px-3 py-2 font-medium">기능(1Depth)</th>
                <th className="px-3 py-2 font-medium">현재 커버리지</th>
                <th className="px-3 py-2 font-medium">진행률</th>
                <th className="px-3 py-2 font-medium">
                  {BASELINES.find((b) => b.value === baseline)?.label} ({data.baseline_date})
                </th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((item) => (
                <tr key={item.depth1} className="border-t border-[var(--border)]">
                  <td className="px-3 py-2 font-medium">{item.depth1}</td>
                  <td className="px-3 py-2">
                    {item.current_coverage_pct ?? 0}%
                    <span className="ml-1 text-xs text-[var(--muted)]">
                      ({item.current_automated}/{item.current_total})
                    </span>
                  </td>
                  <td className="px-3 py-2">
                    <div className="h-2 w-32 overflow-hidden rounded-full bg-[var(--surface)]">
                      <div
                        className="h-full bg-blue-500"
                        style={{ width: `${item.current_coverage_pct ?? 0}%` }}
                      />
                    </div>
                  </td>
                  <td className="px-3 py-2">
                    <DeltaBadge delta={item.delta_pct} />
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
