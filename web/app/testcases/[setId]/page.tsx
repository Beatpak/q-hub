"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { authFetch } from "@/lib/api";

type TestCase = {
  id: string;
  no: number;
  title: string;
  depth1: string | null;
  depth2: string | null;
  depth3: string | null;
  precondition: string | null;
  steps: string | null;
  expected: string | null;
  notes: string | null;
  is_automated: boolean;
  framework: string | null;
};

type TestCaseSetDetail = {
  id: string;
  name: string;
  source_figma_url: string | null;
  filename: string;
  test_case_count: number;
  test_cases: TestCase[];
};

function Cell({ value }: { value: string | null }) {
  if (!value) return <span className="text-[var(--muted)]">-</span>;
  return <div className="whitespace-pre-wrap">{value}</div>;
}

export default function TestCaseSetDetailPage({ params }: { params: { setId: string } }) {
  const [data, setData] = useState<TestCaseSetDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [filters, setFilters] = useState({ depth1: "", depth2: "", depth3: "" });
  const [search, setSearch] = useState("");
  const [editing, setEditing] = useState<TestCase | null>(null);
  const [editForm, setEditForm] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);

  function openEdit(tc: TestCase) {
    setEditing(tc);
    setEditError(null);
    setEditForm({
      title: tc.title,
      depth1: tc.depth1 ?? "",
      depth2: tc.depth2 ?? "",
      depth3: tc.depth3 ?? "",
      precondition: tc.precondition ?? "",
      steps: tc.steps ?? "",
      expected: tc.expected ?? "",
      notes: tc.notes ?? "",
    });
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    if (!editing) return;
    setSaving(true);
    setEditError(null);
    try {
      const res = await authFetch(
        `/testcases/sets/${params.setId}/cases/${editing.id}`,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(editForm),
        }
      );
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail ?? "저장에 실패했습니다.");
      }
      const updated: TestCase = await res.json();
      setData((d) =>
        d ? { ...d, test_cases: d.test_cases.map((tc) => (tc.id === updated.id ? updated : tc)) } : d
      );
      setEditing(null);
    } catch (err) {
      setEditError(err instanceof Error ? err.message : "저장 중 오류가 발생했습니다.");
    } finally {
      setSaving(false);
    }
  }

  useEffect(() => {
    async function load() {
      setLoading(true);
      try {
        const res = await authFetch(`/testcases/sets/${params.setId}`);
        if (!res.ok) throw new Error("상세 정보를 불러오지 못했습니다.");
        setData(await res.json());
        setError(null);
      } catch (e) {
        setError(e instanceof Error ? e.message : "알 수 없는 오류");
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [params.setId]);

  const depth1Options = useMemo(
    () => Array.from(new Set((data?.test_cases ?? []).map((tc) => tc.depth1).filter(Boolean))) as string[],
    [data]
  );
  const depth2Options = useMemo(
    () =>
      Array.from(
        new Set(
          (data?.test_cases ?? [])
            .filter((tc) => !filters.depth1 || tc.depth1 === filters.depth1)
            .map((tc) => tc.depth2)
            .filter(Boolean)
        )
      ) as string[],
    [data, filters.depth1]
  );
  const depth3Options = useMemo(
    () =>
      Array.from(
        new Set(
          (data?.test_cases ?? [])
            .filter((tc) => !filters.depth2 || tc.depth2 === filters.depth2)
            .map((tc) => tc.depth3)
            .filter(Boolean)
        )
      ) as string[],
    [data, filters.depth2]
  );

  const filtered = useMemo(() => {
    if (!data) return [];
    const query = search.trim().toLowerCase();
    return data.test_cases.filter((tc) => {
      if (
        (filters.depth1 && tc.depth1 !== filters.depth1) ||
        (filters.depth2 && tc.depth2 !== filters.depth2) ||
        (filters.depth3 && tc.depth3 !== filters.depth3)
      ) {
        return false;
      }
      if (!query) return true;
      return [
        String(tc.no),
        tc.title,
        tc.depth1,
        tc.depth2,
        tc.depth3,
        tc.precondition,
        tc.steps,
        tc.expected,
        tc.notes,
      ].some((v) => (v ?? "").toLowerCase().includes(query));
    });
  }, [data, filters, search]);

  if (loading) return <p className="text-[var(--muted)]">불러오는 중...</p>;
  if (error) return <p className="text-red-600">{error}</p>;
  if (!data) return null;

  return (
    <div>
      <div className="mb-4 flex items-start justify-between">
        <div>
        <Link href="/testcases" className="text-sm text-blue-600 hover:underline dark:text-blue-400">
          ← 테스트케이스 목록
        </Link>
        <h1 className="mt-1 text-2xl font-semibold">{data.name}</h1>
        <p className="text-sm text-[var(--muted)]">
          {data.filename} · 총 {data.test_case_count}건
          {data.source_figma_url && (
            <>
              {" · "}
              <a href={data.source_figma_url} target="_blank" rel="noreferrer" className="text-blue-600 hover:underline dark:text-blue-400">
                Figma 원본
              </a>
            </>
          )}
        </p>
        </div>
        <button
          onClick={async () => {
            const response = await authFetch(`/testcases/sets/${params.setId}/csv`);
            if (!response.ok) return;
            const blob = await response.blob();
            const url = URL.createObjectURL(blob);
            const link = document.createElement("a");
            link.href = url;
            link.download = data.filename;
            link.click();
            URL.revokeObjectURL(url);
          }}
          className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          CSV 다운로드
        </button>
      </div>

      <div className="mb-4 flex flex-wrap gap-2">
        <select
          className="rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1 text-sm"
          value={filters.depth1}
          onChange={(e) => setFilters({ depth1: e.target.value, depth2: "", depth3: "" })}
        >
          <option value="">1Depth 전체</option>
          {depth1Options.map((o) => (
            <option key={o} value={o}>{o}</option>
          ))}
        </select>
        <select
          className="rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1 text-sm"
          value={filters.depth2}
          onChange={(e) => setFilters((f) => ({ ...f, depth2: e.target.value, depth3: "" }))}
        >
          <option value="">2Depth 전체</option>
          {depth2Options.map((o) => (
            <option key={o} value={o}>{o}</option>
          ))}
        </select>
        <select
          className="rounded-md border border-[var(--border)] bg-[var(--background)] px-2 py-1 text-sm"
          value={filters.depth3}
          onChange={(e) => setFilters((f) => ({ ...f, depth3: e.target.value }))}
        >
          <option value="">3Depth 전체</option>
          {depth3Options.map((o) => (
            <option key={o} value={o}>{o}</option>
          ))}
        </select>
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="전체 열 검색 (제목, 절차, 예상결과 등)"
          className="w-64 rounded-md border border-[var(--border)] bg-[var(--background)] px-3 py-1 text-sm"
        />
        <span className="ml-auto self-center text-sm text-[var(--muted)]">{filtered.length}건 표시</span>
      </div>

      <div className="overflow-x-auto rounded-lg border border-[var(--border)]">
        <table className="w-full min-w-[1100px] table-fixed text-sm">
          <colgroup>
            <col className="w-12" />
            <col className="w-56" />
            <col className="w-28" />
            <col className="w-28" />
            <col className="w-28" />
            <col className="w-56" />
            <col className="w-56" />
            <col className="w-56" />
            <col className="w-32" />
            <col className="w-16" />
          </colgroup>
          <thead className="bg-[var(--surface)] text-left text-[var(--muted)]">
            <tr>
              <th className="px-3 py-2 font-medium">No.</th>
              <th className="px-3 py-2 font-medium">제목</th>
              <th className="px-3 py-2 font-medium">1Depth</th>
              <th className="px-3 py-2 font-medium">2Depth</th>
              <th className="px-3 py-2 font-medium">3Depth</th>
              <th className="px-3 py-2 font-medium">사전조건</th>
              <th className="px-3 py-2 font-medium">절차</th>
              <th className="px-3 py-2 font-medium">예상결과</th>
              <th className="px-3 py-2 font-medium">비고</th>
              <th className="px-3 py-2 font-medium"></th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((tc) => (
              <tr key={tc.id} className="border-t border-[var(--border)] align-top hover:bg-[var(--surface)]">
                <td className="px-3 py-2">{tc.no}</td>
                <td className="px-3 py-2 font-medium">
                  {tc.title}
                  {tc.is_automated && (
                    <span className="ml-1 rounded bg-green-500/10 px-1.5 py-0.5 text-xs text-green-600 dark:text-green-400">
                      {tc.framework ?? "자동화"}
                    </span>
                  )}
                </td>
                <td className="px-3 py-2"><Cell value={tc.depth1} /></td>
                <td className="px-3 py-2"><Cell value={tc.depth2} /></td>
                <td className="px-3 py-2"><Cell value={tc.depth3} /></td>
                <td className="px-3 py-2"><Cell value={tc.precondition} /></td>
                <td className="px-3 py-2"><Cell value={tc.steps} /></td>
                <td className="px-3 py-2"><Cell value={tc.expected} /></td>
                <td className="px-3 py-2"><Cell value={tc.notes} /></td>
                <td className="px-3 py-2">
                  <button
                    onClick={() => openEdit(tc)}
                    className="rounded border border-[var(--border)] px-2 py-1 text-xs hover:bg-[var(--background)]"
                  >
                    수정
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {editing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <form
            onSubmit={handleSave}
            className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-lg border border-[var(--border)] bg-[var(--background)] p-6 shadow-xl"
          >
            <h2 className="mb-4 text-lg font-semibold">TC #{editing.no} 수정</h2>

            {editError && (
              <div className="mb-3 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
                {editError}
              </div>
            )}

            <label className="mb-3 block text-sm">
              <span className="mb-1 block font-medium">제목 *</span>
              <input
                value={editForm.title}
                onChange={(e) => setEditForm((f) => ({ ...f, title: e.target.value }))}
                required
                className="w-full rounded-md border border-[var(--border)] bg-[var(--surface)] px-3 py-2"
                disabled={saving}
              />
            </label>

            <div className="mb-3 grid grid-cols-3 gap-2">
              {(["depth1", "depth2", "depth3"] as const).map((key, i) => (
                <label key={key} className="block text-sm">
                  <span className="mb-1 block font-medium">{i + 1}Depth</span>
                  <input
                    value={editForm[key]}
                    onChange={(e) => setEditForm((f) => ({ ...f, [key]: e.target.value }))}
                    className="w-full rounded-md border border-[var(--border)] bg-[var(--surface)] px-3 py-2"
                    disabled={saving}
                  />
                </label>
              ))}
            </div>

            {(
              [
                ["precondition", "사전조건", 3],
                ["steps", "절차", 5],
                ["expected", "예상결과", 3],
                ["notes", "비고", 2],
              ] as const
            ).map(([key, label, rows]) => (
              <label key={key} className="mb-3 block text-sm">
                <span className="mb-1 block font-medium">{label}</span>
                <textarea
                  value={editForm[key]}
                  onChange={(e) => setEditForm((f) => ({ ...f, [key]: e.target.value }))}
                  rows={rows}
                  className="w-full rounded-md border border-[var(--border)] bg-[var(--surface)] px-3 py-2 font-mono text-xs"
                  disabled={saving}
                />
              </label>
            ))}

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setEditing(null)}
                disabled={saving}
                className="rounded-md border border-[var(--border)] px-4 py-2 text-sm hover:bg-[var(--surface)]"
              >
                취소
              </button>
              <button
                type="submit"
                disabled={saving}
                className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-60"
              >
                {saving ? "저장 중..." : "저장"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
